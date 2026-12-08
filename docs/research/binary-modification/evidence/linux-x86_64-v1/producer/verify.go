package main

import (
	"bufio"
	"bytes"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"reflect"
	"regexp"
	"sort"
	"strings"
)

func decodeStrict(data []byte, value any) error {
	decoder := json.NewDecoder(bytes.NewReader(data))
	decoder.DisallowUnknownFields()
	if err := decoder.Decode(value); err != nil {
		return err
	}
	var extra any
	if err := decoder.Decode(&extra); err != io.EOF {
		return fmt.Errorf("trailing JSON data")
	}
	return nil
}

func require(condition bool, message string) error {
	if !condition {
		return fmt.Errorf("%s", message)
	}
	return nil
}

func readIdentity(root, name string, expected Identity) ([]byte, error) {
	if name == "" || filepath.IsAbs(name) || filepath.Clean(name) != name || strings.HasPrefix(name, "..") {
		return nil, fmt.Errorf("unsafe retained path %q", name)
	}
	path := filepath.Join(root, name)
	info, err := os.Lstat(path)
	if err != nil || !info.Mode().IsRegular() {
		return nil, fmt.Errorf("missing or nonregular retained file %q", name)
	}
	content, err := os.ReadFile(path)
	if err != nil {
		return nil, err
	}
	if identity(content) != expected {
		return nil, fmt.Errorf("identity mismatch: %s", name)
	}
	return content, nil
}

type NativeObservation struct {
	Case          string   `json:"case"`
	Status        string   `json:"status"`
	GuestEntry    uint64   `json:"guest_entry"`
	ArgumentCount uint     `json:"argument_count"`
	Invoked       uint     `json:"invoked"`
	Argument      uint64   `json:"argument"`
	Result        uint64   `json:"result"`
	RBX           uint64   `json:"rbx"`
	Flags         uint64   `json:"flags"`
	RSP           uint64   `json:"rsp"`
	Memory        []uint64 `json:"memory"`
}

func nativeObservations(raw []byte) ([]NativeObservation, error) {
	var observations []NativeObservation
	scanner := bufio.NewScanner(bytes.NewReader(raw))
	for scanner.Scan() {
		var row NativeObservation
		if err := decodeStrict(scanner.Bytes(), &row); err != nil {
			return nil, err
		}
		observations = append(observations, row)
	}
	return observations, scanner.Err()
}

// This oracle is independent of the C replacement's implementation. Ordinary
// integer and guard observations are exact, with no pointer-shaped suppression.
func modifiedBehavior(contract Contract, observation NativeObservation) bool {
	expected := contract.Argument + contract.ReplacementAddend
	return observation.Status == "returned" && observation.Invoked == 1 && observation.ArgumentCount == 1 && observation.Argument == contract.Argument && observation.GuestEntry == imageBase+0x1000 && observation.Result == expected && observation.RBX == contract.PreservedRBX && observation.Flags == contract.PreservedFlags && observation.RSP == contract.PreservedRSP && reflect.DeepEqual(observation.Memory, []uint64{expected, contract.MemoryGuard})
}

func verifyNative(contract Contract, raw []byte) error {
	rows, err := nativeObservations(raw)
	if err != nil {
		return err
	}
	if len(rows) != len(contract.Substitutions) {
		return fmt.Errorf("native observation inventory is incomplete")
	}
	for i, row := range rows {
		if row.Case != contract.Substitutions[i] || row.GuestEntry != imageBase+0x1000 || row.Argument != contract.Argument || row.Flags != contract.PreservedFlags || row.RSP != contract.PreservedRSP || len(row.Memory) != 2 || row.Memory[1] != contract.MemoryGuard {
			return fmt.Errorf("native observation %d violates identity or preserved-state contract", i)
		}
	}
	original := rows[0]
	if original.Status != "returned" || original.Invoked != 1 || original.ArgumentCount != 1 || original.Result != contract.Argument+contract.OriginalAddend || original.Memory[0] != original.Result || original.RBX != contract.PreservedRBX {
		return fmt.Errorf("original reference model did not preserve its separate contract")
	}
	if !modifiedBehavior(contract, rows[1]) {
		return fmt.Errorf("replacement did not satisfy the independent changed-behavior oracle")
	}
	regression := rows[2]
	if regression.Status != "returned" || regression.Invoked != 1 || regression.ArgumentCount != 1 || regression.Result != rows[1].Result || regression.Memory[0] != rows[1].Memory[0] || regression.RBX != contract.PreservedRBX^1 || modifiedBehavior(contract, regression) {
		return fmt.Errorf("observer control did not expose a fix that clobbers preserved state")
	}
	rejected := rows[3]
	if rejected.Status != "rejected-signature" || rejected.Invoked != 0 || rejected.ArgumentCount != 2 || rejected.Result != 0 || rejected.Memory[0] != 0 || rejected.RBX != contract.PreservedRBX {
		return fmt.Errorf("signature rejection was not observed before invocation and effects")
	}
	if modifiedBehavior(contract, original) {
		return fmt.Errorf("modified oracle silently accepted original behavior")
	}
	return nil
}

