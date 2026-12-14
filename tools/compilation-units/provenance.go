//go:build darwin || linux

package main

import (
	"crypto/sha256"
	"debug/buildinfo"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"reflect"
	"runtime"
	"runtime/debug"
	"sort"
	"strings"
	"time"

	"github.com/RecastIR/forge/tools/internal/research"
)

// Set only by the retained snapshot build, before executing the native probe.
var builtSourceDigest, builtRevision, builtTree, builtSchemas string

// Bind both schema names into observable binary metadata. Relabelling all
// three JSON records cannot upgrade a historical producer.
const producerSchemas = receiptSchema + "/" + buildSchema

var captureInputPatterns = []string{"tools/go.mod", "tools/compilation-units/*.go",
	"tools/internal/research/*.go", "tools/internal/reservedwait/*.go",
	"tools/internal/reservedwait/testkit/*.go", "docs/research/compilation-units/*.ll"}

type buildRecord struct {
	Schema       string            `json:"schema"`
	Revision     string            `json:"revision"`
	Tree         string            `json:"tree"`
	SourceState  string            `json:"source_state"`
	GoVersion    string            `json:"go_version"`
	GoTool       toolIdentity      `json:"go_tool"`
	SourceDigest string            `json:"source_digest"`
	Sources      map[string]string `json:"sources"`
	Environment  map[string]string `json:"environment"`
	BuildCommand command           `json:"build_command"`
	Executable   artifact          `json:"executable"`
}

type producerIdentity struct {
	BuildManifest artifact          `json:"build_manifest"`
	Executable    artifact          `json:"executable"`
	Revision      string            `json:"revision"`
	Tree          string            `json:"tree"`
	SourceDigest  string            `json:"source_digest"`
	GoVersion     string            `json:"go_version"`
	BuildSettings map[string]string `json:"build_settings"`
}

func sourceDigest(sources map[string]string) string {
	paths := make([]string, 0, len(sources))
	for path := range sources {
		paths = append(paths, path)
	}
	sort.Strings(paths)
	hash := sha256.New()
	for _, path := range paths {
		fmt.Fprintf(hash, "%s\x00%s\n", path, sources[path])
	}
	return hex.EncodeToString(hash.Sum(nil))
}

// Check both directions. Matching every retained path to a blob cannot
// detect the same omission in a local checkout and its retained snapshot.
func committedInventory(list string, sources map[string]string) bool {
	count := 0
	for _, name := range strings.Split(strings.TrimSuffix(list, "\x00"), "\x00") {
		for _, pattern := range captureInputPatterns {
			if ok, _ := filepath.Match(pattern, name); ok {
				if sources[name] == "" {
					return false
				}
				count++
				break
			}
		}
	}
	return count == len(sources) && count > 0
}

func trustedSources(root string) (map[string]string, error) {
	sources := map[string]string{}
	for _, pattern := range captureInputPatterns {
		paths, err := filepath.Glob(filepath.Join(root, pattern))
		if err != nil || len(paths) == 0 {
			return nil, fmt.Errorf("missing trusted input pattern %s: %v", pattern, err)
		}
		for _, path := range paths {
			info, err := os.Lstat(path)
			if err != nil || !info.Mode().IsRegular() {
				return nil, fmt.Errorf("trusted input is not a regular file: %s", path)
			}
			relative, err := filepath.Rel(root, path)
			if err != nil {
				return nil, err
			}
			hash, err := research.FileSHA256(path)
			if err != nil {
				return nil, err
			}
			sources[filepath.ToSlash(relative)] = hash
		}
	}
	return sources, nil
}

func buildFlags(record buildRecord) string {
	return "-X main.builtSourceDigest=" + record.SourceDigest +
		" -X main.builtRevision=" + record.Revision + " -X main.builtTree=" + record.Tree +
		" -X main.builtSchemas=" + producerSchemas
}

func goBuildArguments(record buildRecord, executable string) []string {
	// Go intentionally omits -ldflags from build metadata with -trimpath. The
	// source/commit flags must remain observable in the retained executable.
	return []string{"build", "-buildvcs=false", "-mod=readonly", "-ldflags", buildFlags(record), "-o", executable, "."}
}

func buildSettings(info *debug.BuildInfo) map[string]string {
	settings := map[string]string{}
	for _, item := range info.Settings {
		settings[item.Key] = item.Value
	}
	return settings
}

