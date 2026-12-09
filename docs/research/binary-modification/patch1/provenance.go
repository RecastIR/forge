package main

import (
	"bytes"
	"reflect"
)

// TransformationProvenance is a view of the existing successful receipt and
// resolved plan. It is never sufficient by itself to authorize observation.
type TransformationProvenance struct {
	Contract  string        `json:"contract"`
	Original  ImageIdentity `json:"original"`
	Derived   ImageIdentity `json:"derived"`
	PlanID    string        `json:"plan_id"`
	ReceiptID string        `json:"receipt_id"`
}

// TransformationResult owns the evidence that a modified observer consumes.
// The constructor reuses the existing plan/receipt authorities; no second
// receipt, asserted plan label or borrowed caller storage can establish it.
type TransformationResult struct {
	original []byte
	plan     *ResolvedPlan
	receipt  TransformationReceipt
	derived  *DerivedImage
}

type TransformationResultView struct {
	OriginalBytes []byte                    `json:"original_bytes"`
	DerivedBytes  []byte                    `json:"derived_bytes"`
	Derived       ImageIdentity             `json:"derived_identity"`
	Plan          *PlanView                 `json:"plan"`
	Receipt       *TransformationReceipt    `json:"receipt"`
	Provenance    *TransformationProvenance `json:"provenance"`
}

func cloneTransformationReceipt(receipt TransformationReceipt) TransformationReceipt {
	receipt.Selection = append([]Selection{}, receipt.Selection...)
	receipt.Stages = append([]StageReceipt{}, receipt.Stages...)
	for index := range receipt.Stages {
		stage := &receipt.Stages[index]
		stage.Locator = cloneLocator(stage.Locator)
		stage.Changed = append([]ByteExtent{}, stage.Changed...)
	}
	return receipt
}

func ValidateTransformationResult(original []byte, plan *ResolvedPlan, derived *DerivedImage, receipt *TransformationReceipt) (*TransformationResult, error) {
	if err := preflightResolvedPlan(original, plan, newProcessing(original, planRequestHeader(plan))); err != nil {
		return nil, err
	}
	limits, err := normalizeLimits(plan.limits)
	if err != nil {
		return nil, err
	}
	// Even a manually fabricated result must pass bounds before content reads,
	// hashing, cloning or replay. Successful owned results already satisfy them.
	if uint64(len(original)) > limits.ImageBytes || derived != nil && uint64(len(derived.data)) > limits.ImageBytes {
		return nil, failure("resource-limit-image")
	}
	if receipt == nil {
		return nil, failure("missing-transformation-receipt")
	}
	if receipt.Contract != ContractVersion {
		return nil, failure("contradictory-transformation-contract")
	}
	if receipt.Outcome != "model-transformation-complete" {
		return nil, failure("unsuccessful-transformation-receipt")
	}
	if derived == nil {
		return nil, failure("missing-derived-image")
	}
	if err := validateReceiptStorage(*receipt, limits); err != nil {
		return nil, err
	}
	if receipt.Profile != ModelProfile || receipt.Guest != ModelGuest || len(receipt.ID) != 64 || len(receipt.PlanID) != 64 {
		return nil, failure("incorrect-receipt-identity")
	}
	if receipt.ID == "" || receipt.ID != receiptIdentity(*receipt) {
		return nil, failure("incorrect-receipt-identity")
	}
	if receipt.PlanID != plan.ID() {
		return nil, failure("receipt-plan-mismatch")
	}
	originalID, err := IdentifyImage(original)
	if err != nil {
		return nil, err
	}
	if originalID != receipt.Original || originalID != plan.original {
		return nil, failure("receipt-original-mismatch")
	}
	request := requestFromPlan(plan)
	rebuilt, _, err := ResolvePlan(original, request)
	if err != nil {
		return nil, err
	}
	if !reflect.DeepEqual(plan.View(), rebuilt.View()) {
		return nil, failure("contradictory-resolved-plan")
	}
	if err := VerifyReceipt(original, request, *receipt); err != nil {
		return nil, err
	}
	actualDerived, err := IdentifyImage(derived.data)
	if err != nil || actualDerived != receipt.Final || derived.identity != actualDerived {
		return nil, failure("derived-image-mismatch")
	}
	return &TransformationResult{
		original: bytes.Clone(original), plan: rebuilt,
		receipt: cloneTransformationReceipt(*receipt),
		derived: &DerivedImage{identity: actualDerived, data: bytes.Clone(derived.data)},
	}, nil
}

func (result *TransformationResult) Provenance() TransformationProvenance {
	return TransformationProvenance{
		Contract: result.receipt.Contract, Original: result.receipt.Original,
		Derived: result.derived.Identity(), PlanID: result.plan.ID(), ReceiptID: result.receipt.ID,
	}
}

func (result *TransformationResult) View() TransformationResultView {
	plan, receipt, provenance := result.plan.View(), cloneTransformationReceipt(result.receipt), result.Provenance()
	return TransformationResultView{
		OriginalBytes: bytes.Clone(result.original), DerivedBytes: result.derived.Bytes(),
		Derived: result.derived.Identity(), Plan: &plan, Receipt: &receipt, Provenance: &provenance,
	}
}

// Reconstruction treats every field as an untrusted observation. Temporary
// borrows below undergo the same bounded constructor before ownership is copied.
func ReconstructTransformationResult(view TransformationResultView) (*TransformationResult, error) {
	var plan *ResolvedPlan
	if view.Plan != nil {
		plan = &ResolvedPlan{id: view.Plan.ID, original: view.Plan.Original, limits: view.Plan.Limits,
			selection: view.Plan.Selection, operations: view.Plan.Operations}
	}
	var derived *DerivedImage
	if view.DerivedBytes != nil {
		derived = &DerivedImage{identity: view.Derived, data: view.DerivedBytes}
	}
	result, err := ValidateTransformationResult(view.OriginalBytes, plan, derived, view.Receipt)
	if err != nil {
		return nil, err
	}
	if view.Provenance != nil && *view.Provenance != result.Provenance() {
		return nil, failure("contradictory-result-provenance")
	}
	return result, nil
}

func resultFromRequest(original []byte, request PlanRequest) (*TransformationResult, error) {
	plan, _, err := ResolvePlan(original, request)
	if err != nil {
		return nil, err
	}
	derived, receipt, err := ExecutePlan(original, plan, nil)
	if err != nil {
		return nil, err
	}
	return ValidateTransformationResult(original, plan, derived, &receipt)
}