func verifyTargets(contract Contract, observations []TargetResult, files map[string][]byte) error {
	expected := []string{"resolved", "rejected-missing-target", "rejected-ambiguous-target", "rejected-instruction-boundary", "rejected-original-bytes", "rejected-image-identity", "resolved", "rejected-missing-target"}
	if len(observations) != len(contract.Targets) || len(expected) != len(contract.Targets) {
		return fmt.Errorf("target experiment inventory is incomplete")
	}
	authoritativeImages, authoritativeInputs := targetExperiments(files["original.exe"])
	for name, expectedImage := range authoritativeImages {
		if !bytes.Equal(files[name], expectedImage) {
			return fmt.Errorf("retained target variant %s differs from the authored experiment input", name)
		}
	}
	for i, observation := range observations {
		if observation.Request.Case != contract.Targets[i] || observation.Outcome != expected[i] || !reflect.DeepEqual(observation.Request, authoritativeInputs[i].Request) {
			return fmt.Errorf("target %d contradicts the producer's declared applicability case", i)
		}
		image, ok := files[observation.Request.Image]
		if !ok || !reflect.DeepEqual(observation, resolveTarget(observation.Request, image)) {
			return fmt.Errorf("target result cannot be reconstructed from retained image bytes")
		}
	}
	if !reflect.DeepEqual(observations[0].Matches, []int{textOffset}) || !reflect.DeepEqual(observations[2].Matches, []int{textOffset, textOffset + 0x10}) || observations[6].Offset != textOffset {
		return fmt.Errorf("target cardinality or rebased RVA correspondence is incorrect")
	}
	return nil
}

func verifyCoherence(contract Contract, rows []CoherenceObservation, original []byte) error {
	if len(rows) != len(contract.Coherence) {
		return fmt.Errorf("coherence inventory is incomplete")
	}
	for i, row := range rows {
		if row.Case != contract.Coherence[i] || row.OriginalCode != hex.EncodeToString(original[textOffset:textOffset+6]) || row.CompiledIdentity != digest(original[textOffset:textOffset+6]) || row.CompiledReturn != contract.OriginalReturn || row.DataBefore != 1 {
			return fmt.Errorf("coherence row %d loses original/compiled identity", i)
		}
		requested, err := hex.DecodeString(row.RequestedCode)
		if err != nil || len(requested) != 6 || requested[0] != 0xb8 || requested[5] != 0xc3 || binary.LittleEndian.Uint32(requested[1:]) != row.GuestReturn {
			return fmt.Errorf("coherence row %d contradicts requested guest bytes", i)
		}
	}
	for _, i := range []int{0, 1} {
		if rows[i].Dispatch != "admitted" || rows[i].ObservedReturn == nil || *rows[i].ObservedReturn != 40 || rows[i].PublishedCode != rows[i].OriginalCode {
			return fmt.Errorf("immutable-code admitted observation is inconsistent")
		}
	}
	if rows[1].DataAfter != 2 || rows[2].PublishedCode != rows[2].OriginalCode || rows[2].ObservedReturn != nil || rows[2].Dispatch != "rejected-write-before-publication" {
		return fmt.Errorf("immutable-code write decision is inconsistent")
	}
	if rows[3].PublishedCode != rows[3].RequestedCode || rows[3].ObservedReturn == nil || *rows[3].ObservedReturn != 40 || rows[3].GuestReturn != 42 || rows[3].Dispatch != "stale-dispatch-demonstration" {
		return fmt.Errorf("stale compiled semantics were not independently exposed")
	}
	if rows[4].PublishedCode != rows[4].RequestedCode || rows[4].ObservedReturn != nil || rows[4].Dispatch != "rejected-stale-version" || digest(mustDecode(rows[4].PublishedCode)) == rows[4].CompiledIdentity {
		return fmt.Errorf("invalidated code was not rejected before dispatch")
	}
	if !reflect.DeepEqual(rows, coherenceExperiments(original)) {
		return fmt.Errorf("coherence model trace contradicts producer contract")
	}
	return nil
}

