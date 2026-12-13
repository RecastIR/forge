//go:build darwin || linux

package main

import (
	"bytes"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"regexp"
	"strings"

	"github.com/RecastIR/forge/tools/internal/research"
)

// These are the reviewed, immutable observer inputs, including support.ll's
// exit-bit assertions. A changed fixture needs an explicit contract review; a
// producer cannot authorize a different observer by recomputing its hashes.
var nativeFixtureDigests = map[string]string{
	"support.ll":               "596e790eb5d73746570107934f2c1436df55496faa433ae118fe69951f36c023",
	"unit-a.ll":                "301d9450bdcc43b6c46f56608514671c4c86415ffc8e2e45aaee4b7b15297ddd",
	"unit-b.ll":                "f4bd4f82286313401bfca01eae42f6fe414f0f4e99a16bf1f097d91d6922952e",
	"incompatible-musttail.ll": "23cd51514ac1a607e7b7439656e329926ac62f458a270a5b855b164c052f6d0a",
}

type qualificationObservation struct {
	Obligation     string   `json:"obligation"`
	Configurations []string `json:"configurations"`
	Status         string   `json:"status"`
	Evidence       []string `json:"evidence,omitempty"`
	Limitation     string   `json:"limitation"`
}

type validationResult struct {
	Schema          string                     `json:"schema"`
	Receipt         string                     `json:"receipt"`
	Status          string                     `json:"status"`
	NativeQualified bool                       `json:"native_qualified"`
	Obligations     []qualificationObservation `json:"obligations"`
	Limitations     []string                   `json:"limitations"`
}

func newValidationResult(path string) validationResult {
	result := validationResult{
		Schema: "forge-build1-native-validation-v1", Receipt: path, Status: "not_run",
		Limitations: []string{
			"Retained process records establish internal consistency, not a cryptographically attested execution; coordinated replacement of all trusted inputs and host records is outside this verifier's assurance.",
			"Only native LLVM/ARM64 Mach-O mechanisms are qualified. Forge guest semantics, production ABI, guest state and integration remain unqualified.",
		},
	}
	for number := 1; number <= 7; number++ {
		result.Obligations = append(result.Obligations, qualificationObservation{
			Obligation: fmt.Sprintf("BUILD1-NATIVE-%d", number), Configurations: []string{"O0", "O2"},
			Status: "not_run", Limitation: "Requires both complete native configurations and applicable controls; no guest semantic claim.",
		})
	}
	return result
}

// verifyCapture reconstructs outcomes from retained inputs, artifacts and raw
// command records. A valid blocked/failed capture returns no error but is never
// NativeQualified. Contradictory evidence is an error even when its hashes agree.
func verifyCapture(root, captureDir string) (validationResult, error) {
	path := filepath.Join(captureDir, "receipt.json")
	result := newValidationResult(path)
	raw, err := os.ReadFile(path)
	if err != nil {
		return result, err
	}
	if err := rejectDuplicateJSONKeys(raw); err != nil {
		return result, err
	}
	var header struct {
		Schema string `json:"schema"`
	}
	if err := json.Unmarshal(raw, &header); err != nil {
		return result, err
	}
	if header.Schema != receiptSchema {
		return verifyHistoricalCapture(captureDir, raw, result)
	}
	var report receipt
	if err := decodeCurrent(raw, &report); err != nil {
		return result, err
	}
	if report.Configuration["command_timeout_seconds"] != "20" || report.Configuration["retirement_budget_ms"] != "1000" {
		return result, fmt.Errorf("unexpected execution budgets")
	}
	if err := validateInventory(report); err != nil {
		return result, err
	}
	if err := validateInputSnapshots(captureDir, report); err != nil {
		return result, err
	}
	if report.Provenance != nil {
		if err := validateProducer(root, captureDir, report.Provenance, report.Inputs); err != nil {
			return result, fmt.Errorf("producer provenance: %w", err)
		}
	}
	commands, err := validateCommandRecords(captureDir, report)
	if err != nil {
		return result, err
	}
	if report.Provenance != nil {
		p := report.Provenance
		tool := report.Tools["orchestrator"]
		revision, ok := commands["repository-revision"]
		if !ok || !revision.Passed || tool.SHA256 != p.Executable.SHA256 || tool.Size != p.Executable.Size || tool.Version != goVersion ||
			p.BuildSettings["GOOS"] != report.Host["system"] || p.BuildSettings["GOARCH"] != report.Host["machine"] || report.Host["go"] != goVersion {
			return result, fmt.Errorf("capture does not match its executing producer")
		}
		data, err := readRetained(captureDir, revision.Stdout)
		if err != nil || strings.TrimSpace(string(data)) != p.Revision {
			return result, fmt.Errorf("running checkout differs from producer revision")
		}
	}
	if err := validateRetainedFiles(captureDir, report); err != nil {
		return result, err
	}
	if err := validateCompletedExperiments(captureDir, report, commands); err != nil {
		return result, err
	}
	result.Status = report.Status
	if report.Status != "passed" {
		for index := range result.Obligations {
			result.Obligations[index].Status = "unqualified"
		}
		return result, nil
	}
	if err := validateNativeEnvironment(captureDir, report, commands); err != nil {
		return result, err
	}
	if report.Provenance == nil {
		return result, fmt.Errorf("native success has no build-to-execution provenance")
	}
	for _, check := range report.Checks {
		if !check.Passed {
			return result, fmt.Errorf("native success contradicts failed check %s", check.Name)
		}
	}
	result.NativeQualified = true
	for index := range result.Obligations {
		result.Obligations[index].Status = "qualified"
		result.Obligations[index].Evidence = []string{"O0-positive", "O2-positive", "actual-object-inspection", "bound-link-and-execution"}
	}
	result.Obligations[2].Evidence = append(result.Obligations[2].Evidence, "incompatible-musttail")
	result.Obligations[3].Evidence = append(result.Obligations[3].Evidence, "O0-duplicate-support", "O2-duplicate-support")
	result.Obligations[5].Evidence = append(result.Obligations[5].Evidence, "O0-missing-unit", "O2-missing-unit")
	return result, nil
}

