package main

import (
	"bytes"
	"encoding/binary"
	"os"
	"path/filepath"
	"reflect"
)

type CoreCase struct {
	Case                     string                 `json:"case"`
	Expected                 string                 `json:"expected"`
	Actual                   string                 `json:"actual"`
	Passed                   bool                   `json:"passed"`
	OriginalBefore           ContentIdentity        `json:"original_before"`
	OriginalAfter            ContentIdentity        `json:"original_after"`
	OriginalUnchanged        bool                   `json:"original_unchanged"`
	Published                bool                   `json:"model_derived_output_returned"`
	Plan                     *PlanView              `json:"plan,omitempty"`
	Receipt                  *TransformationReceipt `json:"receipt,omitempty"`
	Failure                  *FailureObservation    `json:"failure,omitempty"`
	RelatedIdentities        []string               `json:"related_identities,omitempty"`
	OriginalObservationScope string                 `json:"original_observation_scope"`
}

func runCoreCase(id, expected string, image []byte, request PlanRequest, gate FinalValidator) CoreCase {
	if uint64(len(image)) > DefaultLimits().ImageBytes {
		return CoreCase{Case: id, Expected: expected, Actual: "harness-fixture-bound", OriginalObservationScope: "not-acquired"}
	}
	row := CoreCase{Case: id, Expected: expected, OriginalBefore: contentIdentity(image)}
	row.OriginalObservationScope = "independent-known-bounded-harness-fixture"
	plan, failed, err := ResolvePlan(image, request)
	if err != nil {
		row.Failure = &failed
	} else {
		view := plan.View()
		row.Plan = &view
		work := newProcessing(image, planRequestHeader(plan))
		derived, receipt, executeError := executePlanWithWork(image, plan, gate, work)
		err, row.Receipt, row.Published = executeError, &receipt, derived != nil
		if err != nil {
			failed := work.last
			row.Failure = &failed
		}
		if err == nil {
			err = VerifyReceipt(image, request, receipt)
		}
	}
	row.Actual = FailureCode(err)
	row.OriginalAfter = contentIdentity(image)
	row.OriginalUnchanged = row.OriginalBefore == row.OriginalAfter
	row.Passed = row.Actual == expected && row.OriginalUnchanged
	if err != nil {
		row.Passed = row.Passed && !row.Published && (row.Receipt == nil || (row.Receipt.ID == "" && row.Receipt.Final == (ImageIdentity{}) && row.Receipt.Outcome == "failed"))
	}
	return row
}

func dataRequest(image []byte, offsets ...uint64) PlanRequest {
	identity := imageIdentity(image)
	request := PlanRequest{Contract: ContractVersion, Profile: ModelProfile, Guest: ModelGuest, Original: identity, Limits: DefaultLimits()}
	candidate := bytes.Clone(image)
	for _, offset := range offsets {
		request.Operations = append(request.Operations, Operation{
			Kind: "data", Selected: true, AppliesTo: imageIdentity(candidate).ID,
			Locator:  Locator{Domain: "file", FileOffset: pointer(offset)},
			Expected: []byte{candidate[offset]}, Replacement: []byte{candidate[offset] + 10},
		})
		candidate[offset] += 10
	}
	return request
}

func booleanCoreCase(id, expected string, condition bool, image []byte, identities ...string) CoreCase {
	if uint64(len(image)) > DefaultLimits().ImageBytes {
		return CoreCase{Case: id, Expected: expected, Actual: "harness-fixture-bound", OriginalObservationScope: "not-acquired"}
	}
	actual := expected
	if !condition {
		actual = "contract-assertion-failed"
	}
	return CoreCase{Case: id, Expected: expected, Actual: actual, Passed: condition, OriginalBefore: contentIdentity(image), OriginalAfter: contentIdentity(image), OriginalUnchanged: true, RelatedIdentities: identities, OriginalObservationScope: "independent-known-bounded-harness-fixture"}
}

