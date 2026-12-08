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
	"path/filepath"
	"reflect"
	"regexp"
	"strings"
)

func decodeStrict(data []byte, value any) error {
	if err := rejectDuplicateJSONKeys(data); err != nil {
		return err
	}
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
	if !safeHistoricalMember(name) {
		return nil, fmt.Errorf("unsafe retained path %q", name)
	}
	path := filepath.Join(root, name)
	info, err := os.Lstat(path)
	if err != nil {
		return nil, incompletef("retained file unavailable: %s: %v", name, err)
	}
	if !info.Mode().IsRegular() {
		return nil, fmt.Errorf("nonregular retained file %q", name)
	}
	if err := validateRetainedIdentity(expected); err != nil {
		return nil, fmt.Errorf("identity for %s: %w", name, err)
	}
	content, err := os.ReadFile(path)
	if err != nil {
		return nil, incompletef("retained file unavailable: %s: %v", name, err)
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
	return observation.Status == "returned" && observation.Invoked == 1 && observation.ArgumentCount == 1 && observation.Argument == contract.Argument && observation.GuestEntry == historicalV1ImageBase+0x1000 && observation.Result == expected && observation.RBX == contract.PreservedRBX && observation.Flags == contract.PreservedFlags && observation.RSP == contract.PreservedRSP && reflect.DeepEqual(observation.Memory, []uint64{expected, contract.MemoryGuard})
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
		if row.Case != contract.Substitutions[i] || row.GuestEntry != historicalV1ImageBase+0x1000 || row.Argument != contract.Argument || row.Flags != contract.PreservedFlags || row.RSP != contract.PreservedRSP || len(row.Memory) != 2 || row.Memory[1] != contract.MemoryGuard {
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
	authoritativeImages, authoritativeInputs := historicalV1TargetExperiments(files["original.exe"])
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
		if !ok || !reflect.DeepEqual(observation, historicalV1ResolveTarget(observation.Request, image)) {
			return fmt.Errorf("target result cannot be reconstructed from retained image bytes")
		}
	}
	if !reflect.DeepEqual(observations[0].Matches, []int{historicalV1TextOffset}) || !reflect.DeepEqual(observations[2].Matches, []int{historicalV1TextOffset, historicalV1TextOffset + 0x10}) || observations[6].Offset != historicalV1TextOffset {
		return fmt.Errorf("target cardinality or rebased RVA correspondence is incorrect")
	}
	return nil
}

func verifyCoherence(contract Contract, rows []CoherenceObservation, original []byte) error {
	if len(rows) != len(contract.Coherence) {
		return fmt.Errorf("coherence inventory is incomplete")
	}
	for i, row := range rows {
		if row.Case != contract.Coherence[i] || row.OriginalCode != hex.EncodeToString(original[historicalV1TextOffset:historicalV1TextOffset+6]) || row.CompiledIdentity != digest(original[historicalV1TextOffset:historicalV1TextOffset+6]) || row.CompiledReturn != contract.OriginalReturn || row.DataBefore != 1 {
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
	if !reflect.DeepEqual(rows, historicalV1CoherenceExperiments(original)) {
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
	inputs := historicalV1CompositionExperiments(original)
	for i, row := range rows {
		if row.Case != contract.Composition[i] || row.Original != inputs[i].Original || !reflect.DeepEqual(row.Transformations, inputs[i].Transformations) {
			return fmt.Errorf("composition %d input inventory changed", i)
		}
		if !reflect.DeepEqual(row, historicalV1Compose(row.Case, mustDecode(row.Original), row.Transformations)) {
			return fmt.Errorf("composition trace is not reproducible from retained byte operations")
		}
	}
	for _, index := range []int{1, 2, 3} {
		if rows[index].Outcome != "rejected" || rows[index].Published != rows[index].Original || len(rows[index].Invalidates) != 0 {
			return fmt.Errorf("failed patch set published partial state")
		}
	}
	if rows[0].Outcome != "committed-model" || mustDecode(rows[0].Published)[historicalV1TextOffset+1] != 42 || mustDecode(rows[0].Published)[historicalV1DataOffset] != 2 {
		return fmt.Errorf("independent patches did not commit together")
	}
	if rows[4].Outcome != "committed-model" || mustDecode(rows[4].Published)[historicalV1TextOffset+0x11] != 2 || !contains(rows[4].Invalidates, "control-flow-proofs") || !contains(rows[4].Invalidates, "all-compilation-units") {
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

// The original E1–E6 checks use the explicitly frozen v1 semantics.
func verifyHistoricalExperimentsV1(contract Contract, files map[string][]byte) error {
	var observed Observations
	if err := decodeStrict(files["observations.json"], &observed); err != nil {
		return err
	}
	original, derived := files["original.exe"], files["derived.exe"]
	expectedTransformation := "PATCH.0 synthetic constant replacement; image SHA-256=" + digest(original) + "; file offset=513; expected=28; replacement=2a\n"
	if string(files["transformation.txt"]) != expectedTransformation {
		return fmt.Errorf("transformation receipt does not describe the reviewed image, offset and byte substitution")
	}
	if !bytes.Equal(original, historicalV1Fixture()) || len(original) != len(derived) || observed.Static.OriginalSHA != digest(original) || observed.Static.OriginalAfterSHA != digest(original) || observed.Static.DerivedSHA != digest(derived) || observed.Static.Transformation != digest(files["transformation.txt"]) || observed.Static.Expected != "28" {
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
	if !reflect.DeepEqual(changes, []Change{{historicalV1TextOffset + 1, 40, 42}}) || !reflect.DeepEqual(changes, observed.Static.Changes) {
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
		output, outcome := historicalV1TransformConstant(files[rejection.Input], rejection.RequiredSHA, rejection.Expected)
		if output != nil || outcome != rejection.Outcome {
			return fmt.Errorf("static rejection cannot be replayed from retained applicability inputs")
		}
	}
	for index, name := range []string{"original", "derived"} {
		facts, err := historicalV1InspectImage(files[name+".exe"])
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
