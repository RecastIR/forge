package main

import (
	"bytes"
	"encoding/json"
	"os"
	"testing"
)

func TestHistoricalF1ObserverMismatch(t *testing.T) {
	original := SyntheticImage()
	requestA, err := DefaultRequest(original)
	if err != nil {
		t.Fatal(err)
	}
	requestB, err := DefaultRequest(original)
	if err != nil {
		t.Fatal(err)
	}
	requestB.Operations[0].Locator = Locator{Domain: "rva", RVA: pointer(0x1000)}
	planA, _, err := ResolvePlan(original, requestA)
	if err != nil {
		t.Fatal(err)
	}
	planB, _, err := ResolvePlan(original, requestB)
	if err != nil {
		t.Fatal(err)
	}
	derivedA, receiptA, err := ExecutePlan(original, planA, nil)
	if err != nil {
		t.Fatal(err)
	}
	derivedB, receiptB, err := ExecutePlan(original, planB, nil)
	if err != nil {
		t.Fatal(err)
	}
	if !bytes.Equal(derivedA.Bytes(), derivedB.Bytes()) || planA.ID() == planB.ID() || receiptA.ID == receiptB.ID {
		t.Fatal("reproduction prerequisites not established")
	}
	required, err := qualificationContract(derivedA.Identity(), planA.ID(), "modified-behavior")
	if err != nil {
		t.Fatal(err)
	}
	observed, err := qualificationObserve(derivedB.Bytes(), required)
	if err != nil {
		t.Fatal(err)
	}
	assessment := AssessQualification(required, observed)
	if assessment != "accepted-model-observations" || observed.Binding.PlanID != planA.ID() || observed.Binding.PlanID == planB.ID() {
		t.Fatalf("original observer weakness was not reproduced: %s", assessment)
	}
	record := struct {
		Schema          string                   `json:"schema"`
		SourceRevision  string                   `json:"source_revision"`
		Original        []byte                   `json:"original_bytes"`
		Derived         []byte                   `json:"derived_bytes"`
		PlanA           PlanView                 `json:"plan_a"`
		PlanB           PlanView                 `json:"plan_b"`
		ReceiptA        TransformationReceipt    `json:"receipt_a"`
		ReceiptB        TransformationReceipt    `json:"receipt_b"`
		Required        QualificationContract    `json:"required_contract"`
		Observed        QualificationObservation `json:"observed_under_a_from_b"`
		ActualPlanID    string                   `json:"actual_plan_id"`
		ActualReceiptID string                   `json:"actual_receipt_id"`
		Assessment      string                   `json:"assessment"`
	}{"PATCH.1a/historical-f1-reproduction-v1", "9a3a1a770b0b8c5a5fa6fd0235464c1737d0fc67", original, derivedB.Bytes(), planA.View(), planB.View(), receiptA, receiptB, required, observed, planB.ID(), receiptB.ID, assessment}
	raw, err := json.MarshalIndent(record, "", "  ")
	if err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(os.Getenv("F1_REPRO_REPORT"), append(raw, '\n'), 0o600); err != nil {
		t.Fatal(err)
	}
}
