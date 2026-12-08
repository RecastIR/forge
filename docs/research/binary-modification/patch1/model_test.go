package main

import (
	"bytes"
	"encoding/binary"
	"encoding/json"
	"os"
	"reflect"
	"testing"
)

func TestCoreE1ThroughE5(t *testing.T) {
	seen := map[string]bool{}
	rows := CoreExperiments()
	expected := loadReviewedInventory(t).Core
	if len(rows) != len(expected) {
		t.Fatalf("incomplete case inventory: got %d, require %d", len(rows), len(expected))
	}
	for _, row := range rows {
		t.Run(row.Case, func(t *testing.T) {
			if seen[row.Case] {
				t.Fatal("duplicate expected case")
			}
			seen[row.Case] = true
			want, known := expected[row.Case]
			if !known || row.Expected != want || !row.Passed || row.Actual != want || !row.OriginalUnchanged || row.OriginalObservationScope != "independent-known-bounded-harness-fixture" {
				t.Fatalf("expected %s, got %+v", row.Expected, row)
			}
		})
	}
}

// The same reviewed catalog is bound by historical validation to the selected
// producer commit. It is a test input, never a transformation recipe.
type reviewedCaseInventory struct {
	Schema        string            `json:"schema"`
	Core          map[string]string `json:"core_cases"`
	Qualification map[string]string `json:"qualification_cases"`
	Provenance    map[string]string `json:"provenance_cases"`
	BoundedWork   map[string]string `json:"bounded_work_cases"`
}

func loadReviewedInventory(t *testing.T) reviewedCaseInventory {
	t.Helper()
	raw, err := os.ReadFile("inventory-v2.json")
	if err != nil {
		t.Fatal(err)
	}
	var inventory reviewedCaseInventory
	decoder := json.NewDecoder(bytes.NewReader(raw))
	decoder.DisallowUnknownFields()
	if err := decoder.Decode(&inventory); err != nil {
		t.Fatal(err)
	}
	if inventory.Schema != "PATCH.1a/case-inventory-v2" || len(inventory.Core) != 62 || len(inventory.Qualification) != 8 || len(inventory.Provenance) != 20 || len(inventory.BoundedWork) != 22 {
		t.Fatal("reviewed fixed case inventory changed; update the versioned contract explicitly")
	}
	oldRaw, err := os.ReadFile("inventory-v1.json")
	if err != nil {
		t.Fatal(err)
	}
	var original reviewedCaseInventory
	if err := json.Unmarshal(oldRaw, &original); err != nil {
		t.Fatal(err)
	}
	if original.Schema != "PATCH.1/case-inventory-v1" || !reflect.DeepEqual(inventory.Core, original.Core) || !reflect.DeepEqual(inventory.Qualification, original.Qualification) {
		t.Fatal("corrected inventory lost an original reviewed case or expectation")
	}
	return inventory
}

func TestIndependentDerivedBytesAndFullInstructionApplicability(t *testing.T) {
	original := SyntheticImage()
	request, err := DefaultRequest(original)
	if err != nil {
		t.Fatal(err)
	}
	plan, _, err := ResolvePlan(original, request)
	if err != nil {
		t.Fatal(err)
	}
	derived, receipt, err := ExecutePlan(original, plan, nil)
	if err != nil {
		t.Fatal(err)
	}
	want := bytes.Clone(original)
	want[513] = 42
	if !bytes.Equal(derived.Bytes(), want) || len(receipt.Stages) != 1 {
		t.Fatal("derived bytes differ outside intended immediate")
	}
	stage := receipt.Stages[0]
	if stage.Expected != "b828000000" || stage.Observed != stage.Expected || stage.Replacement != "b82a000000" || !reflect.DeepEqual(stage.Changed, []ByteExtent{{513, 1}}) {
		t.Fatalf("complete encoding predicate / exact changed extent lost: %+v", stage)
	}
	if derived.Identity() == receipt.Original || receipt.Final != derived.Identity() {
		t.Fatal("content and original-derived association lost")
	}
	// The immediate alone is insufficient even when it contains the changed byte.
	request.Operations[0].Locator.FileOffset = pointer(513)
	request.Operations[0].Expected = []byte{40}
	request.Operations[0].Replacement = []byte{42}
	if _, _, err := ResolvePlan(original, request); FailureCode(err) != "invalid-instruction-boundary" {
		t.Fatalf("accepted immediate-interior predicate: %v", err)
	}
}

