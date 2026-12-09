package main

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"reflect"
	"regexp"
	"runtime"
	"runtime/debug"
	"sort"
	"strconv"
	"strings"
	"syscall"
	"time"

	"github.com/RecastIR/forge/tools/internal/research"
)

const captureSchema = "rec1-capture-v2"
const historicalCaptureSchema = "rec1-capture-v1"
const buildSchema = "rec1-build-v2"
const historicalBuildSchema = "rec1-build-v1"
const manifestPath = "docs/research/block-recovery/fixtures/manifest-v2.json"
const historicalManifestPath = "docs/research/block-recovery/fixtures/manifest.json"

// prepare-build embeds the input snapshot before compilation. Capture cannot
// bless an older executable by hashing whichever sources happen to be nearby.
var producerDigest, producerRevision string

type buildRecord struct {
	Schema           string            `json:"schema"`
	Revision         string            `json:"revision"`
	SourceDigest     string            `json:"source_digest"`
	Sources          map[string]string `json:"sources"`
	GoVersion        string            `json:"go_version"`
	GoToolSHA256     string            `json:"go_tool_sha256"`
	Command          []string          `json:"command"`
	Stdout           string            `json:"stdout"`
	Stderr           string            `json:"stderr"`
	ExecutableSHA256 string            `json:"executable_sha256"`
	Development      bool              `json:"development"`
}

type retainedFile struct {
	Path   string `json:"path"`
	SHA256 string `json:"sha256"`
}

type referenceRecord struct {
	Offset  uint64       `json:"offset"`
	Command []string     `json:"command"`
	Output  retainedFile `json:"output"`
}

type caseRecord struct {
	Fixture             string            `json:"fixture"`
	Case                string            `json:"case"`
	Input               retainedFile      `json:"input"`
	Report              retainedFile      `json:"report"`
	References          []referenceRecord `json:"references"`
	RecoveryNanoseconds int64             `json:"recovery_nanoseconds"`
	AllocationBytes     uint64            `json:"allocation_bytes"`
}

type scaleRecord struct {
	Blocks              int    `json:"blocks"`
	Instructions        int    `json:"instructions"`
	Edges               int    `json:"edges"`
	Unresolved          int    `json:"unresolved"`
	DuplicateDecodeWork int    `json:"duplicate_decode_work"`
	EvidenceBytes       int    `json:"evidence_bytes"`
	RecoveryNanoseconds int64  `json:"recovery_nanoseconds"`
	AllocationBytes     uint64 `json:"allocation_bytes"`
}

type receipt struct {
	Schema               string            `json:"schema"`
	Baseline             string            `json:"baseline"`
	Build                buildRecord       `json:"build"`
	BuildSettings        map[string]string `json:"build_settings"`
	Host                 string            `json:"host"`
	ReferenceToolPath    string            `json:"reference_tool_path"`
	ReferenceToolVersion string            `json:"reference_tool_version"`
	ReferenceToolSHA256  string            `json:"reference_tool_sha256"`
	Cases                []caseRecord      `json:"cases"`
	Scale                []scaleRecord     `json:"scale"`
	PeakProcessRSSBytes  int64             `json:"peak_process_rss_bytes"`
	Limitations          []string          `json:"limitations"`
}

func shaBytes(raw []byte) string { sum := sha256.Sum256(raw); return hex.EncodeToString(sum[:]) }

func sourceDigest(sources map[string]string) string {
	paths := make([]string, 0, len(sources))
	for p := range sources {
		paths = append(paths, p)
	}
	sort.Strings(paths)
	var b strings.Builder
	for _, p := range paths {
		fmt.Fprintf(&b, "%s\x00%s\n", p, sources[p])
	}
	return shaBytes([]byte(b.String()))
}

func sourcePaths(root string) ([]string, error) {
	var paths []string
	for _, pattern := range []string{"tools/go.mod", "tools/block-recovery/*.go", "tools/internal/research/*.go", manifestPath} {
		matches, err := filepath.Glob(filepath.Join(root, pattern))
		if err != nil || len(matches) == 0 {
			return nil, fmt.Errorf("missing producer input %s", pattern)
		}
		for _, path := range matches {
			relative, err := filepath.Rel(root, path)
			if err != nil {
				return nil, err
			}
			paths = append(paths, filepath.ToSlash(relative))
		}
	}
	raw, err := os.ReadFile(filepath.Join(root, manifestPath))
	if err != nil {
		return nil, err
	}
	manifest, err := parseManifest(raw)
	if err != nil {
		return nil, err
	}
	for _, f := range manifest.Fixtures {
		if f.Specimen != nil {
			paths = append(paths, f.Specimen.Path)
		}
	}
	sort.Strings(paths)
	return paths, nil
}

