package main

import (
	"bytes"
	"encoding/hex"
	"reflect"
)

type ResourceLimits struct {
	ImageBytes       uint64 `json:"image_bytes"`
	Operations       uint64 `json:"inventory_operations"`
	TargetBytes      uint64 `json:"target_bytes"`
	TotalTargetBytes uint64 `json:"total_target_bytes"`
	PlanBytes        uint64 `json:"canonical_plan_bytes"`
	DiagnosticBytes  uint64 `json:"diagnostic_bytes"`
}

func DefaultLimits() ResourceLimits {
	return ResourceLimits{1 << 20, 32, 64, 1024, 64 << 10, 4096}
}

type Locator struct {
	Domain     string  `json:"domain"`
	FileOffset *uint64 `json:"file_offset,omitempty"`
	RVA        *uint64 `json:"rva,omitempty"`
}

type Operation struct {
	Name          string   `json:"name_metadata"`
	Kind          string   `json:"kind"`
	Optional      bool     `json:"optional"`
	Selected      bool     `json:"selected"`
	AppliesTo     string   `json:"applicable_stage_input"`
	Locator       Locator  `json:"locator"`
	Expected      []byte   `json:"expected"`
	Replacement   []byte   `json:"replacement"`
	Prerequisites []uint64 `json:"prerequisite_inventory_indices"`
}

type PlanRequest struct {
	Contract   string         `json:"contract"`
	Profile    string         `json:"profile"`
	Guest      string         `json:"guest"`
	Original   ImageIdentity  `json:"original"`
	Limits     ResourceLimits `json:"limits"`
	Operations []Operation    `json:"operations"`
	Label      string         `json:"label_metadata"`
}

type Selection struct {
	Optional bool `json:"optional"`
	Selected bool `json:"selected"`
}

type ResolvedOperation struct {
	ID             string        `json:"id"`
	InventoryIndex uint64        `json:"inventory_index"`
	Kind           string        `json:"kind"`
	Input          ImageIdentity `json:"input"`
	Output         ImageIdentity `json:"output"`
	Locator        Locator       `json:"locator"`
	Region         string        `json:"region"`
	Offset         uint64        `json:"file_offset"`
	RVA            uint64        `json:"rva"`
	Expected       []byte        `json:"expected"`
	Replacement    []byte        `json:"replacement"`
	Prerequisites  []uint64      `json:"prerequisite_inventory_indices"`
}

// Plans are resolved private values. Callers may inspect a defensive view but
// cannot mutate plan storage or lend it mutable description/input storage.
type ResolvedPlan struct {
	id         string
	original   ImageIdentity
	limits     ResourceLimits
	selection  []Selection
	operations []ResolvedOperation
}

func (plan *ResolvedPlan) ID() string { return plan.id }

type PlanView struct {
	ID         string              `json:"id"`
	Original   ImageIdentity       `json:"original"`
	Limits     ResourceLimits      `json:"limits"`
	Selection  []Selection         `json:"selection"`
	Operations []ResolvedOperation `json:"operations"`
}

func (plan *ResolvedPlan) View() PlanView {
	view := PlanView{plan.id, plan.original, plan.limits, append([]Selection{}, plan.selection...), nil}
	for _, op := range plan.operations {
		view.Operations = append(view.Operations, cloneResolvedOperation(op))
	}
	return view
}

type ByteExtent struct {
	Offset uint64 `json:"file_offset"`
	Length uint64 `json:"length"`
}

type StageReceipt struct {
	ID             string        `json:"id"`
	Order          uint64        `json:"order"`
	InventoryIndex uint64        `json:"inventory_index"`
	OperationID    string        `json:"operation_id"`
	Input          ImageIdentity `json:"input"`
	Output         ImageIdentity `json:"output"`
	Locator        Locator       `json:"locator"`
	Region         string        `json:"region"`
	Offset         uint64        `json:"file_offset"`
	RVA            uint64        `json:"rva"`
	Expected       string        `json:"expected_hex"`
	Observed       string        `json:"observed_hex"`
	Replacement    string        `json:"replacement_hex"`
	Changed        []ByteExtent  `json:"changed_byte_extents"`
	Validation     string        `json:"validation"`
}

