package main

import "bytes"

type BoundedWorkCase struct {
	Case               string           `json:"case"`
	Expected           string           `json:"expected"`
	Actual             string           `json:"actual"`
	Passed             bool             `json:"passed"`
	Path               string           `json:"path"`
	Processing         ProcessingRecord `json:"processing"`
	Published          bool             `json:"published"`
	SuccessfulReceipt  bool             `json:"successful_receipt"`
	LegacyReproduction bool             `json:"legacy_reproduction"`
}

func boundedCase(id, expected, path string, work *modelProcessing, published bool, receipt TransformationReceipt, err error) BoundedWorkCase {
	row := BoundedWorkCase{Case: id, Expected: expected, Actual: FailureCode(err), Path: path,
		Processing: work.last.ProcessingRecord, Published: published,
		SuccessfulReceipt: receipt.Outcome == "model-transformation-complete" && receipt.ID != "",
	}
	row.Passed = row.Actual == row.Expected && boundedCaseInvariant(row)
	return row
}

func boundedCaseInvariant(row BoundedWorkCase) bool {
	observed := row.Processing
	if row.LegacyReproduction {
		return observed.Version == "PATCH.1/processing-v1-observed" && observed.Phase == "legacy-failure-retention" &&
			observed.Work.ContentHashes == 2 && observed.Work.ContentHashBytes == observed.ObservedInputBytes &&
			!observed.InputBoundValidated && observed.OriginalBefore == nil && observed.OriginalAfter != nil && observed.Candidate != nil &&
			observed.OriginalAfter.Length == observed.ObservedInputBytes && observed.Candidate.Length == 0 &&
			observed.OriginalUnchanged == nil && !row.Published && !row.SuccessfulReceipt
	}
	if observed.Version != ProcessingContractVersion {
		return false
	}
	if observed.Phase == "request-policy" || observed.Phase == "input-length" || observed.Phase == "request-bounds" {
		return observed.Work == (WorkCounters{}) && observed.OriginalBefore == nil && observed.OriginalAfter == nil && observed.Candidate == nil && observed.OriginalUnchanged == nil && !row.Published && !row.SuccessfulReceipt
	}
	if !observed.InputBoundValidated || observed.ApplicableLimits == nil || observed.ObservedInputBytes > observed.ApplicableLimits.ImageBytes || observed.OriginalBefore == nil || observed.OriginalAfter == nil || observed.OriginalUnchanged == nil || !*observed.OriginalUnchanged {
		return false
	}
	if observed.Work.ContentHashes == 0 || observed.Work.ContentHashBytes != observed.Work.ContentHashes*observed.ObservedInputBytes || observed.Work.CandidateAllocations != observed.Work.CandidateCopies || observed.Work.CandidateCopiedBytes != observed.Work.CandidateCopies*observed.ObservedInputBytes {
		return false
	}
	return row.Actual == "success" || !row.Published && !row.SuccessfulReceipt
}

// This reproduces exactly the two contentIdentity calls in the old failure
// closure. It is deliberately separate from corrected entry points and is
// corroborated by the retained instrumented historical-source execution.
func legacyFailureHashReproduction(image []byte, request PlanRequest) BoundedWorkCase {
	work := newProcessing(image, request)
	work.record.Version, work.record.Phase = "PATCH.1/processing-v1-observed", "legacy-failure-retention"
	limits := request.Limits
	work.record.ApplicableLimits = &limits
	empty, rejected := work.hash(nil), work.hash(image)
	work.record.Candidate, work.record.OriginalAfter = &empty, &rejected
	row := BoundedWorkCase{Case: "F2.legacy-v1-oversized-rejection", Expected: "resource-limit-image", Actual: "resource-limit-image", Path: "legacy-v1", Processing: work.record, LegacyReproduction: true}
	row.Passed = uint64(len(image)) > limits.ImageBytes && boundedCaseInvariant(row)
	return row
}

