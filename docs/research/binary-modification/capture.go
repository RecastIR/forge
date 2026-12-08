// PATCH.0 bounded research runner. No Forge production package imports this.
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
	"sort"
	"strings"
	"time"
)

var producerFiles = []string{"capture.go", "contract.json", "experiments_test.go", "fixture.go", "fixtures/native-probe.c", "models.go", "verify.go"}

type Contract struct {
	Version           string   `json:"version"`
	Baseline          string   `json:"baseline"`
	Scope             string   `json:"scope"`
	Experiments       []string `json:"experiments"`
	Targets           []string `json:"target_cases"`
	Substitutions     []string `json:"substitution_cases"`
	Coherence         []string `json:"coherence_cases"`
	Composition       []string `json:"composition_cases"`
	Commands          []string `json:"commands"`
	Blocked           []string `json:"blocked_lanes"`
	OriginalReturn    uint32   `json:"original_return"`
	DerivedReturn     uint32   `json:"derived_return"`
	Argument          uint64   `json:"argument"`
	OriginalAddend    uint64   `json:"original_addend"`
	ReplacementAddend uint64   `json:"replacement_addend"`
	PreservedRBX      uint64   `json:"preserved_rbx"`
	PreservedFlags    uint64   `json:"preserved_flags"`
	PreservedRSP      uint64   `json:"preserved_rsp"`
	MemoryGuard       uint64   `json:"memory_guard"`
}

type Identity struct {
	Size   int64  `json:"size"`
	SHA256 string `json:"sha256"`
}

type Command struct {
	Name      string   `json:"name"`
	Arguments []string `json:"argv"`
	Tool      Identity `json:"tool_identity"`
	Outcome   string   `json:"outcome"`
	Exit      int      `json:"exit_status"`
	Stdout    string   `json:"stdout"`
	Stderr    string   `json:"stderr"`
}

type BlockedLane struct {
	ID             string `json:"id"`
	Classification string `json:"classification"`
	Reason         string `json:"reason"`
}

type Change struct {
	Offset int  `json:"file_offset"`
	Before byte `json:"before"`
	After  byte `json:"after"`
}

type StaticObservation struct {
	OriginalSHA      string            `json:"original_sha256"`
	OriginalAfterSHA string            `json:"original_after_sha256"`
	DerivedSHA       string            `json:"derived_sha256"`
	Transformation   string            `json:"transformation_sha256"`
	Expected         string            `json:"expected_original_bytes"`
	Changes          []Change          `json:"changes"`
	Original         ImageFacts        `json:"original_structure"`
	Derived          ImageFacts        `json:"derived_structure"`
	Rejections       []StaticRejection `json:"rejection_controls"`
}

type StaticRejection struct {
	Case             string `json:"case"`
	Input            string `json:"input"`
	InputSHA         string `json:"input_sha256"`
	RequiredSHA      string `json:"required_sha256"`
	Expected         byte   `json:"expected_byte"`
	Outcome          string `json:"outcome"`
	Published        bool   `json:"derived_published"`
	OriginalAfterSHA string `json:"original_after_sha256"`
}

type Observations struct {
	Static      StaticObservation        `json:"E1"`
	Targets     []TargetResult           `json:"E2"`
	Coherence   []CoherenceObservation   `json:"E4"`
	Composition []CompositionObservation `json:"E5"`
}

type Receipt struct {
	Version        string              `json:"version"`
	Baseline       string              `json:"baseline"`
	ProducerCommit string              `json:"producer_commit"`
	Timestamp      string              `json:"captured_utc"`
	Host           string              `json:"host"`
	Invocation     []string            `json:"invocation"`
	Contract       Identity            `json:"contract"`
	Producer       map[string]Identity `json:"producer_files"`
	Artifacts      map[string]Identity `json:"artifacts"`
	Commands       []Command           `json:"commands"`
	Blocked        []BlockedLane       `json:"blocked_lanes"`
}

