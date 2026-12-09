package main

import (
	"encoding/hex"
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"reflect"
	"runtime"
	"sort"
	"strings"
)

// Bound by the Go-only preparation below, never inferred from a nearby checkout.
var observationValidatorRevision string
var observationValidatorDigest string

// A missing integer field must not turn into a successful zero exit status.
func (step *command) UnmarshalJSON(raw []byte) error {
	var value struct {
		Name      *string   `json:"name"`
		Arguments *[]string `json:"arguments"`
		Directory *string   `json:"directory"`
		Exit      *int      `json:"exit"`
		Duration  *int64    `json:"duration_nanoseconds"`
		Stdout    *string   `json:"stdout"`
		Stderr    *string   `json:"stderr"`
	}
	if err := strictObservationJSON(raw, &value); err != nil {
		return err
	}
	if value.Name == nil || value.Arguments == nil || value.Directory == nil || value.Exit == nil || value.Duration == nil || value.Stdout == nil || value.Stderr == nil {
		return fmt.Errorf("recorded command is missing a required field")
	}
	if *value.Name == "" || len(*value.Arguments) == 0 || *value.Directory == "" || *value.Duration < 0 {
		return fmt.Errorf("recorded command has invalid identity or duration")
	}
	*step = command{*value.Name, *value.Arguments, *value.Directory, *value.Exit, *value.Duration, *value.Stdout, *value.Stderr}
	return nil
}

type observationValidatorBuild struct {
	Schema           string         `json:"schema"`
	Revision         string         `json:"revision"`
	SourceDigest     string         `json:"source_digest"`
	Sources          []fileIdentity `json:"sources"`
	GoVersion        string         `json:"go_version"`
	GoToolSHA256     string         `json:"go_tool_sha256"`
	Arguments        []string       `json:"arguments"`
	Environment      []string       `json:"environment"`
	Stdout           string         `json:"stdout"`
	Stderr           string         `json:"stderr"`
	ExecutableSHA256 string         `json:"executable_sha256"`
}

type productionObservationVerification struct {
	Schema                  string                           `json:"schema"`
	Result                  string                           `json:"result"`
	Validator               observationValidatorBuild        `json:"validator_build"`
	OriginalProducer        string                           `json:"original_producer_revision"`
	OriginalBaseline        string                           `json:"original_baseline_revision"`
	CaptureInputs           []fileIdentity                   `json:"capture_inputs"`
	Observations            []validatedProductionObservation `json:"observations"`
	HistoricalSources       int                              `json:"historical_sources_verified"`
	ProductionExecuted      bool                             `json:"production_executed"`
	NativeProbeRebuilt      bool                             `json:"native_probe_rebuilt"`
	IntegratedSourcesClaim  string                           `json:"integrated_production_applicability"`
	UnretainedNativeProgram string                           `json:"unretained_native_program"`
}

func readFileIdentity(path, label string) (fileIdentity, error) {
	raw, err := os.ReadFile(path)
	if err != nil {
		return fileIdentity{}, err
	}
	return fileIdentity{Path: label, SHA256: digestBytes(raw), Bytes: int64(len(raw))}, nil
}

func validatorIdentities(root, revision string) ([]fileIdentity, error) {
	identities := []fileIdentity{}
	for _, path := range observationValidatorPaths {
		raw, err := sourceObject(root, revision, path)
		if err != nil {
			return nil, fmt.Errorf("validator source must be committed: %w", err)
		}
		current, err := os.ReadFile(filepath.Join(root, path))
		if err != nil || digestBytes(current) != digestBytes(raw) {
			return nil, fmt.Errorf("validator source differs from committed producer: %s", path)
		}
		identities = append(identities, fileIdentity{Path: path, SHA256: digestBytes(raw), Bytes: int64(len(raw))})
	}
	sort.Slice(identities, func(i, j int) bool { return identities[i].Path < identities[j].Path })
	return identities, nil
}