// CoreExperiments has a fixed E1–E5 inventory. The case expectations below are
// authored independently of implementation outcomes; capture retains both.
func CoreExperiments() []CoreCase {
	image := SyntheticImage()
	base, err := DefaultRequest(image)
	if err != nil {
		return []CoreCase{booleanCoreCase("E1.fixture", "success", false, image)}
	}
	var rows []CoreCase
	add := func(id, expected string, change func(*PlanRequest)) {
		request, _ := DefaultRequest(image)
		if change != nil {
			change(&request)
		}
		rows = append(rows, runCoreCase(id, expected, image, request, nil))
	}
	rows = append(rows, physicalIdentityCases(image)...)
	changed := bytes.Clone(image)
	changed[0x600]++
	rows = append(rows, runCoreCase("E1.original-derived-separation", "success", image, base, nil))
	rows = append(rows, equalContentDifferentPlans(image))
	add("E1.incorrect-image-identity", "incorrect-image-identity", func(request *PlanRequest) { request.Original.Content.SHA256 = contentIdentity(changed).SHA256 })
	add("E1.forged-interpretation", "incorrect-image-identity", func(request *PlanRequest) { request.Original.Guest = "other-guest" })

	add("E2.exact-file-offset", "success", nil)
	add("E2.exact-rva", "success", func(request *PlanRequest) {
		request.Operations[0].Locator = Locator{Domain: "rva", RVA: pointer(0x1000)}
	})
	add("E2.agreeing-locators", "success", func(request *PlanRequest) {
		request.Operations[0].Locator = Locator{Domain: "both", FileOffset: pointer(0x200), RVA: pointer(0x1000)}
	})
	add("E2.contradictory-locators", "contradictory-locators", func(request *PlanRequest) {
		request.Operations[0].Locator = Locator{Domain: "both", FileOffset: pointer(0x200), RVA: pointer(0x1001)}
	})
	add("E2.out-of-bounds", "out-of-bounds-target", func(request *PlanRequest) { request.Operations[0].Locator.FileOffset = pointer(2047) })
	add("E2.overflow", "overflowing-extent", func(request *PlanRequest) { request.Operations[0].Locator.FileOffset = pointer(^uint64(0) - 1) })
	add("E2.unbacked-section", "unbacked-target", func(request *PlanRequest) {
		request.Operations[0].Locator = Locator{Domain: "rva", RVA: pointer(0x3200)}
	})
	add("E2.unexpected-bytes", "unexpected-original-bytes", func(request *PlanRequest) { request.Operations[0].Expected[1] = 41 })
	add("E2.instruction-interior", "invalid-instruction-boundary", func(request *PlanRequest) { request.Operations[0].Locator.FileOffset = pointer(0x201) })
	add("E2.invalid-address-domain", "invalid-address-domain", func(request *PlanRequest) { request.Operations[0].Locator.Domain = "guest-va" })
	add("E2.missing-locator", "invalid-address-domain", func(request *PlanRequest) { request.Operations[0].Locator.FileOffset = nil })
	add("E2.rva-width", "out-of-range-rva", func(request *PlanRequest) {
		request.Operations[0].Locator = Locator{Domain: "rva", RVA: pointer(1 << 32)}
	})
	ambiguous := bytes.Clone(image)
	binary.LittleEndian.PutUint32(ambiguous[392+40+20:], 0x200)
	ambiguousRequest := base
	ambiguousRequest.Original = imageIdentity(ambiguous)
	rows = append(rows, runCoreCase("E2.ambiguous-mapping", "ambiguous-section-mapping", ambiguous, ambiguousRequest, nil))

	rows = append(rows, runCoreCase("E3.guest-data", "success", image, dataRequest(image, 0x600), nil))
	add("E3.complete-instruction", "success", nil)
	add("E3.unsupported-encoding", "unsupported-instruction-encoding", func(request *PlanRequest) { request.Operations[0].Replacement[0] = 0xb9 })
	add("E3.changed-instruction-length", "replacement-length", func(request *PlanRequest) {
		request.Operations[0].Replacement = append(request.Operations[0].Replacement, 0x90)
	})
	add("E3.control-flow", "unsupported-instruction-encoding", func(request *PlanRequest) { request.Operations[0].Replacement[0] = 0xe9 })
	add("E3.loader-directory", "unsupported-target-region", func(request *PlanRequest) { request.Operations = dataRequest(image, 0x400).Operations })
	add("E3.transitive-unwind", "unsupported-target-region", func(request *PlanRequest) { request.Operations = dataRequest(image, 0x420).Operations })
	add("E3.headers", "unsupported-target-region", func(request *PlanRequest) { request.Operations = dataRequest(image, 0x100).Operations })
	add("E3.partial-instruction", "incomplete-instruction", func(request *PlanRequest) {
		request.Operations[0].Expected = []byte{0xb8}
		request.Operations[0].Replacement = []byte{0xb9}
	})
	structural := append(bytes.Clone(image), byte(0))
	structuralRequest := base
	structuralRequest.Original = imageIdentity(structural)
	rows = append(rows, runCoreCase("E3.structural-image-change", "unsupported-image-structure", structural, structuralRequest, nil))
	add("E3.no-op", "no-op-excluded", func(request *PlanRequest) {
		request.Operations[0].Replacement = bytes.Clone(request.Operations[0].Expected)
	})
	add("E3.executable-script", "unsupported-operation", func(request *PlanRequest) { request.Operations[0].Kind = "shell-hook" })

	add("E4.single-operation", "success", nil)
	rows = append(rows, runCoreCase("E4.independent-operations", "success", image, dataRequest(image, 0x600, 0x601), nil))
	rows = append(rows, runCoreCase("E4.overlap", "overlapping-targets", image, dataRequest(image, 0x600, 0x600), nil))
	prerequisite := dataRequest(image, 0x600, 0x601)
	prerequisite.Operations[1].Prerequisites = []uint64{0}
	rows = append(rows, runCoreCase("E4.present-prerequisite", "success", image, prerequisite, nil))
	prerequisite.Operations[1].Prerequisites = []uint64{2}
	rows = append(rows, runCoreCase("E4.missing-prerequisite", "missing-prerequisite", image, prerequisite, nil))
	late := dataRequest(image, 0x600, 0x601)
	late.Operations[1].Expected[0]++
	rows = append(rows, runCoreCase("E4.late-applicability", "unexpected-original-bytes", image, late, nil))
	rows = append(rows, runCoreCase("E4.final-validation", "downstream-validation-failed", image, base, func([]byte) error { return failure("independent-downstream-rejection") }))
	stage := dataRequest(image, 0x600, 0x601)
	stage.Operations[1].AppliesTo = base.Original.ID
	rows = append(rows, runCoreCase("E4.original-used-as-stage", "incorrect-stage-input", image, stage, nil))
	optional := dataRequest(image, 0x600)
	optional.Operations = append(optional.Operations, Operation{Kind: "data", Optional: true, Selected: false, Locator: Locator{Domain: "file", FileOffset: pointer(9999)}})
	rows = append(rows, runCoreCase("E4.optional-excluded", "success", image, optional, nil))
	optional.Operations[1] = Operation{Kind: "data", Optional: true, Selected: true, AppliesTo: imageIdentity(candidateForData(image, 0x600)).ID, Expected: []byte{1}, Replacement: []byte{2}, Locator: Locator{Domain: "file", FileOffset: pointer(9999)}}
	rows = append(rows, runCoreCase("E4.selected-optional-missing", "out-of-bounds-target", image, optional, nil))
	add("E4.required-unselected", "required-operation-unselected", func(request *PlanRequest) { request.Operations[0].Selected = false })
	add("E4.empty-selection", "empty-selection", func(request *PlanRequest) {
		request.Operations[0].Selected = false
		request.Operations[0].Optional = true
	})
	rows = append(rows, resourceExperiments(image)...)
	rows = append(rows, provenanceExperiments(image)...)
	return rows
}

