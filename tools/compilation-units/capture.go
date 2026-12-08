//go:build darwin || linux

package main

import (
	"bytes"
	"context"
	"encoding/binary"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"runtime"
	"strings"
	"syscall"
	"time"

	"github.com/RecastIR/forge/tools/internal/research"
)

const llvmVersion = "23.1.5"
const goVersion = "go1.27.4"

type artifact struct {
	Path   string `json:"path"`
	SHA256 string `json:"sha256"`
}

type command struct {
	Label       string   `json:"label"`
	Argv        []string `json:"argv"`
	Directory   string   `json:"cwd"`
	Expectation string   `json:"expectation"`
	ReturnCode  *int     `json:"returncode,omitempty"`
	Error       string   `json:"error,omitempty"`
	TimedOut    bool     `json:"timed_out"`
	Passed      bool     `json:"passed"`
	Cleanup     cleanup  `json:"cleanup"`
	Stdout      artifact `json:"stdout"`
	Stderr      artifact `json:"stderr"`
}

type cleanup struct {
	ProcessGroup  int    `json:"process_group,omitempty"`
	Presence      string `json:"presence"`
	ProbeError    string `json:"probe_error,omitempty"`
	StopRequested bool   `json:"stop_requested"`
	StopOutcome   string `json:"stop_outcome,omitempty"`
}

type check struct {
	Name    string `json:"name"`
	Passed  bool   `json:"passed"`
	Details string `json:"details"`
}

type toolIdentity struct {
	Path    string `json:"path"`
	SHA256  string `json:"sha256"`
	Version string `json:"version_stdout,omitempty"`
}

type configuration struct {
	Optimization string   `json:"optimization"`
	Status       string   `json:"status"`
	Reasons      []string `json:"reasons,omitempty"`
}

type receipt struct {
	Schema                  string                  `json:"schema"`
	Scope                   string                  `json:"scope"`
	GuestSemanticsQualified bool                    `json:"guest_semantics_qualified"`
	Status                  string                  `json:"status"`
	TimeUTC                 string                  `json:"time_utc"`
	Host                    map[string]string       `json:"host"`
	Configuration           map[string]string       `json:"configuration"`
	Inputs                  map[string]string       `json:"inputs"`
	Tools                   map[string]toolIdentity `json:"tools"`
	Commands                []command               `json:"commands"`
	Checks                  []check                 `json:"checks"`
	Configurations          []configuration         `json:"configurations"`
	RetainedFiles           map[string]string       `json:"retained_files"`
	Reasons                 []string                `json:"reasons,omitempty"`
	Error                   string                  `json:"error,omitempty"`
}

type capture struct {
	root   string
	output string
	report receipt
}

func newCapture(root, output, sdk string) (*capture, error) {
	c := &capture{root: root, output: output, report: receipt{
		Schema: "forge-build1-native-mechanism-v2", Scope: "handcrafted LLVM/native mechanisms only",
		Status: "incomplete", TimeUTC: time.Now().UTC().Format(time.RFC3339Nano),
		Host: map[string]string{"system": runtime.GOOS, "machine": runtime.GOARCH, "go": runtime.Version()},
		Configuration: map[string]string{"llvm_version": llvmVersion, "go_version": goVersion,
			"sdk_selector": sdk, "target": "arm64-apple-macosx11.0.0", "optimizations": "O0,O2",
			"command_timeout_seconds": "20"},
		Inputs: map[string]string{}, Tools: map[string]toolIdentity{}, Commands: []command{},
		Checks: []check{}, Configurations: []configuration{}, RetainedFiles: map[string]string{},
	}}

	patterns := []string{"tools/go.mod", "tools/compilation-units/*.go",
		"tools/internal/research/*.go", "docs/research/compilation-units/*.ll"}
	for _, pattern := range patterns {
		paths, err := filepath.Glob(filepath.Join(root, pattern))
		if err != nil || len(paths) == 0 {
			return nil, fmt.Errorf("cannot inventory input %s: %v", pattern, err)
		}
		for _, path := range paths {
			if strings.HasSuffix(path, "_test.go") {
				continue
			}
			relative, err := filepath.Rel(root, path)
			if err != nil {
				return nil, err
			}
			data, err := os.ReadFile(path)
			if err != nil {
				return nil, err
			}
			snapshot := filepath.Join(output, "inputs", relative)
			if err := os.MkdirAll(filepath.Dir(snapshot), 0o700); err != nil {
				return nil, err
			}
			if err := os.WriteFile(snapshot, data, 0o600); err != nil {
				return nil, err
			}
			hash, err := research.FileSHA256(snapshot)
			if err != nil {
				return nil, err
			}
			c.report.Inputs[filepath.ToSlash(relative)] = hash
		}
	}
	return c, c.save()
}

func (c *capture) input(name string) string {
	return filepath.Join(c.output, "inputs", "docs", "research", "compilation-units", name)
}

func (c *capture) save() error {
	data, err := json.MarshalIndent(c.report, "", "  ")
	if err != nil {
		return err
	}
	return os.WriteFile(filepath.Join(c.output, "receipt.json"), append(data, '\n'), 0o600)
}

func (c *capture) raw(name string, data []byte) (artifact, error) {
	path := filepath.Join(c.output, name)
	if err := os.WriteFile(path, data, 0o600); err != nil {
		return artifact{}, err
	}
	hash, err := research.FileSHA256(path)
	return artifact{Path: name, SHA256: hash}, err
}

