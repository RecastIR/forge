package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"reflect"
	"runtime"
	"sort"
	"strings"
	"time"
)

// These choices belong to the current reviewed replay contract. No field in a
// receipt, current producer contract, or branch name selects their replacements.
const historicalReplayVersion = "PATCH.0a/historical-v1"
const historicalBaseline = "800a1d745473c676c4ab978b728bf84ac67e60b2"
const historicalProducer = "b6b73f563a9b8921a256526b09217b259a3f64ba"
const historicalCapture = "b95fd0b1277b5ac79233b6fa5bedec29e55f7d84"
const historicalCapturePath = "docs/research/binary-modification/evidence/linux-x86_64-v1"

var historicalProducerFiles = []string{"capture.go", "contract.json", "experiments_test.go", "fixture.go", "fixtures/native-probe.c", "models.go", "verify.go"}

type HistoricalOptions struct {
	Source                string
	Output                string
	History               string
	ApplicabilityRevision string
}

type HistoricalApplicability struct {
	Status           string   `json:"status"`
	Revision         string   `json:"revision"`
	ChangedPaths     []string `json:"changed_paths,omitempty"`
	Reason           string   `json:"reason,omitempty"`
	Scope            string   `json:"scope"`
	Observation      string   `json:"observation,omitempty"`
	RecordedRevision string   `json:"recorded_revision,omitempty"`
}

type historicalObject struct {
	GitBlob  string   `json:"git_blob"`
	Identity Identity `json:"identity"`
	Bytes    []byte   `json:"bytes,omitempty"`
}

type historicalAuthority struct {
	Status        string                      `json:"status"`
	Diagnostic    string                      `json:"diagnostic,omitempty"`
	Baseline      string                      `json:"baseline"`
	Producer      string                      `json:"producer"`
	Capture       string                      `json:"capture"`
	CaptureTree   string                      `json:"capture_tree"`
	Sources       map[string]historicalObject `json:"sources"`
	Receipt       historicalObject            `json:"receipt"`
	Native        historicalObject            `json:"native"`
	Applicability HistoricalApplicability     `json:"applicability"`
}

type HistoricalValidation struct {
	Version                  string                      `json:"version"`
	Kind                     string                      `json:"observation_kind"`
	ValidatedUTC             string                      `json:"validated_utc"`
	Integrity                string                      `json:"historical_integrity"`
	Baseline                 string                      `json:"research_baseline"`
	Producer                 string                      `json:"historical_producer"`
	Capture                  string                      `json:"historical_capture_revision"`
	CapturePath              string                      `json:"historical_capture_path"`
	CaptureTree              string                      `json:"historical_capture_tree"`
	Receipt                  historicalObject            `json:"historical_receipt"`
	ProducerObjects          map[string]historicalObject `json:"historical_producer_objects"`
	NativeGitBlob            string                      `json:"native_git_blob"`
	NativeArtifact           NativeArtifactFacts         `json:"native_artifact"`
	Configuration            []string                    `json:"configuration_checks"`
	Experiments              []string                    `json:"experiment_checks"`
	Applicability            HistoricalApplicability     `json:"current_revision_applicability"`
	WorkingTreeApplicability HistoricalApplicability     `json:"current_working_tree_applicability"`
	VerifierSourceRevision   string                      `json:"verifier_source_revision,omitempty"`
	VerifierSources          map[string]Identity         `json:"verifier_source_identities"`
	ReplayGo                 string                      `json:"replay_go_version"`
	Invocation               []string                    `json:"validation_invocation"`
	Limits                   []string                    `json:"limitations"`
}