func requiredExperiments() map[string]string {
	return map[string]string{
		"preconditions": "", "incompatible-musttail": "",
		"O0-positive": "O0", "O0-missing-unit": "O0", "O0-duplicate-support": "O0",
		"O2-positive": "O2", "O2-missing-unit": "O2", "O2-duplicate-support": "O2",
	}
}

func lifecycleState(value string) bool {
	switch value {
	case "not_run", "blocked", "running", "passed", "failed", "interrupted":
		return true
	}
	return false
}

func validateInventory(report receipt) error {
	if report.GuestSemanticsQualified || !lifecycleState(report.Status) {
		return fmt.Errorf("unsupported qualification scope or overall lifecycle state %q", report.Status)
	}
	expected := requiredExperiments()
	experiments := map[string]experiment{}
	for _, item := range report.Experiments {
		level, exists := expected[item.ID]
		if _, duplicate := experiments[item.ID]; duplicate || !exists || level != item.Optimization || !lifecycleState(item.Status) {
			return fmt.Errorf("duplicate, unknown or inconsistent experiment %q", item.ID)
		}
		if item.Status != "passed" && item.Status != "running" && len(item.Reasons) == 0 && report.Status != "running" && report.Status != "not_run" {
			return fmt.Errorf("experiment %s omits its non-success reason", item.ID)
		}
		experiments[item.ID] = item
	}
	if len(experiments) != len(expected) {
		return fmt.Errorf("experiment inventory is incomplete: got %d, require %d", len(experiments), len(expected))
	}
	configurations := map[string]configuration{}
	for _, item := range report.Configurations {
		if _, duplicate := configurations[item.Optimization]; duplicate || (item.Optimization != "O0" && item.Optimization != "O2") || !lifecycleState(item.Status) {
			return fmt.Errorf("duplicate, unknown or inconsistent configuration %q", item.Optimization)
		}
		configurations[item.Optimization] = item
		allPassed := true
		for id, level := range expected {
			if level == item.Optimization && experiments[id].Status != "passed" {
				allPassed = false
			}
		}
		if (item.Status == "passed") != allPassed {
			return fmt.Errorf("configuration %s outcome contradicts required experiments", item.Optimization)
		}
	}
	if len(configurations) != 2 {
		return fmt.Errorf("both O0 and O2 configurations must remain explicit")
	}
	allPassed := true
	for _, item := range experiments {
		allPassed = allPassed && item.Status == "passed"
		if item.Status == "passed" && item.ID != "preconditions" && experiments["preconditions"].Status != "passed" {
			return fmt.Errorf("experiment %s passed without completed preconditions", item.ID)
		}
		if strings.HasSuffix(item.ID, "-missing-unit") || strings.HasSuffix(item.ID, "-duplicate-support") {
			if item.Status != "not_run" && item.Status != "blocked" && experiments[item.Optimization+"-positive"].Status != "passed" {
				return fmt.Errorf("negative experiment %s ran before its positive control", item.ID)
			}
		}
	}
	if report.Status == "passed" && !allPassed {
		return fmt.Errorf("overall success contradicts incomplete experiment inventory")
	}
	if report.Status == "passed" && (report.Error != "" || len(report.Reasons) != 0) {
		return fmt.Errorf("overall success contains failure reasons")
	}
	return nil
}