type TransformationReceipt struct {
	ID        string         `json:"id"`
	Contract  string         `json:"contract"`
	Profile   string         `json:"profile"`
	Guest     string         `json:"guest"`
	Original  ImageIdentity  `json:"original"`
	PlanID    string         `json:"plan_id"`
	Selection []Selection    `json:"selection"`
	Stages    []StageReceipt `json:"stages"`
	Final     ImageIdentity  `json:"final"`
	Outcome   string         `json:"outcome"`
}

type FailureObservation struct {
	ProcessingRecord
	Code           string `json:"code"`
	SuccessReceipt bool   `json:"successful_receipt"`
}

type DerivedImage struct {
	identity ImageIdentity
	data     []byte
}

func (image *DerivedImage) Identity() ImageIdentity { return image.identity }
func (image *DerivedImage) Bytes() []byte           { return bytes.Clone(image.data) }

func pointer(value uint64) *uint64 { return &value }

func DefaultRequest(original []byte) (PlanRequest, error) {
	identity, err := IdentifyImage(original)
	if err != nil {
		return PlanRequest{}, err
	}
	return PlanRequest{
		Contract: ContractVersion, Profile: ModelProfile, Guest: ModelGuest,
		Original: identity, Limits: DefaultLimits(),
		Operations: []Operation{{
			Name: "constant-fix", Kind: "instruction", Selected: true,
			AppliesTo: identity.ID, Locator: Locator{Domain: "file", FileOffset: pointer(ModelTextOffset)},
			Expected: bytes.Clone(original[0x200:0x205]), Replacement: []byte{0xb8, 42, 0, 0, 0},
		}},
	}, nil
}

func normalizeLimits(limits ResourceLimits) (ResourceLimits, error) {
	maximum := DefaultLimits()
	if limits == (ResourceLimits{}) {
		return maximum, nil
	}
	actual := []uint64{limits.ImageBytes, limits.Operations, limits.TargetBytes, limits.TotalTargetBytes, limits.PlanBytes, limits.DiagnosticBytes}
	ceilings := []uint64{maximum.ImageBytes, maximum.Operations, maximum.TargetBytes, maximum.TotalTargetBytes, maximum.PlanBytes, maximum.DiagnosticBytes}
	for i, value := range actual {
		if value == 0 || value > ceilings[i] {
			return ResourceLimits{}, failure("unsupported-resource-limits")
		}
	}
	// All diagnostics are fixed classification strings; 64 covers the longest.
	if limits.DiagnosticBytes < 64 {
		return ResourceLimits{}, failure("resource-limit-diagnostics")
	}
	return limits, nil
}

func ResolvePlan(original []byte, request PlanRequest) (*ResolvedPlan, FailureObservation, error) {
	return resolvePlanWithWork(original, request, newProcessing(original, request))
}