func (c *capture) run(label string, argv []string, rejection string) (string, error) {
	expectation := "exit zero"
	if rejection != "" {
		expectation = rejection
	}
	row := command{Label: label, Argv: argv, Directory: c.root, Expectation: expectation}
	c.report.Commands = append(c.report.Commands, row)
	index := len(c.report.Commands) - 1
	if err := c.save(); err != nil {
		return "", err
	}

	ctx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
	defer cancel()
	child := exec.CommandContext(ctx, argv[0], argv[1:]...)
	child.Dir = c.root
	child.SysProcAttr = &syscall.SysProcAttr{Setpgid: true}
	child.Cancel = func() error {
		err := syscall.Kill(-child.Process.Pid, syscall.SIGKILL)
		if errors.Is(err, syscall.ESRCH) {
			return os.ErrProcessDone
		}
		return err
	}
	child.WaitDelay = 2 * time.Second
	var stdout, stderr bytes.Buffer
	child.Stdout, child.Stderr = &stdout, &stderr
	runErr := child.Run()
	row.TimedOut = errors.Is(ctx.Err(), context.DeadlineExceeded)
	if child.ProcessState != nil {
		code := child.ProcessState.ExitCode()
		row.ReturnCode = &code
	}
	if runErr != nil {
		row.Error = runErr.Error()
	}
	row.Cleanup.Presence = "not-started"
	if child.Process != nil {
		row.Cleanup.ProcessGroup = child.Process.Pid
		probeErr := syscall.Kill(-child.Process.Pid, 0)
		switch {
		case errors.Is(probeErr, syscall.ESRCH):
			row.Cleanup.Presence = "absent"
		case probeErr == nil:
			row.Cleanup.Presence = "present"
		default:
			row.Cleanup.Presence = "uninspectable"
			row.Cleanup.ProbeError = probeErr.Error()
		}
		if row.Cleanup.Presence != "absent" {
			// Wait may retain ExitError while WaitDelay closes pipes still held by
			// descendants. Treat every remaining/uninspectable group as failed
			// infrastructure, including terminal members not yet drained.
			row.Cleanup.StopRequested = true
			stopErr := syscall.Kill(-child.Process.Pid, syscall.SIGKILL)
			switch {
			case stopErr == nil:
				row.Cleanup.StopOutcome = "signal sent; drainage not established"
			case errors.Is(stopErr, syscall.ESRCH):
				row.Cleanup.StopOutcome = "group absent at stop request"
			default:
				row.Cleanup.StopOutcome = stopErr.Error()
			}
		}
	}
	var err error
	row.Stdout, err = c.raw(label+".stdout", stdout.Bytes())
	if err != nil {
		return "", err
	}
	row.Stderr, err = c.raw(label+".stderr", stderr.Bytes())
	if err != nil {
		return "", err
	}
	row.Passed = runErr == nil
	if rejection != "" {
		matched, err := regexp.MatchString("(?is)"+rejection, stderr.String())
		if err != nil {
			return "", err
		}
		// A crash, launch error or unrelated nonzero exit is not the intended rejection.
		exitErr, expectedExit := runErr.(*exec.ExitError)
		row.Passed = expectedExit && exitErr.ExitCode() > 0 && matched
	}
	row.Passed = row.Passed && !row.TimedOut && row.Cleanup.Presence == "absent"
	c.report.Commands[index] = row
	if err := c.save(); err != nil {
		return "", err
	}
	if !row.Passed {
		return "", fmt.Errorf("unexpected command outcome: %s", label)
	}
	return strings.TrimSpace(stdout.String()), nil
}

func (c *capture) tool(name, path string, args ...string) (string, error) {
	resolved, err := filepath.EvalSymlinks(path)
	if err != nil {
		return "", err
	}
	hash, err := research.FileSHA256(resolved)
	if err != nil {
		return "", err
	}
	c.report.Tools[name] = toolIdentity{Path: resolved, SHA256: hash}
	version, err := c.run("tool-"+name, append([]string{resolved}, args...), "")
	c.report.Tools[name] = toolIdentity{Path: resolved, SHA256: hash, Version: version}
	return resolved, err
}

func (c *capture) check(name string, passed bool, details string) error {
	c.report.Checks = append(c.report.Checks, check{Name: name, Passed: passed, Details: details})
	if err := c.save(); err != nil {
		return err
	}
	if !passed {
		return fmt.Errorf("failed check: %s", name)
	}
	return nil
}

func (c *capture) macho(path string, filetype uint32) error {
	data, err := os.ReadFile(path)
	if err != nil {
		return err
	}
	valid := len(data) >= 32 && binary.LittleEndian.Uint32(data[:4]) == 0xfeedfacf &&
		binary.LittleEndian.Uint32(data[4:8]) == 0x100000c &&
		binary.LittleEndian.Uint32(data[12:16]) == filetype
	return c.check(filepath.Base(path)+"-mach-o", valid,
		fmt.Sprintf("required ARM64 Mach-O file type %d", filetype))
}

func (c *capture) finish() error {
	err := filepath.WalkDir(c.output, func(path string, entry os.DirEntry, walkErr error) error {
		if walkErr != nil {
			return walkErr
		}
		if entry.IsDir() || path == filepath.Join(c.output, "receipt.json") {
			return nil
		}
		relative, err := filepath.Rel(c.output, path)
		if err != nil {
			return err
		}
		hash, err := research.FileSHA256(path)
		if err != nil {
			return err
		}
		c.report.RetainedFiles[filepath.ToSlash(relative)] = hash
		return nil
	})
	if err != nil {
		c.report.Status, c.report.Error = "failed", err.Error()
	}
	return errors.Join(err, c.save())
}