func retainedPath(directory, relative string) (string, error) {
	if relative == "" || filepath.IsAbs(relative) || filepath.ToSlash(filepath.Clean(relative)) != relative || relative == ".." || strings.HasPrefix(relative, "../") {
		return "", fmt.Errorf("unsafe retained artifact path %q", relative)
	}
	path := filepath.Join(directory, filepath.FromSlash(relative))
	current := directory
	for _, part := range strings.Split(relative, "/") {
		current = filepath.Join(current, part)
		info, err := os.Lstat(current)
		if err != nil {
			return "", err
		}
		if info.Mode()&os.ModeSymlink != 0 {
			return "", fmt.Errorf("retained artifact has a symlink component: %s", relative)
		}
	}
	return path, nil
}

func readRetained(directory string, item artifact) ([]byte, error) {
	path, err := retainedPath(directory, item.Path)
	if err != nil {
		return nil, err
	}
	info, err := os.Stat(path)
	if err != nil || !info.Mode().IsRegular() || info.Size() != item.Size {
		return nil, fmt.Errorf("artifact %s is absent, nonregular or has a different length: %v", item.Path, err)
	}
	raw, err := os.ReadFile(path)
	if err != nil {
		return nil, err
	}
	digest := sha256.Sum256(raw)
	if hex.EncodeToString(digest[:]) != item.SHA256 {
		return nil, fmt.Errorf("artifact digest mismatch: %s", item.Path)
	}
	return raw, nil
}

func validateRetainedFiles(directory string, report receipt) error {
	for relative, expected := range report.RetainedFiles {
		path, err := retainedPath(directory, relative)
		if err != nil {
			return err
		}
		actual, err := research.FileSHA256(path)
		if err != nil || actual != expected {
			return fmt.Errorf("retained file identity mismatch: %s: %v", relative, err)
		}
	}
	if report.Status != "passed" {
		return nil
	}
	return filepath.WalkDir(directory, func(path string, entry os.DirEntry, walkErr error) error {
		if walkErr != nil || entry.IsDir() || path == filepath.Join(directory, "receipt.json") {
			return walkErr
		}
		relative, err := filepath.Rel(directory, path)
		if err != nil {
			return err
		}
		if _, exists := report.RetainedFiles[filepath.ToSlash(relative)]; !exists {
			return fmt.Errorf("successful capture omits retained artifact %s", relative)
		}
		return nil
	})
}

func validateInputSnapshots(directory string, report receipt) error {
	for relative, expected := range report.Inputs {
		path, err := retainedPath(directory, "inputs/"+relative)
		if err != nil {
			return err
		}
		actual, err := research.FileSHA256(path)
		if err != nil || actual != expected {
			return fmt.Errorf("input snapshot identity mismatch: %s: %v", relative, err)
		}
	}
	for name, expected := range nativeFixtureDigests {
		if report.Inputs["docs/research/compilation-units/"+name] != expected {
			return fmt.Errorf("unreviewed or missing fixture observer %s", name)
		}
	}
	return nil
}

func commandRejection(label string) string {
	switch {
	case label == "incompatible-musttail":
		return `cannot guarantee tail call.*mismatched.*param`
	case strings.HasSuffix(label, "-missing-unit"):
		return `undefined symbols?.*build1_direct_b`
	case strings.HasSuffix(label, "-duplicate-support"):
		return `duplicate symbol.*build1_image_cell`
	}
	return ""
}

