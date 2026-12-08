package main

import "bytes"

type ProvenanceCase struct {
	Case               string                        `json:"case"`
	Boundary           string                        `json:"boundary"`
	ExpectedAssessment string                        `json:"expected_assessment"`
	ActualAssessment   string                        `json:"actual_assessment"`
	MeetsExpectation   bool                          `json:"meets_expectation"`
	Required           *QualificationContract        `json:"required_contract"`
	Observation        *QualificationObservation     `json:"observation"`
	ActualResult       *TransformationResultView     `json:"actual_result"`
	AlternateResult    *TransformationResultView     `json:"alternate_result"`
	AttemptedResult    *TransformationResultView     `json:"attempted_result"`
	Legacy             *LegacyProvenanceReproduction `json:"legacy_reproduction"`
}

func provenanceFixtures() ([]byte, *TransformationResult, *TransformationResult, error) {
	original := SyntheticImage()
	a, err := DefaultRequest(original)
	if err != nil {
		return nil, nil, nil, err
	}
	b, err := DefaultRequest(original)
	if err != nil {
		return nil, nil, nil, err
	}
	b.Operations[0].Locator = Locator{Domain: "rva", RVA: pointer(0x1000)}
	resultA, err := resultFromRequest(original, a)
	if err != nil {
		return nil, nil, nil, err
	}
	resultB, err := resultFromRequest(original, b)
	if err != nil {
		return nil, nil, nil, err
	}
	if !bytes.Equal(resultA.derived.data, resultB.derived.data) || resultA.plan.ID() == resultB.plan.ID() || resultA.receipt.ID == resultB.receipt.ID {
		return nil, nil, nil, failure("distinct-provenance-fixture-failed")
	}
	return original, resultA, resultB, nil
}