func TestResolvedPlanOwnsDescriptionAndReadViews(t *testing.T) {
	original := SyntheticImage()
	request, _ := DefaultRequest(original)
	plan, _, err := ResolvePlan(original, request)
	if err != nil {
		t.Fatal(err)
	}
	view := plan.View()
	request.Operations[0].Expected[0] = 0
	request.Operations[0].Replacement[1] = 99
	*request.Operations[0].Locator.FileOffset = 0
	view.Operations[0].Replacement[1] = 11
	*view.Operations[0].Locator.FileOffset = 9999
	view.Selection[0].Selected = false
	derived, receipt, err := ExecutePlan(original, plan, nil)
	if err != nil || derived.Bytes()[513] != 42 || receipt.Stages[0].Offset != 512 {
		t.Fatalf("resolved plan borrowed mutable description/view storage: %v", err)
	}
	derived.Bytes()[513] = 100
	if original[513] != 40 || receipt.Stages[0].Replacement != "b82a000000" || derived.Bytes()[513] != 42 || imageIdentity(derived.Bytes()) != derived.Identity() {
		t.Fatal("returned candidate borrows original or receipt storage")
	}
	second, _, err := ExecutePlan(original, plan, nil)
	if err != nil || second.Bytes()[513] != 42 {
		t.Fatal("caller mutation changed later execution")
	}
}

func TestExcludedDescriptionsRemainResourceBounded(t *testing.T) {
	mutations := []struct {
		name   string
		change func(*Operation)
		code   string
	}{
		{"expected", func(op *Operation) { op.Expected = make([]byte, 65) }, "resource-limit-target"},
		{"replacement", func(op *Operation) { op.Replacement = make([]byte, 65) }, "resource-limit-target"},
		{"stage-input", func(op *Operation) { op.AppliesTo = string(make([]byte, 65)) }, "resource-limit-metadata"},
		{"address-domain", func(op *Operation) { op.Locator.Domain = string(make([]byte, 17)) }, "resource-limit-metadata"},
		{"prerequisites", func(op *Operation) { op.Prerequisites = make([]uint64, 33) }, "resource-limit-metadata"},
	}
	for _, mutation := range mutations {
		t.Run(mutation.name, func(t *testing.T) {
			image := SyntheticImage()
			request, _ := DefaultRequest(image)
			excluded := Operation{Optional: true, Selected: false, Kind: "data"}
			mutation.change(&excluded)
			request.Operations = append(request.Operations, excluded)
			if _, _, err := ResolvePlan(image, request); FailureCode(err) != mutation.code {
				t.Fatalf("excluded request escaped bound: %v", err)
			}
		})
	}
}

func TestFixedHeadersBoundPEReaderBeforeFollowingMetadata(t *testing.T) {
	for _, offset := range []int{60, 140, 144, 392 + 24, 392 + 28, 392 + 32} {
		image := SyntheticImage()
		binary.LittleEndian.PutUint32(image[offset:], ^uint32(0))
		if _, err := IdentifyImage(image); err == nil {
			t.Fatalf("followed unmodeled metadata at %#x", offset)
		}
	}
}

func TestPlanStorageCorruptionCannotBypassResolution(t *testing.T) {
	mutations := []struct {
		name  string
		apply func(*ResolvedPlan)
	}{
		{"digest", func(plan *ResolvedPlan) { plan.id = "forged" }},
		{"offset", func(plan *ResolvedPlan) { plan.operations[0].Offset = 0 }},
		{"region", func(plan *ResolvedPlan) { plan.operations[0].Region = ".data" }},
		{"output", func(plan *ResolvedPlan) { plan.operations[0].Output = plan.original }},
		{"operation-id", func(plan *ResolvedPlan) { plan.operations[0].ID = "forged" }},
		{"inventory-index", func(plan *ResolvedPlan) { plan.operations[0].InventoryIndex = 9999 }},
	}
	for _, mutation := range mutations {
		t.Run(mutation.name, func(t *testing.T) {
			image := SyntheticImage()
			request, _ := DefaultRequest(image)
			plan, _, err := ResolvePlan(image, request)
			if err != nil {
				t.Fatal(err)
			}
			mutation.apply(plan)
			derived, receipt, err := ExecutePlan(image, plan, nil)
			if err == nil || derived != nil || receipt.ID != "" || receipt.Final != (ImageIdentity{}) {
				t.Fatal("corrupt resolved plan published success")
			}
		})
	}
}

