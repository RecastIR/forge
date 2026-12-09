package main

import (
	"bytes"
	"reflect"
	"testing"
)

func TestBoundedWorkFiniteInventory(t *testing.T) {
	expectedCases := loadReviewedInventory(t).BoundedWork
	rows, err := BoundedWorkExperiments()
	if err != nil {
		t.Fatal(err)
	}
	if len(rows) != len(expectedCases) {
		t.Fatalf("got %d cases, require %d", len(rows), len(expectedCases))
	}
	seen := map[string]bool{}
	for _, row := range rows {
		t.Run(row.Case, func(t *testing.T) {
			expected, known := expectedCases[row.Case]
			if !known || seen[row.Case] || row.Expected != expected || row.Actual != expected || !row.Passed {
				t.Fatalf("incorrect bounded-work case: %+v", row)
			}
			seen[row.Case] = true
		})
	}
}

func TestPreAdmissionFailurePerformsNoInputWork(t *testing.T) {
	image := SyntheticImage()
	request, _ := DefaultRequest(image)
	plan, _, _ := ResolvePlan(image, request)
	_, receipt, _ := ExecutePlan(image, plan, nil)
	oversized := bytes.Repeat([]byte{0x71}, int(DefaultLimits().ImageBytes)+1)
	before := bytes.Clone(oversized) // Independent harness preservation check.
	for _, path := range []string{"resolve", "execute", "verify"} {
		t.Run(path, func(t *testing.T) {
			work := newProcessing(oversized, request)
			var err error
			switch path {
			case "resolve":
				_, _, err = resolvePlanWithWork(oversized, request, work)
			case "execute":
				_, _, err = executePlanWithWork(oversized, plan, nil, work)
			case "verify":
				err = verifyReceiptWithWork(oversized, request, receipt, work)
			}
			observed := work.last
			if FailureCode(err) != "resource-limit-image" || observed.Phase != "input-length" || observed.Work != (WorkCounters{}) || observed.OriginalBefore != nil || observed.OriginalAfter != nil || observed.Candidate != nil || observed.OriginalUnchanged != nil || observed.SuccessReceipt {
				t.Fatalf("rejection processed input or invented observations: %+v", observed)
			}
			if !bytes.Equal(before, oversized) {
				t.Fatal("rejected input changed")
			}
		})
	}
}

func TestFailurePhasesRetainOnlyAcquiredIdentities(t *testing.T) {
	rows, err := BoundedWorkExperiments()
	if err != nil {
		t.Fatal(err)
	}
	byID := map[string]BoundedWorkCase{}
	for _, row := range rows {
		byID[row.Case] = row
	}
	expectations := []struct {
		id, phase           string
		original, candidate bool
		completed           uint64
	}{
		{"F2.unsupported-policy", "request-policy", false, false, 0},
		{"F2.default-limit-exceeded", "input-length", false, false, 0},
		{"F2.plan-budget-before-preparation", "request-bounds", false, false, 0},
		{"F2.after-identity-failure", "original-identity", true, false, 0},
		{"F2.bounded-malformed", "structural-inspection", true, false, 0},
		{"F2.after-candidate-failure", "candidate-preparation", true, true, 0},
		{"F2.late-resolution-failure", "target-resolution", true, true, 1},
		{"F2.late-execution-failure", "transformation-execution", true, true, 1},
		{"F2.final-validation-failure", "final-validation", true, true, 1},
		{"F2.valid-bounded", "complete", true, true, 1},
	}
	for _, expected := range expectations {
		t.Run(expected.id, func(t *testing.T) {
			row, known := byID[expected.id]
			p := row.Processing
			if !known || p.Phase != expected.phase || (p.OriginalBefore != nil) != expected.original || (p.OriginalAfter != nil) != expected.original || (p.Candidate != nil) != expected.candidate || (p.OriginalUnchanged != nil) != expected.original || p.Completed != expected.completed {
				t.Fatalf("phase acquired observations disagree: %+v", row)
			}
			if expected.original && (!*p.OriginalUnchanged || *p.OriginalBefore != *p.OriginalAfter) {
				t.Fatal("bounded original changed")
			}
			if row.Actual != "success" && (row.Published || row.SuccessfulReceipt) {
				t.Fatal("failed operation published success")
			}
		})
	}
}

