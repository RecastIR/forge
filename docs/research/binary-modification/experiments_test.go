package main

import (
	"bytes"
	"encoding/json"
	"os"
	"path/filepath"
	"reflect"
	"testing"
)

func testContract(t *testing.T) Contract {
	t.Helper()
	contract, _, err := loadContract(".")
	if err != nil {
		t.Fatal(err)
	}
	return contract
}

func TestSyntheticPEAndMalformedStructure(t *testing.T) {
	image := fixture()
	facts, err := inspectImage(image)
	if err != nil || facts.Immediate != 40 || facts.Base != imageBase || facts.Entry != 0x1000 {
		t.Fatalf("fixture structure: %+v, %v", facts, err)
	}
	for _, size := range []int{0, 64, 512, len(image) - 1} {
		if _, err := inspectImage(image[:size]); err == nil {
			t.Fatalf("accepted truncated PE of %d bytes", size)
		}
	}
	corrupt := bytes.Clone(image)
	corrupt[0x410] = 0
	if _, err := inspectImage(corrupt); err == nil {
		t.Fatal("accepted contradicted leaf unwind metadata")
	}
}

func TestTargetIdentityBoundariesAndCardinality(t *testing.T) {
	contract := testContract(t)
	images, observations := targetExperiments(fixture())
	if err := verifyTargets(contract, observations, images); err != nil {
		t.Fatal(err)
	}
	for _, row := range observations {
		if row.Request.Case == "ambiguous-signature" && !reflect.DeepEqual(row.Matches, []int{512, 528}) {
			t.Fatal("signature ambiguity lost")
		}
	}
	request := observations[0].Request
	request.Expected = ""
	if resolveTarget(request, images["original.exe"]).Outcome != "rejected-input" {
		t.Fatal("empty match pattern accepted")
	}
	request = observations[0].Request
	request.Address = ^uint64(0)
	if resolveTarget(request, images["original.exe"]).Outcome != "rejected-missing-target" {
		t.Fatal("overflowing address accepted")
	}
}

func TestTransactionalCompositionPreservesOriginalOnLateFailure(t *testing.T) {
	original := fixture()
	before := bytes.Clone(original)
	rows := compositionExperiments(original)
	if err := verifyComposition(testContract(t), rows, original); err != nil {
		t.Fatal(err)
	}
	if !bytes.Equal(original, before) {
		t.Fatal("composition mutated source snapshot")
	}
	for _, i := range []int{1, 3} {
		if len(rows[i].Stages) != 2 || rows[i].Stages[0].CandidateSHA == "" || rows[i].Published != rows[i].Original {
			t.Fatal("late failure did not discard staged modifications")
		}
	}
	patch := rows[0].Transformations[0]
	patch.WriteOffset = -1
	row := compose("invalid-offset", original, []Transformation{patch})
	if row.Stages[0].Outcome != "rejected-input" || row.Published != row.Original {
		t.Fatal("invalid offset did not fail transactionally")
	}
}

func TestStaleCodeObservationAndNoDispatchAfterInvalidation(t *testing.T) {
	original := fixture()
	rows := coherenceExperiments(original)
	if err := verifyCoherence(testContract(t), rows, original); err != nil {
		t.Fatal(err)
	}
	value := uint32(42)
	rows[4].ObservedReturn = &value
	if err := verifyCoherence(testContract(t), rows, original); err == nil {
		t.Fatal("accepted dispatch after invalidation")
	}
	code := original[textOffset : textOffset+6]
	changed := bytes.Clone(code)
	changed[1] = 43
	denied := applyCodePolicy("arbitrary-name", "immutable-admitted-code", code, changed, 1, digest(code))
	if denied.Dispatch != "rejected-write-before-publication" || denied.PublishedCode != rows[0].OriginalCode || denied.ObservedReturn != nil {
		t.Fatal("immutable-code decision depends on case label rather than changed bytes")
	}
	stale := applyCodePolicy("also-arbitrary", "version-check-only-model-no-recompilation", code, code, 1, digest(changed))
	if stale.Dispatch != "rejected-stale-version" || stale.ObservedReturn != nil {
		t.Fatal("dispatch did not compare actual live code identity with compiled identity")
	}
	valid := applyCodePolicy("invalidated-dispatch", "version-check-only-model-no-recompilation", code, code, 1, digest(code))
	if valid.Dispatch != "admitted" || valid.ObservedReturn == nil || *valid.ObservedReturn != 40 {
		t.Fatal("dispatch outcome was selected from its experiment name")
	}
}