func TestStageInputsOrderingAndLateFailure(t *testing.T) {
	image := SyntheticImage()
	before := bytes.Clone(image)
	request := dataRequest(image, 0x600, 0x601)
	plan, _, err := ResolvePlan(image, request)
	if err != nil {
		t.Fatal(err)
	}
	derived, receipt, err := ExecutePlan(image, plan, nil)
	if err != nil {
		t.Fatal(err)
	}
	if receipt.Stages[1].Input != receipt.Stages[0].Output || receipt.Stages[1].Order != 1 || derived.Bytes()[0x600] != 11 || derived.Bytes()[0x601] != 12 {
		t.Fatal("stage sequence does not bind actual intermediate image")
	}
	request.Operations[1].Expected[0] = 99
	bad, observed, err := ResolvePlan(image, request)
	if FailureCode(err) != "unexpected-original-bytes" || bad != nil || observed.Completed != 1 || observed.SuccessReceipt || !bytes.Equal(image, before) {
		t.Fatal("late applicability failure lost atomicity or its private-stage observation")
	}
	if observed.Candidate == nil || *observed.Candidate != contentIdentity(candidateForData(image, 0x600)) {
		t.Fatal("retained failed candidate observation is not the actual private image")
	}
}

func TestFinalValidationCannotPublishOrMutateCandidate(t *testing.T) {
	image := SyntheticImage()
	request, _ := DefaultRequest(image)
	plan, _, _ := ResolvePlan(image, request)
	derived, failed, err := ExecutePlan(image, plan, func(candidate []byte) error {
		if candidate[513] != 42 {
			t.Fatal("validator did not observe fully prepared candidate")
		}
		return failure("independent-rejection")
	})
	if FailureCode(err) != "downstream-validation-failed" || derived != nil || failed.ID != "" || failed.Final != (ImageIdentity{}) || len(failed.Stages) != 1 || image[513] != 40 {
		t.Fatal("failed final validation published success or discarded failure context")
	}
	derived, _, err = ExecutePlan(image, plan, func(candidate []byte) error {
		candidate[513] = 99
		return nil
	})
	if err != nil || derived.Bytes()[513] != 42 {
		t.Fatal("downstream validator borrowed mutable private candidate")
	}
}

func TestSelectedRangesAndWholeFixtureMetadataClosure(t *testing.T) {
	for _, offset := range []int{0, 60, 134, 0x188 + 12, 0x400, 0x408, 0x420, 0x430} {
		image := SyntheticImage()
		image[offset] ^= 1
		if _, err := IdentifyImage(image); err == nil {
			t.Fatalf("accepted unmodeled structural/loader fact at %#x", offset)
		}
	}
	// The raw section exists but its virtual tail has no input bytes.
	image := SyntheticImage()
	request := dataRequest(image, 0x7ff)
	request.Operations[0].Locator = Locator{Domain: "rva", RVA: pointer(0x31ff)}
	if _, _, err := ResolvePlan(image, request); err != nil {
		t.Fatalf("last raw-backed byte rejected: %v", err)
	}
	request.Operations[0].Expected = []byte{0, 0}
	request.Operations[0].Replacement = []byte{1, 1}
	if _, _, err := ResolvePlan(image, request); FailureCode(err) != "unbacked-target" {
		t.Fatalf("accepted extent crossing into zero fill: %v", err)
	}
}