func resolvePlanWithWork(original []byte, request PlanRequest, work *modelProcessing) (*ResolvedPlan, FailureObservation, error) {
	// Source input is never written. Candidate is private even when resolution
	// computes deterministic output identities for a later immutable plan.
	candidate := []byte(nil)
	completed := uint64(0)
	fail := func(err error) (*ResolvedPlan, FailureObservation, error) {
		return nil, work.retain(original, candidate, completed, FailureCode(err), false), err
	}
	limits, err := preflightRequest(original, request, work)
	if err != nil {
		return fail(err)
	}
	work.record.Phase = "original-identity"
	originalContent := work.hash(original)
	work.record.OriginalBefore = &originalContent
	if request.Original != imageIdentityFromContent(originalContent) {
		return fail(failure("incorrect-image-identity"))
	}
	work.record.Phase = "structural-inspection"
	if _, err := inspectFixtureWithWork(original, work); err != nil {
		return fail(err)
	}
	candidate = work.prepareCandidate(original)
	plan := &ResolvedPlan{original: request.Original, limits: limits}
	selectedIndices := make(map[uint64]bool)
	total, requestBytes := uint64(0), uint64(0)
	for index, operation := range request.Operations {
		plan.selection = append(plan.selection, Selection{Optional: operation.Optional, Selected: operation.Selected})
		if uint64(len(operation.Name)) > limits.DiagnosticBytes || uint64(len(operation.Prerequisites)) > limits.Operations {
			return fail(failure("resource-limit-metadata"))
		}
		if operation.Kind != "data" && operation.Kind != "instruction" {
			return fail(failure("unsupported-operation"))
		}
		if !operation.Selected {
			if !operation.Optional {
				return fail(failure("required-operation-unselected"))
			}
			continue
		}
		if len(operation.Expected) == 0 || len(operation.Expected) != len(operation.Replacement) {
			return fail(failure("replacement-length"))
		}
		if uint64(len(operation.Expected)) > limits.TargetBytes || uint64(len(operation.Expected)) > limits.TotalTargetBytes-total {
			return fail(failure("resource-limit-target"))
		}
		total += uint64(len(operation.Expected))
		for i, prerequisite := range operation.Prerequisites {
			if prerequisite >= uint64(index) || !selectedIndices[prerequisite] {
				return fail(failure("missing-prerequisite"))
			}
			if i > 0 && operation.Prerequisites[i-1] >= prerequisite {
				return fail(failure("noncanonical-prerequisites"))
			}
		}
		if bytes.Equal(operation.Expected, operation.Replacement) {
			return fail(failure("no-op-excluded"))
		}
		work.record.Phase = "target-resolution"
		input := work.identify(candidate)
		if operation.AppliesTo != input.ID {
			return fail(failure("incorrect-stage-input"))
		}
		resolved, err := resolveOperation(candidate, operation, work)
		if err != nil {
			return fail(err)
		}
		for _, previous := range plan.operations {
			if overlaps(resolved.Offset, uint64(len(resolved.Expected)), previous.Offset, uint64(len(previous.Expected))) {
				return fail(failure("overlapping-targets"))
			}
		}
		resolved.InventoryIndex = uint64(index)
		resolved.Input = input
		copy(candidate[resolved.Offset:], resolved.Replacement)
		if _, err := inspectFixtureWithWork(candidate, work); err != nil {
			return fail(failure("intermediate-image-validation"))
		}
		resolved.Output = work.identify(candidate)
		resolved.ID = operationIdentity(resolved)
		plan.operations = append(plan.operations, resolved)
		selectedIndices[uint64(index)] = true
		completed++
		// Account the complete semantic operation, not only its digest in plan.
		requestBytes += uint64(len(resolved.Expected)+len(resolved.Replacement)) + 512 + 8*uint64(len(resolved.Prerequisites))
		if requestBytes > limits.PlanBytes {
			return fail(failure("resource-limit-plan"))
		}
	}
	if len(plan.operations) == 0 {
		return fail(failure("empty-selection"))
	}
	encoded := planEncoding(plan)
	if uint64(len(encoded))+requestBytes > limits.PlanBytes {
		return fail(failure("resource-limit-plan"))
	}
	plan.id = newIdentity("resolved-plan", encoded)
	work.record.Phase = "resolved"
	return plan, work.retain(original, candidate, completed, "success", false), nil
}

