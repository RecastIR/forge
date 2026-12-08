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
	Code           string          `json:"code"`
	Completed      uint64          `json:"completed_private_stages"`
	Candidate      ContentIdentity `json:"private_candidate_observation"`
	OriginalAfter  ContentIdentity `json:"original_after"`
	SuccessReceipt bool            `json:"successful_receipt"`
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

func validateRequest(original []byte, request PlanRequest) (ResourceLimits, error) {
	if request.Contract != ContractVersion || request.Profile != ModelProfile || request.Guest != ModelGuest {
		return ResourceLimits{}, failure("unsupported-contract-profile")
	}
	limits, err := normalizeLimits(request.Limits)
	if err != nil {
		return limits, err
	}
	if uint64(len(original)) > limits.ImageBytes {
		return limits, failure("resource-limit-image")
	}
	if len(request.Operations) == 0 || uint64(len(request.Operations)) > limits.Operations {
		return limits, failure("resource-limit-operations")
	}
	if uint64(len(request.Label)) > limits.DiagnosticBytes {
		return limits, failure("resource-limit-metadata")
	}
	// Even excluded optional descriptions have finite parse/storage cost. They
	// may name an absent target, but cannot hide oversized bytes or commands.
	descriptionBytes := uint64(len(request.Label))
	for _, operation := range request.Operations {
		if uint64(len(operation.Name)) > limits.DiagnosticBytes || len(operation.AppliesTo) > 64 || len(operation.Locator.Domain) > 16 || uint64(len(operation.Prerequisites)) > limits.Operations {
			return limits, failure("resource-limit-metadata")
		}
		if uint64(len(operation.Expected)) > limits.TargetBytes || uint64(len(operation.Replacement)) > limits.TargetBytes {
			return limits, failure("resource-limit-target")
		}
		descriptionBytes += uint64(len(operation.Name)+len(operation.AppliesTo)+len(operation.Locator.Domain)+len(operation.Expected)+len(operation.Replacement)) + 128 + 8*uint64(len(operation.Prerequisites))
		if descriptionBytes > limits.PlanBytes {
			return limits, failure("resource-limit-plan")
		}
	}
	identity, err := IdentifyImage(original)
	if err != nil {
		return limits, err
	}
	if request.Original != identity {
		return limits, failure("incorrect-image-identity")
	}
	return limits, nil
}

func ResolvePlan(original []byte, request PlanRequest) (*ResolvedPlan, FailureObservation, error) {
	// Source input is never written. Candidate is private even when resolution
	// computes deterministic output identities for a later immutable plan.
	candidate := []byte(nil)
	completed := uint64(0)
	fail := func(err error) (*ResolvedPlan, FailureObservation, error) {
		return nil, FailureObservation{Code: FailureCode(err), Completed: completed, Candidate: contentIdentity(candidate), OriginalAfter: contentIdentity(original)}, err
	}
	limits, err := validateRequest(original, request)
	if err != nil {
		return fail(err)
	}
	candidate = bytes.Clone(original)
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
		input := imageIdentity(candidate)
		if operation.AppliesTo != input.ID {
			return fail(failure("incorrect-stage-input"))
		}
		resolved, err := resolveOperation(candidate, operation)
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
		if _, err := inspectFixture(candidate); err != nil {
			return fail(failure("intermediate-image-validation"))
		}
		resolved.Output = imageIdentity(candidate)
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
	return plan, FailureObservation{}, nil
}

func resolveOperation(candidate []byte, operation Operation) (ResolvedOperation, error) {
	sections, err := inspectFixture(candidate)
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
	receipt := TransformationReceipt{Contract: ContractVersion, Profile: ModelProfile, Guest: ModelGuest, Outcome: "failed"}
	if plan == nil {
		return nil, receipt, failure("missing-resolved-plan")
	}
	receipt.Original, receipt.PlanID = plan.original, plan.id
	receipt.Selection = append([]Selection{}, plan.selection...)
	// Independently reconstruct all resolved facts before execution. A private
	// plan is not an authority to bypass applicability if storage was corrupted.
	rebuilt, _, err := ResolvePlan(original, requestFromPlan(plan))
	if err != nil {
		return nil, receipt, err
	}
	if !reflect.DeepEqual(plan.View(), rebuilt.View()) {
		return nil, receipt, failure("contradictory-resolved-plan")
	}
	candidate := bytes.Clone(original)
	for order, op := range rebuilt.operations {
		before := bytes.Clone(candidate[op.Offset : op.Offset+uint64(len(op.Expected))])
		copy(candidate[op.Offset:], op.Replacement)
		if _, err := inspectFixture(candidate); err != nil {
			return nil, receipt, failure("intermediate-image-validation")
		}
		stage := StageReceipt{
			Order: uint64(order), InventoryIndex: op.InventoryIndex, OperationID: op.ID,
			Input: op.Input, Output: imageIdentity(candidate), Locator: cloneLocator(op.Locator),
			Region: op.Region, Offset: op.Offset, RVA: op.RVA,
			Expected: hex.EncodeToString(op.Expected), Observed: hex.EncodeToString(before), Replacement: hex.EncodeToString(op.Replacement),
			Changed: changedExtents(op.Offset, before, op.Replacement), Validation: "synthetic-stage-valid",
		}
		stage.ID = stageIdentity(stage)
		receipt.Stages = append(receipt.Stages, stage)
	}
	if _, err := IdentifyImage(candidate); err != nil {
		return nil, receipt, failure("derived-image-validation")
	}
	if additional != nil {
		if err := additional(bytes.Clone(candidate)); err != nil {
			return nil, receipt, failure("downstream-validation-failed")
		}
	}
	receipt.Final, receipt.Outcome = imageIdentity(candidate), "model-transformation-complete"
	receipt.ID = receiptIdentity(receipt)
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
	plan, _, err := ResolvePlan(original, request)
	if err != nil {
		return err
	}
	_, expected, err := ExecutePlan(original, plan, nil)
	if err != nil {
		return err
	}
	if !reflect.DeepEqual(expected, receipt) {
		return failure("contradictory-transformation-receipt")
	}
	return nil
}