func processOutcome(row command, stderr []byte) bool {
	clean, err := replayOwnership(row)
	if err != nil || !clean || row.Streams != "retained" || row.StreamError != "" || row.ReturnCode == nil || row.TimedOut || row.ValidationError != "" {
		return false
	}
	rejection := commandRejection(row.Label)
	if rejection == "" {
		return *row.ReturnCode == 0 && row.Error == ""
	}
	if *row.ReturnCode <= 0 || *row.ReturnCode > 125 {
		return false
	}
	if row.Error != fmt.Sprintf("exit status %d", *row.ReturnCode) {
		return false
	}
	crash := regexp.MustCompile(`(?i)(PLEASE submit a bug report|Stack dump:|Segmentation fault|Abort trap|LLVM ERROR:|unable to execute command|failed due to signal)`)
	return !crash.Match(stderr) && regexp.MustCompile("(?is)"+rejection).Match(stderr)
}

func validateCommandRecords(directory string, report receipt) (map[string]command, error) {
	rows := map[string]command{}
	experiments := map[string]experiment{}
	for _, item := range report.Experiments {
		experiments[item.ID] = item
	}
	known := map[string]artifact{}
	for path, hash := range report.Inputs {
		retained := "inputs/" + path
		info, err := os.Stat(filepath.Join(directory, filepath.FromSlash(retained)))
		if err != nil {
			return nil, err
		}
		known[retained] = artifact{Path: retained, SHA256: hash, Size: info.Size()}
	}
	for index, row := range report.Commands {
		if _, exists := rows[row.Label]; exists || row.Label == "" {
			return nil, fmt.Errorf("duplicate or empty command label %q", row.Label)
		}
		experiment, exists := experiments[row.Experiment]
		if !exists || experiment.Status == "not_run" || experiment.Status == "blocked" && row.Experiment != "preconditions" {
			return nil, fmt.Errorf("command %s contradicts experiment lifecycle", row.Label)
		}
		if row.State != "running" && row.State != "interrupted" && row.State != "passed" && row.State != "failed" {
			return nil, fmt.Errorf("command %s has unsupported state %q", row.Label, row.State)
		}
		if len(row.Argv) == 0 || row.Directory == "" {
			return nil, fmt.Errorf("command %s has no execution identity", row.Label)
		}
		expectation := "exit zero"
		if rejection := commandRejection(row.Label); rejection != "" {
			expectation = rejection
		}
		if row.Expectation != expectation {
			return nil, fmt.Errorf("command %s changes the reviewed outcome contract", row.Label)
		}
		if _, err := replayOwnership(row); err != nil {
			return nil, err
		}
		if !row.Passed && (index != len(report.Commands)-1 || experiment.Status == "passed" || report.Status == "passed" || experiment.Status == "blocked") {
			return nil, fmt.Errorf("continued after unsuccessful command %s", row.Label)
		}
		if row.Streams != "retained" && len(report.RetainedFiles) != 0 {
			return nil, fmt.Errorf("unfinished output has a final inventory")
		}
		stderr, err := validateStreams(directory, row, report.RetainedFiles)
		if err != nil {
			return nil, err
		}
		if row.State == "running" {
			if row.Passed || row.Streams != "pending" || row.Owner.PID != 0 || report.Status != "running" {
				return nil, fmt.Errorf("contradictory running record")
			}
			rows[row.Label] = row
			continue
		}
		if !row.Passed && row.ValidationError == "" {
			return nil, fmt.Errorf("missing command failure reason")
		}
		passed := processOutcome(row, stderr)
		if row.Passed && !passed || row.State == "passed" && !row.Passed || row.Passed && row.State != "passed" {
			return nil, fmt.Errorf("command %s success contradicts raw process outcome", row.Label)
		}
		if !row.Passed && experiment.Status == "passed" {
			return nil, fmt.Errorf("experiment %s conceals failed command %s", experiment.ID, row.Label)
		}
		for _, input := range row.Inputs {
			if _, err := readRetained(directory, input); err != nil {
				return nil, err
			}
			previous, exists := known[input.Path]
			if !exists && strings.HasSuffix(input.Path, "/duplicate-support.o") {
				previous, exists = known[strings.TrimSuffix(input.Path, "duplicate-support.o")+"support.o"]
				previous.Path = input.Path
			}
			if !exists || previous != input {
				return nil, fmt.Errorf("command %s consumes unproduced or changed artifact %s", row.Label, input.Path)
			}
		}
		for _, output := range row.Outputs {
			if _, err := readRetained(directory, output); err != nil {
				return nil, err
			}
			if _, exists := known[output.Path]; exists {
				return nil, fmt.Errorf("command %s overwrites a previously bound artifact %s", row.Label, output.Path)
			}
			if row.Passed {
				known[output.Path] = output
			}
		}
		rows[row.Label] = row
	}
	return rows, nil
}

