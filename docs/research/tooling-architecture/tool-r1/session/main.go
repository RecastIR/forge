// Linux research launcher. The build owner supplies a private session and
// the expected receipt digest over a trusted channel, never via the worker.
package main

import (
	"crypto/sha256"
	"encoding/json/v2"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"runtime"
	"slices"
	"syscall"
)

type receipt struct {
	Worker      string
	Version     string
	Target      string
	Sources     map[string]string
	Directories []string
	Files       []string
	Checkout    string
	Device      uint64
	Inode       uint64
	Revision    string
	Provenance  map[string]any
}

func digest(path string) (string, error) {
	info, err := os.Lstat(path)
	if err != nil || !info.Mode().IsRegular() {
		return "", fmt.Errorf("not regular: %s", path)
	}
	f, err := os.Open(path)
	if err != nil {
		return "", err
	}
	defer f.Close()
	h := sha256.New()
	if _, err = io.Copy(h, f); err != nil {
		return "", err
	}
	return fmt.Sprintf("%x", h.Sum(nil)), nil
}

func validate(r receipt) error {
	var st syscall.Stat_t
	if syscall.Lstat(r.Checkout, &st) != nil || st.Dev != r.Device || st.Ino != r.Inode {
		return fmt.Errorf("checkout identity")
	}
	if r.Target != runtime.GOOS+"/"+runtime.GOARCH || r.Version != "go1.27.4" || len(r.Revision) != 40 || len(r.Sources) == 0 {
		return fmt.Errorf("inapplicable session")
	}
	// Only detached worktrees are in this experiment. A symbolic ref is uncertain.
	keys := append([]string{}, r.Files...)
	for _, dir := range r.Directories {
		info, err := os.Lstat(dir)
		if err != nil || !info.IsDir() {
			return fmt.Errorf("invalid directory: %s", dir)
		}
		entries, err := os.ReadDir(dir)
		if err != nil {
			return err
		}
		for _, entry := range entries {
			if entry.Name() == "testdata" && entry.IsDir() {
				continue
			}
			keys = append(keys, filepath.Join(dir, entry.Name()))
		}
	}
	if len(keys) != len(r.Sources) {
		return fmt.Errorf("input membership changed")
	}
	for _, key := range keys {
		h, err := digest(key)
		if err != nil || h != r.Sources[key] {
			return fmt.Errorf("changed input: %s", key)
		}
	}
	return nil
}

func launch(args []string) error {
	if len(args) < 3 {
		return fmt.Errorf("session digest worker-args...")
	}
	base, want := args[0], args[1]
	if real, err := filepath.EvalSymlinks(base); err != nil || real != base || !filepath.IsAbs(base) {
		return fmt.Errorf("invalid session path")
	}
	lock, err := os.Open(filepath.Join(base, "lock"))
	if err != nil {
		return err
	}
	defer lock.Close()
	if err = syscall.Flock(int(lock.Fd()), syscall.LOCK_SH); err != nil {
		return err
	}
	data, err := os.ReadFile(filepath.Join(base, "receipt"))
	if err != nil || fmt.Sprintf("%x", sha256.Sum256(data)) != want {
		return fmt.Errorf("receipt mismatch")
	}
	var r receipt
	if err = json.Unmarshal(data, &r, json.RejectUnknownMembers(true)); err != nil {
		return err
	}
	if err = validate(r); err != nil {
		return err
	}
	worker := filepath.Join(base, "worker")
	got, err := digest(worker)
	if err != nil || got != r.Worker {
		return fmt.Errorf("worker mismatch")
	}
	if !slices.Equal(args[2:], []string{"--policy", "--suite", "release", "--ctest-regex"}) && (args[2] != "admit" || len(args) != 7 || args[3] != r.Checkout) {
		return fmt.Errorf("unbound source root")
	}
	// Retain the shared descriptor through exec and process exit, even on rejection.
	if _, _, errno := syscall.Syscall(syscall.SYS_FCNTL, lock.Fd(), syscall.F_SETFD, 0); errno != 0 {
		return errno
	}
	err = syscall.Exec(worker, append([]string{worker}, args[2:]...), os.Environ())
	runtime.KeepAlive(lock)
	return err
}

func main() {
	if err := launch(os.Args[1:]); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(70)
	}
}
