package main

import (
	"bytes"
	"debug/buildinfo"
	"encoding/json"
	"errors"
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
)

const strengthenedGoContract = "net1a-explicit-go-v1"
const qualifiedGoVersion = "go1.26.5"
const goInputsPath = scopeRoot + "/go-inputs.json"
const goLauncherPath = scopeRoot + "/bootstrap/launch.go"
const goToolPath = scopeRoot + "/tool"
const qualifiedGoModule = "module recastir.local/net1qualification\n\ngo 1.23\n"

type goInputsManifest struct {
	Schema   int      `json:"schema"`
	Contract string   `json:"contract"`
	Files    []string `json:"files"`
}

// The manifest is the one compilation inventory. Separate hashes identify the
// module, launcher and manifest because none is a Go compilation-unit argument.
type goSourceInventory struct {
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

// The reviewed single-file launcher produces this record before it executes
// the capture driver. It is build provenance, not executable attestation.
type goDriverBuild struct {
	Schema       int               `json:"schema"`
	Workspace    string            `json:"workspace"`
	Inventory    goSourceInventory `json:"inventory"`
	GoVersion    string            `json:"go_version"`
	Build        commandRecord     `json:"build"`
	BinaryPath   string            `json:"binary_path"`
	BinarySHA256 string            `json:"binary_sha256"`
}

func parseGoInputs(raw []byte) (goInputsManifest, error) {
	var manifest goInputsManifest
	if err := json.Unmarshal(raw, &manifest); err != nil {
		return manifest, err
	}
	canonical, err := json.MarshalIndent(manifest, "", "  ")
	if err != nil || !bytes.Equal(append(canonical, '\n'), raw) {
		return manifest, errors.New("Go input manifest must be canonical, complete and unique")
	}
	if manifest.Schema != 1 || manifest.Contract != strengthenedGoContract || len(manifest.Files) == 0 {
		return manifest, errors.New("unknown strengthened Go input manifest contract")
	}
	previous := ""
	for _, name := range manifest.Files {
		if path.Base(name) != name || strings.ContainsAny(name, "\\:") || !strings.HasSuffix(name, ".go") || strings.HasSuffix(name, "_test.go") || strings.HasPrefix(name, ".") || strings.HasPrefix(name, "_") || strings.HasPrefix(name, "-") || name <= previous {
			return manifest, errors.New("Go input manifest filenames must be unique sorted ordinary Go files")
		}
		previous = name
	}
	return manifest, nil
}

func goSourceEnvironment(goos, goarch string) map[string]string {
	env := baseEnvironment()
	for k, v := range map[string]string{
		"GOOS": goos, "GOARCH": goarch, "CGO_ENABLED": "0", "GOENV": "off",
		"GOFLAGS": "", "GOWORK": "off", "GOTOOLCHAIN": "local", "GO111MODULE": "on", "GOROOT": "",
		"GOPROXY": "off", "GOSUMDB": "off", "GOEXPERIMENT": "", "GOCACHEPROG": "",
		"GOAMD64": "v1", "GOARM64": "v8.0",
	} {
		env[k] = v
	}
	return env
}

func goSourceFiles(inventory goSourceInventory) []string {
	names := make([]string, 0, len(inventory.Files))
	for name := range inventory.Files {
		names = append(names, path.Base(name))
	}
	sort.Strings(names)
	return names
}

func goInventorySources(inventory goSourceInventory) map[string]string {
	result := map[string]string{
		goToolPath + "/go.mod": inventory.ModuleSHA256,
		goInputsPath:           inventory.InventorySHA256,
		goLauncherPath:         inventory.LauncherSHA256,
	}
	for name, sha := range inventory.Files {
		result[name] = sha
	}
	return result
}

func explicitGoBuildCommand(inventory goSourceInventory, cwd, binary string) commandRecord {
	argv := []string{"go", "build", "-trimpath", "-buildvcs=false", "-mod=readonly", "-o", binary}
	argv = append(argv, goSourceFiles(inventory)...)
	return planned("build", cwd, argv, 120, goSourceEnvironment(inventory.GOOS, inventory.GOARCH))
}

func validGoTarget(goos, goarch string) bool {
	return goos == "linux" && goarch == "amd64" || goos == "windows" && goarch == "amd64" || goos == "darwin" && goarch == "arm64"
}

func goBuildAuxiliary(name string) bool {
	switch strings.ToLower(path.Ext(name)) {
	case ".c", ".cc", ".cpp", ".cxx", ".h", ".hpp", ".s", ".syso", ".m", ".mm", ".f", ".for", ".f90":
		return true
	}
	return name == "go.sum"
}

// A -trimpath binary has no embedded runtime GOROOT. Resolve the installed
// qualified tool once per inventory inspection, without inheriting a different
// SDK root. The absolute root is a local lookup detail, not historical identity.
func qualifiedGoLibrary(goos, goarch string) (build.Context, error) {
	lookup := run(planned("go-source-toolchain", "", []string{"go", "env", "-json", "GOROOT", "GOVERSION"}, 10, goSourceEnvironment(goos, goarch)))
	if !commandOK(lookup) || lookup.Stderr != "" {
		return build.Context{}, fmt.Errorf("qualified Go tool lookup failed: exit=%d timeout=%t stderr=%q", lookup.Exit, lookup.TimedOut, lookup.Stderr)
	}
	var identity struct {
		GOROOT    string
		GOVERSION string
	}
	if err := json.Unmarshal([]byte(lookup.Stdout), &identity); err != nil {
		return build.Context{}, fmt.Errorf("qualified Go tool identity: %w", err)
	}
	if identity.GOVERSION != qualifiedGoVersion || !filepath.IsAbs(identity.GOROOT) || filepath.Clean(identity.GOROOT) != identity.GOROOT {
		return build.Context{}, fmt.Errorf("Go source admission requires installed %s with a clean absolute GOROOT; observed version=%q root=%q", qualifiedGoVersion, identity.GOVERSION, identity.GOROOT)
	}
	return build.Context{GOROOT: identity.GOROOT, GOOS: goos, GOARCH: goarch, Compiler: "gc"}, nil
}

func checkGoUnit(name string, raw []byte, library build.Context) error {
	file, err := parser.ParseFile(token.NewFileSet(), name, raw, parser.ParseComments)
	if err != nil {
		return fmt.Errorf("Go source syntax %s: %w", name, err)
	}
	if file.Name.Name != "main" {
		return fmt.Errorf("Go source package must be main: %s", name)
	}
	for _, comment := range file.Comments {
		for _, line := range comment.List {
			for _, directive := range []string{"//go:embed", "//go:generate", "//go:linkname"} {
				if strings.HasPrefix(line.Text, directive) {
					return fmt.Errorf("unqualified Go source directive %s in %s", directive, name)
				}
			}
		}
	}
	for _, imported := range file.Imports {
		name, err := strconv.Unquote(imported.Path.Value)
		if err != nil || name == "C" || name == "embed" {
			return errors.New("unqualified cgo or embedded Go input")
		}
		// IgnoreVendor also prevents go/build from invoking an ambient module
		// lookup. This context has no GOPATH and admits only the resolved SDK.
		pkg, err := library.Import(name, "", build.FindOnly|build.IgnoreVendor)
		if err != nil || !pkg.Goroot {
			return fmt.Errorf("Go dependency is not standard-library-only: %s", name)
		}
	}
	return nil
}

// MatchFile supplies filename and build-constraint selection without executing
// package initializers or generators. Explicit compilation still prevents an
// excluded file from silently entering a build if its future tags change.
func eligibleGoFiles(files map[string][]byte, goos, goarch string) ([]string, error) {
	if !validGoTarget(goos, goarch) {
		return nil, errors.New("unqualified Go source target")
	}
	if !bytes.Equal(files["go.mod"], []byte(qualifiedGoModule)) {
		return nil, errors.New("Go module/dependency contract forbids replacement, requirements and toolchain overrides")
	}
	library, err := qualifiedGoLibrary(goos, goarch)
	if err != nil {
		return nil, err
	}
	context := build.Default
	context.GOOS, context.GOARCH, context.CgoEnabled = goos, goarch, false
	context.Compiler = "gc"
	context.BuildTags = nil
	context.ToolTags = nil
	context.ReleaseTags = nil
	for minor := 1; minor <= 26; minor++ {
		context.ReleaseTags = append(context.ReleaseTags, fmt.Sprintf("go1.%d", minor))
	}
	if goarch == "amd64" {
		context.ToolTags = append(context.ToolTags, "amd64.v1")
	} else {
		context.ToolTags = append(context.ToolTags, "arm64.v8.0")
	}
	context.OpenFile = func(name string) (io.ReadCloser, error) {
		raw, exists := files[filepath.Base(name)]
		if !exists {
			return nil, os.ErrNotExist
		}
		return io.NopCloser(bytes.NewReader(raw)), nil
	}
	result := []string{}
	for name, raw := range files {
		if goBuildAuxiliary(name) {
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
		match, err := context.MatchFile("tool", name)
		if err != nil {
			return nil, fmt.Errorf("Go source selection %s: %w", name, err)
		}
		if !match {
			continue
		}
		if err := checkGoUnit(name, raw, library); err != nil {
			return nil, err
		}
		result = append(result, name)
	}
	sort.Strings(result)
	return result, nil
}

func committedGoFiles(root, revision string) (map[string][]byte, error) {
	listing, err := git(root, "ls-tree", "-rz", "--full-name", revision, "--", goToolPath)
	if err != nil {
		return nil, err
	}
	files := map[string][]byte{}
	for _, entry := range bytes.Split(listing, []byte{0}) {
		if len(entry) == 0 {
			continue
		}
		parts := strings.SplitN(string(entry), "\t", 2)
		if len(parts) != 2 {
			return nil, errors.New("malformed committed Go tree entry")
		}
		name := parts[1]
		if path.Dir(name) != goToolPath {
			continue
		}
		base := path.Base(name)
		if !strings.HasSuffix(base, ".go") && base != "go.mod" && !goBuildAuxiliary(base) {
			continue
		}
		fields := strings.Fields(parts[0])
		if len(fields) != 3 || fields[1] != "blob" || fields[0] != "100644" && fields[0] != "100755" {
			return nil, fmt.Errorf("nonregular committed Go input: %s", name)
		}
		raw, err := git(root, "show", revision+":"+name)
		if err != nil {
			return nil, err
		}
		files[base] = raw
	}
	return files, nil
}

func workingGoFiles(root string) (map[string][]byte, error) {
	directory := filepath.Join(root, filepath.FromSlash(goToolPath))
	entries, err := os.ReadDir(directory)
	if err != nil {
		return nil, err
	}
	files := map[string][]byte{}
	for _, entry := range entries {
		name := entry.Name()
		if !strings.HasSuffix(name, ".go") && name != "go.mod" && !goBuildAuxiliary(name) {
			continue
		}
		info, err := entry.Info()
		if err != nil || !info.Mode().IsRegular() {
			return nil, fmt.Errorf("nonregular working Go input: %s", name)
		}
		raw, err := os.ReadFile(filepath.Join(directory, name))
		if err != nil {
			return nil, err
		}
		files[name] = raw
	}
	return files, nil
}

func inspectGoSourceInventory(root, revision, goos, goarch string, checkWorking bool) (goSourceInventory, error) {
	result := goSourceInventory{Schema: 1, Contract: strengthenedGoContract, Producer: revision, GOOS: goos, GOARCH: goarch, Files: map[string]string{}}
	if !validSHA(revision, 40) {
		return result, errors.New("Go source producer must be an exact commit")
	}
	manifestRaw, err := git(root, "show", revision+":"+goInputsPath)
	if err != nil {
		return result, err
	}
	manifest, err := parseGoInputs(manifestRaw)
	if err != nil {
		return result, err
	}
	launcher, err := git(root, "show", revision+":"+goLauncherPath)
	if err != nil {
		return result, err
	}
	files, err := committedGoFiles(root, revision)
	if err != nil {
		return result, err
	}
	eligible, err := eligibleGoFiles(files, goos, goarch)
	if err != nil {
		return result, err
	}
	if !reflect.DeepEqual(eligible, manifest.Files) {
		return result, fmt.Errorf("committed eligible Go inventory differs from manifest: got %v, want %v", eligible, manifest.Files)
	}
	for _, name := range manifest.Files {
		result.Files[goToolPath+"/"+name] = digest(files[name])
	}
	result.ModuleSHA256, result.InventorySHA256, result.LauncherSHA256 = digest(files["go.mod"]), digest(manifestRaw), digest(launcher)
	if !checkWorking {
		return result, nil
	}
	working, err := workingGoFiles(root)
	if err != nil {
		return result, err
	}
	eligible, err = eligibleGoFiles(working, goos, goarch)
	if err != nil {
		return result, err
	}
	if !reflect.DeepEqual(eligible, manifest.Files) {
		return result, fmt.Errorf("working eligible Go inventory differs from manifest: got %v, want %v", eligible, manifest.Files)
	}
	for name, sha := range goInventorySources(result) {
		current, err := os.ReadFile(filepath.Join(root, filepath.FromSlash(name)))
		if err != nil || digest(current) != sha {
			return result, fmt.Errorf("uncommitted qualified Go input: %s", name)
		}
	}
	return result, nil
}

func validateHistoricalGoInventory(root, revision, goos, goarch string) error {
	files, err := committedGoFiles(root, revision)
	if err != nil {
		return err
	}
	eligible, err := eligibleGoFiles(files, goos, goarch)
	if err != nil {
		return err
	}
	want := []string{"model.go", "native_semantics.go", "qualify.go"}
	if !reflect.DeepEqual(eligible, want) {
		return fmt.Errorf("historical committed eligible Go inventory differs from legacy source scope: got %v", eligible)
	}
	return nil
}

func validateGoContractSelection(schema int, declared, registered string) error {
	if schema == 1 {
		if declared != "" || registered != "" {
			return errors.New("historical receipt cannot be promoted to strengthened Go source scope")
		}
		return nil
	}
	if schema != 2 || declared != strengthenedGoContract || registered != strengthenedGoContract {
		return errors.New("unknown or disconnected strengthened Go producer contract")
	}
	return nil
}

func goRecordedPath(goos string, parts ...string) string {
	for i := range parts {
		parts[i] = strings.ReplaceAll(parts[i], "\\", "/")
	}
	result := path.Join(parts...)
	if goos == "windows" {
		return strings.ReplaceAll(result, "/", "\\")
	}
	return result
}

func cleanGoAbsolutePath(goos, value string) bool {
	if goos != "windows" && strings.Contains(value, "\\") {
		return false
	}
	normalized := strings.ReplaceAll(value, "\\", "/")
	if strings.IndexByte(normalized, 0) >= 0 || path.Clean(normalized) != normalized {
		return false
	}
	if goos == "windows" {
		return len(normalized) >= 3 && ((normalized[0] >= 'A' && normalized[0] <= 'Z') || (normalized[0] >= 'a' && normalized[0] <= 'z')) && normalized[1:3] == ":/"
	}
	return strings.HasPrefix(normalized, "/")
}

func validateGoDriverBuild(root string, inventory goSourceInventory, proof goDriverBuild, checkRunning bool) error {
	if proof.Schema != 1 || inventory.Schema != 1 || inventory.Contract != strengthenedGoContract || !reflect.DeepEqual(inventory, proof.Inventory) {
		return errors.New("capture-driver and model Go source identities are disconnected")
	}
	actual, err := inspectGoSourceInventory(root, inventory.Producer, inventory.GOOS, inventory.GOARCH, checkRunning)
	if err != nil {
		return err
	}
	if !reflect.DeepEqual(actual, inventory) {
		return errors.New("recorded Go inventory differs from committed producer inputs")
	}
	if !cleanGoAbsolutePath(inventory.GOOS, proof.Workspace) || !cleanGoAbsolutePath(inventory.GOOS, proof.BinaryPath) || !validSHA(proof.BinarySHA256, 64) || proof.GoVersion != qualifiedGoVersion {
		return errors.New("capture-driver build identity is incomplete")
	}
	expected := explicitGoBuildCommand(inventory, goRecordedPath(inventory.GOOS, proof.Workspace, goToolPath), proof.BinaryPath)
	expected.Name = "driver-build"
	if !sameCommand(proof.Build, expected) || !commandOK(proof.Build) {
		return errors.New("capture-driver explicit build command or outcome contract")
	}
	if !checkRunning {
		return nil
	}
	executable, err := os.Executable()
	if err != nil {
		return err
	}
	raw, err := os.ReadFile(executable)
	if err != nil || digest(raw) != proof.BinarySHA256 {
		return errors.New("running capture driver differs from launcher-built executable")
	}
	info, err := buildinfo.ReadFile(executable)
	if err != nil || info.GoVersion != proof.GoVersion || info.GoVersion != runtime.Version() || len(info.Deps) != 0 {
		return errors.New("running capture driver toolchain or dependency contract")
	}
	settings := map[string]string{}
	for _, setting := range info.Settings {
		settings[setting.Key] = setting.Value
	}
	for key, value := range map[string]string{"GOOS": inventory.GOOS, "GOARCH": inventory.GOARCH, "CGO_ENABLED": "0", "-trimpath": "true"} {
		if settings[key] != value {
			return fmt.Errorf("running capture driver build setting %s", key)
		}
	}
	return nil
}

// These bounded controls exercise source selection using a real isolated Git
// tree. The synthetic build record tests association checks, not execution.
// It is never registered as a capture or represented as a built executable.
func goSourceControls(root string) ([]controlResult, error) {
	directory, err := os.MkdirTemp("", "net1a-source-controls-")
	if err != nil {
		return nil, err
	}
	defer os.RemoveAll(directory)
	manifestRaw, err := os.ReadFile(filepath.Join(root, filepath.FromSlash(goInputsPath)))
	if err != nil {
		return nil, err
	}
	manifest, err := parseGoInputs(manifestRaw)
	if err != nil {
		return nil, err
	}
	paths := []string{goInputsPath, goLauncherPath, goToolPath + "/go.mod"}
	for _, name := range manifest.Files {
		paths = append(paths, goToolPath+"/"+name)
	}
	for _, name := range paths {
		raw, err := os.ReadFile(filepath.Join(root, filepath.FromSlash(name)))
		if err != nil {
			return nil, err
		}
		target := filepath.Join(directory, filepath.FromSlash(name))
		if err = os.MkdirAll(filepath.Dir(target), 0755); err != nil {
			return nil, err
		}
		if err = os.WriteFile(target, raw, 0600); err != nil {
			return nil, err
		}
	}
	command := func(args ...string) ([]byte, error) {
		cmd := exec.Command("git", args...)
		cmd.Dir = directory
		cmd.Env = append(os.Environ(), "GIT_CONFIG_GLOBAL="+os.DevNull, "GIT_CONFIG_NOSYSTEM=1", "GIT_CONFIG_COUNT=0")
		return cmd.CombinedOutput()
	}
	commit := func() (string, error) {
		if output, err := command("add", "-A"); err != nil {
			return "", fmt.Errorf("source control fixture add: %s: %w", output, err)
		}
		if output, err := command("-c", "user.name=NET.1a controls", "-c", "user.email=net1a@example.invalid", "-c", "commit.gpgsign=false", "commit", "-qm", "Isolated Go input control"); err != nil {
			return "", fmt.Errorf("source control fixture commit: %s: %w", output, err)
		}
		raw, err := command("rev-parse", "HEAD")
		return strings.TrimSpace(string(raw)), err
	}
	if output, err := command("init", "-q"); err != nil {
		return nil, fmt.Errorf("source control fixture init: %s: %w", output, err)
	}
	baseline, err := commit()
	if err != nil {
		return nil, err
	}
	inv, err := inspectGoSourceInventory(directory, baseline, "linux", "amd64", true)
	if err != nil {
		return nil, fmt.Errorf("source control positive baseline: %w", err)
	}
	results := []controlResult{}
	reject := func(name, reason string, err error) error {
		if err == nil || !strings.Contains(err.Error(), reason) {
			return fmt.Errorf("source control %s did not reach %s: %v", name, reason, err)
		}
		results = append(results, controlResult{Name: name, Result: "rejected", Reason: err.Error()})
		return nil
	}
	positive := func(name string, err error) error {
		if err != nil {
			return fmt.Errorf("source positive control %s: %w", name, err)
		}
		results = append(results, controlResult{Name: name, Result: "accepted", Reason: "selected build inventory and applicable source contract remain valid"})
		return nil
	}
	probe := filepath.Join(directory, filepath.FromSlash(goToolPath), "unrecorded.go")
	if err = os.WriteFile(probe, []byte("package main\nvar benignUnrecordedInput = 1\n"), 0600); err != nil {
		return nil, err
	}
	_, observed := inspectGoSourceInventory(directory, baseline, "linux", "amd64", true)
	if err = reject("NET1a-N19-uncommitted-eligible-source", "working eligible Go inventory", observed); err != nil {
		return nil, err
	}
	extra, err := commit()
	if err != nil {
		return nil, err
	}
	_, observed = inspectGoSourceInventory(directory, extra, "linux", "amd64", false)
	if err = reject("NET1a-N20-committed-unrecorded-source", "committed eligible Go inventory", observed); err != nil {
		return nil, err
	}
	if err = os.Remove(probe); err != nil {
		return nil, err
	}
	selectedPath := filepath.Join(directory, filepath.FromSlash(goToolPath), manifest.Files[0])
	original, err := os.ReadFile(selectedPath)
	if err != nil {
		return nil, err
	}
	if err = os.WriteFile(selectedPath, append([]byte("//go:build windows\n\n"), original...), 0600); err != nil {
		return nil, err
	}
	_, observed = inspectGoSourceInventory(directory, baseline, "linux", "amd64", true)
	if err = reject("NET1a-N21-changed-build-constraint", "working eligible Go inventory", observed); err != nil {
		return nil, err
	}
	if err = os.WriteFile(selectedPath, original, 0600); err != nil {
		return nil, err
	}
	excluded := filepath.Join(directory, filepath.FromSlash(goToolPath), "excluded_windows.go")
	if err = os.WriteFile(excluded, []byte("package main\nvar excludedInput = 1\n"), 0600); err != nil {
		return nil, err
	}
	_, observed = inspectGoSourceInventory(directory, baseline, "windows", "amd64", true)
	if err = reject("NET1a-N21-changed-target-selection", "working eligible Go inventory", observed); err != nil {
		return nil, err
	}
	_, observed = inspectGoSourceInventory(directory, baseline, "linux", "amd64", true)
	if err = positive("NET1a-P-source-build-excluded", observed); err != nil {
		return nil, err
	}
	if err = os.WriteFile(filepath.Join(directory, filepath.FromSlash(goToolPath), "unrecorded_test.go"), []byte("package main\n"), 0600); err != nil {
		return nil, err
	}
	_, observed = inspectGoSourceInventory(directory, baseline, "linux", "amd64", true)
	if err = positive("NET1a-P-source-test-only", observed); err != nil {
		return nil, err
	}
	proof := goDriverBuild{Schema: 1, Workspace: directory, Inventory: inv, GoVersion: qualifiedGoVersion, BinaryPath: filepath.Join(directory, "driver"), BinarySHA256: strings.Repeat("a", 64)}
	proof.Build = explicitGoBuildCommand(inv, filepath.Join(directory, filepath.FromSlash(goToolPath)), proof.BinaryPath)
	proof.Build.Name = "driver-build"
	proof.Inventory.Files = map[string]string{}
	for name, sha := range inv.Files {
		proof.Inventory.Files[name] = sha
	}
	proof.Inventory.Files[goToolPath+"/"+manifest.Files[0]] = strings.Repeat("b", 64)
	if err = reject("NET1a-N22-disconnected-driver-model", "capture-driver and model Go source identities", validateGoDriverBuild(directory, inv, proof, false)); err != nil {
		return nil, err
	}
	if err = reject("NET1a-N23-unknown-strengthened-contract", "unknown or disconnected", validateGoContractSelection(2, "net1a-unreviewed-go-v2", strengthenedGoContract)); err != nil {
		return nil, err
	}
	if err = reject("NET1a-N24-historical-scope-promotion", "historical receipt cannot be promoted", validateGoContractSelection(1, strengthenedGoContract, strengthenedGoContract)); err != nil {
		return nil, err
	}
	if err = positive("NET1a-P-historical-contract-representation", validateGoContractSelection(1, "", "")); err != nil {
		return nil, err
	}
	return results, nil
}