func digest(data []byte) string {
	value := sha256.Sum256(data)
	return hex.EncodeToString(value[:])
}

func identity(data []byte) Identity {
	return Identity{Size: int64(len(data)), SHA256: digest(data)}
}

func writeFile(path string, data []byte) error {
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return err
	}
	return os.WriteFile(path, data, 0o644)
}

func writeJSON(path string, value any) error {
	data, err := json.MarshalIndent(value, "", "  ")
	if err != nil {
		return err
	}
	return writeFile(path, append(data, '\n'))
}

func loadContract(source string) (Contract, []byte, error) {
	data, err := os.ReadFile(filepath.Join(source, "contract.json"))
	var contract Contract
	if err == nil {
		err = decodeStrict(data, &contract)
	}
	return contract, data, err
}

func captureCommand(out, name string, arguments ...string) Command {
	command := Command{Name: name, Arguments: arguments, Exit: -1, Stdout: name + ".stdout", Stderr: name + ".stderr"}
	resolved, err := exec.LookPath(arguments[0])
	if err != nil {
		command.Outcome = "unavailable"
		_ = writeFile(filepath.Join(out, command.Stdout), nil)
		_ = writeFile(filepath.Join(out, command.Stderr), []byte(err.Error()+"\n"))
		return command
	}
	if content, err := os.ReadFile(resolved); err == nil {
		command.Tool = identity(content)
	}
	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()
	process := exec.CommandContext(ctx, resolved, arguments[1:]...)
	var stdout, stderr bytes.Buffer
	process.Stdout, process.Stderr = &stdout, &stderr
	err = process.Run()
	command.Outcome, command.Exit = "completed", 0
	if err != nil {
		command.Outcome, command.Exit = "failed", -1
		var exitError *exec.ExitError
		if errors.As(err, &exitError) {
			command.Exit = exitError.ExitCode()
		}
		if ctx.Err() != nil {
			command.Outcome = "timeout"
		}
		stderr.WriteString("\nrunner: " + err.Error() + "\n")
	}
	if err := writeFile(filepath.Join(out, command.Stdout), stdout.Bytes()); err != nil {
		command.Outcome = "retention-failed"
	}
	if err := writeFile(filepath.Join(out, command.Stderr), stderr.Bytes()); err != nil {
		command.Outcome = "retention-failed"
	}
	return command
}

