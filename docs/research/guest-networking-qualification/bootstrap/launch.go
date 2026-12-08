// NET.1a's authoritative entry compiles this one named file, not a Go package.
// The reviewed executor invokes it with the documented Go environment. This
// launcher independently checks and builds the driver before the driver can
// classify a capture. It is not a cryptographic toolchain attestation system.
package main

import (
	"bytes"
	"context"
	"crypto/sha256"
	"debug/buildinfo"
	"encoding/hex"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"go/build"
	"go/build/constraint"
	"go/parser"
	"go/token"
	"io"
	"os"
	"os/exec"
	"path"
	"path/filepath"
	"reflect"
	"runtime"
	"sort"
	"strconv"
	"strings"
	"time"
)

const scope = "docs/research/guest-networking-qualification"
const contract = "net1a-explicit-go-v1"
const goVersion = "go1.26.5"

type manifest struct {
	Schema   int      `json:"schema"`
	Contract string   `json:"contract"`
	Files    []string `json:"files"`
}
type inventory struct {
	Schema          int               `json:"schema"`
	Contract        string            `json:"contract"`
	Producer        string            `json:"producer"`
	GOOS            string            `json:"goos"`
	GOARCH          string            `json:"goarch"`
	Files           map[string]string `json:"files"`
	ModuleSHA256    string            `json:"module_sha256"`
	InventorySHA256 string            `json:"inventory_sha256"`
	LauncherSHA256  string            `json:"launcher_sha256"`
}
type command struct {
	Name           string            `json:"name"`
	Argv           []string          `json:"argv"`
	Cwd            string            `json:"cwd"`
	Environment    map[string]string `json:"environment"`
	TimeoutSeconds int               `json:"timeout_seconds"`
	Exit           int               `json:"exit"`
	TimedOut       bool              `json:"timed_out"`
	Stdout         string            `json:"stdout"`
	Stderr         string            `json:"stderr"`
}
type driverBuild struct {
	Schema       int       `json:"schema"`
	Workspace    string    `json:"workspace"`
	Inventory    inventory `json:"inventory"`
	GoVersion    string    `json:"go_version"`
	Build        command   `json:"build"`
	BinaryPath   string    `json:"binary_path"`
	BinarySHA256 string    `json:"binary_sha256"`
}

func sha(raw []byte) string {
	sum := sha256.Sum256(raw)
	return hex.EncodeToString(sum[:])
}

func git(root string, args ...string) ([]byte, error) {
	cmd := exec.Command("git", args...)
	cmd.Dir = root
	return cmd.Output()
}

func environment() map[string]string {
	return map[string]string{
		"CL": "", "_CL_": "", "CFLAGS": "", "CXXFLAGS": "", "LDFLAGS": "",
		"ASAN_OPTIONS": "", "UBSAN_OPTIONS": "", "LSAN_OPTIONS": "",
		"GOOS": runtime.GOOS, "GOARCH": runtime.GOARCH, "CGO_ENABLED": "0",
		"GOENV": "off", "GOFLAGS": "", "GOWORK": "off", "GOTOOLCHAIN": "local", "GOROOT": "",
		"GO111MODULE": "on", "GOPROXY": "off", "GOSUMDB": "off", "GOEXPERIMENT": "",
		"GOCACHEPROG": "", "GOAMD64": "v1", "GOARM64": "v8.0",
	}
}

func execute(record command) command {
	ctx, cancel := context.WithTimeout(context.Background(), time.Duration(record.TimeoutSeconds)*time.Second)
	defer cancel()
	cmd := exec.CommandContext(ctx, record.Argv[0], record.Argv[1:]...)
	cmd.Dir = record.Cwd
	for _, item := range os.Environ() {
		key, _, _ := strings.Cut(item, "=")
		if _, overridden := record.Environment[key]; !overridden {
			cmd.Env = append(cmd.Env, item)
		}
	}
	keys := []string{}
	for key := range record.Environment {
		keys = append(keys, key)
	}
	sort.Strings(keys)
	for _, key := range keys {
		cmd.Env = append(cmd.Env, key+"="+record.Environment[key])
	}
	var stdout, stderr bytes.Buffer
	cmd.Stdout, cmd.Stderr = &stdout, &stderr
	if err := cmd.Run(); err != nil {
		record.Exit = -1
		var exit *exec.ExitError
		if errors.As(err, &exit) {
			record.Exit = exit.ExitCode()
		} else {
			stderr.WriteString(err.Error())
		}
	}
	record.TimedOut = ctx.Err() == context.DeadlineExceeded
	record.Stdout, record.Stderr = stdout.String(), stderr.String()
	return record
}