func ProvenanceExperiments() ([]ProvenanceCase, error) {
	original, a, b, err := provenanceFixtures()
	if err != nil {
		return nil, err
	}
	provenanceA, provenanceB := a.Provenance(), b.Provenance()
	contractA, err := qualificationContract(provenanceA.Derived, &provenanceA, "modified-behavior")
	if err != nil {
		return nil, err
	}
	contractB, err := qualificationContract(provenanceB.Derived, &provenanceB, "modified-behavior")
	if err != nil {
		return nil, err
	}
	originalContract, err := qualificationContract(provenanceA.Original, nil, "original-behavior")
	if err != nil {
		return nil, err
	}
	observationA, err := ObserveModified(a)
	if err != nil {
		return nil, err
	}
	observationB, err := ObserveModified(b)
	if err != nil {
		return nil, err
	}
	originalObservation, err := ObserveOriginal(original)
	if err != nil {
		return nil, err
	}
	viewA, viewB := a.View(), b.View()
	var rows []ProvenanceCase
	assess := func(id, expected string, contract QualificationContract, observed QualificationObservation, actual, alternate *TransformationResultView) {
		outcome := AssessQualification(contract, observed)
		rows = append(rows, ProvenanceCase{Case: id, Boundary: "qualification", ExpectedAssessment: expected,
			ActualAssessment: outcome, MeetsExpectation: outcome == expected, Required: &contract,
			Observation: &observed, ActualResult: actual, AlternateResult: alternate})
	}
	assess("F1.original-independent", "accepted-model-observations", originalContract, originalObservation, nil, nil)
	assess("F1.plan-a-own-contract", "accepted-model-observations", contractA, observationA, &viewA, &viewB)
	assess("F1.plan-b-own-contract", "accepted-model-observations", contractB, observationB, &viewB, &viewA)
	assess("F1.plan-a-under-b", "rejected-qualification-applicability", contractB, observationA, &viewA, &viewB)
	assess("F1.plan-b-under-a", "rejected-qualification-applicability", contractA, observationB, &viewB, &viewA)
	reconstructed, err := ReconstructTransformationResult(a.View())
	if err != nil {
		return nil, err
	}
	independent, err := ObserveModified(reconstructed)
	if err != nil {
		return nil, err
	}
	reconstructedView := reconstructed.View()
	assess("F1.reconstructed-result", "accepted-model-observations", contractA, independent, &reconstructedView, &viewA)

	coordinated := observationB
	coordinated.Binding = qualificationBinding(contractA)
	assess("F1.coordinated-observation-identifiers", "rejected-qualification-applicability", contractA, coordinated, &viewB, &viewA)
	missingAuthority := observationA
	missingAuthority.authority = nil
	assess("F1.expected-cannot-supply-actual-provenance", "rejected-observation-provenance", contractA, missingAuthority, nil, &viewA)
	relabeled := originalObservation
	relabeled.Binding, relabeled.Final = qualificationBinding(contractA), observationA.Final
	assess("F1.original-relabeled-modified", "rejected-qualification-applicability", contractA, relabeled, nil, &viewA)
	originalWithModified := originalObservation
	originalWithModified.Binding.Transformation = &provenanceA
	assess("F1.original-carrying-modified-provenance", "rejected-qualification-applicability", originalContract, originalWithModified, nil, &viewA)

	attempt := func(id, expected string, view TransformationResultView) {
		result, rejected := ReconstructTransformationResult(view)
		outcome := FailureCode(rejected)
		rows = append(rows, ProvenanceCase{Case: id, Boundary: "transformation-result", ExpectedAssessment: expected,
			ActualAssessment: outcome, MeetsExpectation: outcome == expected && result == nil,
			Required: &contractA, AttemptedResult: &view, AlternateResult: &viewA})
	}
	missing := a.View()
	missing.Receipt = nil
	attempt("F1.missing-receipt", "missing-transformation-receipt", missing)
	_, failedReceipt, failed := ExecutePlan(original, a.plan, func([]byte) error { return failure("injected-final-rejection") })
	if failed == nil {
		return nil, failure("failed-result-fixture-accepted")
	}
	unsuccessful := a.View()
	unsuccessful.Receipt, unsuccessful.DerivedBytes, unsuccessful.Derived = &failedReceipt, nil, ImageIdentity{}
	attempt("F1.failed-receipt", "unsuccessful-transformation-receipt", unsuccessful)
	wrongID := a.View()
	wrongID.Receipt.ID = "0000000000000000000000000000000000000000000000000000000000000000"
	attempt("F1.incorrect-receipt-identity", "incorrect-receipt-identity", wrongID)
	unrelated := a.View()
	unrelated.Receipt = b.View().Receipt
	attempt("F1.unrelated-successful-receipt", "receipt-plan-mismatch", unrelated)
	wrongOriginal := a.View()
	wrongOriginal.OriginalBytes[ModelDataOffset]++
	attempt("F1.wrong-original-input", "receipt-original-mismatch", wrongOriginal)
	wrongDerived := a.View()
	wrongDerived.DerivedBytes[ModelTextOffset+1] = 43
	attempt("F1.wrong-derived-bytes", "derived-image-mismatch", wrongDerived)
	wrongVersion := a.View()
	wrongVersion.Receipt.Contract = "PATCH.1/unrelated-contract"
	attempt("F1.contradictory-contract-version", "contradictory-transformation-contract", wrongVersion)
	wrongProvenance := b.View()
	wrongProvenance.Provenance = &provenanceA
	attempt("F1.rewritten-result-identifiers", "contradictory-result-provenance", wrongProvenance)
	_, noResultError := ObserveModified(nil)
	missingOutcome := FailureCode(noResultError)
	rows = append(rows, ProvenanceCase{Case: "F1.modified-without-result", Boundary: "modified-observer",
		ExpectedAssessment: "missing-transformation-provenance", ActualAssessment: missingOutcome,
		MeetsExpectation: missingOutcome == "missing-transformation-provenance", Required: &contractA})

	legacy, err := reproduceLegacyProvenance(a, b)
	if err != nil {
		return nil, err
	}
	legacyOutcome := "historical-reproduction-failed"
	if legacy.Assessment == "accepted-model-observations" && legacy.Observed.Binding.PlanID == a.plan.ID() && legacy.ActualPlanID == b.plan.ID() && legacy.ActualPlanID != legacy.Observed.Binding.PlanID {
		legacyOutcome = "reproduced-v1-provenance-acceptance"
	}
	rows = append(rows, ProvenanceCase{Case: "F1.historical-v1-observer-acceptance", Boundary: "legacy-v1-observer",
		ExpectedAssessment: "reproduced-v1-provenance-acceptance", ActualAssessment: legacyOutcome,
		MeetsExpectation: legacyOutcome == "reproduced-v1-provenance-acceptance", Required: &contractA,
		ActualResult: &viewB, AlternateResult: &viewA, Legacy: &legacy})
	return rows, nil
}