func capture(source, output, goTool string) error {
	if runtime.GOOS != "linux" || runtime.GOARCH != "amd64" {
		return fmt.Errorf("this capture contract is limited to Linux x86_64; other hosts need separately reviewed evidence profiles")
	}
	source, _ = filepath.Abs(source)
	output, _ = filepath.Abs(output)
	contract, contractBytes, err := loadContract(source)
	if err != nil {
		return err
	}
	if err := os.Mkdir(output, 0o755); err != nil {
		return fmt.Errorf("capture requires a fresh output directory: %w", err)
	}
	commitBytes, err := exec.Command("git", "-C", source, "rev-parse", "HEAD").Output()
	if err != nil {
		return fmt.Errorf("record producer commit: %w", err)
	}
	receipt := Receipt{Version: contract.Version, Baseline: contract.Baseline, ProducerCommit: strings.TrimSpace(string(commitBytes)), Timestamp: time.Now().UTC().Format(time.RFC3339), Host: runtime.GOOS + "/" + runtime.GOARCH, Invocation: os.Args, Contract: identity(contractBytes), Producer: map[string]Identity{}, Artifacts: map[string]Identity{}, Commands: []Command{}, Blocked: []BlockedLane{}}
	for _, name := range producerFiles {
		content, err := os.ReadFile(filepath.Join(source, name))
		if err != nil {
			return err
		}
		committed, err := exec.Command("git", "-C", source, "show", receipt.ProducerCommit+":docs/research/binary-modification/"+name).Output()
		if err != nil || !bytes.Equal(content, committed) {
			return fmt.Errorf("producer file must match committed HEAD before capture: %s", name)
		}
		receipt.Producer[name] = identity(content)
		if err := writeFile(filepath.Join(output, "producer", name), content); err != nil {
			return err
		}
	}
	if err := writeJSON(filepath.Join(output, "receipt.json"), receipt); err != nil {
		return err
	}
	original := fixture()
	images, targets := targetExperiments(original)
	derived, transformOutcome := transformConstant(original, digest(original), 40)
	if transformOutcome != "transformed" {
		return fmt.Errorf("positive fixture transformation failed: %s", transformOutcome)
	}
	images["derived.exe"] = derived
	for name, content := range images {
		if err := writeFile(filepath.Join(output, name), content); err != nil {
			return err
		}
	}
	originalFacts, err := inspectImage(original)
	if err != nil {
		return err
	}
	derivedFacts, err := inspectImage(derived)
	if err != nil {
		return err
	}
	transformation := []byte("PATCH.0 synthetic constant replacement; image SHA-256=" + digest(original) + "; file offset=513; expected=28; replacement=2a\n")
	if err := writeFile(filepath.Join(output, "transformation.txt"), transformation); err != nil {
		return err
	}
	observations := Observations{Static: StaticObservation{OriginalSHA: digest(original), OriginalAfterSHA: digest(original), DerivedSHA: digest(derived), Transformation: digest(transformation), Expected: "28", Changes: []Change{{textOffset + 1, 40, 42}}, Original: originalFacts, Derived: derivedFacts}, Targets: targets, Coherence: coherenceExperiments(original), Composition: compositionExperiments(original)}
	for _, control := range []struct {
		name, image string
		expected    byte
	}{{"wrong-version", "wrong-version.exe", 40}, {"unexpected-original-byte", "original.exe", 41}} {
		input := images[control.image]
		before := digest(input)
		output, outcome := transformConstant(input, digest(original), control.expected)
		observations.Static.Rejections = append(observations.Static.Rejections, StaticRejection{Case: control.name, Input: control.image, InputSHA: before, RequiredSHA: digest(original), Expected: control.expected, Outcome: outcome, Published: output != nil, OriginalAfterSHA: digest(input)})
	}
	if err := writeJSON(filepath.Join(output, "observations.json"), observations); err != nil {
		return err
	}
	prerequisites := map[string]string{}
	for _, tool := range []string{"forge", "llvm-config", "clang", "xcrun", "wine", "wine64"} {
		path, err := exec.LookPath(tool)
		if err == nil {
			prerequisites[tool] = path
		} else {
			prerequisites[tool] = "not-found-in-PATH"
		}
	}
	if err := writeJSON(filepath.Join(output, "prerequisites.json"), prerequisites); err != nil {
		return err
	}
	commands := [][]string{
		{"platform", "uname", "-sm"},
		{"go-version", goTool, "version"},
		{"gcc-version", "gcc", "--version"},
		{"objdump-version", "objdump", "--version"},
		{"objdump-original", "objdump", "-x", "-d", filepath.Join(output, "original.exe")},
		{"objdump-derived", "objdump", "-x", "-d", filepath.Join(output, "derived.exe")},
		{"native-build", "gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-pedantic", filepath.Join(output, "producer", "fixtures", "native-probe.c"), "-o", filepath.Join(output, "native-probe")},
		{"native-execute", filepath.Join(output, "native-probe")},
	}
	for _, argv := range commands {
		receipt.Commands = append(receipt.Commands, captureCommand(output, argv[0], argv[1:]...))
		if err := writeJSON(filepath.Join(output, "receipt.json"), receipt); err != nil {
			return err
		}
	}
	originalAfter, err := os.ReadFile(filepath.Join(output, "original.exe"))
	if err != nil {
		return err
	}
	observations.Static.OriginalAfterSHA = digest(originalAfter)
	if err := writeJSON(filepath.Join(output, "observations.json"), observations); err != nil {
		return err
	}
	for _, id := range contract.Blocked {
		reason := "No Windows execution environment in this Linux capture; no Windows reference was run."
		if strings.HasPrefix(id, "forge-") {
			reason = "Forge executable and LLVM development/build tools absent in the capture environment; PE inspect/lift integration was not run. GNU objdump and debug/pe do not substitute for Forge admission."
		} else if strings.HasPrefix(id, "darwin-") {
			reason = "Linux x86_64 capture cannot execute macOS ARM64 artifacts; Forge native output and native runner unavailable."
		}
		receipt.Blocked = append(receipt.Blocked, BlockedLane{ID: id, Classification: "unavailable-not-executed", Reason: reason})
	}
	// Keep the actually executed native binary. It is original synthetic code,
	// small, and its exact identity is part of the execution chain.
	entries, err := os.ReadDir(output)
	if err != nil {
		return err
	}
	for _, entry := range entries {
		if entry.IsDir() || entry.Name() == "receipt.json" {
			continue
		}
		content, err := os.ReadFile(filepath.Join(output, entry.Name()))
		if err != nil {
			return err
		}
		receipt.Artifacts[entry.Name()] = identity(content)
	}
	if err := writeJSON(filepath.Join(output, "receipt.json"), receipt); err != nil {
		return err
	}
	return verify(source, output)
}