func currentSources(root string) (map[string]string, error) {
	paths, err := sourcePaths(root)
	if err != nil {
		return nil, err
	}
	sources := map[string]string{}
	for _, p := range paths {
		info, err := os.Lstat(filepath.Join(root, p))
		if err != nil || !info.Mode().IsRegular() {
			return nil, fmt.Errorf("producer input not regular: %s", p)
		}
		digest, err := research.FileSHA256(filepath.Join(root, p))
		if err != nil {
			return nil, err
		}
		sources[p] = digest
	}
	return sources, nil
}

func runCommand(ctx context.Context, dir string, args []string) (string, string, error) {
	cmd := exec.CommandContext(ctx, args[0], args[1:]...)
	cmd.Dir = dir
	cmd.Env = append(os.Environ(), "LC_ALL=C", "GOTOOLCHAIN=local", "GOPROXY=off", "GOSUMDB=off")
	var stdout, stderr strings.Builder
	cmd.Stdout = &stdout
	cmd.Stderr = &stderr
	err := cmd.Run()
	return stdout.String(), stderr.String(), err
}

func gitText(root string, args ...string) (string, error) {
	ctx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
	defer cancel()
	stdout, stderr, err := runCommand(ctx, root, append([]string{"git"}, args...))
	if err != nil {
		return "", fmt.Errorf("git %v: %w: %s", args, err, stderr)
	}
	return strings.TrimSpace(stdout), nil
}

func writeJSON(path string, v any) error {
	raw, err := json.MarshalIndent(v, "", "  ")
	if err != nil {
		return err
	}
	raw = append(raw, '\n')
	return os.WriteFile(path, raw, 0o644)
}

func prepareBuild(root, output string, development bool) error {
	if runtime.Version() != requiredGo {
		return fmt.Errorf("requires %s; got %s", requiredGo, runtime.Version())
	}
	if _, err := os.Stat(output); !os.IsNotExist(err) {
		return fmt.Errorf("prepare output must not exist: %s", output)
	}
	sources, err := currentSources(root)
	if err != nil {
		return err
	}
	revision, err := gitText(root, "rev-parse", "HEAD")
	if err != nil {
		return err
	}
	if !development {
		for p, digest := range sources {
			raw, err := exec.Command("git", "-C", root, "show", revision+":"+p).Output()
			if err != nil || shaBytes(raw) != digest {
				return fmt.Errorf("uncommitted producer input %s; commit before retained capture", p)
			}
		}
	}
	if err := os.MkdirAll(output, 0o755); err != nil {
		return err
	}
	goTool := filepath.Join(runtime.GOROOT(), "bin", "go")
	goHash, err := research.FileSHA256(goTool)
	if err != nil {
		return err
	}
	record := buildRecord{Schema: buildSchema, Revision: revision, SourceDigest: sourceDigest(sources), Sources: sources, GoVersion: runtime.Version(), GoToolSHA256: goHash, Development: development}
	executable := filepath.Join(output, "rec1-pilot")
	flags := "-X main.producerDigest=" + record.SourceDigest + " -X main.producerRevision=" + revision
	record.Command = []string{goTool, "build", "-buildvcs=false", "-mod=readonly", "-ldflags", flags, "-o", executable, "."}
	ctx, cancel := context.WithTimeout(context.Background(), 60*time.Second)
	defer cancel()
	record.Stdout, record.Stderr, err = runCommand(ctx, filepath.Join(root, "tools/block-recovery"), record.Command)
	if err != nil {
		return fmt.Errorf("producer build failed: %w: %s", err, record.Stderr)
	}
	after, err := currentSources(root)
	if err != nil || !reflect.DeepEqual(sources, after) {
		return fmt.Errorf("producer source changed during build")
	}
	record.ExecutableSHA256, err = research.FileSHA256(executable)
	if err != nil {
		return err
	}
	return writeJSON(filepath.Join(output, "build.json"), record)
}

