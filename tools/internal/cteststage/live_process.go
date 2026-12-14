package cteststage

import (
	"bytes"
	"context"
	"crypto/sha256"
	"errors"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"slices"
	"strings"
	"syscall"
	"time"

	"github.com/RecastIR/forge/tools/internal/ctestadmission"
	"github.com/RecastIR/forge/tools/internal/ctestreport"
	"github.com/RecastIR/forge/tools/internal/reservedwait"
)

type process struct {
	Lifecycle          *retirement `json:",omitempty"`
	Argv               []string
	PID                int
	Started, Completed time.Time
	Exit               *int
	Error              string
}

func (p *process) start(cmd *exec.Cmd) error {
	p.Argv = cmd.Args
	if err := cmd.Start(); err != nil {
		p.Error = err.Error()
		return err
	}
	p.PID = cmd.Process.Pid
	p.Started = time.Now()
	return nil
}

func (p *process) wait(cmd *exec.Cmd) error {
	err := cmd.Wait()
	p.Completed = time.Now()
	if err != nil {
		p.Error = err.Error()
	}
	if cmd.ProcessState != nil {
		status := cmd.ProcessState.Sys().(syscall.WaitStatus)
		code := status.ExitStatus()
		if status.Signaled() {
			code = -int(status.Signal())
		}
		p.Exit = &code
	}
	return err
}

func (p process) status() int {
	if p.Exit == nil {
		return 1
	}
	if *p.Exit < 0 {
		return 128 - *p.Exit
	}
	if *p.Exit == 0 && p.Error != "" {
		return 5
	}
	return *p.Exit
}

type observation struct {
	Revision, SourceSHA, Directory, Preset, Config, RunID    string
	Device, Inode                                            uint64
	Owner, Workers                                           int
	Executable, ExecutableSHA, EnvironmentSHA, GeneratedSHA  string
	Make, FullRegistration, Registration, Execution          process
	PreflightSHA, ReportSHA                                  string
	FullSHA                                                  string
	BuildNS                                                  []int64
	Products                                                 map[string]product
	RegistrationOnly, Fixture                                bool
	SourceChecks                                             int64
	Validation, Acquisition, Admission, Publication, Recheck int64
	External, Status                                         int
	Inspection, Oracle                                       *int
	Failure                                                  string
	Quarantined                                              bool
}

type evidenceFile struct {
	path   string
	info   os.FileInfo
	digest string
	limit  int64
}

func bindFile(path string, limit int64) (evidenceFile, error) {
	file := evidenceFile{path: path, limit: limit}
	var err error
	file.info, err = os.Lstat(path)
	if err != nil {
		return file, err
	}
	file.digest, err = digestFile(path, limit)
	if err != nil {
		return file, err
	}
	return file, file.identity()
}

func (f evidenceFile) identity() error {
	st, err := os.Lstat(f.path)
	if err != nil || f.info == nil || !same(f.info, st) {
		return fmt.Errorf("missing or replaced %s", f.path)
	}
	return nil
}

func (f evidenceFile) verify() error {
	if err := f.identity(); err != nil {
		return err
	}
	sum, err := digestFile(f.path, f.limit)
	if err != nil || sum != f.digest {
		return fmt.Errorf("changed %s", f.path)
	}
	return nil
}

func writeNew(path string, raw []byte) error {
	f, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	if err != nil {
		return err
	}
	_, err = f.Write(raw)
	return errors.Join(err, f.Close())
}

func prepare(path, archive string) error {
	st, err := os.Lstat(path)
	if errors.Is(err, os.ErrNotExist) {
		return nil
	}
	if err != nil || !regular(st) {
		return fmt.Errorf("aliased or nonregular previous evidence %s", path)
	}
	// Move within the owned configuration, including across-volume jobs.
	if err = os.Rename(path, filepath.Join(archive, filepath.Base(path))); err != nil {
		return err
	}
	return absent(path)
}

func absent(path string) error {
	if _, err := os.Lstat(path); !errors.Is(err, os.ErrNotExist) {
		return fmt.Errorf("unexpected evidence %s", path)
	}
	return nil
}

type inventoryBuffer struct{ data bytes.Buffer }

func (b *inventoryBuffer) Write(p []byte) (int, error) {
	if len(p) > ctestadmission.MaxConfiguredBytes-b.data.Len() {
		return 0, errors.New("configured inventory exceeds limit")
	}
	return b.data.Write(p)
}

type operation struct {
	plan
	live                           Live
	lock                           *os.File
	state                          handoff
	record                         *observation
	inventory, report, full, claim evidenceFile
	// The reserved-wait mechanism for every CTest child of this operation.
	platform reservedwait.Platform
}

// Bind the CMake-generated registration files separately. A postflight
// listing cannot authenticate the original command graph.
func generated(dir string) (string, error) {
	var lines []string
	err := filepath.WalkDir(dir, func(path string, d os.DirEntry, err error) error {
		if err != nil {
			return err
		}
		if strings.HasPrefix(path, dir+"/generated/") && d.Type().IsRegular() || strings.HasSuffix(d.Name(), ".cmake") || d.Name() == "CMakeCache.txt" || d.Name() == "Makefile" || d.Name() == ".forge-ctest-managed" {
			st, e := os.Lstat(path)
			if e != nil {
				return e
			}
			hash, e := digestFile(path, 16<<20)
			if e != nil {
				return e
			}
			id := st.Sys().(*syscall.Stat_t)
			lines = append(lines, fmt.Sprintf("%q %d:%d %s", path, id.Dev, id.Ino, hash))
		}
		return nil
	})
	if err != nil {
		return "", err
	}
	slices.Sort(lines)
	return fmt.Sprintf("%x", sha256.Sum256([]byte(strings.Join(lines, "\n")))), nil
}