func validatorSourceDigest(sources []fileIdentity) string {
	raw, _ := json.Marshal(sources)
	return digestBytes(raw)
}

func observationBuildArguments(goTool, executable, revision, sourceDigest string) []string {
	flags := "-X main.observationValidatorRevision=" + revision + " -X main.observationValidatorDigest=" + sourceDigest
	arguments := []string{goTool, "build", "-buildvcs=false", "-ldflags", flags, "-o", executable}
	for _, path := range observationValidatorPaths {
		if strings.HasSuffix(path, ".go") {
			arguments = append(arguments, path)
		}
	}
	return arguments
}

func observationBuildEnvironment() []string {
	return []string{"GOTOOLCHAIN=local", "GOPROXY=off", "GOSUMDB=off", "GOWORK=off", "GOFLAGS=", "GOOS=" + runtime.GOOS, "GOARCH=" + runtime.GOARCH, "CGO_ENABLED=0"}
}

func validateObservationBuildProfile(build observationValidatorBuild, goTool, executable string) error {
	arguments := observationBuildArguments(goTool, executable, build.Revision, build.SourceDigest)
	if !reflect.DeepEqual(build.Arguments, arguments) || !reflect.DeepEqual(build.Environment, observationBuildEnvironment()) || build.Stdout != "" || build.Stderr != "" {
		return fmt.Errorf("validator build command/environment profile mismatch")
	}
	return nil
}

func prepareObservationValidator(root string) (string, string, error) {
	if runtime.Version() != "go1.27.4" {
		return "", "", fmt.Errorf("observation validator requires go1.27.4")
	}
	head := exec.Command("git", "rev-parse", "HEAD")
	head.Dir = root
	raw, err := head.Output()
	if err != nil {
		return "", "", err
	}
	revision := strings.TrimSpace(string(raw))
	sources, err := validatorIdentities(root, revision)
	if err != nil {
		return "", "", err
	}
	if err := os.MkdirAll(filepath.Join(root, "build", "tmp"), 0755); err != nil {
		return "", "", err
	}
	directory, err := os.MkdirTemp(filepath.Join(root, "build", "tmp"), "rec1-observation-validator-")
	if err != nil {
		return "", "", err
	}
	executable := filepath.Join(directory, "verify-production-observations")
	goTool := filepath.Join(runtime.GOROOT(), "bin", "go")
	goIdentity, err := readFileIdentity(goTool, "go")
	if err != nil {
		return "", "", err
	}
	arguments := observationBuildArguments(goTool, executable, revision, validatorSourceDigest(sources))
	environment := observationBuildEnvironment()
	cmd := exec.Command(arguments[0], arguments[1:]...)
	cmd.Dir = root
	cmd.Env = append(os.Environ(), environment...)
	var stderr strings.Builder
	cmd.Stderr = &stderr
	stdout, err := cmd.Output()
	if err != nil {
		return "", "", fmt.Errorf("Go observation validator build failed: %w: %s", err, stderr.String())
	}
	after, err := validatorIdentities(root, revision)
	if err != nil || !reflect.DeepEqual(sources, after) {
		return "", "", fmt.Errorf("validator source changed during preparation")
	}
	program, err := readFileIdentity(executable, "validator")
	if err != nil {
		return "", "", err
	}
	build := observationValidatorBuild{Schema: "rec1-observation-validator-build-v1", Revision: revision, SourceDigest: validatorSourceDigest(sources), Sources: sources, GoVersion: runtime.Version(), GoToolSHA256: goIdentity.SHA256, Arguments: arguments, Environment: environment, Stdout: string(stdout), Stderr: stderr.String(), ExecutableSHA256: program.SHA256}
	buildPath := filepath.Join(directory, "build.json")
	if err := writeNewObservationJSON(buildPath, build); err != nil {
		return "", "", err
	}
	return executable, buildPath, nil
}