func TestStaticTransformationRejectsBeforePublishing(t *testing.T) {
	original := fixture()
	wrong := bytes.Clone(original)
	wrong[dataOffset]++
	for _, input := range []struct {
		image    []byte
		expected byte
		outcome  string
	}{{wrong, 40, "rejected-image-identity"}, {original, 41, "rejected-original-bytes"}} {
		before := bytes.Clone(input.image)
		output, outcome := transformConstant(input.image, digest(original), input.expected)
		if output != nil || outcome != input.outcome || !bytes.Equal(input.image, before) {
			t.Fatal("static transformation published or mutated input on failed applicability")
		}
	}
}

func TestChangedBehaviorObserverRejectsPreservedPropertyRegressions(t *testing.T) {
	contract := testContract(t)
	valid := NativeObservation{Case: "replacement", Status: "returned", GuestEntry: imageBase + 0x1000, ArgumentCount: 1, Invoked: 1, Argument: 7, Result: 12, RBX: contract.PreservedRBX, Flags: contract.PreservedFlags, RSP: contract.PreservedRSP, Memory: []uint64{12, contract.MemoryGuard}}
	if !modifiedBehavior(contract, valid) {
		t.Fatal("positive changed-behavior control rejected")
	}
	mutations := []func(*NativeObservation){
		func(row *NativeObservation) { row.RBX ^= 1 },
		func(row *NativeObservation) { row.Flags ^= 1 },
		func(row *NativeObservation) { row.RSP += 8 },
		func(row *NativeObservation) { row.Memory[1] = 0 },
		func(row *NativeObservation) { row.GuestEntry++ },
		func(row *NativeObservation) { row.ArgumentCount++ },
	}
	for index, mutate := range mutations {
		row := valid
		row.Memory = append([]uint64{}, valid.Memory...)
		mutate(&row)
		if modifiedBehavior(contract, row) {
			t.Fatalf("accepted preserved-property regression %d with correct scalar fix", index)
		}
	}
}

func copyEvidence(t *testing.T, source, destination string) {
	t.Helper()
	err := filepath.WalkDir(source, func(path string, entry os.DirEntry, err error) error {
		if err != nil {
			return err
		}
		relative, err := filepath.Rel(source, path)
		if err != nil {
			return err
		}
		if entry.IsDir() {
			return os.MkdirAll(filepath.Join(destination, relative), 0o755)
		}
		content, err := os.ReadFile(path)
		if err != nil {
			return err
		}
		return writeFile(filepath.Join(destination, relative), content)
	})
	if err != nil {
		t.Fatal(err)
	}
}