func (a *operation) check() error {
	if err := a.verifyLock(a.lock); err != nil {
		return err
	}
	if err := a.checkSource(); err != nil {
		return err
	}
	if err := a.claim.verify(); err != nil {
		return err
	}
	if a.full.path != "" {
		if err := a.full.verify(); err != nil {
			return err
		}
	}
	if err := a.verifyProducts(); err != nil {
		return err
	}
	hash, err := generated(a.dir)
	if err != nil || hash != a.record.GeneratedSHA {
		return errors.New("changed generated CTest registration")
	}
	return a.inventory.verify()
}

func (a *operation) checkEvidence() error {
	if err := a.check(); err != nil {
		return err
	}
	exe, hash, err := executable(a.state.Environment["PATH"])
	if err != nil || exe != a.record.Executable || hash != a.record.ExecutableSHA {
		return errors.New("changed executed CTest")
	}
	return a.report.verify()
}

func (a *operation) invoke(ctx context.Context, o Owner, proc *process, args []string, stdout io.Writer) error {
	exe, hash, err := executable(a.state.Environment["PATH"])
	if err != nil {
		return err
	}
	if a.record.Executable != "" && (a.record.Executable != exe || a.record.ExecutableSHA != hash) {
		return errors.New("replaced CTest")
	}
	a.record.Executable, a.record.ExecutableSHA = exe, hash
	return a.runCTest(ctx, proc, exe, args, stdout, o.Stderr)
}

func (a *operation) preflight(ctx context.Context, o Owner) error {
	if err := a.verifyHandoff(a.lock, a.state); err != nil {
		return err
	}
	if len(a.state.BuildNS) != 2 || a.state.BuildNS[0] <= 0 || a.state.BuildNS[1] <= 0 {
		return errors.New("missing completed configure and build")
	}
	a.record.BuildNS = a.state.BuildNS
	var err error
	a.claim, err = bindFile(a.dir+"/.ctest-unsettled", 128)
	if err != nil {
		return err
	}
	if err := a.checkSource(); err != nil {
		return err
	}
	if a.LocalCapture {
		if err := os.Mkdir(filepath.Dir(a.MemoryFile), 0700); err != nil {
			return err
		}
	}
	archive := a.dir + "/.previous-" + a.token
	if err := os.Mkdir(archive, 0700); err != nil {
		return err
	}
	for _, file := range []string{"required-tests.xml", "inventory.json", "registered.json"} {
		if err := prepare(a.dir+"/"+file, archive); err != nil {
			return err
		}
	}
	generatedSHA, err := generated(a.dir)
	if err != nil {
		return err
	}
	a.record.GeneratedSHA = generatedSHA
	var full inventoryBuffer
	if a.Gate == "release" && !a.live.Fixture {
		args := append(slices.Clone(a.registration[:len(a.registration)-3]), "--show-only=json-v1")
		if err := a.invoke(ctx, o, &a.record.FullRegistration, args, &full); err != nil {
			return err
		}
		path := a.dir + "/registered.json"
		a.record.FullSHA = fmt.Sprintf("%x", sha256.Sum256(full.data.Bytes()))
		if err := writeNew(path, full.data.Bytes()); err != nil {
			return err
		}
		a.full, err = bindFile(path, ctestadmission.MaxConfiguredBytes)
		if err != nil || a.full.digest != a.record.FullSHA {
			return errors.New("changed full inventory")
		}
	}
	var raw inventoryBuffer
	if err := a.invoke(ctx, o, &a.record.Registration, a.registration, &raw); err != nil {
		return err
	}
	start := time.Now()
	defer func() { a.record.Validation = time.Since(start).Nanoseconds() }()
	// Retain the original transport, including rejected registrations.
	path := a.dir + "/inventory.json"
	a.record.PreflightSHA = fmt.Sprintf("%x", sha256.Sum256(raw.data.Bytes()))
	if err := writeNew(path, raw.data.Bytes()); err != nil {
		return err
	}
	a.inventory, err = bindFile(path, ctestadmission.MaxConfiguredBytes)
	if err != nil || a.inventory.digest != a.record.PreflightSHA {
		return errors.New("changed original registration")
	}
	_, err = o.Selection.ValidateConfigured(raw.data.Bytes(), a.Gate, a.dir)
	if err != nil {
		return err
	}
	if a.live.Fixture {
		return a.products(nil)
	}
	data := raw.data.Bytes()
	if a.Gate == "release" {
		data = full.data.Bytes()
	} else {
		a.record.FullSHA = a.record.PreflightSHA
	}
	commands, err := o.Selection.ValidateGraph(data, raw.data.Bytes(), a.Gate, a.state.Interpreter)
	if err != nil {
		return err
	}
	return a.products(commands)
}

// Capture after Wait even on failure. Never replace the original execution
// status with a subsequent file, diagnostic, or publication error.
func (a *operation) execute(ctx context.Context, o Owner) error {
	if err := a.check(); err != nil {
		return err
	}
	path := a.dir + "/required-tests.xml"
	if err := absent(path); err != nil {
		return err
	}
	if err := ctx.Err(); err != nil {
		return err
	}
	r := a.record
	err := a.invoke(ctx, o, &r.Execution, a.execution, o.Stdout)
	if r.Execution.Exit == nil || !r.Execution.settled() {
		return err
	}
	start := time.Now()
	var readErr error
	a.report, readErr = bindFile(path, ctestreport.MaxReportBytes)
	r.Acquisition = time.Since(start).Nanoseconds()
	if readErr == nil {
		r.ReportSHA = a.report.digest
	}
	return errors.Join(err, readErr)
}