func readBuild(root, buildPath string) (buildRecord, error) {
	var b buildRecord
	raw, err := os.ReadFile(buildPath)
	if err != nil {
		return b, err
	}
	if err := strictJSON(raw, &b); err != nil {
		return b, err
	}
	if b.Schema != buildSchema || b.GoVersion != requiredGo || producerDigest == "" || producerDigest != b.SourceDigest || producerRevision != b.Revision {
		return b, fmt.Errorf("producer is not bound to this build record")
	}
	self, err := os.Executable()
	if err != nil {
		return b, err
	}
	digest, err := research.FileSHA256(self)
	if err != nil || digest != b.ExecutableSHA256 {
		return b, fmt.Errorf("producer executable differs from recorded build")
	}
	current, err := currentSources(root)
	if err != nil || !reflect.DeepEqual(current, b.Sources) {
		return b, fmt.Errorf("producer inputs changed since build")
	}
	return b, nil
}

func retain(output, path string, raw []byte) (retainedFile, error) {
	if err := os.MkdirAll(filepath.Dir(filepath.Join(output, path)), 0o755); err != nil {
		return retainedFile{}, err
	}
	if err := os.WriteFile(filepath.Join(output, path), raw, 0o644); err != nil {
		return retainedFile{}, err
	}
	return retainedFile{Path: filepath.ToSlash(path), SHA256: shaBytes(raw)}, nil
}

func retainedBytes(output string, f retainedFile) ([]byte, error) {
	clean := filepath.Clean(filepath.FromSlash(f.Path))
	if filepath.IsAbs(clean) || clean == ".." || strings.HasPrefix(clean, ".."+string(filepath.Separator)) || filepath.ToSlash(clean) != f.Path {
		return nil, fmt.Errorf("unsafe retained path %q", f.Path)
	}
	info, err := os.Lstat(filepath.Join(output, clean))
	if err != nil || !info.Mode().IsRegular() {
		return nil, fmt.Errorf("missing regular retained file %s", f.Path)
	}
	raw, err := os.ReadFile(filepath.Join(output, clean))
	if err != nil {
		return nil, err
	}
	if shaBytes(raw) != f.SHA256 {
		return nil, fmt.Errorf("retained file hash mismatch: %s", f.Path)
	}
	return raw, nil
}

var disassemblyLine = regexp.MustCompile(`^\s*([0-9a-f]+):\s+((?:[0-9a-f]{2}\s+)+)(\S+)(?:\s+(.*))?$`)

func checkReference(raw []byte, input []byte, base uint64, want expectedInstruction, edges []expectedEdge) error {
	found := 0
	for _, line := range strings.Split(string(raw), "\n") {
		match := disassemblyLine.FindStringSubmatch(line)
		if match == nil {
			continue
		}
		found++
		address, err := strconv.ParseUint(match[1], 16, 64)
		if err != nil {
			return err
		}
		encoded, err := hex.DecodeString(strings.Join(strings.Fields(match[2]), ""))
		if err != nil {
			return err
		}
		if address != base+want.Offset || uint64(len(encoded)) != want.Size || !reflect.DeepEqual(encoded, input[want.Offset:want.Offset+want.Size]) || match[3] != want.Mnemonic {
			return fmt.Errorf("independent disassembly mismatch at %#x: %s", base+want.Offset, line)
		}
		if want.Flow == "direct-jump" || want.Flow == "direct-call" || want.Flow == "conditional" {
			operands := strings.Fields(match[4])
			if len(operands) == 0 {
				return fmt.Errorf("reference omitted direct target")
			}
			target, err := strconv.ParseUint(strings.TrimPrefix(operands[0], "0x"), 16, 64)
			if err != nil {
				return fmt.Errorf("reference target malformed: %s", operands[0])
			}
			matched := false
			for _, edge := range edges {
				if edge.Source == want.Offset && edge.Target != nil && edge.Kind != "conditional-fallthrough" && base+*edge.Target == target {
					matched = true
				}
			}
			if !matched {
				return fmt.Errorf("reference direct target %#x differs from hand expectation", target)
			}
		}
	}
	if found != 1 {
		return fmt.Errorf("reference expected exactly one instruction, observed %d", found)
	}
	return nil
}

func measuredRecover(input Input) (Report, int64, uint64, error) {
	runtime.GC()
	var before, after runtime.MemStats
	runtime.ReadMemStats(&before)
	start := time.Now()
	report, err := Recover(input)
	elapsed := time.Since(start).Nanoseconds()
	runtime.ReadMemStats(&after)
	return report, elapsed, after.TotalAlloc - before.TotalAlloc, err
}