func mustDecode(value string) []byte {
	decoded, _ := hex.DecodeString(value)
	return decoded
}

func verifyComposition(contract Contract, rows []CompositionObservation, original []byte) error {
	if len(rows) != len(contract.Composition) {
		return fmt.Errorf("composition inventory is incomplete")
	}
	inputs := compositionExperiments(original)
	for i, row := range rows {
		if row.Case != contract.Composition[i] || row.Original != inputs[i].Original || !reflect.DeepEqual(row.Transformations, inputs[i].Transformations) {
			return fmt.Errorf("composition %d input inventory changed", i)
		}
		if !reflect.DeepEqual(row, compose(row.Case, mustDecode(row.Original), row.Transformations)) {
			return fmt.Errorf("composition trace is not reproducible from retained byte operations")
		}
	}
	for _, index := range []int{1, 2, 3} {
		if rows[index].Outcome != "rejected" || rows[index].Published != rows[index].Original || len(rows[index].Invalidates) != 0 {
			return fmt.Errorf("failed patch set published partial state")
		}
	}
	if rows[0].Outcome != "committed-model" || mustDecode(rows[0].Published)[textOffset+1] != 42 || mustDecode(rows[0].Published)[dataOffset] != 2 {
		return fmt.Errorf("independent patches did not commit together")
	}
	if rows[4].Outcome != "committed-model" || mustDecode(rows[4].Published)[textOffset+0x11] != 2 || !contains(rows[4].Invalidates, "control-flow-proofs") || !contains(rows[4].Invalidates, "all-compilation-units") {
		return fmt.Errorf("control-flow change failed conservative modeled invalidation")
	}
	if !reflect.DeepEqual(rows[5].Invalidates, []string{"application-scenario-qualification"}) {
		return fmt.Errorf("external asset was treated as guest image data")
	}
	return nil
}

func contains(values []string, target string) bool {
	for _, value := range values {
		if value == target {
			return true
		}
	}
	return false
}