func TestLateExecutionFailureRetainsPrivateCandidate(t *testing.T) {
	image := SyntheticImage()
	before := bytes.Clone(image)
	request := dataRequest(image, 0x600, 0x601)
	plan, _, err := ResolvePlan(image, request)
	if err != nil {
		t.Fatal(err)
	}
	work := newProcessing(image, request)
	work.failAfterStage = 1
	derived, receipt, err := executePlanWithWork(image, plan, nil, work)
	if FailureCode(err) != "injected-execution-failure" || derived != nil || receipt.ID != "" || receipt.Final != (ImageIdentity{}) || len(receipt.Stages) != 1 || !bytes.Equal(image, before) {
		t.Fatal("late execution failure violated atomic publication")
	}
	if work.last.Candidate == nil || *work.last.Candidate != contentIdentity(candidateForData(image, 0x600)) || work.last.Completed != 1 || work.last.Phase != "transformation-execution" {
		t.Fatalf("late execution failed to retain actual private candidate: %+v", work.last)
	}
}

func TestPlanAndReceiptStorageRejectBeforeCopyOrHash(t *testing.T) {
	image := SyntheticImage()
	request, _ := DefaultRequest(image)
	plan, _, _ := ResolvePlan(image, request)
	_, receipt, _ := ExecutePlan(image, plan, nil)
	mutations := []struct {
		name   string
		mutate func(*TransformationReceipt)
	}{
		{"header", func(r *TransformationReceipt) { r.ID = string(make([]byte, 65)) }},
		{"inventory", func(r *TransformationReceipt) { r.Stages = make([]StageReceipt, 33) }},
		{"target-observation", func(r *TransformationReceipt) { r.Stages[0].Observed = string(make([]byte, 129)) }},
		{"changed-inventory", func(r *TransformationReceipt) { r.Stages[0].Changed = make([]ByteExtent, 65) }},
		{"image-metadata", func(r *TransformationReceipt) { r.Original.Module = string(make([]byte, 65)) }},
	}
	for _, mutation := range mutations {
		t.Run(mutation.name, func(t *testing.T) {
			bad := receipt
			bad.Stages = append([]StageReceipt{}, receipt.Stages...)
			mutation.mutate(&bad)
			work := newProcessing(image, request)
			if err := verifyReceiptWithWork(image, request, bad, work); err == nil || work.last.Work != (WorkCounters{}) || work.last.OriginalBefore != nil {
				t.Fatalf("invalid receipt reached input work: %+v", work.last)
			}
		})
	}
	for _, kind := range []string{"selection", "operations", "target", "prerequisites", "identity"} {
		t.Run("plan-"+kind, func(t *testing.T) {
			bad := *plan
			bad.operations = append([]ResolvedOperation{}, plan.operations...)
			switch kind {
			case "selection":
				bad.selection = make([]Selection, 33)
			case "operations":
				bad.operations = make([]ResolvedOperation, 33)
			case "target":
				bad.operations[0].Expected = make([]byte, 65)
			case "prerequisites":
				bad.operations[0].Prerequisites = make([]uint64, 33)
			case "identity":
				bad.original.ID = string(make([]byte, 65))
			}
			work := newProcessing(image, planRequestHeader(&bad))
			derived, _, err := executePlanWithWork(image, &bad, nil, work)
			if err == nil || derived != nil || work.last.Work != (WorkCounters{}) || work.last.OriginalBefore != nil {
				t.Fatalf("invalid plan reached input work: %+v", work.last)
			}
		})
	}
}

func TestWorkWitnessSeparatesLegacyAndCorrectedPaths(t *testing.T) {
	rows, err := BoundedWorkExperiments()
	if err != nil {
		t.Fatal(err)
	}
	legacy, corrected := rows[0], rows[1]
	if !legacy.LegacyReproduction || legacy.Processing.Version == corrected.Processing.Version || legacy.Processing.Work.ContentHashes != 2 || legacy.Processing.Work.ContentHashBytes != 1048577 || !reflect.DeepEqual(corrected.Processing.Work, WorkCounters{}) || legacy.Processing.OriginalUnchanged != nil || corrected.Processing.OriginalAfter != nil {
		t.Fatal("legacy weakness and corrected no-work rejection were conflated")
	}
	if legacy.Processing.RequestedLimits != corrected.Processing.RequestedLimits || legacy.Processing.ObservedInputBytes != corrected.Processing.ObservedInputBytes || legacy.Actual != corrected.Actual {
		t.Fatal("legacy and corrected control do not use equivalent rejected inputs")
	}
}