func TestCanonicalIdentityEncodingVectors(t *testing.T) {
	// Independently calculated with Python hashlib and integer.to_bytes, not the
	// model encoder. These pin domain/length framing and lowercase SHA-256.
	vectors := []struct {
		domain  string
		payload []byte
		want    string
	}{
		{"test", nil, "c3ce5ba5bfb803b9c0c917e76f8c9f8fea6f3a81590b3eac8b0e116f38f3cae2"},
		{"test", []byte("abc"), "e4777d5f4ed5ae754322f554cf7d80cbfb1c8dba4f4e1254cad87a543cafe0c0"},
		{"other", []byte("abc"), "684a5906d907dd40760e52419b33538ed5547aee7e1d7b78230229a15643b43b"},
	}
	for _, vector := range vectors {
		if got := newIdentity(vector.domain, vector.payload); got != vector.want {
			t.Fatalf("canonical vector %s: %s", vector.domain, got)
		}
	}
	if contentIdentity([]byte("abc")) != (ContentIdentity{SHA256: "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad", Length: 3}) {
		t.Fatal("raw content digest is not ordinary SHA-256")
	}
	var encoded identityEncoder
	encoded.number(0x0102030405060708)
	encoded.optional(nil)
	encoded.optional(pointer(0))
	want := []byte{1, 2, 3, 4, 5, 6, 7, 8, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0}
	if !bytes.Equal(encoded.bytes, want) {
		t.Fatal("fixed numeric and optional-address encoding changed")
	}
}

func TestIndependentCompleteIdentityVectors(t *testing.T) {
	// These constants were calculated separately in Python using literal field
	// order, struct.pack('>Q'), UTF-8 strings, and hashlib. The external procedure
	// consumes the authored fixture bytes, not any model identity helper.
	image := SyntheticImage()
	request, _ := DefaultRequest(image)
	plan, _, err := ResolvePlan(image, request)
	if err != nil {
		t.Fatal(err)
	}
	derived, receipt, err := ExecutePlan(image, plan, nil)
	if err != nil {
		t.Fatal(err)
	}
	pairs := []struct{ role, actual, expected string }{
		{"original-content", contentIdentity(image).SHA256, "7d638dce4bc62cc9b1825a1731e596cde941fede42011f883005e8965eab7111"},
		{"original-interpretation", plan.original.ID, "69e065410081134c1a1e430c6b0a35ee63789824aae32462ce0311da6c034433"},
		{"derived-content", derived.Identity().Content.SHA256, "4e9ce09048b3a080e65c9b0c067d6557140cd034f6223469c9986693ccb0f47c"},
		{"derived-interpretation", derived.Identity().ID, "32ec9f98496d317b76de1bbbbe94e7f9faf95649717938b2bfc2693df335a727"},
		{"operation", plan.operations[0].ID, "fa0f0f4b6197a6d742c9f864395a656909ec533da4ddbbc60e09fca0117a4f82"},
		{"plan", plan.ID(), "0384f9d367692b9458fa47e6e6cf01afd08c1230b5dd9b1920a64b35b0912fe0"},
		{"stage", receipt.Stages[0].ID, "d841077c52345fab9c7b56e6afe433be7365435516c3bd123dab5eb64840de5e"},
		{"receipt", receipt.ID, "afa0f7eef7577325d7ffad761592ba75f8588c49b3e90dcc735e10d2d69a5147"},
	}
	for _, pair := range pairs {
		if pair.actual != pair.expected {
			t.Fatalf("%s identity changed: %s", pair.role, pair.actual)
		}
	}
}

func TestChangedByteExtentsAreMaximalExactRuns(t *testing.T) {
	want := []ByteExtent{{11, 2}, {15, 1}, {17, 1}}
	if got := changedExtents(10, []byte{0, 0, 0, 0, 0, 0, 0, 0}, []byte{0, 1, 2, 0, 0, 3, 0, 4}); !reflect.DeepEqual(got, want) {
		t.Fatalf("changed extents: %+v", got)
	}
}

func TestOriginalInstructionAndReplacementBothAdmitTheFiniteForm(t *testing.T) {
	image := SyntheticImage()
	image[0x200] = 0xb9
	if _, err := IdentifyImage(image); FailureCode(err) != "unsupported-instruction-encoding" {
		t.Fatalf("original unsupported form admitted: %v", err)
	}
	image = SyntheticImage()
	binary.LittleEndian.PutUint32(image[0x201:], 0xffffffff)
	request, _ := DefaultRequest(image)
	request.Operations[0].Replacement = []byte{0xb8, 0, 0, 0, 0}
	plan, _, err := ResolvePlan(image, request)
	if err != nil {
		t.Fatal(err)
	}
	derived, _, err := ExecutePlan(image, plan, nil)
	if err != nil || !bytes.Equal(derived.Bytes()[512:518], []byte{0xb8, 0, 0, 0, 0, 0xc3}) {
		t.Fatal("finite form does not handle full unsigned immediate byte domain")
	}
}