func validateBoundObservationValidator(root, buildPath string) (observationValidatorBuild, error) {
	var build observationValidatorBuild
	raw, err := os.ReadFile(buildPath)
	if err != nil {
		return build, err
	}
	if err := strictObservationJSON(raw, &build); err != nil {
		return build, err
	}
	sources, err := validatorIdentities(root, observationValidatorRevision)
	if err != nil {
		return build, err
	}
	if build.Schema != "rec1-observation-validator-build-v1" || build.Revision != observationValidatorRevision || build.SourceDigest != observationValidatorDigest || build.SourceDigest != validatorSourceDigest(sources) || !reflect.DeepEqual(build.Sources, sources) || build.GoVersion != runtime.Version() || runtime.Version() != "go1.27.4" {
		return build, fmt.Errorf("validator build/source identity mismatch")
	}
	programPath, err := os.Executable()
	if err != nil {
		return build, err
	}
	goPath := filepath.Join(runtime.GOROOT(), "bin", "go")
	if err := validateObservationBuildProfile(build, goPath, programPath); err != nil {
		return build, err
	}
	program, err := readFileIdentity(programPath, "validator")
	if err != nil || program.SHA256 != build.ExecutableSHA256 {
		return build, fmt.Errorf("executing validator differs from prepared executable")
	}
	goTool, err := readFileIdentity(goPath, "go")
	if err != nil || goTool.SHA256 != build.GoToolSHA256 {
		return build, fmt.Errorf("validator Go tool identity mismatch")
	}
	return build, nil
}

func writeNewObservationJSON(path string, value any) error {
	raw, err := json.MarshalIndent(value, "", "  ")
	if err != nil {
		return err
	}
	file, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0644)
	if err != nil {
		return err
	}
	_, writeErr := file.Write(append(raw, '\n'))
	closeErr := file.Close()
	if writeErr != nil {
		return writeErr
	}
	return closeErr
}

func runProductionObservationVerification(root, capture, output, buildPath string) error {
	if output == "" {
		return fmt.Errorf("-verification-out is required for a separate validation event")
	}
	if observationValidatorRevision == "" {
		if buildPath != "" {
			return fmt.Errorf("unbound validator cannot consume a prepared build record")
		}
		executable, prepared, err := prepareObservationValidator(root)
		if err != nil {
			return err
		}
		cmd := exec.Command(executable, "-root", root, "-verify-observations", capture, "-verification-out", output, "-observation-build-record", prepared)
		cmd.Stdout, cmd.Stderr = os.Stdout, os.Stderr
		return cmd.Run()
	}
	if buildPath == "" {
		return fmt.Errorf("source-bound validator requires its prepared build record")
	}
	build, err := validateBoundObservationValidator(root, buildPath)
	if err != nil {
		return err
	}
	contract, err := loadProductionObservationContract(root)
	if err != nil {
		return err
	}
	if err := validateProductionExpectationInputs(root, contract); err != nil {
		return err
	}
	event, err := validateRetainedProductionObservations(root, capture, contract)
	if err != nil {
		return err
	}
	event.Validator = build
	if err := writeNewObservationJSON(output, event); err != nil {
		return err
	}
	fmt.Println(output)
	return nil
}