// prepareBuild takes the source snapshot before compiling. The final binary
// carries that snapshot's identity; runtime source copying cannot bless an old
// executable. The enclosing capture is build evidence, never native success.
func prepareBuild(root, output string) (result error) {
	ctx, stop := commandContext()
	defer stop()
	if runtime.Version() != goVersion {
		return fmt.Errorf("snapshot build requires %s; observed %s", goVersion, runtime.Version())
	}
	root, err := filepath.Abs(root)
	if err != nil {
		return err
	}
	if !filepath.IsAbs(output) {
		output = filepath.Join(root, output)
	}
	if err := os.MkdirAll(filepath.Dir(output), 0o700); err != nil {
		return err
	}
	if err := os.Mkdir(output, 0o700); err != nil {
		return fmt.Errorf("snapshot build requires a new output directory: %w", err)
	}
	c, err := newCapture(root, output, "macosx")
	if err != nil {
		return err
	}
	root, output = c.root, c.output
	defer func() {
		c.report.Status = "blocked"
		c.report.Reasons = []string{"Runner build evidence only; no native mechanism experiment was attempted."}
		if result != nil {
			c.report.Error = result.Error()
		}
		result = errors.Join(result, c.finish(), ctx.Err())
	}()
	c.ctx = ctx
	c.timeout = 2 * time.Minute
	c.report.Configuration["command_timeout_seconds"] = "120"
	revision, err := c.run("build-revision", []string{"git", "rev-parse", "HEAD"}, "")
	if err != nil {
		return err
	}
	tree, err := c.run("build-tree", []string{"git", "rev-parse", "HEAD^{tree}"}, "")
	if err != nil {
		return err
	}
	state, err := c.run("build-source-state", []string{"git", "status", "--porcelain=v1", "--untracked-files=all"}, "")
	if err != nil {
		return err
	}
	if state != "" {
		return fmt.Errorf("runner qualification requires a clean producing revision; see build-source-state.stdout")
	}
	goPath, err := c.tool("go", filepath.Join(runtime.GOROOT(), "bin", "go"), "version")
	if err != nil {
		return err
	}
	if c.report.Tools["go"].Version != "go version "+goVersion+" "+runtime.GOOS+"/"+runtime.GOARCH {
		return fmt.Errorf("selected Go executable does not match the running bootstrap toolchain")
	}
	record := buildRecord{
		Schema: buildSchema, Revision: revision, Tree: tree,
		SourceState: state, GoVersion: runtime.Version(), GoTool: c.report.Tools["go"],
		Sources: c.report.Inputs, SourceDigest: sourceDigest(c.report.Inputs),
		Environment: map[string]string{
			"GOTOOLCHAIN": "local", "GOPROXY": "off", "GOSUMDB": "off", "GOENV": "off",
			"GOWORK": "off", "GOFLAGS": "", "CGO_ENABLED": "0", "GOROOT": runtime.GOROOT(),
			"GOOS": runtime.GOOS, "GOARCH": runtime.GOARCH,
		},
	}
	executable := filepath.Join(output, "runner")
	envPath, err := exec.LookPath("env")
	if err != nil {
		return err
	}
	envPath, err = filepath.EvalSymlinks(envPath)
	if err != nil {
		return err
	}
	argv := []string{envPath}
	keys := make([]string, 0, len(record.Environment))
	for key := range record.Environment {
		keys = append(keys, key)
	}
	sort.Strings(keys)
	for _, key := range keys {
		argv = append(argv, key+"="+record.Environment[key])
	}
	argv = append(argv, goPath)
	argv = append(argv, goBuildArguments(record, executable)...)
	var inputs []string
	for path := range record.Sources {
		inputs = append(inputs, filepath.Join(output, "inputs", filepath.FromSlash(path)))
	}
	sort.Strings(inputs)
	c.root = filepath.Join(output, "inputs", "tools", "compilation-units")
	_, buildErr := c.runBound("build-runner", argv, "", inputs, []string{executable})
	c.root = root
	record.BuildCommand = c.report.Commands[len(c.report.Commands)-1]
	if buildErr != nil {
		return buildErr
	}
	record.Executable, buildErr = c.identify(executable)
	if buildErr != nil {
		return buildErr
	}
	if hash, err := research.FileSHA256(goPath); err != nil || hash != record.GoTool.SHA256 {
		return fmt.Errorf("Go compiler identity changed during build: %v", err)
	}
	info, err := buildinfo.ReadFile(executable)
	if err != nil {
		return err
	}
	if info.GoVersion != goVersion || buildSettings(info)["-ldflags"] != buildFlags(record) {
		return fmt.Errorf("built runner does not contain the required source/toolchain build identity")
	}
	if ctx.Err() != nil {
		return ctx.Err()
	}
	data, err := json.MarshalIndent(record, "", "  ")
	if err != nil {
		return err
	}
	temp := filepath.Join(output, "build.json.tmp")
	if err := os.WriteFile(temp, append(data, '\n'), 0o600); err != nil {
		return err
	}
	if err := ctx.Err(); err != nil {
		return err
	}
	if err := os.Rename(temp, filepath.Join(output, "build.json")); err != nil {
		return err
	}
	fmt.Printf("snapshot runner: %s\nbuild manifest: %s\n", executable, filepath.Join(output, "build.json"))
	return nil
}

