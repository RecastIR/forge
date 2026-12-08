// FS.1 capture orchestration. Native observations and model schedules are
// separate profiles. All revision checks use the shared Python History helper.
package main

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"
	"time"
)

type command struct {
	Stage          string   `json:"stage"`
	Argv           []string `json:"argv"`
	Directory      string   `json:"directory"`
	TimeoutSeconds int      `json:"timeout_seconds"`
	ExitCode       int      `json:"exit_code"`
	TimedOut       bool     `json:"timed_out"`
	Stdout         string   `json:"stdout"`
	Stderr         string   `json:"stderr"`
}

type receipt struct {
	Schema           string            `json:"schema"`
	Kind             string            `json:"kind"`
	Platform         string            `json:"platform"`
	Profile          string            `json:"profile"`
	Status           string            `json:"status"`
	Failure          string            `json:"failure,omitempty"`
	Started          string            `json:"started_utc"`
	ExpectedRevision string            `json:"expected_source_revision"`
	Identity         map[string]any    `json:"identity,omitempty"`
	Host             map[string]string `json:"host"`
	Hosted           map[string]string `json:"hosted"`
	Commands         []command         `json:"commands"`
	BinarySHA256     string            `json:"binary_sha256,omitempty"`
	RawSHA256        string            `json:"raw_sha256,omitempty"`
	Observations     json.RawMessage   `json:"observations,omitempty"`
	Sanitized        bool              `json:"sanitized"`
	SanitizerScope   string            `json:"sanitizer_scope"`
}

func (r *receipt) run(stage, directory string, seconds int, argv ...string) (string, error) {
	fmt.Fprintln(os.Stderr, "+", stage)
	ctx, cancel := context.WithTimeout(context.Background(), time.Duration(seconds)*time.Second)
	defer cancel()
	child := exec.CommandContext(ctx, argv[0], argv[1:]...)
	child.Dir = directory
	var stdout, stderr bytes.Buffer
	child.Stdout, child.Stderr = &stdout, &stderr
	err := child.Run()
	code := 0
	if err != nil {
		code = -1
		var exit *exec.ExitError
		if errors.As(err, &exit) {
			code = exit.ExitCode()
		}
	}
	r.Commands = append(r.Commands, command{stage, argv, directory, seconds, code,
		ctx.Err() == context.DeadlineExceeded, stdout.String(), stderr.String()})
	if err != nil {
		return stdout.String(), fmt.Errorf("%s: %w: %s", stage, err, stderr.String())
	}
	return stdout.String(), nil
}

func digest(raw []byte) string {
	sum := sha256.Sum256(raw)
	return hex.EncodeToString(sum[:])
}