func selectedHistoricalAuthority(options HistoricalOptions) (historicalAuthority, error) {
	var authority historicalAuthority
	request, err := json.Marshal(map[string]any{
		"history": options.History, "baseline": historicalBaseline,
		"producer": historicalProducer, "capture": historicalCapture,
		"sources": historicalProducerFiles, "applicability": options.ApplicabilityRevision,
	})
	if err != nil {
		return authority, err
	}
	command := exec.Command("python3", filepath.Join(options.Source, "historical_history.py"))
	command.Stdin = bytes.NewReader(request)
	command.Env = append(os.Environ(), "GIT_NO_LAZY_FETCH=1", "GIT_NO_REPLACE_OBJECTS=1", "PYTHONDONTWRITEBYTECODE=1")
	var stderr bytes.Buffer
	command.Stderr = &stderr
	raw, runError := command.Output()
	if len(raw) == 0 {
		return authority, incompletef("shared historical evidence adapter unavailable: %v: %s", runError, strings.TrimSpace(stderr.String()))
	}
	if err := decodeStrict(raw, &authority); err != nil {
		return authority, fmt.Errorf("invalid shared historical evidence result: %w", err)
	}
	switch authority.Status {
	case "incomplete":
		return authority, incompletef("%s", authority.Diagnostic)
	case "invalid":
		return authority, fmt.Errorf("%s", authority.Diagnostic)
	case "valid":
		if runError != nil || authority.Baseline != historicalBaseline || authority.Producer != historicalProducer || authority.Capture != historicalCapture || !reflect.DeepEqual(sortedKeys(authority.Sources), historicalProducerFiles) {
			return authority, fmt.Errorf("historical adapter did not establish the selected replay authority")
		}
	default:
		return authority, fmt.Errorf("unknown historical adapter outcome: %q", authority.Status)
	}
	return authority, nil
}

func historicalArtifactFiles(contract Contract) []string {
	names := []string{"ambiguous.exe", "derived.exe", "native-probe", "observations.json", "original.exe", "prerequisites.json", "rebased.exe", "transformation.txt", "wrong-version.exe"}
	for _, name := range contract.Commands {
		names = append(names, name+".stdout", name+".stderr")
	}
	sort.Strings(names)
	return names
}

func verify(source, output string) error {
	_, err := verifyHistorical(HistoricalOptions{Source: source, Output: output})
	return err
}