func historicalProductionSources(root string, record receipt) error {
	if len(record.Sources) == 0 {
		return fmt.Errorf("historical production source inventory is empty")
	}
	seen := map[string]fileIdentity{}
	for _, source := range record.Sources {
		if _, duplicate := seen[source.Path]; duplicate {
			return fmt.Errorf("duplicate historical source identity")
		}
		seen[source.Path] = source
		raw, err := sourceObject(root, record.Producer, source.Path)
		if err != nil || digestBytes(raw) != source.SHA256 || int64(len(raw)) != source.Bytes {
			return fmt.Errorf("historical source identity unavailable or contradictory: %s", source.Path)
		}
		if strings.HasPrefix(source.Path, "compiler/") || strings.HasPrefix(source.Path, "runtime/include/") || strings.HasPrefix(source.Path, "tests/") {
			baselineRaw, err := sourceObject(root, record.Baseline, source.Path)
			if err != nil || digestBytes(baselineRaw) != source.SHA256 {
				return fmt.Errorf("historical source differs from its claimed production baseline: %s", source.Path)
			}
		}
	}
	list := exec.Command("git", "ls-tree", "-r", "--name-only", record.Producer, "--", "compiler", "runtime/include")
	list.Dir = root
	raw, err := list.Output()
	if err != nil {
		return fmt.Errorf("historical production source inventory unavailable")
	}
	required := []string{specimenDirectory + "/recover.cpp", specimenDirectory + "/reproduce.go", "tests/fixtures/generate.py", "tests/integration/test_functions.py", "tests/differential/fixtures/functions/call_leaves.S"}
	for _, path := range strings.Fields(string(raw)) {
		if strings.HasSuffix(path, ".h") || strings.HasSuffix(path, ".cpp") || strings.HasSuffix(path, ".def") || strings.HasSuffix(path, "CMakeLists.txt") {
			required = append(required, path)
		}
	}
	for _, name := range []string{"leaves.exe", "shared-forward.exe", "shared-reverse.exe", "disjoint-forward.exe", "disjoint-reverse.exe", "leaves.s"} {
		required = append(required, specimenDirectory+"/inputs/"+name)
	}
	if record.ObservationValidation != nil {
		required = append(required, observationValidatorPaths...)
	}
	for _, path := range required {
		if _, present := seen[path]; !present {
			return fmt.Errorf("historical source inventory omitted %s", path)
		}
	}
	return nil
}

func validateFreshObservationBinding(root string, record receipt, contract productionObservationContract) error {
	binding := record.ObservationValidation
	if binding == nil {
		return nil // The immutable legacy producer predates structured validation.
	}
	raw, err := sourceObject(root, record.Producer, observationContractPath)
	if err != nil {
		return err
	}
	return validateObservationBinding(*binding, raw, contract)
}

func validateObservationBinding(binding observationValidationBinding, raw []byte, contract productionObservationContract) error {
	var producedContract productionObservationContract
	if err := strictObservationJSON(raw, &producedContract); err != nil {
		return err
	}
	if binding.Schema != contract.Schema || binding.ContractSHA256 != digestBytes(raw) || binding.Specimens != len(contract.Specimens) || !reflect.DeepEqual(producedContract, contract) {
		return fmt.Errorf("fresh observation validation binding differs from committed independent contract")
	}
	return nil
}

