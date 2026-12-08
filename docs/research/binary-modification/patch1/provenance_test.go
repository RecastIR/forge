package main

import (
	"bytes"
	"encoding/json"
	"reflect"
	"strings"
	"testing"
)

func TestProvenanceFiniteInventory(t *testing.T) {
	expected := loadReviewedInventory(t).Provenance
	rows, err := ProvenanceExperiments()
	if err != nil {
		t.Fatal(err)
	}
	if len(rows) != len(expected) {
		t.Fatalf("got %d provenance cases, require %d", len(rows), len(expected))
	}
	seen := map[string]bool{}
	for _, row := range rows {
		t.Run(row.Case, func(t *testing.T) {
			if seen[row.Case] || row.ExpectedAssessment != expected[row.Case] || row.ActualAssessment != expected[row.Case] || !row.MeetsExpectation {
				t.Fatalf("provenance contract case failed: %+v", row)
			}
			seen[row.Case] = true
			if row.Boundary == "transformation-result" && (row.Observation != nil || row.AttemptedResult == nil) {
				t.Fatal("failed result was promoted into an observation")
			}
		})
	}
}

func TestEqualContentProvenanceRequiresActualPlanAndReceipt(t *testing.T) {
	original, a, b, err := provenanceFixtures()
	if err != nil {
		t.Fatal(err)
	}
	before := bytes.Clone(original)
	pa, pb := a.Provenance(), b.Provenance()
	if pa.Original != pb.Original || pa.Derived != pb.Derived || pa.PlanID == pb.PlanID || pa.ReceiptID == pb.ReceiptID {
		t.Fatal("equal-content/different-provenance prerequisite failed")
	}
	ca, err := qualificationContract(pa.Derived, &pa, "modified-behavior")
	if err != nil {
		t.Fatal(err)
	}
	cb, err := qualificationContract(pb.Derived, &pb, "modified-behavior")
	if err != nil {
		t.Fatal(err)
	}
	oa, err := ObserveModified(a)
	if err != nil {
		t.Fatal(err)
	}
	ob, err := ObserveModified(b)
	if err != nil {
		t.Fatal(err)
	}
	if ca.ConfigurationID == cb.ConfigurationID || ca.ID == cb.ID {
		t.Fatal("qualification collapsed equal content with distinct provenance")
	}
	if oa.Binding.Transformation.PlanID != pa.PlanID || ob.Binding.Transformation.PlanID != pb.PlanID || oa.Binding.Transformation.ReceiptID != pa.ReceiptID || ob.Binding.Transformation.ReceiptID != pb.ReceiptID {
		t.Fatal("actual observer did not acquire plan and receipt independently")
	}
	for _, pair := range []struct {
		contract    QualificationContract
		observation QualificationObservation
		expected    string
	}{
		{ca, oa, "accepted-model-observations"}, {cb, ob, "accepted-model-observations"},
		{ca, ob, "rejected-qualification-applicability"}, {cb, oa, "rejected-qualification-applicability"},
	} {
		if got := AssessQualification(pair.contract, pair.observation); got != pair.expected {
			t.Fatal(got)
		}
	}
	legacy, err := reproduceLegacyProvenance(a, b)
	if err != nil {
		t.Fatal(err)
	}
	if legacy.Assessment != "accepted-model-observations" || legacy.ActualPlanID != pb.PlanID || legacy.Observed.Binding.PlanID != pa.PlanID {
		t.Fatal("v1 observer acceptance was not reproduced from an actual distinct plan result")
	}
	if !bytes.Equal(original, before) {
		t.Fatal("qualification or reproduction mutated original")
	}
}