func BoundedWorkExperiments() ([]BoundedWorkCase, error) {
	// Harness setup owns one known 2KiB fixture and independently prepares the
	// bounded positive plan/receipt. These setup calls are outside each measured
	// processing path and are never represented as that path's work counters.
	image := SyntheticImage()
	request, err := DefaultRequest(image)
	if err != nil {
		return nil, err
	}
	plan, _, err := ResolvePlan(image, request)
	if err != nil {
		return nil, err
	}
	_, validReceipt, err := ExecutePlan(image, plan, nil)
	if err != nil {
		return nil, err
	}
	oversized := make([]byte, int(DefaultLimits().ImageBytes)+1)
	rows := []BoundedWorkCase{legacyFailureHashReproduction(oversized, request)}
	resolve := func(id, expected string, input []byte, selected PlanRequest) {
		work := newProcessing(input, selected)
		_, _, err := resolvePlanWithWork(input, selected, work)
		rows = append(rows, boundedCase(id, expected, "resolve", work, false, TransformationReceipt{}, err))
	}
	execute := func(id, expected string, input []byte, selected *ResolvedPlan, gate FinalValidator) {
		work := newProcessing(input, planRequestHeader(selected))
		derived, receipt, err := executePlanWithWork(input, selected, gate, work)
		rows = append(rows, boundedCase(id, expected, "execute", work, derived != nil, receipt, err))
	}
	verify := func(id, expected string, input []byte, receipt TransformationReceipt) {
		work := newProcessing(input, request)
		err := verifyReceiptWithWork(input, request, receipt, work)
		// A verifier returns no image or new successful receipt to its caller.
		rows = append(rows, boundedCase(id, expected, "verify", work, false, TransformationReceipt{}, err))
	}
	resolve("F2.default-limit-exceeded", "resource-limit-image", oversized, request)
	reduced := request
	reduced.Limits.ImageBytes = 1024
	resolve("F2.reduced-limit-exceeded", "resource-limit-image", image, reduced)
	unsupported := request
	unsupported.Limits.ImageBytes++
	resolve("F2.unsupported-policy", "unsupported-resource-limits", oversized, unsupported)
	unsupported = request
	unsupported.Contract = "PATCH.1/unknown"
	resolve("F2.unsupported-contract", "unsupported-contract-profile", oversized, unsupported)
	unsupported = request
	unsupported.Profile = "unsupported-profile"
	resolve("F2.unsupported-profile", "unsupported-contract-profile", oversized, unsupported)
	malformed := bytes.Clone(image)
	malformed[0] = 0
	malformedRequest := request
	malformedRequest.Original = imageIdentity(malformed)
	resolve("F2.bounded-malformed", "malformed-image", malformed, malformedRequest)
	execute("F2.valid-bounded", "success", image, plan, nil)
	wrongIdentity := request
	wrongIdentity.Original.ID = "wrong-identity"
	resolve("F2.after-identity-failure", "incorrect-image-identity", image, wrongIdentity)
	afterCandidate, _ := DefaultRequest(image)
	afterCandidate.Operations[0].Kind = "unsupported"
	resolve("F2.after-candidate-failure", "unsupported-operation", image, afterCandidate)
	late := dataRequest(image, 0x600, 0x601)
	late.Operations[1].Expected[0]++
	resolve("F2.late-resolution-failure", "unexpected-original-bytes", image, late)
	executionPlan, _, err := ResolvePlan(image, dataRequest(image, 0x600, 0x601))
	if err != nil {
		return nil, err
	}
	executionWork := newProcessing(image, planRequestHeader(executionPlan))
	executionWork.failAfterStage = 1
	partial, failedReceipt, executionError := executePlanWithWork(image, executionPlan, nil, executionWork)
	rows = append(rows, boundedCase("F2.late-execution-failure", "injected-execution-failure", "execute", executionWork, partial != nil, failedReceipt, executionError))
	execute("F2.final-validation-failure", "downstream-validation-failed", image, plan, func([]byte) error { return failure("independent-validator-rejection") })
	execute("F2.execute-oversized", "resource-limit-image", oversized, plan, nil)
	verify("F2.verify-oversized", "resource-limit-image", oversized, validReceipt)
	oversizedPlan := *plan
	oversizedPlan.selection = make([]Selection, 33)
	execute("F2.oversized-plan-inventory", "resource-limit-operations", image, &oversizedPlan, nil)
	excluded, _ := DefaultRequest(image)
	excluded.Operations = append(excluded.Operations, Operation{Optional: true, Kind: "data", Expected: make([]byte, 65)})
	resolve("F2.oversized-excluded-target", "resource-limit-target", image, excluded)
	total := request
	total.Limits.TotalTargetBytes = 4
	resolve("F2.total-budget-before-preparation", "resource-limit-target", image, total)
	budget := request
	budget.Limits.PlanBytes = 512
	resolve("F2.plan-budget-before-preparation", "resource-limit-plan", image, budget)
	metadata := validReceipt
	metadata.ID = string(make([]byte, 65))
	verify("F2.oversized-receipt-metadata", "resource-limit-metadata", image, metadata)
	stages := validReceipt
	stages.Stages = make([]StageReceipt, 33)
	verify("F2.oversized-receipt-inventory", "resource-limit-operations", image, stages)
	extents := validReceipt
	extents.Stages = append([]StageReceipt{}, validReceipt.Stages...)
	extents.Stages[0].Changed = make([]ByteExtent, 65)
	verify("F2.oversized-receipt-extents", "resource-limit-receipt", image, extents)
	return rows, nil
}