func auxiliary(name string) bool {
	switch strings.ToLower(path.Ext(name)) {
	case ".c", ".cc", ".cpp", ".cxx", ".h", ".hpp", ".s", ".syso", ".m", ".mm", ".f", ".for", ".f90":
		return true
	}
	return name == "go.sum"
}

func standardLibrary() (build.Context, error) {
	lookup := execute(command{Name: "go-source-toolchain", Argv: []string{"go", "env", "-json", "GOROOT", "GOVERSION"}, Environment: environment(), TimeoutSeconds: 10})
	if lookup.Exit != 0 || lookup.TimedOut || lookup.Stderr != "" {
		return build.Context{}, fmt.Errorf("qualified Go tool lookup failed: exit=%d timeout=%t stderr=%q", lookup.Exit, lookup.TimedOut, lookup.Stderr)
	}
	var identity struct {
		GOROOT    string
		GOVERSION string
	}
	if err := json.Unmarshal([]byte(lookup.Stdout), &identity); err != nil {
		return build.Context{}, fmt.Errorf("qualified Go tool identity: %w", err)
	}
	if identity.GOVERSION != goVersion || !filepath.IsAbs(identity.GOROOT) || filepath.Clean(identity.GOROOT) != identity.GOROOT {
		return build.Context{}, fmt.Errorf("Go source admission requires installed %s with a clean absolute GOROOT; observed version=%q root=%q", goVersion, identity.GOVERSION, identity.GOROOT)
	}
	return build.Context{GOROOT: identity.GOROOT, GOOS: runtime.GOOS, GOARCH: runtime.GOARCH, Compiler: "gc"}, nil
}

func selected(files map[string][]byte) ([]string, error) {
	if !bytes.Equal(files["go.mod"], []byte("module recastir.local/net1qualification\n\ngo 1.23\n")) {
		return nil, errors.New("unqualified module, dependency, replacement or toolchain declaration")
	}
	library, err := standardLibrary()
	if err != nil {
		return nil, err
	}
	ctx := build.Default
	ctx.GOOS, ctx.GOARCH, ctx.CgoEnabled = runtime.GOOS, runtime.GOARCH, false
	ctx.Compiler = "gc"
	ctx.BuildTags = nil
	ctx.ToolTags = nil
	ctx.ReleaseTags = nil
	for minor := 1; minor <= 26; minor++ {
		ctx.ReleaseTags = append(ctx.ReleaseTags, fmt.Sprintf("go1.%d", minor))
	}
	if runtime.GOARCH == "amd64" {
		ctx.ToolTags = []string{"amd64.v1"}
	} else {
		ctx.ToolTags = []string{"arm64.v8.0"}
	}
	ctx.OpenFile = func(name string) (io.ReadCloser, error) {
		raw, exists := files[filepath.Base(name)]
		if !exists {
			return nil, os.ErrNotExist
		}
		return io.NopCloser(bytes.NewReader(raw)), nil
	}
	names := []string{}
	for name, raw := range files {
		if auxiliary(name) {
			return nil, fmt.Errorf("unqualified non-Go build input: %s", name)
		}
		if !strings.HasSuffix(name, ".go") || strings.HasSuffix(name, "_test.go") {
			continue
		}
		for _, line := range strings.Split(string(raw), "\n") {
			line = strings.TrimSpace(line)
			if (constraint.IsGoBuild(line) || constraint.IsPlusBuild(line)) && (strings.Contains(line, "goexperiment.") || strings.Contains(line, "boringcrypto")) {
				return nil, fmt.Errorf("unqualified Go experiment build constraint: %s", name)
			}
		}
		match, err := ctx.MatchFile("tool", name)
		if err != nil {
			return nil, err
		}
		if !match {
			continue
		}
		unit, err := parser.ParseFile(token.NewFileSet(), name, raw, parser.ParseComments)
		if err != nil || unit.Name.Name != "main" {
			return nil, fmt.Errorf("unqualified Go source syntax/package: %s", name)
		}
		for _, group := range unit.Comments {
			for _, comment := range group.List {
				for _, directive := range []string{"//go:generate", "//go:embed", "//go:linkname"} {
					if strings.HasPrefix(comment.Text, directive) {
						return nil, fmt.Errorf("unqualified source directive: %s", directive)
					}
				}
			}
		}
		for _, imported := range unit.Imports {
			importPath, err := strconv.Unquote(imported.Path.Value)
			if err != nil || importPath == "C" || importPath == "embed" {
				return nil, errors.New("unqualified cgo or embedded input")
			}
			// The installed qualified tool supplies GOROOT even when this
			// launcher is built with -trimpath. No GOPATH/module fallback.
			pkg, err := library.Import(importPath, "", build.FindOnly|build.IgnoreVendor)
			if err != nil || !pkg.Goroot {
				return nil, fmt.Errorf("nonstandard Go dependency: %s", importPath)
			}
		}
		names = append(names, name)
	}
	sort.Strings(names)
	return names, nil
}