func TestTransformationResultAndObservationOwnTheirAuthority(t *testing.T) {
	original := SyntheticImage()
	request, _ := DefaultRequest(original)
	plan, _, err := ResolvePlan(original, request)
	if err != nil {
		t.Fatal(err)
	}
	derived, receipt, err := ExecutePlan(original, plan, nil)
	if err != nil {
		t.Fatal(err)
	}
	result, err := ValidateTransformationResult(original, plan, derived, &receipt)
	if err != nil {
		t.Fatal(err)
	}
	provenance := result.Provenance()
	required, err := qualificationContract(provenance.Derived, &provenance, "modified-behavior")
	if err != nil {
		t.Fatal(err)
	}
	observed, err := ObserveModified(result)
	if err != nil {
		t.Fatal(err)
	}
	originalObservation, err := ObserveOriginal(original)
	if err != nil {
		t.Fatal(err)
	}
	originalContract, err := qualificationContract(originalObservation.Binding.Input, nil, "original-behavior")
	if err != nil {
		t.Fatal(err)
	}
	original[ModelTextOffset+1] = 99
	plan.operations[0].Replacement[1] = 99
	derived.data[ModelTextOffset+1] = 99
	receipt.Stages[0].Changed[0].Offset++
	receipt.Stages[0].Locator.FileOffset = pointer(1)
	view := result.View()
	view.OriginalBytes[0] = 0
	view.DerivedBytes[0] = 0
	view.Plan.Operations[0].Replacement[0] = 0
	view.Receipt.Stages[0].Changed[0].Offset++
	view.Provenance.PlanID = "altered"
	if AssessQualification(required, observed) != "accepted-model-observations" || AssessQualification(originalContract, originalObservation) != "accepted-model-observations" {
		t.Fatal("actual authority borrowed caller-owned input, result or view storage")
	}
	fresh, err := ObserveModified(result)
	if err != nil || AssessQualification(required, fresh) != "accepted-model-observations" {
		t.Fatalf("%v", err)
	}
	raw, err := json.Marshal(fresh)
	if err != nil {
		t.Fatal(err)
	}
	var serialized map[string]json.RawMessage
	if err := json.Unmarshal(raw, &serialized); err != nil {
		t.Fatal(err)
	}
	if len(serialized["actual_authority"]) == 0 || bytes.Equal(serialized["actual_authority"], []byte("null")) {
		t.Fatal("serialized modified observation omitted its independent authority")
	}
}

func TestQualificationIdentifiersCannotManufactureEvidence(t *testing.T) {
	_, a, b, err := provenanceFixtures()
	if err != nil {
		t.Fatal(err)
	}
	pa := a.Provenance()
	required, err := qualificationContract(pa.Derived, &pa, "modified-behavior")
	if err != nil {
		t.Fatal(err)
	}
	actual, err := ObserveModified(b)
	if err != nil {
		t.Fatal(err)
	}
	actual.Binding = qualificationBinding(required)
	if got := AssessQualification(required, actual); got != "rejected-qualification-applicability" {
		t.Fatal(got)
	}
	actual.authority = nil
	if got := AssessQualification(required, actual); got != "rejected-observation-provenance" {
		t.Fatal(got)
	}
	if _, err := ObserveModified(nil); FailureCode(err) != "missing-transformation-provenance" {
		t.Fatal(err)
	}
	if _, err := qualificationContract(pa.Original, &pa, "original-behavior"); err == nil {
		t.Fatal("original contract acquired modified provenance")
	}
}

func TestActualProvenanceDoesNotChooseBehavioralOracle(t *testing.T) {
	original := SyntheticImage()
	request, _ := DefaultRequest(original)
	request.Operations[0].Replacement[1] = 43
	result, err := resultFromRequest(original, request)
	if err != nil {
		t.Fatal(err)
	}
	provenance := result.Provenance()
	required, err := qualificationContract(provenance.Derived, &provenance, "modified-behavior")
	if err != nil {
		t.Fatal(err)
	}
	actual, err := ObserveModified(result)
	if err != nil {
		t.Fatal(err)
	}
	if required.Expected.GPR[0] != 42 || actual.Final.GPR[0] != 43 || AssessQualification(required, actual) != "mismatch-intended-result" {
		t.Fatal("valid transformation changed the independent modified oracle")
	}
	originalRequired, err := qualificationContract(provenance.Original, nil, "original-behavior")
	if err != nil || originalRequired.Expected.GPR[0] != 40 {
		t.Fatal("original oracle changed")
	}
}

func TestQualificationSuccessorVersionsAndBoundedRequirements(t *testing.T) {
	_, a, _, err := provenanceFixtures()
	if err != nil {
		t.Fatal(err)
	}
	provenance := a.Provenance()
	required, err := qualificationContract(provenance.Derived, &provenance, "modified-behavior")
	if err != nil {
		t.Fatal(err)
	}
	if required.Version != "PATCH.1a/qualification-model-v2" || required.Observer != "PATCH.1a/state-observer-model-v2" {
		t.Fatal("corrected identity meaning reused v1 versions")
	}
	repeated, err := qualificationContract(provenance.Derived, &provenance, "modified-behavior")
	if err != nil || !reflect.DeepEqual(required, repeated) {
		t.Fatal("equivalent requirements are nondeterministic")
	}
	oversized := provenance.Derived
	oversized.ID = strings.Repeat("x", 65)
	if _, err := qualificationContract(oversized, nil, "original-behavior"); FailureCode(err) != "resource-limit-metadata" {
		t.Fatal(err)
	}
	oversizedProvenance := provenance
	oversizedProvenance.Original.Content.SHA256 = strings.Repeat("x", 65)
	if _, err := qualificationContract(provenance.Derived, &oversizedProvenance, "modified-behavior"); FailureCode(err) != "resource-limit-metadata" {
		t.Fatal(err)
	}
}