func capture(root, output, buildPath, objdump string) error {
	if runtime.GOOS != "linux" || runtime.GOARCH != "amd64" {
		return fmt.Errorf("this retained reference profile requires Linux amd64")
	}
	if _, err := os.Stat(output); !os.IsNotExist(err) {
		return fmt.Errorf("capture output must not exist: %s", output)
	}
	b, err := readBuild(root, buildPath)
	if err != nil {
		return err
	}
	manifestRaw, err := os.ReadFile(filepath.Join(root, manifestPath))
	if err != nil {
		return err
	}
	manifest, err := parseManifest(manifestRaw)
	if err != nil {
		return err
	}
	for _, f := range manifest.Fixtures {
		if f.Specimen != nil {
			raw, err := os.ReadFile(filepath.Join(root, f.Specimen.Path))
			if err != nil {
				return err
			}
			if err := checkSpecimen(manifest, f, raw); err != nil {
				return err
			}
		}
	}
	objdump, err = exec.LookPath(objdump)
	if err != nil {
		return err
	}
	objdump, err = filepath.Abs(objdump)
	if err != nil {
		return err
	}
	ctx, cancel := context.WithTimeout(context.Background(), 60*time.Second)
	defer cancel()
	version, stderr, err := runCommand(ctx, root, []string{objdump, "--version"})
	if err != nil || stderr != "" || !strings.HasPrefix(version, "GNU objdump (GNU Binutils for Debian) 2.44\n") {
		return fmt.Errorf("requires recorded GNU objdump Debian 2.44 profile; got %s %s", version, stderr)
	}
	toolHash, err := research.FileSHA256(objdump)
	if err != nil {
		return err
	}
	if err := os.MkdirAll(output, 0o755); err != nil {
		return err
	}
	r := receipt{Schema: captureSchema, Baseline: manifest.Baseline, Build: b, Host: runtime.GOOS + "/" + runtime.GOARCH, ReferenceToolPath: objdump, ReferenceToolVersion: version, ReferenceToolSHA256: toolHash, BuildSettings: map[string]string{}, Limitations: []string{
		"Research structure only; no guest or translated native execution, LLVM generation, CPU qualification, memory-effect or continuation proof.",
		"Reference disassembly checks only hand-selected instruction extents and direct targets; it does not independently infer reachability or function ownership.",
		"Scale cases are original synthetic independent two-instruction regions, not production recovery or large-application performance evidence.",
		"AllocationBytes measures Go TotalAlloc delta; peak RSS is cumulative for this producer process and its retained reference buffers; it excludes objdump child processes and is not per-scenario peak memory.",
		"No production recovery timing comparison is claimed; the selected production specimen is handled by the separate baseline evidence.",
	}}
	if info, ok := debug.ReadBuildInfo(); ok {
		for _, setting := range info.Settings {
			r.BuildSettings[setting.Key] = setting.Value
		}
	}
	for _, f := range manifest.Fixtures {
		var first Report
		for ci, c := range f.Cases {
			input := fixtureInput(manifest, f, c)
			report, elapsed, allocation, err := measuredRecover(input)
			if err != nil {
				return fmt.Errorf("%s/%s: %w", f.ID, c.Name, err)
			}
			if err := checkReportIntegrity(input, report); err != nil {
				return fmt.Errorf("%s/%s: %w", f.ID, c.Name, err)
			}
			if err := checkExpected(manifest, c, report); err != nil {
				return fmt.Errorf("%s/%s: %w", f.ID, c.Name, err)
			}
			if ci == 0 {
				first = report
			}
			if err := checkIdentityRelation(first, report, c.IdentityRelation); err != nil {
				return fmt.Errorf("%s/%s: %w", f.ID, c.Name, err)
			}
			dir := filepath.Join(f.ID, c.Name)
			record := caseRecord{Fixture: f.ID, Case: c.Name, RecoveryNanoseconds: elapsed, AllocationBytes: allocation}
			record.Input, err = retain(output, filepath.Join(dir, "input.bin"), input.Bytes)
			if err != nil {
				return err
			}
			raw, err := json.MarshalIndent(report, "", "  ")
			if err != nil {
				return err
			}
			record.Report, err = retain(output, filepath.Join(dir, "recovery.json"), append(raw, '\n'))
			if err != nil {
				return err
			}
			for _, want := range c.Expected.Instructions {
				command := []string{objdump, "-D", "-b", "binary", "-m", "i386:x86-64", "-M", "intel", "--insn-width=16", "--disassemble-zeroes", fmt.Sprintf("--adjust-vma=%d", input.BaseRVA), fmt.Sprintf("--start-address=%d", input.BaseRVA+want.Offset), fmt.Sprintf("--stop-address=%d", input.BaseRVA+want.Offset+want.Size), record.Input.Path}
				stdout, stderr, err := runCommand(ctx, output, command)
				if err != nil || stderr != "" {
					return fmt.Errorf("independent reference failed: %v %s", err, stderr)
				}
				if err := checkReference([]byte(stdout), input.Bytes, input.BaseRVA, want, c.Expected.Edges); err != nil {
					return fmt.Errorf("%s/%s: %w", f.ID, c.Name, err)
				}
				artifact, err := retain(output, filepath.Join(dir, fmt.Sprintf("reference-%04x.txt", want.Offset)), []byte(stdout))
				if err != nil {
					return err
				}
				record.References = append(record.References, referenceRecord{Offset: want.Offset, Command: command, Output: artifact})
			}
			r.Cases = append(r.Cases, record)
		}
	}
	for _, count := range []int{16, 128, 512} {
		scale, err := measureScale(count)
		if err != nil {
			return err
		}
		r.Scale = append(r.Scale, scale)
	}
	var usage syscall.Rusage
	if err := syscall.Getrusage(syscall.RUSAGE_SELF, &usage); err == nil {
		r.PeakProcessRSSBytes = usage.Maxrss * 1024
	}
	return writeJSON(filepath.Join(output, "receipt.json"), r)
}