func verifyHistoricalCapture(directory string, raw []byte, result validationResult) (validationResult, error) {
	// Retained preflights are immutable records, not an alternate producer
	// contract. Pin their receipt bytes so edited final fields cannot promote
	// historical failure to success even with recomputed log inventories.
	digest := sha256.Sum256(raw)
	allowed := map[string]bool{
		"097fcecf12fbcbc7ac95ae2e40a0bf6b51816cab94b368f999f379fac7eaf7b5": true,
		"a22c89742c5ff4dfa59e04b7d68b3e3292f1ea7e22737060e98cc5fdfd28d4c3": true,
		"f33765d9f19977ed2fe3063f5d84c186eb7727449928e1e7583d1dd091e89455": true,
	}
	// Exact historical v3/v1 and v4/v2 receipt bytes bind the original
	// manifest, executable and streams. Read only the disposition and
	// inventory. Older traces cannot establish v5 terminal consistency.
	key := hex.EncodeToString(digest[:])
	switch key {
	case "8f440ea805d4360093cc9945ebb334a343193510de6161d03f9f395bd3b62e54",
		"e7af081a5e2bcbd5adfb48552563437ee458308ee27bce0e5d59bfd515d66604",
		"13da0b78bc99f4d22c754967c58230cb680160610460ad1292c951746193e27a",
		"fcf6b9798b75fd483c79de4d02e0ff64d0df5641e582614521c137eed85d9851",
		"d37b3a862e6909621d46c252defd622d6f6678908b27f6f9d74994938c23121e":
		var legacy struct {
			Schema        string            `json:"schema"`
			Status        string            `json:"status"`
			RetainedFiles map[string]string `json:"retained_files"`
		}
		if err := json.Unmarshal(raw, &legacy); err != nil {
			return result, err
		}
		if err := validateRetainedFiles(directory, receipt{Status: legacy.Status, RetainedFiles: legacy.RetainedFiles}); err != nil {
			return result, err
		}
		result.Status = legacy.Status
		result.Limitations = append(result.Limitations, "Pinned historical "+legacy.Schema+" evidence only. No v5 retirement qualification.")
		return result, nil
	}
	if !allowed[key] {
		return result, fmt.Errorf("unsupported or modified historical producer receipt; native v5 evidence is required")
	}
	var historical struct {
		Status        string            `json:"status"`
		RetainedFiles map[string]string `json:"retained_files"`
	}
	if err := json.Unmarshal(raw, &historical); err != nil {
		return result, err
	}
	if historical.Status != "blocked" {
		return result, fmt.Errorf("historical preflight did not remain blocked")
	}
	if err := validateRetainedFiles(directory, receipt{Status: "blocked", RetainedFiles: historical.RetainedFiles}); err != nil {
		return result, err
	}
	result.Status = "blocked"
	result.Limitations = append(result.Limitations, "Historical preflight only; no pinned Go or native experiment was qualified.")
	return result, nil
}

func rejectDuplicateJSONKeys(raw []byte) error {
	decoder := json.NewDecoder(bytes.NewReader(raw))
	var visit func() error
	visit = func() error {
		token, err := decoder.Token()
		if err != nil {
			return err
		}
		delimiter, nested := token.(json.Delim)
		if !nested {
			return nil
		}
		keys := map[string]bool{}
		for decoder.More() {
			if delimiter == '{' {
				token, err := decoder.Token()
				if err != nil {
					return err
				}
				key, ok := token.(string)
				if !ok || keys[key] {
					return fmt.Errorf("duplicate or invalid JSON key %q", key)
				}
				keys[key] = true
			}
			if err := visit(); err != nil {
				return err
			}
		}
		_, err = decoder.Token()
		return err
	}
	if err := visit(); err != nil {
		return err
	}
	if _, err := decoder.Token(); !errors.Is(err, io.EOF) {
		return fmt.Errorf("trailing JSON data: %v", err)
	}
	return nil
}