func candidateForData(image []byte, offset uint64) []byte {
	copy := bytes.Clone(image)
	copy[offset] += 10
	return copy
}

func physicalIdentityCases(image []byte) []CoreCase {
	row := booleanCoreCase("E1.same-bytes-different-physical-sources", "same-content-distinct-files", false, image)
	replacementRow := booleanCoreCase("E1.same-filename-different-bytes", "different-content", false, image)
	directory, err := os.MkdirTemp("", "forge-patch1-identity-")
	if err != nil {
		return []CoreCase{row, replacementRow}
	}
	defer os.RemoveAll(directory)
	first, second := filepath.Join(directory, "first.exe"), filepath.Join(directory, "second.exe")
	if os.WriteFile(first, image, 0o600) != nil || os.WriteFile(second, image, 0o600) != nil {
		return []CoreCase{row, replacementRow}
	}
	firstInfo, firstError := os.Stat(first)
	secondInfo, secondError := os.Stat(second)
	firstBytes, firstRead := os.ReadFile(first)
	secondBytes, secondRead := os.ReadFile(second)
	passed := firstError == nil && secondError == nil && firstRead == nil && secondRead == nil && !os.SameFile(firstInfo, secondInfo) && imageIdentity(firstBytes) == imageIdentity(secondBytes)
	row = booleanCoreCase(row.Case, row.Expected, passed, image, imageIdentity(firstBytes).ID, imageIdentity(secondBytes).ID)
	changed := bytes.Clone(image)
	changed[0x600]++
	if err := os.WriteFile(first, changed, 0o600); err != nil {
		return []CoreCase{row, replacementRow}
	}
	replaced, err := os.ReadFile(first)
	passed = err == nil && bytes.Equal(replaced, changed) && imageIdentity(firstBytes) != imageIdentity(replaced)
	replacementRow = booleanCoreCase(replacementRow.Case, replacementRow.Expected, passed, image, imageIdentity(firstBytes).ID, imageIdentity(replaced).ID)
	return []CoreCase{row, replacementRow}
}