func scaleInput(count int) Input {
	raw := make([]byte, count*2)
	entries := make([]Entry, 0, count)
	for i := 0; i < count; i++ {
		raw[i*2] = 0x90
		raw[i*2+1] = 0xc3
		entries = append(entries, Entry{RVA: uint64(0x1000 + i*2), Kind: "scale-entry", Source: "authored NOP RET pair"})
	}
	return Input{ImageID: fmt.Sprintf("rec1-scale-%d", count), Architecture: "x86_64", Mode: "long64", BaseRVA: 0x1000, Bytes: raw, Entries: entries, AnnotationDigest: "scale-contract-v1"}
}

func measureScale(count int) (scaleRecord, error) {
	r, elapsed, allocation, err := measuredRecover(scaleInput(count))
	if err != nil {
		return scaleRecord{}, err
	}
	if len(r.Instructions) != 2*count || len(r.Blocks) != count || len(r.Edges) != 2*count || len(r.Conflicts) != 0 || r.LocalValidity != "valid" || r.Coverage != "closed-static" {
		return scaleRecord{}, fmt.Errorf("scale structure differs at %d regions", count)
	}
	raw, err := json.Marshal(r)
	if err != nil {
		return scaleRecord{}, err
	}
	// Each unique instruction is decoded once within a run. The engine retains
	// its attempt count so this claim is checked, not inferred from output size.
	return scaleRecord{Blocks: len(r.Blocks), Instructions: len(r.Instructions), Edges: len(r.Edges), Unresolved: r.UnresolvedDestinations, DuplicateDecodeWork: r.DecodeAttempts - len(r.Instructions), EvidenceBytes: len(raw), RecoveryNanoseconds: elapsed, AllocationBytes: allocation}, nil
}