func verifyHistorical(options HistoricalOptions) (*HistoricalValidation, error) {
	if options.Source == "" {
		options.Source = "."
	}
	if options.History == "" {
		options.History = options.Source
	}
	if options.ApplicabilityRevision == "" {
		options.ApplicabilityRevision = "HEAD"
	}
	authority, err := selectedHistoricalAuthority(options)
	if err != nil {
		return nil, err
	}
	var contract Contract
	contractObject := authority.Sources["contract.json"]
	if err := decodeStrict(contractObject.Bytes, &contract); err != nil {
		return nil, fmt.Errorf("selected historical contract: %w", err)
	}
	if contract.Version != "PATCH.0/research-v1" || contract.Baseline != historicalBaseline {
		return nil, fmt.Errorf("selected historical contract contradicts replay version")
	}
	expectedFiles := historicalArtifactFiles(contract)
	if err := validateHistoricalInventory(options.Output, historicalProducerFiles, expectedFiles); err != nil {
		return nil, err
	}
	raw, err := os.ReadFile(filepath.Join(options.Output, "receipt.json"))
	if err != nil {
		return nil, incompletef("retained receipt unavailable: %v", err)
	}
	var receipt, reviewed Receipt
	if err := decodeStrict(raw, &receipt); err != nil {
		return nil, fmt.Errorf("retained receipt: %w", err)
	}
	if err := decodeStrict(authority.Receipt.Bytes, &reviewed); err != nil {
		return nil, fmt.Errorf("selected historical receipt: %w", err)
	}
	if receipt.ProducerCommit != historicalProducer || receipt.Baseline != historicalBaseline || receipt.Version != contract.Version || receipt.Contract != identity(contractObject.Bytes) {
		return nil, fmt.Errorf("receipt producer, baseline or contract contradicts the independently selected historical replay")
	}
	if !reflect.DeepEqual(sortedKeys(receipt.Producer), historicalProducerFiles) || !reflect.DeepEqual(sortedKeys(receipt.Artifacts), expectedFiles) {
		return nil, fmt.Errorf("receipt source or artifact inventory contradicts the historical contract")
	}
	for _, name := range historicalProducerFiles {
		archived, err := readIdentity(options.Output, "producer/"+name, receipt.Producer[name])
		if err != nil {
			return nil, err
		}
		object := authority.Sources[name]
		if !bytes.Equal(archived, object.Bytes) || identity(archived) != object.Identity {
			return nil, fmt.Errorf("archived producer %s contradicts selected historical Git object %s", name, object.GitBlob)
		}
	}
	files := map[string][]byte{}
	for _, name := range expectedFiles {
		files[name], err = readIdentity(options.Output, name, receipt.Artifacts[name])
		if err != nil {
			return nil, err
		}
	}
	// Structural inspection precedes identity/profile equality, so coordinated
	// receipt rehashing cannot hide a malformed or unrelated native specimen.
	native, err := inspectHistoricalNativeV1(files["native-probe"])
	if err != nil {
		return nil, fmt.Errorf("historical native executable: %w", err)
	}
	if !bytes.Equal(files["native-probe"], authority.Native.Bytes) || identity(files["native-probe"]) != authority.Native.Identity {
		return nil, fmt.Errorf("native executable contradicts independently selected Git blob %s", authority.Native.GitBlob)
	}
	if err := validateHistoricalConfiguration(receipt, contract, files, reviewed); err != nil {
		return nil, err
	}
	if err := verifyHistoricalExperimentsV1(contract, files); err != nil {
		return nil, err
	}
	// Preserve raw historical identity as well as reconstructed semantics. This
	// final check cannot substitute for the structural/configuration/E1–E6 checks
	// above. JSON formatting changes do not create a new historical capture.
	if !reflect.DeepEqual(receipt, reviewed) || identity(raw) != authority.Receipt.Identity {
		return nil, fmt.Errorf("retained receipt or artifact identities differ from independently selected capture %s", historicalCapture)
	}
	result := &HistoricalValidation{
		Version: historicalReplayVersion, Kind: "subsequent-offline-validation-no-new-execution",
		ValidatedUTC: time.Now().UTC().Format(time.RFC3339), Integrity: "valid",
		Baseline: historicalBaseline, Producer: historicalProducer, Capture: historicalCapture,
		CapturePath: historicalCapturePath, CaptureTree: authority.CaptureTree,
		Receipt: authority.Receipt, ProducerObjects: authority.Sources,
		NativeGitBlob: authority.Native.GitBlob, NativeArtifact: native,
		Applicability: authority.Applicability, ReplayGo: runtime.Version(), Invocation: os.Args,
		Configuration: []string{
			"33 required regular files and only their declared parent directories; no symlinks or extras",
			"Linux x86_64; Go 1.27.4; GCC 14.2.0; GNU binutils 2.44 applicable version observations",
			"canonical SHA-256 and positive tool sizes; GCC and objdump cross-command identities",
			"historical capture action, output/source/Go selection, native compiler input/flags/output and execution argv",
			"eight completed commands, exit zero, retained clean stderr; exact raw capture identities",
			"five unavailable-not-executed lanes, original reasons, and six absent prerequisite observations",
		},
		Experiments: []string{
			"E1: frozen v1 PE structure, exact immutable original and derived bytes, one-byte transformation, two pre-publication rejections",
			"E2: eight frozen target requests/results, missing/ambiguous/boundary/byte/version and rebasing controls",
			"E3/E6: historical native specimen and exact results 9/12/12; modeled preserved state, memory guard and pre-invocation signature rejection",
			"E4: five frozen coherence policies, stale-code demonstration and no dispatch after invalidation",
			"E5: six frozen transactional composition traces, rollback and conservative invalidation",
		},
		Limits: []string{
			"Historical identity, bounded ELF inspection and recorded build/execution relationships are separate checks; none proves machine-code equivalence to C or cryptographic execution attestation.",
			"No native recompilation, native specimen execution, GCC/objdump rerun, network access or automatic toolchain download occurs in replay.",
			"Tool executable identities do not cover compiler subprocesses, shared libraries, operating system dependencies or a hermetic build.",
			"RBX, flags and RSP are modeled guest fields, not physical register observations or Forge ABI qualification.",
			"All five Forge/Windows/macOS integration and reference lanes remain unavailable; models and static inspection do not qualify production support.",
			"Source applicability compares only the seven historical producer files; unchanged source does not establish current runtime qualification.",
		},
	}
	result.Receipt.Bytes = nil
	for name, object := range result.ProducerObjects {
		object.Bytes = nil
		result.ProducerObjects[name] = object
	}
	result.WorkingTreeApplicability = historicalWorkingTreeApplicability(options.Source, receipt)
	result.VerifierSources = currentVerifierIdentities(options.Source)
	command := exec.Command("git", "-C", options.Source, "rev-parse", "--verify", "HEAD")
	command.Env = append(os.Environ(), "GIT_NO_LAZY_FETCH=1", "GIT_NO_REPLACE_OBJECTS=1")
	if raw, err := command.Output(); err == nil {
		result.VerifierSourceRevision = strings.TrimSpace(string(raw))
	}
	return result, nil
}