func capture() (result error) {
	kind := flag.String("kind", "", "model or native")
	platform := flag.String("platform", "", "model, linux, darwin or windows")
	profile := flag.String("profile", "normal", "descriptive profile label; not qualification authority")
	revision := flag.String("expected-revision", "", "exact committed producer SHA")
	output := flag.String("output", "", "new capture directory (never overwritten)")
	rootArg := flag.String("root", ".", "repository root")
	python := flag.String("python", "python3", "Python interpreter for existing evidence mechanism")
	cxx := flag.String("cxx", "c++", "C++ compiler (use cl on Windows)")
	goTool := flag.String("go", "go", "Go compiler for the standalone model")
	parent := flag.String("parent", "", "native fixture parent directory on the filesystem under test")
	sanitize := flag.Bool("sanitize", false, "instrument POSIX fixture with ASan/UBSan")
	flag.Parse()
	if (*kind != "model" && *kind != "native") || *revision == "" || *output == "" {
		return fmt.Errorf("--kind model|native, --expected-revision and --output are required")
	}
	if *platform == "" {
		*platform = runtime.GOOS
		if *kind == "model" {
			*platform = "model"
		}
	}
	if (*kind == "model") != (*platform == "model") {
		return fmt.Errorf("model kind and platform must agree")
	}
	root, err := filepath.Abs(*rootArg)
	if err != nil {
		return err
	}
	out, err := filepath.Abs(*output)
	if err != nil {
		return err
	}
	if err = os.Mkdir(out, 0o755); err != nil {
		return fmt.Errorf("capture needs a new directory: %w", err)
	}
	r := receipt{Schema: "forge-fs-capture-v1", Kind: *kind, Platform: *platform,
		Profile: *profile, Status: "failed", Started: time.Now().UTC().Format(time.RFC3339),
		ExpectedRevision: *revision, Sanitized: *sanitize, SanitizerScope: "none",
		Host:   map[string]string{"os": runtime.GOOS, "architecture": runtime.GOARCH, "go": runtime.Version()},
		Hosted: map[string]string{}}
	for _, key := range []string{"GITHUB_REPOSITORY", "GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT",
		"GITHUB_JOB", "RUNNER_OS", "RUNNER_ARCH", "ImageOS", "ImageVersion"} {
		r.Hosted[key] = os.Getenv(key)
	}
	if *platform == "windows" {
		r.Host["windows_sdk"] = os.Getenv("WindowsSDKVersion")
		r.Host["vc_tools"] = os.Getenv("VCToolsVersion")
	}
	defer func() {
		if result != nil {
			r.Failure = result.Error()
		}
		encoded, err := json.MarshalIndent(r, "", "  ")
		if err == nil {
			err = os.WriteFile(filepath.Join(out, "receipt.json"), append(encoded, '\n'), 0o644)
		}
		if err != nil {
			result = errors.Join(result, fmt.Errorf("persist receipt: %w", err))
		}
	}()
	if *kind == "native" && *platform != runtime.GOOS {
		return fmt.Errorf("native platform %s differs from executing host %s", *platform, runtime.GOOS)
	}
	if *platform == "darwin" && runtime.GOARCH != "arm64" {
		return fmt.Errorf("Darwin qualification requires native ARM64")
	}
	if *platform == "windows" && runtime.GOARCH != "amd64" {
		return fmt.Errorf("Windows qualification requires x64")
	}
	if *sanitize && (*kind != "native" || *platform == "windows") {
		return fmt.Errorf("this sanitizer profile is only for POSIX native fixture")
	}
	var sdkPath string
	if *platform == "darwin" {
		if _, err = r.run("darwin-os", root, 15, "sw_vers"); err != nil {
			return err
		}
		if _, err = r.run("darwin-sdk", root, 15, "xcrun", "--sdk", "macosx", "--show-sdk-version"); err != nil {
			return err
		}
		sdkOutput, sdkErr := r.run("darwin-sdk-path", root, 15, "xcrun", "--sdk", "macosx", "--show-sdk-path")
		if sdkErr != nil {
			return sdkErr
		}
		sdkPath = strings.TrimSpace(sdkOutput)
		if !filepath.IsAbs(sdkPath) || strings.ContainsAny(sdkPath, "\r\n") {
			return fmt.Errorf("selected macOS SDK path must be one absolute directory")
		}
		sdkInfo, sdkErr := os.Stat(sdkPath)
		if sdkErr != nil {
			return fmt.Errorf("inspect selected macOS SDK: %w", sdkErr)
		}
		if !sdkInfo.IsDir() {
			return fmt.Errorf("selected macOS SDK path is not a directory")
		}
		r.Host["sdk_path"] = sdkPath
	}
	dir := filepath.Join(root, "docs", "research", "guest-filesystem-qualification")
	identityArgs := []string{*python, filepath.Join(dir, "revision.py"), "--expected-revision", *revision,
		"--kind", *kind, "--platform", *platform}
	rawIdentity, err := r.run("source-identity", root, 30, identityArgs...)
	if err != nil {
		return err
	}
	if err = json.Unmarshal([]byte(rawIdentity), &r.Identity); err != nil {
		return err
	}
	binaryName := "fs-probe"
	if runtime.GOOS == "windows" {
		binaryName += ".exe"
	}
	binary := filepath.Join(out, binaryName)
	var compiler []string
	if *kind == "model" {
		if _, err = r.run("toolchain", root, 15, *goTool, "version"); err != nil {
			return err
		}
		compiler = []string{*goTool, "build", "-o", binary, filepath.Join(dir, "model.go")}
	} else if *platform == "windows" {
		compiler = []string{*cxx, "/nologo", "/std:c++20", "/EHsc", "/W4", "/WX", "/O2",
			filepath.Join(dir, "windows.cpp"), "/Fe:" + binary, "/Fo:" + filepath.Join(out, "probe.obj")}
	} else {
		if _, err = r.run("toolchain", root, 15, *cxx, "--version"); err != nil {
			return err
		}
		compiler = []string{*cxx, "-std=c++20", "-Wall", "-Wextra", "-Werror", "-Wconversion", "-O2",
			filepath.Join(dir, "posix.cpp"), "-o", binary}
		if *platform == "darwin" {
			compiler = append(compiler, "-isysroot", sdkPath)
		}
		if *sanitize {
			compiler = append(compiler, "-g", "-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-fno-omit-frame-pointer")
			r.SanitizerScope = "only the standalone POSIX probe and paths it executes; no Forge/system-library instrumentation"
			r.Host["ASAN_OPTIONS"], r.Host["UBSAN_OPTIONS"] = os.Getenv("ASAN_OPTIONS"), os.Getenv("UBSAN_OPTIONS")
		}
	}
	if _, err = r.run("compile", root, 120, compiler...); err != nil {
		return err
	}
	bytes, err := os.ReadFile(binary)
	if err != nil {
		return err
	}
	r.BinarySHA256 = digest(bytes)
	args := []string{binary}
	if *parent != "" {
		args = append(args, *parent)
	}
	raw, runErr := r.run("execute", root, 60, args...)
	if err = os.WriteFile(filepath.Join(out, "raw.json"), []byte(raw), 0o644); err != nil {
		return err
	}
	r.RawSHA256 = digest([]byte(raw))
	if runErr != nil {
		return runErr
	}
	if *kind == "native" && r.Commands[len(r.Commands)-1].Stderr != "" {
		return fmt.Errorf("native probe emitted diagnostics; inspect execute stderr (including cleanup/sanitizer failures)")
	}
	if !json.Valid([]byte(raw)) {
		return fmt.Errorf("fixture stdout is not a single valid JSON document")
	}
	r.Observations = json.RawMessage(raw)
	if _, err = r.run("semantic-validation", root, 30, *python, filepath.Join(dir, "validate.py"),
		"raw", "--file", filepath.Join(out, "raw.json"), "--platform", *platform); err != nil {
		return err
	}
	finalIdentity, err := r.run("source-identity-after", root, 30, identityArgs...)
	if err != nil {
		return err
	}
	if strings.TrimSpace(rawIdentity) != strings.TrimSpace(finalIdentity) {
		return fmt.Errorf("producer identity changed during capture")
	}
	r.Status = "passed"
	return nil
}

func main() {
	if err := capture(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