func copyProducerDirectory(source, destination string) error {
	return filepath.WalkDir(source, func(path string, entry os.DirEntry, walkErr error) error {
		if walkErr != nil {
			return walkErr
		}
		relative, err := filepath.Rel(source, path)
		if err != nil {
			return err
		}
		target := filepath.Join(destination, relative)
		if entry.IsDir() {
			return os.MkdirAll(target, 0o700)
		}
		if entry.Type()&os.ModeSymlink != 0 {
			return fmt.Errorf("producer archive contains a symlink: %s", relative)
		}
		info, err := entry.Info()
		if err != nil || !info.Mode().IsRegular() {
			return fmt.Errorf("producer archive contains a nonregular file: %s", relative)
		}
		in, err := os.Open(path)
		if err != nil {
			return err
		}
		defer in.Close()
		out, err := os.OpenFile(target, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o600)
		if err != nil {
			return err
		}
		_, copyErr := io.Copy(out, in)
		closeErr := out.Close()
		if copyErr != nil {
			return copyErr
		}
		return closeErr
	})
}

func (c *capture) captureProvenance(o options) error {
	manifest, err := filepath.Abs(o.buildManifest)
	if err != nil {
		return err
	}
	if filepath.Base(manifest) != "build.json" {
		return fmt.Errorf("producer manifest must be the snapshot build's build.json")
	}
	data, err := os.ReadFile(manifest)
	if err != nil {
		return err
	}
	var record buildRecord
	if err := decodeBuildRecord(data, &record); err != nil {
		return err
	}
	if builtSchemas != producerSchemas || builtRevision == "" || builtSourceDigest != record.SourceDigest || builtRevision != record.Revision || builtTree != record.Tree {
		return fmt.Errorf("executing runner was not built from the supplied source snapshot")
	}
	if err := validatePreparation(filepath.Dir(manifest), record); err != nil {
		return fmt.Errorf("producer preparation: %w", err)
	}
	current, err := os.Executable()
	if err != nil {
		return err
	}
	hash, err := research.FileSHA256(current)
	if err != nil || hash != record.Executable.SHA256 {
		return fmt.Errorf("executing runner differs from the snapshot build artifact: %v", err)
	}
	info, ok := debug.ReadBuildInfo()
	if !ok || info.GoVersion != goVersion {
		return fmt.Errorf("executing runner has no pinned Go build identity")
	}
	producer := filepath.Join(c.output, "producer")
	relative, err := filepath.Rel(filepath.Dir(manifest), c.output)
	if err != nil || relative == "." || (relative != ".." && !strings.HasPrefix(relative, ".."+string(filepath.Separator))) {
		return fmt.Errorf("native output must be outside the producer build directory")
	}
	if err := copyProducerDirectory(filepath.Dir(manifest), producer); err != nil {
		return err
	}
	manifestArtifact, err := c.remember(filepath.Join(producer, "build.json"))
	if err != nil {
		return err
	}
	executableArtifact, err := c.remember(filepath.Join(producer, record.Executable.Path))
	if err != nil {
		return err
	}
	c.report.Provenance = &producerIdentity{
		BuildManifest: manifestArtifact, Executable: executableArtifact, Revision: record.Revision,
		Tree: record.Tree, SourceDigest: record.SourceDigest, GoVersion: info.GoVersion, BuildSettings: buildSettings(info),
	}
	if err := validateProducer(c.root, c.output, c.report.Provenance, c.report.Inputs); err != nil {
		return err
	}
	return c.save()
}