func historicalManifest(root string, r receipt) (fixtureManifest, error) {
	selectedManifest, selectedFixtureSchema, selectedBuildSchema := manifestPath, fixtureSchema, buildSchema
	switch r.Schema {
	case historicalCaptureSchema:
		selectedManifest, selectedFixtureSchema, selectedBuildSchema = historicalManifestPath, historicalFixtureSchema, historicalBuildSchema
	case captureSchema:
	default:
		return fixtureManifest{}, fmt.Errorf("unsupported historical capture schema %q", r.Schema)
	}
	if r.Build.Schema != selectedBuildSchema || r.Build.Development || r.Build.GoVersion != requiredGo || sourceDigest(r.Build.Sources) != r.Build.SourceDigest {
		return fixtureManifest{}, fmt.Errorf("unsupported, development, or inconsistent receipt")
	}
	if matched, _ := regexp.MatchString(`^[0-9a-f]{40}$`, r.Build.Revision); !matched {
		return fixtureManifest{}, fmt.Errorf("invalid producer revision")
	}
	listed, err := gitText(root, "ls-tree", "-r", "--name-only", r.Build.Revision, "--", "tools/go.mod", "tools/block-recovery", "tools/internal/research", selectedManifest)
	if err != nil {
		return fixtureManifest{}, err
	}
	wanted := map[string]bool{}
	for _, path := range strings.Split(listed, "\n") {
		if path == "tools/go.mod" || path == selectedManifest || strings.HasSuffix(path, ".go") {
			wanted[path] = true
		}
	}
	historicalRaw, err := exec.Command("git", "-C", root, "show", r.Build.Revision+":"+selectedManifest).Output()
	if err != nil {
		return fixtureManifest{}, err
	}
	historicalFixtures, err := parseManifest(historicalRaw)
	if err != nil {
		return fixtureManifest{}, err
	}
	if historicalFixtures.Schema != selectedFixtureSchema {
		return fixtureManifest{}, fmt.Errorf("capture and fixture schemas disagree")
	}
	for _, f := range historicalFixtures.Fixtures {
		if f.Specimen != nil {
			wanted[f.Specimen.Path] = true
		}
	}
	if len(wanted) != len(r.Build.Sources) {
		return fixtureManifest{}, fmt.Errorf("historical producer source inventory incomplete")
	}
	for path := range wanted {
		if _, ok := r.Build.Sources[path]; !ok {
			return fixtureManifest{}, fmt.Errorf("historical producer omits %s", path)
		}
	}
	if len(r.Build.ExecutableSHA256) != 64 || len(r.Build.GoToolSHA256) != 64 || len(r.ReferenceToolSHA256) != 64 || r.Host != "linux/amd64" || !strings.HasPrefix(r.ReferenceToolVersion, "GNU objdump (GNU Binutils for Debian) 2.44\n") {
		return fixtureManifest{}, fmt.Errorf("missing producer/reference identity")
	}
	flags := "-X main.producerDigest=" + r.Build.SourceDigest + " -X main.producerRevision=" + r.Build.Revision
	if len(r.Build.Command) != 9 || r.Build.Command[1] != "build" || r.Build.Command[2] != "-buildvcs=false" || r.Build.Command[3] != "-mod=readonly" || r.Build.Command[4] != "-ldflags" || r.Build.Command[5] != flags || r.Build.Command[6] != "-o" || r.Build.Command[8] != "." || r.Build.Stdout != "" || r.Build.Stderr != "" {
		return fixtureManifest{}, fmt.Errorf("historical producer build contract differs")
	}
	if r.BuildSettings["-ldflags"] != flags || r.BuildSettings["GOOS"] != "linux" || r.BuildSettings["GOARCH"] != "amd64" {
		return fixtureManifest{}, fmt.Errorf("producer build settings differ")
	}
	var manifest []byte
	for path, digest := range r.Build.Sources {
		if strings.Contains(path, ":") || filepath.IsAbs(path) || strings.HasPrefix(path, "../") {
			return fixtureManifest{}, fmt.Errorf("invalid source path")
		}
		raw, err := exec.Command("git", "-C", root, "show", r.Build.Revision+":"+path).Output()
		if err != nil {
			return fixtureManifest{}, fmt.Errorf("historical object unavailable: %s:%s", r.Build.Revision, path)
		}
		if shaBytes(raw) != digest {
			return fixtureManifest{}, fmt.Errorf("historical producer hash mismatch: %s", path)
		}
		if path == selectedManifest {
			manifest = raw
		}
	}
	if len(manifest) == 0 {
		return fixtureManifest{}, fmt.Errorf("missing historical fixture manifest")
	}
	m, err := parseManifest(manifest)
	if err != nil {
		return m, err
	}
	if r.Baseline != m.Baseline {
		return m, fmt.Errorf("baseline mismatch")
	}
	for _, f := range m.Fixtures {
		if f.Specimen != nil {
			raw, err := exec.Command("git", "-C", root, "show", r.Build.Revision+":"+f.Specimen.Path).Output()
			if err != nil {
				return m, err
			}
			if err := checkSpecimen(m, f, raw); err != nil {
				return m, err
			}
		}
	}
	if _, err := gitText(root, "merge-base", "--is-ancestor", r.Baseline, r.Build.Revision); err != nil {
		return m, fmt.Errorf("baseline ancestry unavailable or false: %w", err)
	}
	return m, nil
}