func main() {
	if len(os.Args) < 2 {
		fmt.Fprintln(os.Stderr, "usage: go run . verify -out DIRECTORY [-source DIRECTORY] [-history REPOSITORY] [-applicability REVISION] [-report FILE]")
		os.Exit(2)
	}
	flags := flag.NewFlagSet(os.Args[1], flag.ExitOnError)
	source := flags.String("source", ".", "current verifier source directory; never a historical authority")
	out := flags.String("out", "", "retained historical capture directory")
	goTool := flags.String("go", "go", "Go executable for version provenance")
	history := flags.String("history", "", "local Git history repository (default: source repository)")
	applicability := flags.String("applicability", "HEAD", "revision for separate source applicability comparison")
	report := flags.String("report", "", "write a separate subsequent offline validation JSON record")
	_ = flags.Parse(os.Args[2:])
	if *out == "" {
		fmt.Fprintln(os.Stderr, "-out is required")
		os.Exit(2)
	}
	var err error
	var validation *HistoricalValidation
	switch os.Args[1] {
	case "capture":
		// The selected v1 contract describes an immutable historical execution.
		// Its original capture implementation remains available at the producer
		// revision; the strengthened replay must not fabricate a replacement.
		_ = goTool
		err = fmt.Errorf("historical-v1 is replay only; a new capture requires a separately reviewed producer and replay profile")
	case "verify":
		validation, err = verifyHistorical(HistoricalOptions{Source: *source, Output: *out, History: *history, ApplicabilityRevision: *applicability})
		if err == nil && *report != "" {
			err = writeHistoricalValidation(*report, *out, validation)
		}
	default:
		err = fmt.Errorf("unknown command %q", os.Args[1])
	}
	if err != nil {
		classification := "invalid"
		if isIncomplete(err) {
			classification = "incomplete"
		}
		fmt.Fprintf(os.Stderr, "PATCH.0a historical evidence %s: %v\n", classification, err)
		os.Exit(evidenceExitCode(err))
	}
	fmt.Printf("PATCH.0a historical evidence valid (%s); revision applicability=%s; working-tree applicability=%s; all five integration/reference lanes remain unavailable.\n", validation.Version, validation.Applicability.Status, validation.WorkingTreeApplicability.Status)
}

func sortedKeys[V any](values map[string]V) []string {
	keys := make([]string, 0, len(values))
	for key := range values {
		keys = append(keys, key)
	}
	sort.Strings(keys)
	return keys
}