func inputs(root, producer string) (inventory, []string, error) {
	result := inventory{Schema: 1, Contract: contract, Producer: producer, GOOS: runtime.GOOS, GOARCH: runtime.GOARCH, Files: map[string]string{}}
	read := func(name string) ([]byte, error) {
		committed, err := git(root, "show", producer+":"+name)
		if err != nil {
			return nil, err
		}
		current, err := os.ReadFile(filepath.Join(root, filepath.FromSlash(name)))
		if err != nil || !bytes.Equal(current, committed) {
			return nil, fmt.Errorf("uncommitted qualified input: %s", name)
		}
		return committed, nil
	}
	manifestRaw, err := read(scope + "/go-inputs.json")
	if err != nil {
		return result, nil, err
	}
	var admitted manifest
	if err = json.Unmarshal(manifestRaw, &admitted); err != nil {
		return result, nil, err
	}
	canonical, err := json.MarshalIndent(admitted, "", "  ")
	if err != nil || !bytes.Equal(append(canonical, '\n'), manifestRaw) || admitted.Schema != 1 || admitted.Contract != contract || len(admitted.Files) == 0 {
		return result, nil, errors.New("unknown or noncanonical Go input manifest")
	}
	previous := ""
	for _, name := range admitted.Files {
		if path.Base(name) != name || strings.ContainsAny(name, "\\:") || !strings.HasSuffix(name, ".go") || strings.HasSuffix(name, "_test.go") || strings.HasPrefix(name, ".") || strings.HasPrefix(name, "_") || strings.HasPrefix(name, "-") || name <= previous {
			return result, nil, errors.New("invalid explicit Go input filename")
		}
		previous = name
	}
	launcher, err := read(scope + "/bootstrap/launch.go")
	if err != nil {
		return result, nil, err
	}
	module, err := read(scope + "/tool/go.mod")
	if err != nil {
		return result, nil, err
	}
	listing, err := git(root, "ls-tree", "-rz", "--full-name", producer, "--", scope+"/tool")
	if err != nil {
		return result, nil, err
	}
	committedFiles := map[string][]byte{}
	for _, entry := range bytes.Split(listing, []byte{0}) {
		if len(entry) == 0 {
			continue
		}
		parts := strings.SplitN(string(entry), "\t", 2)
		if len(parts) != 2 {
			return result, nil, errors.New("malformed committed tool tree")
		}
		name := parts[1]
		if path.Dir(name) != scope+"/tool" {
			continue
		}
		base := path.Base(name)
		if !strings.HasSuffix(base, ".go") && base != "go.mod" && !auxiliary(base) {
			continue
		}
		metadata := strings.Fields(parts[0])
		if len(metadata) != 3 || metadata[1] != "blob" || metadata[0] != "100644" && metadata[0] != "100755" {
			return result, nil, fmt.Errorf("nonregular committed Go input: %s", name)
		}
		committedFiles[base], err = git(root, "show", producer+":"+name)
		if err != nil {
			return result, nil, err
		}
	}
	selectedCommitted, err := selected(committedFiles)
	if err != nil || !reflect.DeepEqual(selectedCommitted, admitted.Files) {
		return result, nil, fmt.Errorf("committed eligible Go inventory differs from manifest: %v (%v)", selectedCommitted, err)
	}
	entries, err := os.ReadDir(filepath.Join(root, scope, "tool"))
	if err != nil {
		return result, nil, err
	}
	working := map[string][]byte{}
	for _, entry := range entries {
		name := entry.Name()
		if !strings.HasSuffix(name, ".go") && name != "go.mod" && !auxiliary(name) {
			continue
		}
		info, err := entry.Info()
		if err != nil || !info.Mode().IsRegular() {
			return result, nil, fmt.Errorf("nonregular working Go input: %s", name)
		}
		working[name], err = os.ReadFile(filepath.Join(root, scope, "tool", name))
		if err != nil {
			return result, nil, err
		}
	}
	selectedWorking, err := selected(working)
	if err != nil || !reflect.DeepEqual(selectedWorking, admitted.Files) {
		return result, nil, fmt.Errorf("working eligible Go inventory differs from manifest: %v (%v)", selectedWorking, err)
	}
	for _, name := range admitted.Files {
		if !bytes.Equal(working[name], committedFiles[name]) {
			return result, nil, fmt.Errorf("uncommitted eligible Go source: %s", name)
		}
		result.Files[scope+"/tool/"+name] = sha(committedFiles[name])
	}
	result.ModuleSHA256, result.InventorySHA256, result.LauncherSHA256 = sha(module), sha(manifestRaw), sha(launcher)
	return result, admitted.Files, nil
}