func validateRetainedProductionObservations(root, capture string, contract productionObservationContract) (productionObservationVerification, error) {
	event := productionObservationVerification{Schema: "rec1-production-observation-verification-v1", Result: "passed", IntegratedSourcesClaim: "not-established; historical baseline only", UnretainedNativeProgram: "original executable digest retained; native executable not rebuilt or rerun"}
	raw, err := os.ReadFile(filepath.Join(capture, "receipt.json"))
	if err != nil {
		return event, err
	}
	var record receipt
	if err := strictObservationJSON(raw, &record); err != nil {
		return event, err
	}
	if record.Status != "passed-production-rejection-and-disjoint-controls" || record.Baseline != contract.BaselineRevision {
		return event, fmt.Errorf("capture is not a completed observation of the expected production baseline")
	}
	if record.Go != "go1.27.4" || record.Host != "linux/amd64" {
		return event, fmt.Errorf("unsupported historical production capture profile")
	}
	if err := historicalProductionSources(root, record); err != nil {
		return event, err
	}
	if err := validateFreshObservationBinding(root, record, contract); err != nil {
		return event, err
	}
	for _, expected := range contract.EvidenceSources {
		for _, source := range record.Sources {
			if source.Path == expected.Path && source.SHA256 != expected.SHA256 {
				return event, fmt.Errorf("captured observer/expectation contract differs: %s", source.Path)
			}
		}
	}
	event.OriginalProducer, event.OriginalBaseline = record.Producer, record.Baseline
	event.HistoricalSources = len(record.Sources)
	event.CaptureInputs = append(event.CaptureInputs, fileIdentity{Path: "receipt.json", SHA256: digestBytes(raw), Bytes: int64(len(raw))})
	commands := map[string]command{}
	for _, step := range record.Commands {
		if _, duplicate := commands[step.Name]; duplicate || step.Exit != 0 {
			return event, fmt.Errorf("duplicate or unsuccessful historical command")
		}
		commands[step.Name] = step
	}
	head, present := commands["repository-head"]
	if !present || !reflect.DeepEqual(head.Arguments, []string{"git", "rev-parse", "HEAD"}) || strings.TrimSpace(head.Stdout) != record.Producer || head.Stderr != "" {
		return event, fmt.Errorf("recorded repository-head contradicts claimed historical producer")
	}
	recovery, present := commands["production-recovery"]
	if !present || len(recovery.Arguments) != 3 || filepath.Base(recovery.Arguments[1]) != "leaves.exe" || filepath.Dir(recovery.Arguments[1]) != recovery.Arguments[2] {
		return event, fmt.Errorf("missing or contradictory native observation invocation")
	}
	link, present := commands["link-production-probe"]
	if !present || len(link.Arguments) < 3 || link.Arguments[len(link.Arguments)-2] != "-o" || link.Arguments[len(link.Arguments)-1] != recovery.Arguments[0] {
		return event, fmt.Errorf("native observation did not invoke the recorded linked probe")
	}
	for _, stream := range []struct{ name, expected string }{{"production-recovery.stdout", recovery.Stdout}, {"production-recovery.stderr", recovery.Stderr}} {
		data, err := os.ReadFile(filepath.Join(capture, stream.name))
		if err != nil || string(data) != stream.expected {
			return event, fmt.Errorf("raw production observation differs from receipt: %s", stream.name)
		}
		event.CaptureInputs = append(event.CaptureInputs, fileIdentity{Path: stream.name, SHA256: digestBytes(data), Bytes: int64(len(data))})
	}
	if recovery.Stderr != "" {
		return event, fmt.Errorf("unexpected successful native observation stderr")
	}
	observations, err := validateProductionObservations([]byte(recovery.Stdout), contract)
	if err != nil {
		return event, err
	}
	event.Observations = observations
	outputs := map[string]fileIdentity{}
	for _, output := range record.Outputs {
		if _, duplicate := outputs[output.Path]; duplicate || filepath.Base(output.Path) != output.Path || len(output.SHA256) != 64 || output.Bytes <= 0 {
			return event, fmt.Errorf("invalid or duplicate output identity")
		}
		if _, err := hex.DecodeString(output.SHA256); err != nil {
			return event, fmt.Errorf("invalid output digest")
		}
		outputs[output.Path] = output
		if output.Path == "rebuildable-production-probe" {
			continue
		}
		actual, err := readFileIdentity(filepath.Join(capture, output.Path), output.Path)
		if err != nil || actual != output {
			return event, fmt.Errorf("retained output identity mismatch: %s", output.Path)
		}
		event.CaptureInputs = append(event.CaptureInputs, actual)
	}
	for _, name := range []string{"rebuildable-production-probe", "leaves.exe", "leaves.s"} {
		if _, present := outputs[name]; !present {
			return event, fmt.Errorf("required historical output absent: %s", name)
		}
	}
	for _, expected := range contract.Specimens {
		if output, present := outputs[expected.Input]; !present || output.SHA256 != expected.SHA256 {
			return event, fmt.Errorf("historical specimen identity differs from independent expectation: %s", expected.Input)
		}
		data, err := os.ReadFile(filepath.Join(capture, expected.Input))
		if err != nil {
			return event, err
		}
		if err := validateExpectedSpecimen(data, contract.ImageBase, expected); err != nil {
			return event, err
		}
	}
	sort.Slice(event.CaptureInputs, func(i, j int) bool { return event.CaptureInputs[i].Path < event.CaptureInputs[j].Path })
	return event, nil
}