func equalContentDifferentPlans(image []byte) CoreCase {
	first, _, firstError := ResolvePlan(image, dataRequest(image, 0x600, 0x601))
	second, _, secondError := ResolvePlan(image, dataRequest(image, 0x601, 0x600))
	if firstError != nil || secondError != nil {
		return booleanCoreCase("E1.different-plans-identical-derived", "same-content-different-provenance", false, image)
	}
	one, oneReceipt, oneError := ExecutePlan(image, first, nil)
	two, twoReceipt, twoError := ExecutePlan(image, second, nil)
	passed := oneError == nil && twoError == nil && bytes.Equal(one.Bytes(), two.Bytes()) && one.Identity() == two.Identity() && first.ID() != second.ID() && oneReceipt.ID != twoReceipt.ID
	return booleanCoreCase("E1.different-plans-identical-derived", "same-content-different-provenance", passed, image, first.ID(), second.ID(), oneReceipt.ID, twoReceipt.ID)
}

func resourceExperiments(image []byte) []CoreCase {
	var rows []CoreCase
	add := func(id, expected string, change func(*PlanRequest)) {
		request, _ := DefaultRequest(image)
		change(&request)
		rows = append(rows, runCoreCase(id, expected, image, request, nil))
	}
	add("E4.limit-image", "resource-limit-image", func(request *PlanRequest) { request.Limits.ImageBytes = 1024 })
	add("E4.limit-operation-count", "resource-limit-operations", func(request *PlanRequest) { request.Operations = make([]Operation, 33) })
	add("E4.limit-target", "resource-limit-target", func(request *PlanRequest) {
		request.Operations[0].Expected = make([]byte, 65)
		request.Operations[0].Replacement = make([]byte, 65)
	})
	add("E4.limit-total-target", "resource-limit-target", func(request *PlanRequest) { request.Limits.TotalTargetBytes = 4 })
	add("E4.limit-plan", "resource-limit-plan", func(request *PlanRequest) { request.Limits.PlanBytes = 256 })
	add("E4.limit-diagnostics", "resource-limit-diagnostics", func(request *PlanRequest) { request.Limits.DiagnosticBytes = 1 })
	add("E4.unsupported-contract", "unsupported-contract-profile", func(request *PlanRequest) { request.Contract = "PATCH.1/unknown" })
	return rows
}

