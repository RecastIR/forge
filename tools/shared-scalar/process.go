package main

import (
	"context"
	"errors"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"syscall"
	"time"

	"github.com/RecastIR/forge/tools/internal/research"
)

type recorder struct {
	e        *evidence
	timeout  time.Duration
	deadline time.Time
}

func (r *recorder) command(id, directory string, argv ...string) (string, error) {
	stdout := "logs/" + id + ".stdout"
	stderr := "logs/" + id + ".stderr"
	out, err := os.Create(filepath.Join(r.e.Output, stdout))
	if err != nil {
		return "", err
	}
	defer out.Close()
	errout, err := os.Create(filepath.Join(r.e.Output, stderr))
	if err != nil {
		return "", err
	}
	defer errout.Close()
	bound := r.timeout
	if remaining := time.Until(r.deadline); !r.deadline.IsZero() && remaining < bound {
		bound = remaining
	}
	ctx, cancel := context.WithTimeout(context.Background(), bound)
	defer cancel()
	cmd := exec.CommandContext(ctx, argv[0], argv[1:]...)
	cmd.Dir, cmd.Stdout, cmd.Stderr = directory, out, errout
	// LLVM drivers may launch a linker. A timeout terminates the command group,
	// not just the driver, and Wait reaps the direct child before publication.
	cmd.SysProcAttr = &syscall.SysProcAttr{Setpgid: true}
	cmd.Cancel = func() error {
		if err := syscall.Kill(-cmd.Process.Pid, syscall.SIGKILL); err != nil && !errors.Is(err, syscall.ESRCH) {
			return err
		}
		return nil
	}
	cmd.WaitDelay = time.Second
	runErr := cmd.Run()
	code := -1
	if cmd.ProcessState != nil {
		code = cmd.ProcessState.ExitCode()
	}
	status := "PASSED"
	if runErr != nil {
		status = "FAILED"
	}
	if ctx.Err() != nil {
		status = "TIMED_OUT"
	}
	r.e.Commands = append(r.e.Commands, commandRecord{
		ID: id, Argv: argv, Directory: directory, Status: status,
		ExitCode: &code, Stdout: stdout, Stderr: stderr,
	})
	if closeErr := out.Close(); closeErr != nil && runErr == nil {
		runErr = closeErr
	}
	if closeErr := errout.Close(); closeErr != nil && runErr == nil {
		runErr = closeErr
	}
	if runErr != nil {
		return "", fmt.Errorf("%s: %s: %w (retained %s)", id, status, runErr, stderr)
	}
	data, err := os.ReadFile(filepath.Join(r.e.Output, stdout))
	return strings.TrimSpace(string(data)), err
}

func (r *recorder) tool(name, path string, args ...string) error {
	resolved, err := exec.LookPath(path)
	if err != nil {
		return err
	}
	resolved, err = filepath.Abs(resolved)
	if err != nil {
		return err
	}
	hash, err := research.FileSHA256(resolved)
	if err != nil {
		return err
	}
	id := "identity-" + name
	if _, err := r.command(id, r.e.Root, append([]string{resolved}, args...)...); err != nil {
		return err
	}
	r.e.Tools = append(r.e.Tools, toolRecord{Name: name, Path: resolved, SHA256: hash, Version: id})
	return nil
}