func verify(source, output string) error {
	contract, contractBytes, err := loadContract(source)
	if err != nil {
		return err
	}
	raw, err := os.ReadFile(filepath.Join(output, "receipt.json"))
	if err != nil {
		return err
	}
	var receipt Receipt
	if err := decodeStrict(raw, &receipt); err != nil {
		return err
	}
	if receipt.Version != contract.Version || receipt.Baseline != contract.Baseline || receipt.Contract != identity(contractBytes) || receipt.Host != "linux/amd64" || !regexp.MustCompile(`^[0-9a-f]{40}$`).MatchString(receipt.ProducerCommit) {
		return fmt.Errorf("receipt configuration/contract binding is invalid")
	}
	if !reflect.DeepEqual(sortedKeys(receipt.Producer), producerFiles) {
		return fmt.Errorf("producer source inventory differs from the trusted runner")
	}
	for _, name := range producerFiles {
		archived, err := readIdentity(output, "producer/"+name, receipt.Producer[name])
		if err != nil {
			return err
		}
		committed, err := exec.Command("git", "-C", source, "show", receipt.ProducerCommit+":docs/research/binary-modification/"+name).Output()
		if err != nil {
			return fmt.Errorf("producer revision/file unavailable; fetch %s: %s", receipt.ProducerCommit, name)
		}
		trusted, err := os.ReadFile(filepath.Join(source, name))
		if err != nil || !bytes.Equal(archived, committed) || !bytes.Equal(archived, trusted) {
			return fmt.Errorf("producer source %s differs from its committed revision or trusted replay source", name)
		}
	}
	ancestry := exec.Command("git", "-C", source, "merge-base", "--is-ancestor", receipt.Baseline, receipt.ProducerCommit)
	if err := ancestry.Run(); err != nil {
		return fmt.Errorf("baseline ancestry unavailable or contradicted")
	}
	var expectedFiles = []string{"ambiguous.exe", "derived.exe", "native-probe", "observations.json", "original.exe", "prerequisites.json", "rebased.exe", "transformation.txt", "wrong-version.exe"}
	for _, name := range contract.Commands {
		expectedFiles = append(expectedFiles, name+".stdout", name+".stderr")
	}
	sort.Strings(expectedFiles)
	if !reflect.DeepEqual(sortedKeys(receipt.Artifacts), expectedFiles) || len(receipt.Commands) != len(contract.Commands) {
		return fmt.Errorf("artifact/command inventory is incomplete or unexpected")
	}
	files := map[string][]byte{}
	for _, name := range expectedFiles {
		files[name], err = readIdentity(output, name, receipt.Artifacts[name])
		if err != nil {
			return err
		}
	}
	for i, command := range receipt.Commands {
		if command.Name != contract.Commands[i] || command.Outcome != "completed" || command.Exit != 0 || len(command.Arguments) == 0 || command.Tool.Size <= 0 || len(command.Tool.SHA256) != 64 || command.Stdout != command.Name+".stdout" || command.Stderr != command.Name+".stderr" || len(files[command.Stderr]) != 0 {
			return fmt.Errorf("command %d did not complete with retained clean observations", i)
		}
	}
	if !strings.Contains(string(files["go-version.stdout"]), "go1.27.4 linux/amd64") || !strings.Contains(string(files["gcc-version.stdout"]), "14.2.0") || !strings.Contains(string(files["objdump-version.stdout"]), "2.44") {
		return fmt.Errorf("capture toolchain differs from the bounded researched profile")
	}
	executed := receipt.Commands[7]
	if executed.Tool != receipt.Artifacts["native-probe"] || len(executed.Arguments) != 1 || filepath.Base(executed.Arguments[0]) != "native-probe" {
		return fmt.Errorf("native execution is not bound to retained synthetic executable")
	}
	capturedRoot := filepath.Dir(executed.Arguments[0])
	if !filepath.IsAbs(capturedRoot) {
		return fmt.Errorf("captured commands lack an absolute working artifact location")
	}
	expectedArguments := [][]string{
		{"uname", "-sm"},
		{receipt.Commands[1].Arguments[0], "version"},
		{"gcc", "--version"},
		{"objdump", "--version"},
		{"objdump", "-x", "-d", filepath.Join(capturedRoot, "original.exe")},
		{"objdump", "-x", "-d", filepath.Join(capturedRoot, "derived.exe")},
		{"gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-pedantic", filepath.Join(capturedRoot, "producer", "fixtures", "native-probe.c"), "-o", filepath.Join(capturedRoot, "native-probe")},
		{filepath.Join(capturedRoot, "native-probe")},
	}
	for i := range expectedArguments {
		if !reflect.DeepEqual(receipt.Commands[i].Arguments, expectedArguments[i]) {
			return fmt.Errorf("command %s is not the contract's producer/consumer invocation", receipt.Commands[i].Name)
		}
	}
	var prerequisites map[string]string
	if err := decodeStrict(files["prerequisites.json"], &prerequisites); err != nil {
		return err
	}
	if !reflect.DeepEqual(sortedKeys(prerequisites), []string{"clang", "forge", "llvm-config", "wine", "wine64", "xcrun"}) {
		return fmt.Errorf("environment prerequisite inventory is incomplete")
	}
	for _, state := range prerequisites {
		if state != "not-found-in-PATH" {
			return fmt.Errorf("unavailable-lane assumption requires reassessment for this environment")
		}
	}
	if len(receipt.Blocked) != len(contract.Blocked) {
		return fmt.Errorf("unavailable evidence lanes were omitted")
	}
	for i, lane := range receipt.Blocked {
		if lane.ID != contract.Blocked[i] || lane.Classification != "unavailable-not-executed" || lane.Reason == "" {
			return fmt.Errorf("unavailable integration was promoted or incompletely reported")
		}
	}
	var observed Observations
	if err := decodeStrict(files["observations.json"], &observed); err != nil {
		return err
	}
	original, derived := files["original.exe"], files["derived.exe"]
	expectedTransformation := "PATCH.0 synthetic constant replacement; image SHA-256=" + digest(original) + "; file offset=513; expected=28; replacement=2a\n"
	if string(files["transformation.txt"]) != expectedTransformation {
		return fmt.Errorf("transformation receipt does not describe the reviewed image, offset and byte substitution")
	}
	if !bytes.Equal(original, fixture()) || len(original) != len(derived) || observed.Static.OriginalSHA != digest(original) || observed.Static.OriginalAfterSHA != digest(original) || observed.Static.DerivedSHA != digest(derived) || observed.Static.Transformation != digest(files["transformation.txt"]) || observed.Static.Expected != "28" {
		return fmt.Errorf("static transformation identities differ from retained fixtures")
	}
	if observed.Static.Original.Immediate != contract.OriginalReturn || observed.Static.Derived.Immediate != contract.DerivedReturn {
		return fmt.Errorf("static behavior expectations differ from the reviewed contract")
	}
	changes := []Change{}
	for i := range original {
		if original[i] != derived[i] {
			changes = append(changes, Change{i, original[i], derived[i]})
		}
	}
	if !reflect.DeepEqual(changes, []Change{{textOffset + 1, 40, 42}}) || !reflect.DeepEqual(changes, observed.Static.Changes) {
		return fmt.Errorf("changed-byte inventory does not match exact original/derived difference")
	}
	if len(observed.Static.Rejections) != 2 {
		return fmt.Errorf("static transformation rejection inventory is incomplete")
	}
	expectedRejections := []StaticRejection{
		{Case: "wrong-version", Input: "wrong-version.exe", InputSHA: digest(files["wrong-version.exe"]), RequiredSHA: digest(original), Expected: 40, Outcome: "rejected-image-identity", Published: false, OriginalAfterSHA: digest(files["wrong-version.exe"])},
		{Case: "unexpected-original-byte", Input: "original.exe", InputSHA: digest(original), RequiredSHA: digest(original), Expected: 41, Outcome: "rejected-original-bytes", Published: false, OriginalAfterSHA: digest(original)},
	}
	if !reflect.DeepEqual(observed.Static.Rejections, expectedRejections) {
		return fmt.Errorf("static rejection did not preserve input and withhold derived output")
	}
	for _, rejection := range observed.Static.Rejections {
		output, outcome := transformConstant(files[rejection.Input], rejection.RequiredSHA, rejection.Expected)
		if output != nil || outcome != rejection.Outcome {
			return fmt.Errorf("static rejection cannot be replayed from retained applicability inputs")
		}
	}
	for index, name := range []string{"original", "derived"} {
		facts, err := inspectImage(files[name+".exe"])
		if err != nil {
			return err
		}
		recorded, immediate := observed.Static.Original, "28"
		if index == 1 {
			recorded, immediate = observed.Static.Derived, "2a"
		}
		if !reflect.DeepEqual(facts, recorded) {
			return fmt.Errorf("PE structural facts contradict actual bytes")
		}
		text := string(files["objdump-"+name+".stdout"])
		if !strings.Contains(text, "file format pei-x86-64") || !strings.Contains(text, "140001000:") || !regexp.MustCompile(`b8\s+`+immediate+`\s+00\s+00\s+00\s+mov\s+\$0x`+immediate+`,%eax`).MatchString(text) || !regexp.MustCompile(`140001005:\s+c3\s+ret`).MatchString(text) {
			return fmt.Errorf("independent objdump observation does not expose the declared constant and instruction boundaries")
		}
	}
	if err := verifyTargets(contract, observed.Targets, files); err != nil {
		return err
	}
	if err := verifyNative(contract, files["native-execute.stdout"]); err != nil {
		return err
	}
	if err := verifyCoherence(contract, observed.Coherence, original); err != nil {
		return err
	}
	return verifyComposition(contract, observed.Composition, original)
}
