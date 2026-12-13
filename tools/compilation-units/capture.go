//go:build darwin || linux

package main

import (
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
	"time"

	"github.com/RecastIR/forge/tools/internal/research"
)

// The capture and its nested preparation must use the same generation.
const (
	receiptSchema = "forge-build1-native-mechanism-v5"
	buildSchema   = "forge-build1-runner-build-v3"

	llvmVersion = "23.1.5"
	goVersion   = "go1.27.4"
)

type artifact struct {
	Path   string `json:"path"`
	SHA256 string `json:"sha256"`
	Size   int64  `json:"size"`
}

type command struct {
	Label           string       `json:"label"`
	Experiment      string       `json:"experiment"`
	State           string       `json:"state"`
	Argv            []string     `json:"argv"`
	Directory       string       `json:"cwd"`
	Expectation     string       `json:"expectation"`
	ReturnCode      *int         `json:"returncode,omitempty"`
	Error           string       `json:"error,omitempty"`
	ValidationError string       `json:"validation_error,omitempty"`
	TimedOut        bool         `json:"timed_out"`
	Passed          bool         `json:"passed"`
	Owner           ownership    `json:"ownership"`
	Streams         string       `json:"streams"`
	StreamError     string       `json:"stream_error,omitempty"`
	Stdout          artifact     `json:"stdout"`
	Stderr          artifact     `json:"stderr"`
	Executable      toolIdentity `json:"executable"`
	Inputs          []artifact   `json:"inputs"`
	Outputs         []artifact   `json:"outputs"`
}

type check struct {
	Name       string `json:"name"`
	Experiment string `json:"experiment"`
	Passed     bool   `json:"passed"`
	Details    string `json:"details"`
}

type toolIdentity struct {
	SelectionPath string `json:"selection_path,omitempty"`
	Path          string `json:"path"`
	SHA256        string `json:"sha256"`
	Size          int64  `json:"size"`
	Version       string `json:"version_stdout,omitempty"`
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
	Provenance              *producerIdentity       `json:"producer,omitempty"`
	Commands                []command               `json:"commands"`
	Checks                  []check                 `json:"checks"`
	Experiments             []experiment            `json:"experiments"`
	Configurations          []configuration         `json:"configurations"`
	ObjectInspections       []tailInspection        `json:"object_inspections"`
	ExecutableInspections   []linkedTailInspection  `json:"executable_inspections"`
	RetainedFiles           map[string]string       `json:"retained_files"`
	Reasons                 []string                `json:"reasons,omitempty"`
	Error                   string                  `json:"error,omitempty"`
}

type capture struct {
	root         string
	output       string
	report       receipt
	active       string
	ctx          context.Context
	timeout      time.Duration
	artifacts    map[string]artifact
	ops          processOps
	unsafeReason string
}