func resolveOperation(candidate []byte, operation Operation, work *modelProcessing) (ResolvedOperation, error) {
	work.record.Work.TargetResolutions++
	sections, err := inspectFixtureWithWork(candidate, work)
	if err != nil {
		return ResolvedOperation{}, err
	}
	locator := operation.Locator
	switch locator.Domain {
	case "file":
		if locator.FileOffset == nil || locator.RVA != nil {
			return ResolvedOperation{}, failure("invalid-address-domain")
		}
	case "rva":
		if locator.RVA == nil || locator.FileOffset != nil {
			return ResolvedOperation{}, failure("invalid-address-domain")
		}
	case "both":
		if locator.RVA == nil || locator.FileOffset == nil {
			return ResolvedOperation{}, failure("invalid-address-domain")
		}
	default:
		return ResolvedOperation{}, failure("invalid-address-domain")
	}
	extent := uint64(len(operation.Expected))
	for _, address := range []*uint64{locator.FileOffset, locator.RVA} {
		if address != nil && extent > ^uint64(0)-*address {
			return ResolvedOperation{}, failure("overflowing-extent")
		}
	}
	if locator.FileOffset != nil && !bounded(*locator.FileOffset, extent, uint64(len(candidate))) {
		return ResolvedOperation{}, failure("out-of-bounds-target")
	}
	if locator.RVA != nil && !bounded(*locator.RVA, extent, 1<<32) {
		return ResolvedOperation{}, failure("out-of-range-rva")
	}
	var selected *modelSection
	var offset, rva uint64
	for i := range sections {
		section := &sections[i]
		var displacement uint64
		if locator.FileOffset != nil {
			if *locator.FileOffset < section.offset || !bounded(*locator.FileOffset-section.offset, extent, section.raw) {
				continue
			}
			displacement = *locator.FileOffset - section.offset
		} else {
			if *locator.RVA < section.rva || !bounded(*locator.RVA-section.rva, extent, section.virtual) {
				continue
			}
			displacement = *locator.RVA - section.rva
			if !bounded(displacement, extent, section.raw) {
				return ResolvedOperation{}, failure("unbacked-target")
			}
		}
		if selected != nil {
			return ResolvedOperation{}, failure("ambiguous-target")
		}
		selected, offset, rva = section, section.offset+displacement, section.rva+displacement
	}
	if selected == nil {
		return ResolvedOperation{}, failure("unsupported-target-region")
	}
	if locator.RVA != nil && *locator.RVA != rva {
		return ResolvedOperation{}, failure("contradictory-locators")
	}
	if operation.Kind == "data" {
		if selected.name != ".data" || selected.flags != 0xc0000040 {
			return ResolvedOperation{}, failure("unsupported-target-region")
		}
	} else {
		if selected.name != ".text" || selected.flags != 0x60000020 {
			return ResolvedOperation{}, failure("unsupported-target-region")
		}
		if offset != ModelTextOffset {
			return ResolvedOperation{}, failure("invalid-instruction-boundary")
		}
		if extent != 5 {
			return ResolvedOperation{}, failure("incomplete-instruction")
		}
		if operation.Expected[0] != 0xb8 || operation.Replacement[0] != 0xb8 {
			return ResolvedOperation{}, failure("unsupported-instruction-encoding")
		}
	}
	if !bytes.Equal(candidate[offset:offset+extent], operation.Expected) {
		return ResolvedOperation{}, failure("unexpected-original-bytes")
	}
	return cloneResolvedOperation(ResolvedOperation{
		Kind: operation.Kind, Locator: locator, Region: selected.name,
		Offset: offset, RVA: rva, Expected: operation.Expected, Replacement: operation.Replacement,
		Prerequisites: operation.Prerequisites,
	}), nil
}

func cloneLocator(locator Locator) Locator {
	if locator.FileOffset != nil {
		locator.FileOffset = pointer(*locator.FileOffset)
	}
	if locator.RVA != nil {
		locator.RVA = pointer(*locator.RVA)
	}
	return locator
}

func cloneResolvedOperation(op ResolvedOperation) ResolvedOperation {
	op.Locator = cloneLocator(op.Locator)
	op.Expected = bytes.Clone(op.Expected)
	op.Replacement = bytes.Clone(op.Replacement)
	op.Prerequisites = append([]uint64{}, op.Prerequisites...)
	return op
}

func requestFromPlan(plan *ResolvedPlan) PlanRequest {
	request := PlanRequest{Contract: ContractVersion, Profile: ModelProfile, Guest: ModelGuest, Original: plan.original, Limits: plan.limits}
	for _, selection := range plan.selection {
		request.Operations = append(request.Operations, Operation{Kind: "data", Optional: selection.Optional, Selected: selection.Selected})
	}
	for _, op := range plan.operations {
		if op.InventoryIndex >= uint64(len(request.Operations)) {
			return PlanRequest{}
		}
		selection := plan.selection[op.InventoryIndex]
		request.Operations[op.InventoryIndex] = Operation{
			Kind: op.Kind, Optional: selection.Optional, Selected: selection.Selected, AppliesTo: op.Input.ID,
			Locator: cloneLocator(op.Locator), Expected: bytes.Clone(op.Expected), Replacement: bytes.Clone(op.Replacement),
			Prerequisites: append([]uint64{}, op.Prerequisites...),
		}
	}
	return request
}

// FinalValidator is fault injection for the ordinary downstream validation
// boundary. It cannot waive inspectFixture or modify the private candidate.
// It is never stored in a plan, identity-bearing manifest, or production path.
type FinalValidator func([]byte) error

func ExecutePlan(original []byte, plan *ResolvedPlan, additional FinalValidator) (*DerivedImage, TransformationReceipt, error) {
	return executePlanWithWork(original, plan, additional, newProcessing(original, planRequestHeader(plan)))
}