func provenanceExperiments(image []byte) []CoreCase {
	if uint64(len(image)) > DefaultLimits().ImageBytes {
		return []CoreCase{booleanCoreCase("E5.fixture", "success", false, image)}
	}
	request, _ := DefaultRequest(image)
	plan, _, err := ResolvePlan(image, request)
	if err != nil {
		return []CoreCase{booleanCoreCase("E5.fixture", "success", false, image)}
	}
	derived, receipt, err := ExecutePlan(image, plan, nil)
	if err != nil {
		return []CoreCase{booleanCoreCase("E5.execution", "success", false, image)}
	}
	equivalent, _ := DefaultRequest(image)
	equivalent.Label, equivalent.Operations[0].Name = "/elsewhere/name.exe", "renamed-human-label"
	equivalent.Limits = ResourceLimits{}
	equivalent.Operations[0].Prerequisites = []uint64{}
	other, _, equivalentError := ResolvePlan(image, equivalent)
	var rows []CoreCase
	rows = append(rows, booleanCoreCase("E5.equivalent-plan", "same-plan-identity", equivalentError == nil && plan.ID() == other.ID(), image, plan.ID(), other.ID()))
	changed, _ := DefaultRequest(image)
	changed.Operations[0].Replacement[1] = 43
	other, _, changedError := ResolvePlan(image, changed)
	rows = append(rows, booleanCoreCase("E5.changed-semantics", "different-plan-identity", changedError == nil && plan.ID() != other.ID(), image, plan.ID(), other.ID()))
	repeated, repeatedReceipt, repeatedError := ExecutePlan(image, plan, nil)
	rows = append(rows, booleanCoreCase("E5.deterministic-output", "identical-bytes-and-receipt", repeatedError == nil && bytes.Equal(derived.Bytes(), repeated.Bytes()) && reflect.DeepEqual(receipt, repeatedReceipt), image, derived.Identity().ID, receipt.ID))
	rows = append(rows, runCoreCase("E5.complete-stage-chain", "success", image, dataRequest(image, 0x600, 0x601), nil))
	mutations := []struct {
		name   string
		change func(*TransformationReceipt)
	}{
		{"missing-stage", func(r *TransformationReceipt) { r.Stages = nil }},
		{"contradictory-stage", func(r *TransformationReceipt) { r.Stages[0].Input = r.Stages[0].Output }},
		{"missing-stage-id", func(r *TransformationReceipt) { r.Stages[0].ID = "" }},
		{"missing-changed-extent", func(r *TransformationReceipt) { r.Stages[0].Changed = nil }},
		{"contradictory-observed-bytes", func(r *TransformationReceipt) { r.Stages[0].Observed = "b829000000" }},
		{"wrong-final-image", func(r *TransformationReceipt) { r.Final = r.Original }},
		{"rehashed-contradictory-stage", func(r *TransformationReceipt) {
			r.Stages[0].Output = r.Original
			r.Stages[0].ID = stageIdentity(r.Stages[0])
			r.ID = receiptIdentity(*r)
		}},
	}
	for _, mutation := range mutations {
		_, altered, _ := ExecutePlan(image, plan, nil)
		mutation.change(&altered)
		actual := FailureCode(VerifyReceipt(image, request, altered))
		rows = append(rows, CoreCase{Case: "E5." + mutation.name, Expected: "contradictory-transformation-receipt", Actual: actual, Passed: actual == "contradictory-transformation-receipt", OriginalBefore: contentIdentity(image), OriginalAfter: contentIdentity(image), OriginalUnchanged: true, Receipt: &altered, OriginalObservationScope: "independent-known-bounded-harness-fixture"})
	}
	orderedRequest := dataRequest(image, 0x600, 0x601)
	orderedPlan, _, orderError := ResolvePlan(image, orderedRequest)
	if orderError != nil {
		return append(rows, booleanCoreCase("E5.rehashed-reordered-stage-chain", "contradictory-transformation-receipt", false, image))
	}
	_, reordered, orderError := ExecutePlan(image, orderedPlan, nil)
	if orderError != nil {
		return append(rows, booleanCoreCase("E5.rehashed-reordered-stage-chain", "contradictory-transformation-receipt", false, image))
	}
	reordered.Stages[0], reordered.Stages[1] = reordered.Stages[1], reordered.Stages[0]
	for i := range reordered.Stages {
		reordered.Stages[i].Order = uint64(i)
		reordered.Stages[i].ID = stageIdentity(reordered.Stages[i])
	}
	reordered.ID = receiptIdentity(reordered)
	actual := FailureCode(VerifyReceipt(image, orderedRequest, reordered))
	rows = append(rows, CoreCase{Case: "E5.rehashed-reordered-stage-chain", Expected: "contradictory-transformation-receipt", Actual: actual, Passed: actual == "contradictory-transformation-receipt", OriginalBefore: contentIdentity(image), OriginalAfter: contentIdentity(image), OriginalUnchanged: true, Receipt: &reordered, OriginalObservationScope: "independent-known-bounded-harness-fixture"})
	return rows
}