func decodeBuildRecord(data []byte, record *buildRecord) error {
	return decodeCurrent(data, record)
}

func retainedProducerArtifact(directory string, item artifact) error {
	if item.Path == "" || filepath.IsAbs(item.Path) || filepath.Clean(item.Path) != item.Path || item.Path == ".." || strings.HasPrefix(item.Path, ".."+string(filepath.Separator)) {
		return fmt.Errorf("unsafe producer artifact path: %q", item.Path)
	}
	path := filepath.Join(directory, item.Path)
	info, err := os.Lstat(path)
	if err != nil || !info.Mode().IsRegular() || info.Size() != item.Size {
		return fmt.Errorf("producer artifact size/type mismatch: %s", item.Path)
	}
	hash, err := research.FileSHA256(path)
	if err != nil || hash != item.SHA256 {
		return fmt.Errorf("producer artifact digest mismatch: %s", item.Path)
	}
	return nil
}

// The caller supplies the trusted producer checkout. Matching self-reported
// hashes alone does not authorize a new producer. This is reproducible evidence
// validation, not a signature or protection against a compromised capture host.
func validateProducer(root, directory string, producer *producerIdentity, inputs map[string]string) error {
	if producer == nil || producer.BuildManifest.Path != "producer/build.json" || producer.Executable.Path != "producer/runner" {
		return fmt.Errorf("missing or unexpected runner producer binding")
	}
	for _, item := range []artifact{producer.BuildManifest, producer.Executable} {
		if err := retainedProducerArtifact(directory, item); err != nil {
			return err
		}
	}
	data, err := os.ReadFile(filepath.Join(directory, producer.BuildManifest.Path))
	if err != nil {
		return err
	}
	var record buildRecord
	if err := decodeBuildRecord(data, &record); err != nil {
		return err
	}
	if record.Schema != buildSchema || record.GoVersion != goVersion || producer.GoVersion != goVersion || record.SourceState != "" ||
		record.Revision != producer.Revision || record.Tree != producer.Tree || record.SourceDigest != producer.SourceDigest ||
		record.SourceDigest != sourceDigest(record.Sources) || !reflect.DeepEqual(record.Sources, inputs) {
		return fmt.Errorf("producer revision/source/toolchain contract mismatch")
	}
	trusted, err := trustedSources(root)
	if err != nil || !reflect.DeepEqual(trusted, record.Sources) {
		return fmt.Errorf("producer source inventory differs from the complete trusted checkout: %v", err)
	}
	if len(record.Revision) != 40 || len(record.Tree) != 40 || len(record.GoTool.SHA256) != 64 || record.GoTool.Size <= 0 ||
		record.GoTool.Version != "go version "+goVersion+" "+record.Environment["GOOS"]+"/"+record.Environment["GOARCH"] ||
		record.GoTool.SelectionPath != filepath.Join(record.Environment["GOROOT"], "bin", "go") || !filepath.IsAbs(record.GoTool.Path) {
		return fmt.Errorf("invalid producer commit, tree or Go executable identity")
	}
	producerDir := filepath.Join(directory, "producer")
	if err := validatePreparation(producerDir, record); err != nil {
		return err
	}
	row := record.BuildCommand
	if row.ReturnCode == nil || *row.ReturnCode != 0 || row.TimedOut || row.Error != "" || !row.Owner.Retired || row.Owner.Cancelled {
		return fmt.Errorf("runner build did not complete cleanly")
	}
	if row.State != "passed" || !row.Passed || row.ValidationError != "" || row.Expectation != "exit zero" || row.Executable.Path == "" || row.Executable.SHA256 == "" {
		return fmt.Errorf("runner build has an incomplete execution record")
	}
	for _, item := range []artifact{row.Stdout, row.Stderr, record.Executable} {
		if err := retainedProducerArtifact(producerDir, item); err != nil {
			return err
		}
	}
	if record.Executable.Path != "runner" || record.Executable.SHA256 != producer.Executable.SHA256 || record.Executable.Size != producer.Executable.Size {
		return fmt.Errorf("runner executable was replaced after compilation")
	}
	if len(row.Outputs) != 1 || row.Outputs[0] != record.Executable || len(row.Inputs) != len(record.Sources) {
		return fmt.Errorf("runner build omitted required source or executable bindings")
	}
	seen := map[string]bool{}
	for _, item := range row.Inputs {
		path, ok := strings.CutPrefix(item.Path, "inputs/")
		if !ok || seen[path] || record.Sources[path] != item.SHA256 {
			return fmt.Errorf("runner build consumes an unexpected source: %s", item.Path)
		}
		seen[path] = true
		if err := retainedProducerArtifact(producerDir, item); err != nil {
			return err
		}
	}
	info, err := buildinfo.ReadFile(filepath.Join(directory, producer.Executable.Path))
	if err != nil || info.GoVersion != goVersion || !reflect.DeepEqual(buildSettings(info), producer.BuildSettings) ||
		producer.BuildSettings["-ldflags"] != buildFlags(record) || producer.BuildSettings["CGO_ENABLED"] != "0" ||
		producer.BuildSettings["GOOS"] != record.Environment["GOOS"] || producer.BuildSettings["GOARCH"] != record.Environment["GOARCH"] {
		return fmt.Errorf("retained binary does not carry the declared source and toolchain build relationship")
	}
	for _, key := range []string{"GOTOOLCHAIN", "GOPROXY", "GOSUMDB", "GOENV", "GOWORK", "GOFLAGS", "CGO_ENABLED"} {
		expected := map[string]string{"GOTOOLCHAIN": "local", "GOPROXY": "off", "GOSUMDB": "off", "GOENV": "off", "GOWORK": "off", "GOFLAGS": "", "CGO_ENABLED": "0"}[key]
		if record.Environment[key] != expected {
			return fmt.Errorf("unqualified build environment: %s", key)
		}
	}
	if len(row.Argv) < 2 || filepath.Base(row.Argv[0]) != "env" || row.Label != "build-runner" {
		return fmt.Errorf("unexpected runner build command")
	}
	if row.Executable.Path != row.Argv[0] || !filepath.IsAbs(row.Argv[0]) || row.Executable.Size <= 0 || len(row.Executable.SHA256) != 64 {
		return fmt.Errorf("runner build launcher differs from its actual executable identity")
	}
	keys := make([]string, 0, len(record.Environment))
	for key := range record.Environment {
		keys = append(keys, key)
	}
	sort.Strings(keys)
	expectedArgs := []string{row.Argv[0]}
	for _, key := range keys {
		expectedArgs = append(expectedArgs, key+"="+record.Environment[key])
	}
	buildRoot := filepath.Dir(filepath.Dir(filepath.Dir(row.Directory)))
	expectedArgs = append(expectedArgs, record.GoTool.Path)
	expectedArgs = append(expectedArgs, goBuildArguments(record, filepath.Join(buildRoot, "runner"))...)
	if !reflect.DeepEqual(row.Argv, expectedArgs) || !strings.HasSuffix(filepath.ToSlash(row.Directory), "/inputs/tools/compilation-units") {
		return fmt.Errorf("runner build argv does not compile the retained snapshot")
	}
	observedTree, err := exec.Command("git", "--no-replace-objects", "-C", root, "rev-parse", record.Revision+"^{tree}").Output()
	if err != nil || strings.TrimSpace(string(observedTree)) != record.Tree {
		return fmt.Errorf("trusted checkout lacks the declared producer revision/tree")
	}
	list, err := exec.Command("git", "--no-replace-objects", "-C", root, "ls-tree", "-rz", "--name-only", record.Revision,
		"--", "tools", "docs/research/compilation-units").Output()
	if err != nil || !committedInventory(string(list), record.Sources) {
		return fmt.Errorf("source inventory differs from declared producing revision")
	}
	for path, hash := range record.Sources {
		if filepath.IsAbs(path) || filepath.Clean(path) != path || strings.HasPrefix(path, "..") {
			return fmt.Errorf("unsafe source path: %s", path)
		}
		current, err := research.FileSHA256(filepath.Join(root, filepath.FromSlash(path)))
		if err != nil || current != hash {
			return fmt.Errorf("producer is not the trusted checkout's source: %s", path)
		}
		snapshot, err := research.FileSHA256(filepath.Join(producerDir, "inputs", filepath.FromSlash(path)))
		if err != nil || snapshot != hash {
			return fmt.Errorf("pre-build source snapshot differs: %s", path)
		}
		committed, err := exec.Command("git", "--no-replace-objects", "-C", root, "show", record.Revision+":"+path).Output()
		if err != nil {
			return fmt.Errorf("source absent from declared producing revision: %s", path)
		}
		digest := sha256.Sum256(committed)
		if hex.EncodeToString(digest[:]) != hash {
			return fmt.Errorf("source snapshot differs from declared producing revision: %s", path)
		}
	}
	return nil
}