func writeJSON(name string, value any) error {
	raw, err := json.MarshalIndent(value, "", "  ")
	if err != nil {
		return err
	}
	return os.WriteFile(name, append(raw, '\n'), 0600)
}

func launch(producer, output, directory string) error {
	if runtime.Version() != goVersion {
		return fmt.Errorf("authoritative launcher requires %s, observed %s", goVersion, runtime.Version())
	}
	if !((runtime.GOOS == "linux" || runtime.GOOS == "windows") && runtime.GOARCH == "amd64" || runtime.GOOS == "darwin" && runtime.GOARCH == "arm64") {
		return errors.New("unqualified launcher target")
	}
	for key, value := range environment() {
		if strings.HasPrefix(key, "GO") || key == "CGO_ENABLED" {
			if os.Getenv(key) != value {
				return fmt.Errorf("authoritative launcher requires explicit %s=%q before go run", key, value)
			}
		}
	}
	rootRaw, err := git(".", "rev-parse", "--show-toplevel")
	if err != nil {
		return err
	}
	root := strings.TrimSpace(string(rootRaw))
	head, err := git(root, "rev-parse", "HEAD")
	if err != nil || len(producer) != 40 || producer != strings.TrimSpace(string(head)) {
		return errors.New("launcher requires the exact current committed producer")
	}
	output, err = filepath.Abs(output)
	if err != nil {
		return err
	}
	directory, err = filepath.Abs(directory)
	if err != nil || directory == output {
		return errors.New("driver build directory must be separate from capture output")
	}
	for _, name := range []string{output, directory} {
		if _, err = os.Stat(name); !errors.Is(err, os.ErrNotExist) {
			return fmt.Errorf("launcher output must not already exist: %s", name)
		}
	}
	inv, files, err := inputs(root, producer)
	if err != nil {
		return err
	}
	if err = os.MkdirAll(directory, 0755); err != nil {
		return err
	}
	suffix := ""
	if runtime.GOOS == "windows" {
		suffix = ".exe"
	}
	binary := filepath.Join(directory, "net1-driver"+suffix)
	argv := []string{"go", "build", "-trimpath", "-buildvcs=false", "-mod=readonly", "-o", binary}
	argv = append(argv, files...)
	buildRecord := execute(command{Name: "driver-build", Argv: argv, Cwd: filepath.Join(root, scope, "tool"), Environment: environment(), TimeoutSeconds: 120})
	proof := driverBuild{Schema: 1, Workspace: root, Inventory: inv, Build: buildRecord, BinaryPath: binary}
	proofPath := filepath.Join(directory, "driver-build.json")
	if buildRecord.Exit != 0 || buildRecord.TimedOut {
		_ = writeJSON(proofPath, proof)
		return errors.New("explicit capture-driver build failed; retained driver-build.json")
	}
	current, _, err := inputs(root, producer)
	if err != nil || !reflect.DeepEqual(current, inv) {
		return errors.New("qualified inputs changed during driver compilation")
	}
	raw, err := os.ReadFile(binary)
	if err != nil {
		return err
	}
	info, err := buildinfo.ReadFile(binary)
	if err != nil || len(info.Deps) != 0 || info.GoVersion != runtime.Version() {
		return errors.New("capture-driver toolchain or standard-library dependency contract")
	}
	proof.GoVersion, proof.BinarySHA256 = info.GoVersion, sha(raw)
	if err = writeJSON(proofPath, proof); err != nil {
		return err
	}
	execution := execute(command{Name: "driver-execute", Argv: []string{binary, "capture", "--profile", "model-go", "--output", output, "--driver-build", proofPath}, Cwd: root, Environment: environment(), TimeoutSeconds: 300})
	if err = writeJSON(filepath.Join(directory, "driver-execution.json"), execution); err != nil {
		return err
	}
	fmt.Print(execution.Stdout)
	fmt.Fprint(os.Stderr, execution.Stderr)
	if execution.Exit != 0 || execution.TimedOut {
		return errors.New("launcher-built capture driver failed; retained driver-execution.json")
	}
	return nil
}

func main() {
	producer := flag.String("producer", "", "exact committed producer")
	output := flag.String("output", "", "fresh capture output directory")
	directory := flag.String("build-dir", "", "fresh separate driver build directory")
	flag.Parse()
	if *producer == "" || *output == "" || *directory == "" || flag.NArg() != 0 {
		fmt.Fprintln(os.Stderr, "usage: go run bootstrap/launch.go --producer COMMIT --output DIR --build-dir DIR")
		os.Exit(2)
	}
	if err := launch(*producer, *output, *directory); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
