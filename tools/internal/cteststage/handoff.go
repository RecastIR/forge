package cteststage

import (
	"context"
	"encoding/binary"
	"encoding/json/v2"
	"errors"
	"fmt"
	"io"
	"net"
	"os"
	"os/exec"
	"path/filepath"
	"slices"
	"syscall"
)

// The workflow sends one existing directory description and a bounded
// description of its post-Make state. No supplied argv is ever executed.
type handoff struct {
	PID                              int
	Token, Directory, Preset, Config string
	Argv                             []string
	BuildNS                          []int64
	Interpreter                      string
	Environment                      map[string]string
}

func environment(m map[string]string) []string {
	out := make([]string, 0, len(m))
	for k, v := range m {
		out = append(out, k+"="+v)
	}
	return out
}

func socketPair() (*net.UnixConn, *os.File, error) {
	pair, err := syscall.Socketpair(syscall.AF_UNIX, syscall.SOCK_STREAM, 0)
	if err != nil {
		return nil, nil, err
	}
	syscall.CloseOnExec(pair[0])
	syscall.CloseOnExec(pair[1])
	parent := os.NewFile(uintptr(pair[0]), "owner")
	child := os.NewFile(uintptr(pair[1]), "workflow")
	link, err := net.FileConn(parent)
	parent.Close()
	if err != nil {
		child.Close()
		return nil, nil, err
	}
	return link.(*net.UnixConn), child, nil
}

func receive(link *net.UnixConn) (*os.File, handoff, error) {
	var state handoff
	var lead [1]byte
	control := make([]byte, syscall.CmsgSpace(4))
	n, size, flags, _, err := link.ReadMsgUnix(lead[:], control)
	if err != nil {
		return nil, state, err
	}
	messages, err := syscall.ParseSocketControlMessage(control[:size])
	if err != nil {
		return nil, state, err
	}
	var fds []int
	for _, m := range messages {
		rights, e := syscall.ParseUnixRights(&m)
		if e != nil {
			err = e
		}
		for _, fd := range rights {
			syscall.CloseOnExec(fd)
		}
		fds = append(fds, rights...)
	}
	if err != nil || n != 1 || lead[0] != 'D' || flags&syscall.MSG_CTRUNC != 0 || len(fds) != 1 {
		for _, fd := range fds {
			syscall.Close(fd)
		}
		return nil, state, errors.New("expected one build lock from the workflow")
	}
	lock := os.NewFile(uintptr(fds[0]), "build directory")
	var length uint32
	if err = binary.Read(link, binary.BigEndian, &length); err != nil || length == 0 || length > maxEnvelope {
		return lock, state, errors.New("invalid handoff size")
	}
	raw := make([]byte, length)
	if _, err = io.ReadFull(link, raw); err != nil {
		return lock, state, err
	}
	err = json.Unmarshal(raw, &state, json.RejectUnknownMembers(true))
	return lock, state, err
}

func (p plan) verifyLock(lock *os.File) error {
	st, err := physicalDir(p.dir)
	if err != nil {
		return err
	}
	held, err := lock.Stat()
	if err != nil || !os.SameFile(st, held) || !os.SameFile(st, p.directory) {
		return errors.New("changed configuration directory")
	}
	if _, err = os.Lstat(p.dir + "/guest-process.active"); !errors.Is(err, os.ErrNotExist) {
		return errors.New("unsettled guest process")
	}
	marker := p.dir + "/.ctest-unsettled"
	info, err := os.Lstat(marker)
	if err != nil || !regular(info) || info.Size() != int64(len(p.token)) {
		return errors.New("missing live claim")
	}
	contents, err := os.ReadFile(marker)
	if err != nil || string(contents) != p.token {
		return errors.New("changed live claim")
	}
	return nil
}

func (p plan) verifyHandoff(lock *os.File, h handoff) error {
	if h.PID <= 1 || h.Token != p.token || h.Directory != p.dir || h.Preset != p.Gate || h.Config != p.config || !slices.Equal(h.Argv, p.execution) {
		return errors.New("unexpected live owner, configuration or CTest arguments")
	}
	for _, key := range []string{"BUILD_ROOT", "FORGE_TEST_RUN_ID", "CTEST_PARALLEL_LEVEL", "FORGE_MEMORY_EVENT_CONFIGURATION", "FORGE_MEMORY_EVENT_EVIDENCE", "FORGE_MACOS_TOOLCHAIN", "PATH"} {
		if h.Environment[key] != p.env[key] {
			return fmt.Errorf("different child environment: %s", key)
		}
	}
	for _, key := range []string{"FORGE_LIVE_HANDOFF", "FORGE_NATIVE_GATE", "FORGE_CI_TIMING_SUMMARY", "FORGE_CI_TIMING_FILE"} {
		if _, ok := h.Environment[key]; ok {
			return fmt.Errorf("leaked %s", key)
		}
	}
	return p.verifyLock(lock)
}

type makeProcess struct {
	link    *net.UnixConn
	done    chan struct{}
	outcome process
}

// Wait runs once, including on acquisition failure. Closing the private
// channel unblocks a pending read when Make exits without a handoff.
func (o Owner) startMake(ctx context.Context, l Live, p plan) (*makeProcess, error) {
	link, child, err := socketPair()
	if err != nil {
		return nil, err
	}
	defer child.Close()
	cmd := exec.CommandContext(ctx, "/usr/bin/make", p.Argv[1:]...)
	cmd.Args = p.Argv
	cmd.Dir = l.Source
	cmd.Env = environment(p.env)
	cmd.Stdout = o.Stdout
	cmd.Stderr = o.Stderr
	cmd.ExtraFiles = []*os.File{child}
	m := &makeProcess{link: link, done: make(chan struct{})}
	if err = m.outcome.start(cmd); err != nil {
		link.Close()
		return nil, err
	}
	go func() {
		m.outcome.wait(cmd)
		link.Close()
		close(m.done)
	}()
	if _, err = fmt.Fprintln(m.link, l.Revision, l.ManagedKey); err != nil {
		m.link.Close()
		<-m.done
		return nil, err
	}
	return m, nil
}

// Do not resolve registered Python launchers. Only the external CTest
// program itself is located once using the approved workflow PATH.
func executable(path string) (string, string, error) {
	for _, dir := range filepath.SplitList(path) {
		if !filepath.IsAbs(dir) {
			return "", "", errors.New("relative CTest search directory")
		}
		name := filepath.Join(dir, "ctest")
		if f, e := os.Stat(name); e == nil && f.Mode().IsRegular() && f.Mode().Perm()&0111 != 0 {
			real, err := filepath.EvalSymlinks(name)
			if err != nil {
				return "", "", err
			}
			hash, err := digestFile(real, 256<<20)
			return real, hash, err
		}
	}
	return "", "", errors.New("missing CTest executable")
}