func TestRetainedEvidenceRejectsMissingAndRehashedContradictions(t *testing.T) {
	source := "evidence/linux-x86_64-v1"
	if _, err := os.Stat(filepath.Join(source, "receipt.json")); err != nil {
		t.Skip("capture is not present yet; run again after retained capture")
	}
	if err := verify(".", source); err != nil {
		t.Fatal(err)
	}
	mutations := map[string]func(string, *Receipt){
		"missing-artifact":      func(out string, receipt *Receipt) { _ = os.Remove(filepath.Join(out, "original.exe")) },
		"missing-command":       func(out string, receipt *Receipt) { receipt.Commands = receipt.Commands[:7] },
		"empty-arguments":       func(out string, receipt *Receipt) { receipt.Commands[1].Arguments = nil },
		"unrelated-build-input": func(out string, receipt *Receipt) { receipt.Commands[6].Arguments[7] = "/tmp/unrelated.c" },
		"omitted-blocked-lane":  func(out string, receipt *Receipt) { receipt.Blocked = receipt.Blocked[:4] },
		"promoted-blocked-lane": func(out string, receipt *Receipt) { receipt.Blocked[0].Classification = "passed" },
		"rehashed-return-only-observer": func(out string, receipt *Receipt) {
			path := filepath.Join(out, "native-execute.stdout")
			raw, _ := os.ReadFile(path)
			rows, _ := nativeObservations(raw)
			rows[1].RBX ^= 1
			var rewritten []byte
			for _, row := range rows {
				line, _ := json.Marshal(row)
				rewritten = append(rewritten, append(line, '\n')...)
			}
			_ = writeFile(path, rewritten)
			receipt.Artifacts["native-execute.stdout"] = identity(rewritten)
		},
		"rehashed-incomplete-target-inventory": func(out string, receipt *Receipt) {
			path := filepath.Join(out, "observations.json")
			raw, _ := os.ReadFile(path)
			var observed Observations
			_ = json.Unmarshal(raw, &observed)
			observed.Targets = observed.Targets[:7]
			_ = writeJSON(path, observed)
			raw, _ = os.ReadFile(path)
			receipt.Artifacts["observations.json"] = identity(raw)
		},
		"rehashed-contradictory-transformation": func(out string, receipt *Receipt) {
			path := filepath.Join(out, "transformation.txt")
			raw, _ := os.ReadFile(path)
			raw = bytes.ReplaceAll(raw, []byte("replacement=2a"), []byte("replacement=2b"))
			_ = writeFile(path, raw)
			receipt.Artifacts["transformation.txt"] = identity(raw)
			observationPath := filepath.Join(out, "observations.json")
			observations, _ := os.ReadFile(observationPath)
			var observed Observations
			_ = json.Unmarshal(observations, &observed)
			observed.Static.Transformation = digest(raw)
			_ = writeJSON(observationPath, observed)
			observations, _ = os.ReadFile(observationPath)
			receipt.Artifacts["observations.json"] = identity(observations)
		},
		"rehashed-malformed-wrong-version": func(out string, receipt *Receipt) {
			path := filepath.Join(out, "wrong-version.exe")
			raw := []byte("not an executable, but would also fail an image-identity check")
			_ = writeFile(path, raw)
			receipt.Artifacts["wrong-version.exe"] = identity(raw)
			observationPath := filepath.Join(out, "observations.json")
			observations, _ := os.ReadFile(observationPath)
			var observed Observations
			_ = json.Unmarshal(observations, &observed)
			observed.Static.Rejections[0].InputSHA = digest(raw)
			observed.Static.Rejections[0].OriginalAfterSHA = digest(raw)
			_ = writeJSON(observationPath, observed)
			observations, _ = os.ReadFile(observationPath)
			receipt.Artifacts["observations.json"] = identity(observations)
		},
		"rehashed-producer": func(out string, receipt *Receipt) {
			path := filepath.Join(out, "producer", "fixtures", "native-probe.c")
			raw, _ := os.ReadFile(path)
			raw = append(raw, []byte("\n/* unaudited modification */\n")...)
			_ = writeFile(path, raw)
			receipt.Producer["fixtures/native-probe.c"] = identity(raw)
		},
	}
	for name, mutate := range mutations {
		t.Run(name, func(t *testing.T) {
			out := t.TempDir()
			copyEvidence(t, source, out)
			raw, _ := os.ReadFile(filepath.Join(out, "receipt.json"))
			var receipt Receipt
			if err := json.Unmarshal(raw, &receipt); err != nil {
				t.Fatal(err)
			}
			mutate(out, &receipt)
			if err := writeJSON(filepath.Join(out, "receipt.json"), receipt); err != nil {
				t.Fatal(err)
			}
			if err := verify(".", out); err == nil {
				t.Fatal("accepted missing or contradictory retained evidence")
			}
		})
	}
}