func executePlanWithWork(original []byte, plan *ResolvedPlan, additional FinalValidator, work *modelProcessing) (*DerivedImage, TransformationReceipt, error) {
	receipt := TransformationReceipt{Contract: ContractVersion, Profile: ModelProfile, Guest: ModelGuest, Outcome: "failed"}
	var candidate []byte
	completed := uint64(0)
	fail := func(err error) (*DerivedImage, TransformationReceipt, error) {
		work.retain(original, candidate, completed, FailureCode(err), false)
		return nil, receipt, err
	}
	if err := preflightResolvedPlan(original, plan, work); err != nil {
		return fail(err)
	}
	receipt.Original, receipt.PlanID = plan.original, plan.id
	receipt.Selection = append([]Selection{}, plan.selection...)
	work.record.Work.PlanReconstructions++
	rebuilt, observed, err := resolvePlanWithWork(original, requestFromPlan(plan), work)
	if err != nil {
		work.last = observed
		return nil, receipt, err
	}
	if !reflect.DeepEqual(plan.View(), rebuilt.View()) {
		return fail(failure("contradictory-resolved-plan"))
	}
	candidate = work.prepareCandidate(original)
	for order, op := range rebuilt.operations {
		work.record.Phase = "transformation-execution"
		before := bytes.Clone(candidate[op.Offset : op.Offset+uint64(len(op.Expected))])
		copy(candidate[op.Offset:], op.Replacement)
		if _, err := inspectFixtureWithWork(candidate, work); err != nil {
			return fail(failure("intermediate-image-validation"))
		}
		stage := StageReceipt{
			Order: uint64(order), InventoryIndex: op.InventoryIndex, OperationID: op.ID,
			Input: op.Input, Output: work.identify(candidate), Locator: cloneLocator(op.Locator),
			Region: op.Region, Offset: op.Offset, RVA: op.RVA,
			Expected: hex.EncodeToString(op.Expected), Observed: hex.EncodeToString(before), Replacement: hex.EncodeToString(op.Replacement),
			Changed: changedExtents(op.Offset, before, op.Replacement), Validation: "synthetic-stage-valid",
		}
		stage.ID = stageIdentity(stage)
		receipt.Stages = append(receipt.Stages, stage)
		completed++
		if work.failAfterStage != 0 && completed == work.failAfterStage {
			return fail(failure("injected-execution-failure"))
		}
	}
	work.record.Phase = "final-validation"
	if _, err := inspectFixtureWithWork(candidate, work); err != nil {
		return fail(failure("derived-image-validation"))
	}
	if additional != nil {
		observation := work.prepareCandidate(candidate)
		work.record.Phase = "final-validation"
		if err := additional(observation); err != nil {
			return fail(failure("downstream-validation-failed"))
		}
	}
	receipt.Final, receipt.Outcome = work.identify(candidate), "model-transformation-complete"
	receipt.ID = receiptIdentity(receipt)
	work.record.Phase = "complete"
	work.retain(original, candidate, completed, "success", true)
	return &DerivedImage{identity: receipt.Final, data: candidate}, receipt, nil
}

func changedExtents(base uint64, before, after []byte) []ByteExtent {
	var extents []ByteExtent
	for i := 0; i < len(before); {
		if before[i] == after[i] {
			i++
			continue
		}
		start := i
		for i < len(before) && before[i] != after[i] {
			i++
		}
		extents = append(extents, ByteExtent{base + uint64(start), uint64(i - start)})
	}
	return extents
}

// Verification is selected by independent original bytes and requested plan.
// Self-consistent hashes in a supplied receipt are not sufficient authority.
func VerifyReceipt(original []byte, request PlanRequest, receipt TransformationReceipt) error {
	return verifyReceiptWithWork(original, request, receipt, newProcessing(original, request))
}

func verifyReceiptWithWork(original []byte, request PlanRequest, receipt TransformationReceipt, work *modelProcessing) error {
	limits, err := preflightRequest(original, request, work)
	if err == nil {
		err = validateReceiptStorage(receipt, limits)
	}
	if err != nil {
		work.retain(original, nil, 0, FailureCode(err), false)
		return err
	}
	plan, _, err := resolvePlanWithWork(original, request, work)
	if err != nil {
		return err
	}
	_, expected, err := executePlanWithWork(original, plan, nil, work)
	if err != nil {
		return err
	}
	work.record.Phase = "receipt-verification"
	if !reflect.DeepEqual(expected, receipt) {
		work.retain(original, nil, uint64(len(expected.Stages)), "contradictory-transformation-receipt", false)
		return failure("contradictory-transformation-receipt")
	}
	work.retain(original, nil, uint64(len(expected.Stages)), "success", true)
	return nil
}