func historicalWorkingTreeApplicability(source string, receipt Receipt) HistoricalApplicability {
	report := HistoricalApplicability{Status: "unchanged", Revision: "working-tree", Scope: "Only the seven historical producer source identities; no execution or qualification claim."}
	for _, name := range historicalProducerFiles {
		info, err := os.Lstat(filepath.Join(source, name))
		if err != nil {
			report.Status, report.Reason = "unknown", "current source unavailable: "+name
			continue
		}
		if !info.Mode().IsRegular() {
			report.ChangedPaths = append(report.ChangedPaths, name)
			continue
		}
		raw, err := os.ReadFile(filepath.Join(source, name))
		if err != nil {
			report.Status, report.Reason = "unknown", "current source unavailable: "+name
			continue
		}
		if identity(raw) != receipt.Producer[name] {
			report.ChangedPaths = append(report.ChangedPaths, name)
		}
	}
	if report.Status != "unknown" && len(report.ChangedPaths) != 0 {
		report.Status = "changed"
	}
	return report
}

func currentVerifierIdentities(source string) map[string]Identity {
	identities := map[string]Identity{}
	entries, err := os.ReadDir(source)
	if err == nil {
		for _, entry := range entries {
			if !entry.IsDir() && (strings.HasSuffix(entry.Name(), ".go") || entry.Name() == "historical_history.py") {
				if raw, err := os.ReadFile(filepath.Join(source, entry.Name())); err == nil {
					identities[entry.Name()] = identity(raw)
				}
			}
		}
	}
	if raw, err := os.ReadFile(filepath.Join(source, "..", "evidence_revisions.py")); err == nil {
		identities["../evidence_revisions.py"] = identity(raw)
	}
	return identities
}

func writeHistoricalValidation(filename, captureDirectory string, validation *HistoricalValidation) error {
	filename, err := filepath.Abs(filename)
	if err != nil {
		return err
	}
	captureDirectory, err = filepath.Abs(captureDirectory)
	if err != nil {
		return err
	}
	relative, err := filepath.Rel(captureDirectory, filename)
	if err != nil || (relative != ".." && !strings.HasPrefix(relative, ".."+string(filepath.Separator))) {
		return fmt.Errorf("subsequent validation record must be outside the preserved capture directory")
	}
	for parent := filepath.Dir(filename); ; parent = filepath.Dir(parent) {
		info, err := os.Lstat(parent)
		if err != nil && !os.IsNotExist(err) {
			return err
		}
		if err == nil && (info.Mode()&os.ModeSymlink != 0 || !info.IsDir()) {
			return fmt.Errorf("validation output parent is a symlink or non-directory: %s", parent)
		}
		if filepath.Dir(parent) == parent {
			break
		}
	}
	// An explicit separate output is required, and an existing record is never
	// overwritten. Historical observations are not the report's output location.
	if err := os.MkdirAll(filepath.Dir(filename), 0o755); err != nil {
		return err
	}
	raw, err := json.MarshalIndent(validation, "", "  ")
	if err != nil {
		return err
	}
	file, err := os.OpenFile(filename, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o644)
	if err != nil {
		return fmt.Errorf("create separate replay record: %w", err)
	}
	if _, err := file.Write(append(raw, '\n')); err != nil {
		_ = file.Close()
		return err
	}
	return file.Close()
}