// Reconstruct ALL preparation commands, including the commands that supplied
// the manifest's inputs. This receipt is never a native experiment.
func validatePreparation(dir string, b buildRecord) error {
	raw, err := os.ReadFile(filepath.Join(dir, "receipt.json"))
	if err != nil {
		return err
	}
	var prep receipt
	if err := decodeCurrent(raw, &prep); err != nil {
		return err
	}
	if b.Schema != buildSchema || prep.Host["system"] != b.Environment["GOOS"] || prep.Host["machine"] != b.Environment["GOARCH"] ||
		prep.Host["go"] != goVersion || b.BuildCommand.Directory != filepath.Join(prep.Configuration["capture_directory"], "inputs", "tools", "compilation-units") ||
		prep.Schema != receiptSchema || prep.Status != "not_run" || prep.Error != "" || prep.Provenance != nil ||
		prep.Configuration["command_timeout_seconds"] != "120" || prep.Configuration["retirement_budget_ms"] != "1000" ||
		!reflect.DeepEqual(prep.Inputs, b.Sources) || prep.Tools["go"] != b.GoTool || len(prep.Commands) != 5 ||
		!reflect.DeepEqual(prep.Commands[4], b.BuildCommand) {
		return fmt.Errorf("inconsistent preparation receipt")
	}
	if err := validateInventory(prep); err != nil {
		return err
	}
	for _, e := range prep.Experiments {
		if e.Status != "not_run" {
			return fmt.Errorf("build attempted native experiment")
		}
	}
	expected := []struct {
		label  string
		args   []string
		output string
	}{
		{"build-revision", []string{"git", "rev-parse", "HEAD"}, b.Revision},
		{"build-tree", []string{"git", "rev-parse", "HEAD^{tree}"}, b.Tree},
		{"build-source-state", []string{"git", "status", "--porcelain=v1", "--untracked-files=all"}, ""},
		{"tool-go", []string{b.GoTool.Path, "version"}, b.GoTool.Version},
		{"build-runner", b.BuildCommand.Argv, ""},
	}
	for i, row := range prep.Commands {
		want := expected[i]
		if row.Label != want.label || !reflect.DeepEqual(row.Argv, want.args) || row.Experiment != "" ||
			row.State != "passed" || !row.Passed || row.Expectation != "exit zero" ||
			!processOutcome(row, nil) || row.Executable.Size <= 0 || len(row.Executable.SHA256) != 64 {
			return fmt.Errorf("invalid preparation command %s", want.label)
		}
		if _, err := validateStreams(dir, row, prep.RetainedFiles); err != nil {
			return err
		}
		if i < 4 {
			out, err := readRetained(dir, row.Stdout)
			if err != nil || strings.TrimSpace(string(out)) != want.output || row.Directory != prep.Configuration["repository_root"] || len(row.Inputs)+len(row.Outputs) != 0 {
				return fmt.Errorf("invalid preparation observation %s", want.label)
			}
			if i < 3 && row.Executable != prep.Commands[0].Executable || i == 3 && (row.Executable.Path != b.GoTool.Path || row.Executable.SHA256 != b.GoTool.SHA256 || row.Executable.Size != b.GoTool.Size) {
				return fmt.Errorf("preparation executable changed")
			}
		}
	}
	expectedFiles := map[string]string{"runner": b.Executable.SHA256}
	for name, digest := range b.Sources {
		expectedFiles["inputs/"+name] = digest
	}
	for _, row := range prep.Commands {
		for _, a := range []artifact{row.Stdout, row.Stderr} {
			expectedFiles[a.Path] = a.SHA256
		}
	}
	expectedFiles["build.json"], err = research.FileSHA256(filepath.Join(dir, "build.json"))
	if err != nil || !reflect.DeepEqual(expectedFiles, prep.RetainedFiles) {
		return fmt.Errorf("incomplete or inconsistent preparation inventory")
	}
	return validateRetainedFiles(dir, prep)
}