func newCapture(root, output, sdk string) (*capture, error) {
	var err error
	root, err = filepath.EvalSymlinks(root)
	if err != nil {
		return nil, err
	}
	output, err = filepath.EvalSymlinks(output)
	if err != nil {
		return nil, err
	}
	c := &capture{root: root, output: output, ctx: context.Background(), timeout: 20 * time.Second,
		ops: nativeOps(), artifacts: map[string]artifact{}, report: receipt{
			Schema: receiptSchema, Scope: "handcrafted LLVM/native mechanisms only",
			Status: "not_run", TimeUTC: time.Now().UTC().Format(time.RFC3339Nano),
			Host: map[string]string{"system": runtime.GOOS, "machine": runtime.GOARCH, "go": runtime.Version()},
			Configuration: map[string]string{"llvm_version": llvmVersion, "go_version": goVersion,
				"sdk_selector": sdk, "target": "arm64-apple-macosx11.0.0", "optimizations": "O0,O2",
				"data_layout": "e-m:o-i64:64-i128:128-n32:64-S128", "relocation_model": "pic",
				"command_timeout_seconds": "20", "retirement_budget_ms": "1000", "capture_directory": output, "repository_root": root},
			Inputs: map[string]string{}, Tools: map[string]toolIdentity{}, Commands: []command{},
			Checks: []check{}, Experiments: expectedExperiments(), ObjectInspections: []tailInspection{}, ExecutableInspections: []linkedTailInspection{},
			Configurations: []configuration{{Optimization: "O0", Status: "not_run"}, {Optimization: "O2", Status: "not_run"}},
			RetainedFiles:  map[string]string{},
		}}
	// Publish the complete inventory before even input acquisition. A crash or
	// failed snapshot cannot erase the unattempted configurations.
	if err := c.save(); err != nil {
		return c, err
	}
	for _, pattern := range captureInputPatterns {
		paths, err := filepath.Glob(filepath.Join(root, pattern))
		if err != nil || len(paths) == 0 {
			return c, fmt.Errorf("cannot inventory input %s: %v", pattern, err)
		}
		for _, path := range paths {
			info, err := os.Lstat(path)
			if err != nil || !info.Mode().IsRegular() {
				return c, fmt.Errorf("snapshot input is not an ordinary file: %s: %v", path, err)
			}
			relative, err := filepath.Rel(root, path)
			if err != nil {
				return c, err
			}
			data, err := os.ReadFile(path)
			if err != nil {
				return c, err
			}
			snapshot := filepath.Join(output, "inputs", relative)
			if err := os.MkdirAll(filepath.Dir(snapshot), 0o700); err != nil {
				return c, err
			}
			if err := os.WriteFile(snapshot, data, 0o400); err != nil {
				return c, err
			}
			identity, err := c.remember(snapshot)
			if err != nil {
				return c, err
			}
			c.report.Inputs[filepath.ToSlash(relative)] = identity.SHA256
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
	temporary := filepath.Join(c.output, "receipt.json.tmp")
	if err := os.WriteFile(temporary, append(data, '\n'), 0o600); err != nil {
		return err
	}
	// The rename commits the final verdict. Recheck after serialization.
	if c.report.Status == "passed" && c.ctx.Err() != nil {
		c.report.Status = "interrupted"
		c.report.Reasons = append(c.report.Reasons, c.ctx.Err().Error())
		return c.save()
	}
	return os.Rename(temporary, filepath.Join(c.output, "receipt.json"))
}

func fileIdentity(path string) (toolIdentity, error) {
	resolved, err := filepath.EvalSymlinks(path)
	if err != nil {
		return toolIdentity{}, err
	}
	resolved, err = filepath.Abs(resolved)
	if err != nil {
		return toolIdentity{}, err
	}
	info, err := os.Stat(resolved)
	if err != nil {
		return toolIdentity{}, err
	}
	if !info.Mode().IsRegular() {
		return toolIdentity{}, fmt.Errorf("not a regular file: %s", path)
	}
	hash, err := research.FileSHA256(resolved)
	return toolIdentity{Path: resolved, SHA256: hash, Size: info.Size()}, err
}

func (c *capture) identify(path string) (artifact, error) {
	identity, err := fileIdentity(path)
	if err != nil {
		return artifact{}, err
	}
	root, err := filepath.EvalSymlinks(c.output)
	if err != nil {
		return artifact{}, err
	}
	relative, err := filepath.Rel(root, identity.Path)
	if err != nil || relative == ".." || strings.HasPrefix(relative, ".."+string(filepath.Separator)) || filepath.IsAbs(relative) {
		return artifact{}, fmt.Errorf("artifact escapes capture: %s", path)
	}
	// Every retained artifact has one stable name. Symlink indirection would
	// make the path in command arguments differ from the recorded identity.
	absolute, err := filepath.Abs(path)
	if err != nil || filepath.Clean(absolute) != identity.Path {
		return artifact{}, fmt.Errorf("artifact must not be a symlink: %s", path)
	}
	return artifact{Path: filepath.ToSlash(relative), SHA256: identity.SHA256, Size: identity.Size}, nil
}

func (c *capture) remember(path string) (artifact, error) {
	identity, err := c.identify(path)
	if err != nil {
		return artifact{}, err
	}
	if old, found := c.artifacts[identity.Path]; found && old != identity {
		return artifact{}, fmt.Errorf("artifact identity changed: %s", identity.Path)
	}
	c.artifacts[identity.Path] = identity
	return identity, nil
}

func (c *capture) raw(name string, data []byte) (artifact, error) {
	path := filepath.Join(c.output, name)
	if err := os.WriteFile(path, data, 0o600); err != nil {
		return artifact{}, err
	}
	return c.identify(path)
}

func (c *capture) run(label string, argv []string, rejection string) (string, error) {
	return c.runBound(label, argv, rejection, nil, nil)
}

func (c *capture) runBound(label string, argv []string, rejection string, inputs, outputs []string) (value string, resultErr error) {
	if c.unsafeReason != "" {
		return "", errors.New(c.unsafeReason)
	}
	expectation := "exit zero"
	if rejection != "" {
		expectation = rejection
	}
	row := command{Label: label, Experiment: c.active, State: "running", Argv: append([]string{}, argv...),
		Directory: c.root, Expectation: expectation, Inputs: []artifact{}, Outputs: []artifact{},
		Owner: ownership{Primary: "not_started", Steps: []observation{}}, Streams: "pending"}
	c.report.Commands = append(c.report.Commands, row)
	index := len(c.report.Commands) - 1
	defer func() {
		if err := c.ctx.Err(); err != nil {
			row.Owner.Cancelled = true
			resultErr = errors.Join(resultErr, err)
		}
		if resultErr != nil {
			row.ValidationError = resultErr.Error()
			row.State = "failed"
			if row.Owner.Cancelled || c.ctx.Err() != nil {
				row.State = "interrupted"
			}
			row.Passed = false
		} else {
			row.State, row.Passed = "passed", true
		}
		if row.Streams == "pending" {
			row.Streams = "partial"
		}
		if row.Streams == "partial" || row.Owner.PID != 0 && !row.Owner.Retired {
			c.unsafeReason = "capture cannot be reused after incomplete retirement or stream evidence: " + label
		}
		c.report.Commands[index] = row
		if err := c.save(); err != nil {
			c.unsafeReason = "command receipt publication failed: " + label
			resultErr = errors.Join(resultErr, err)
		}
	}()
	if label == "" || filepath.Base(label) != label || len(argv) == 0 {
		return "", fmt.Errorf("invalid command identity %q", label)
	}
	for _, previous := range c.report.Commands[:index] {
		if previous.Label == label {
			return "", fmt.Errorf("duplicate command label: %s", label)
		}
	}
	row.Stdout.Path, row.Stderr.Path = label+".stdout", label+".stderr"
	c.report.Commands[index] = row
	if err := c.save(); err != nil {
		return "", err
	}
	stdout, err := os.OpenFile(filepath.Join(c.output, row.Stdout.Path), os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o600)
	if err != nil {
		return "", err
	}
	var stderr *os.File
	// One closer covers failed construction and ordinary completion. Keep
	// partial files in place, without inventing their final identities.
	closeStreams := func() (outData, errData []byte, failure error) {
		if row.Streams != "pending" {
			return nil, nil, nil
		}
		row.Streams = "partial"
		defer func() {
			if failure != nil {
				row.StreamError = failure.Error()
			}
		}()
		if stderr == nil {
			return nil, nil, stdout.Close()
		}
		outInfo, outErr := stdout.Stat()
		errInfo, errErr := stderr.Stat()
		if err := errors.Join(outErr, errErr, stdout.Close(), stderr.Close()); err != nil {
			return nil, nil, err
		}
		if row.Owner.PID != 0 && !row.Owner.Retired {
			return nil, nil, nil
		}
		out, outData, err := c.stableStream(row.Stdout.Path, outInfo)
		if err != nil {
			return nil, nil, err
		}
		diagnostic, errData, err := c.stableStream(row.Stderr.Path, errInfo)
		if err != nil {
			return nil, nil, err
		}
		row.Stdout, row.Stderr, row.Streams = out, diagnostic, "retained"
		c.artifacts[out.Path], c.artifacts[diagnostic.Path] = out, diagnostic
		return outData, errData, nil
	}
	defer func() {
		if row.Streams == "pending" {
			_, _, err := closeStreams()
			resultErr = errors.Join(resultErr, err)
		}
	}()
	stderr, err = os.OpenFile(filepath.Join(c.output, row.Stderr.Path), os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o600)
	if err != nil {
		return "", err
	}
	for _, path := range inputs {
		identity, err := c.identify(path)
		if err != nil {
			return "", err
		}
		expected, found := c.artifacts[identity.Path]
		if !found || expected != identity {
			return "", fmt.Errorf("input differs from captured or generated bytes: %s", path)
		}
		row.Inputs = append(row.Inputs, identity)
	}
	for _, path := range outputs {
		if _, err := os.Lstat(path); !errors.Is(err, os.ErrNotExist) {
			return "", fmt.Errorf("command output must be fresh: %s", path)
		}
	}
	path, err := exec.LookPath(argv[0])
	if err != nil {
		return "", err
	}
	row.Executable, err = fileIdentity(path)
	if err != nil {
		return "", err
	}
	for _, selected := range c.report.Tools {
		if selected.Path == row.Executable.Path && (selected.SHA256 != row.Executable.SHA256 || selected.Size != row.Executable.Size) {
			return "", fmt.Errorf("selected tool changed: %s", path)
		}
	}
	c.report.Commands[index] = row
	if err := c.save(); err != nil {
		return "", err
	}
	owner := processOwner{ops: c.ops, row: &row}
	runErr := owner.run(c.ctx, c.timeout, stdout, stderr)
	outData, errData, closeErr := closeStreams()
	if err := errors.Join(runErr, closeErr); err != nil {
		return "", err
	}
	if row.TimedOut || c.ctx.Err() != nil || !row.Owner.clean() || row.ReturnCode == nil {
		return "", fmt.Errorf("unexpected command outcome or surviving group member: %s", label)
	}
	code := *row.ReturnCode
	passed := code == 0
	if rejection != "" {
		matched, err := regexp.Match("(?is)"+rejection, errData)
		if err != nil {
			return "", err
		}
		crash := regexp.MustCompile(`(?i)(PLEASE submit a bug report|Stack dump:|Segmentation fault|Abort trap|LLVM ERROR:|unable to execute command|failed due to signal)`)
		passed = code > 0 && code <= 125 && row.Error == fmt.Sprintf("exit status %d", code) && matched && !crash.Match(errData)
	}
	if !passed {
		return "", fmt.Errorf("unexpected command outcome: %s", label)
	}
	for _, before := range row.Inputs {
		after, err := c.identify(filepath.Join(c.output, filepath.FromSlash(before.Path)))
		if err != nil || before != after {
			return "", fmt.Errorf("input changed while command ran: %s: %v", before.Path, err)
		}
	}
	toolAfter, err := fileIdentity(row.Executable.Path)
	if err != nil || toolAfter != row.Executable {
		return "", fmt.Errorf("executable changed while command ran: %s: %v", row.Executable.Path, err)
	}
	for _, path := range outputs {
		identity, err := c.remember(path)
		if err != nil {
			return "", err
		}
		row.Outputs = append(row.Outputs, identity)
	}
	return strings.TrimSpace(string(outData)), nil
}

func (c *capture) stableStream(name string, before os.FileInfo) (artifact, []byte, error) {
	path := filepath.Join(c.output, name)
	id, err := c.identify(path)
	if err != nil {
		return artifact{}, nil, err
	}
	data, err := readRetained(c.output, id)
	if err != nil {
		return artifact{}, nil, err
	}
	after, err := os.Lstat(path)
	if err != nil || !os.SameFile(before, after) || before.Size() != after.Size() || !before.ModTime().Equal(after.ModTime()) {
		return artifact{}, nil, fmt.Errorf("stream changed while settling %s: %v", name, err)
	}
	return id, data, nil
}

func (c *capture) tool(name, path string, args ...string) (string, error) {
	selected, err := filepath.Abs(path)
	if err != nil {
		return "", err
	}
	identity, err := fileIdentity(path)
	if err != nil {
		return "", err
	}
	identity.SelectionPath = selected
	c.report.Tools[name] = identity
	version, err := c.run("tool-"+name, append([]string{identity.Path}, args...), "")
	identity.Version = version
	c.report.Tools[name] = identity
	return identity.Path, err
}

func (c *capture) check(name string, passed bool, details string) error {
	c.report.Checks = append(c.report.Checks, check{Name: name, Experiment: c.active, Passed: passed, Details: details})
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
	return c.check(c.active+"-"+filepath.Base(path)+"-mach-o", valid,
		fmt.Sprintf("required ARM64 Mach-O file type %d", filetype))
}

func (c *capture) finish() error {
	c.settleExperiments()
	if c.unsafeReason != "" {
		if c.report.Status != "interrupted" {
			c.report.Status = "failed"
		}
		c.report.Reasons = append(c.report.Reasons, c.unsafeReason)
		return errors.Join(errors.New(c.unsafeReason), c.save())
	}
	err := filepath.WalkDir(c.output, func(path string, entry os.DirEntry, walkErr error) error {
		if walkErr != nil {
			return walkErr
		}
		if entry.IsDir() || path == filepath.Join(c.output, "receipt.json") || path == filepath.Join(c.output, "receipt.json.tmp") {
			return nil
		}
		identity, err := c.identify(path)
		if err != nil {
			return err
		}
		if expected, found := c.artifacts[identity.Path]; found && expected != identity {
			return fmt.Errorf("retained artifact changed after use: %s", identity.Path)
		}
		c.report.RetainedFiles[identity.Path] = identity.SHA256
		return nil
	})
	if err != nil {
		c.report.Status, c.report.Error = "failed", err.Error()
	}
	if interrupted := c.ctx.Err(); interrupted != nil {
		c.report.Status = "interrupted"
		c.report.Reasons = append(c.report.Reasons, interrupted.Error())
	}
	return errors.Join(err, c.save())
}