func verify(root, output string, reproduce bool) error {
	raw, err := os.ReadFile(filepath.Join(output, "receipt.json"))
	if err != nil {
		return err
	}
	var r receipt
	if err := strictJSON(raw, &r); err != nil {
		return err
	}
	manifest, err := historicalManifest(root, r)
	if err != nil {
		return err
	}
	if reproduce {
		if r.Schema != captureSchema {
			return fmt.Errorf("superseded historical capture cannot satisfy current applicability; use -verify for historical validation")
		}
		current, err := currentSources(root)
		if err != nil || !reflect.DeepEqual(current, r.Build.Sources) {
			return fmt.Errorf("current applicability differs from historical producer; historical -verify remains available")
		}
	}
	expectedCount := 0
	for _, f := range manifest.Fixtures {
		expectedCount += len(f.Cases)
	}
	if len(r.Cases) != expectedCount {
		return fmt.Errorf("case receipt count %d != %d", len(r.Cases), expectedCount)
	}
	index := 0
	for _, f := range manifest.Fixtures {
		var first Report
		for ci, c := range f.Cases {
			record := r.Cases[index]
			index++
			if record.Fixture != f.ID || record.Case != c.Name || record.RecoveryNanoseconds <= 0 {
				return fmt.Errorf("case identity or measurement missing")
			}
			input := fixtureInput(manifest, f, c)
			data, err := retainedBytes(output, record.Input)
			if err != nil {
				return err
			}
			if !reflect.DeepEqual(data, input.Bytes) {
				return fmt.Errorf("retained input differs from historical fixture")
			}
			data, err = retainedBytes(output, record.Report)
			if err != nil {
				return err
			}
			var report Report
			if err := strictJSON(data, &report); err != nil {
				return err
			}
			if err := checkReportIntegrityVersion(input, report, manifest.Schema); err != nil {
				return fmt.Errorf("%s/%s: %w", f.ID, c.Name, err)
			}
			if err := checkExpected(manifest, c, report); err != nil {
				return fmt.Errorf("%s/%s: %w", f.ID, c.Name, err)
			}
			if ci == 0 {
				first = report
			}
			if err := checkIdentityRelation(first, report, c.IdentityRelation); err != nil {
				return err
			}
			if len(record.References) != len(c.Expected.Instructions) {
				return fmt.Errorf("missing independent instruction references")
			}
			for i, reference := range record.References {
				want := c.Expected.Instructions[i]
				if reference.Offset != want.Offset {
					return fmt.Errorf("reference order/identity differs")
				}
				expectedCommand := []string{r.ReferenceToolPath, "-D", "-b", "binary", "-m", "i386:x86-64", "-M", "intel", "--insn-width=16", "--disassemble-zeroes", fmt.Sprintf("--adjust-vma=%d", input.BaseRVA), fmt.Sprintf("--start-address=%d", input.BaseRVA+want.Offset), fmt.Sprintf("--stop-address=%d", input.BaseRVA+want.Offset+want.Size), record.Input.Path}
				if !reflect.DeepEqual(reference.Command, expectedCommand) {
					return fmt.Errorf("reference command differs from instruction contract")
				}
				data, err := retainedBytes(output, reference.Output)
				if err != nil {
					return err
				}
				if err := checkReference(data, input.Bytes, input.BaseRVA, want, c.Expected.Edges); err != nil {
					return err
				}
			}
			if reproduce {
				fresh, err := Recover(input)
				if err != nil {
					return err
				}
				if !reflect.DeepEqual(fresh, report) {
					return fmt.Errorf("current engine differs from retained %s/%s", f.ID, c.Name)
				}
			}
		}
	}
	if len(r.Scale) != 3 {
		return fmt.Errorf("missing scale samples")
	}
	for i, count := range []int{16, 128, 512} {
		s := r.Scale[i]
		if s.Blocks != count || s.Instructions != 2*count || s.Edges != 2*count || s.Unresolved != 0 || s.DuplicateDecodeWork != 0 || s.EvidenceBytes <= 0 || s.RecoveryNanoseconds <= 0 {
			return fmt.Errorf("scale accounting mismatch")
		}
	}
	return nil
}
