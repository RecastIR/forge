package main

import "bytes"

const ProcessingContractVersion = "PATCH.1a/processing-v2"

// These counters witness this finite model's processing boundaries. They are
// per invocation, are never consulted for admission, and expose no production
// accounting API. A content hash always covers a whole original/candidate.
type WorkCounters struct {
	ContentHashes         uint64 `json:"content_hashes"`
	ContentHashBytes      uint64 `json:"content_hash_bytes"`
	StructuralInspections uint64 `json:"structural_inspections"`
	PEParses              uint64 `json:"pe_parses"`
	CandidateAllocations  uint64 `json:"candidate_allocations"`
	CandidateCopies       uint64 `json:"candidate_copies"`
	CandidateCopiedBytes  uint64 `json:"candidate_copied_bytes"`
	TargetResolutions     uint64 `json:"target_resolutions"`
	PlanReconstructions   uint64 `json:"plan_reconstructions"`
}

type ProcessingRecord struct {
	Version             string           `json:"version"`
	Phase               string           `json:"phase"`
	ObservedInputBytes  uint64           `json:"observed_input_bytes"`
	RequestedContract   string           `json:"requested_contract"`
	RequestedProfile    string           `json:"requested_profile"`
	RequestedGuest      string           `json:"requested_guest"`
	RequestedLimits     ResourceLimits   `json:"requested_limits"`
	ApplicableLimits    *ResourceLimits  `json:"applicable_limits"`
	InputBoundValidated bool             `json:"input_bound_validated"`
	OriginalBefore      *ContentIdentity `json:"original_before"`
	OriginalAfter       *ContentIdentity `json:"original_after"`
	Candidate           *ContentIdentity `json:"private_candidate"`
	OriginalUnchanged   *bool            `json:"original_unchanged"`
	Completed           uint64           `json:"completed_private_stages"`
	Work                WorkCounters     `json:"work"`
}

type modelProcessing struct {
	record ProcessingRecord
	last   FailureObservation
	// Fixed fault injection for this research model, never a plan field or
	// exported transformation input. Zero disables it on every ordinary path.
	failAfterStage uint64
}

func boundedPolicyLabel(value string) string {
	if len(value) > 64 {
		return "<oversize-policy-label>"
	}
	return value
}

func newProcessing(original []byte, request PlanRequest) *modelProcessing {
	return &modelProcessing{record: ProcessingRecord{
		Version: ProcessingContractVersion, Phase: "request-policy", ObservedInputBytes: uint64(len(original)),
		RequestedContract: boundedPolicyLabel(request.Contract), RequestedProfile: boundedPolicyLabel(request.Profile),
		RequestedGuest: boundedPolicyLabel(request.Guest), RequestedLimits: request.Limits,
	}}
}

func (work *modelProcessing) hash(image []byte) ContentIdentity {
	work.record.Work.ContentHashes++
	work.record.Work.ContentHashBytes += uint64(len(image))
	return contentIdentity(image)
}

func (work *modelProcessing) identify(image []byte) ImageIdentity {
	return imageIdentityFromContent(work.hash(image))
}

func (work *modelProcessing) prepareCandidate(original []byte) []byte {
	work.record.Phase = "candidate-preparation"
	work.record.Work.CandidateAllocations++
	work.record.Work.CandidateCopies++
	work.record.Work.CandidateCopiedBytes += uint64(len(original))
	return bytes.Clone(original)
}

func (work *modelProcessing) retain(original, candidate []byte, completed uint64, code string, successReceipt bool) FailureObservation {
	// A missing identity is null, not the digest of empty bytes. Failure handling
	// cannot acquire an identity that the applicable input bound never admitted.
	if work.record.OriginalBefore != nil {
		after := work.hash(original)
		unchanged := *work.record.OriginalBefore == after
		work.record.OriginalAfter, work.record.OriginalUnchanged = &after, &unchanged
	}
	work.record.Candidate = nil
	if candidate != nil {
		identity := work.hash(candidate)
		work.record.Candidate = &identity
	}
	work.record.Completed = completed
	work.last = FailureObservation{ProcessingRecord: work.record, Code: code, SuccessReceipt: successReceipt}
	return work.last
}

func validateIdentityStorage(identity ImageIdentity) error {
	if len(identity.ID) > 64 || len(identity.Content.SHA256) > 64 || len(identity.Module) > 64 || len(identity.Format) > 16 || len(identity.Guest) > 64 || len(identity.Interpretation) > 64 {
		return failure("resource-limit-metadata")
	}
	return nil
}

// Preflight checks only fixed-size policy values, slice/string lengths, and at
// most the admitted operation inventory. It never traverses original bytes.
func preflightRequest(original []byte, request PlanRequest, work *modelProcessing) (ResourceLimits, error) {
	work.record.Phase = "request-policy"
	if request.Contract != ContractVersion || request.Profile != ModelProfile || request.Guest != ModelGuest {
		return ResourceLimits{}, failure("unsupported-contract-profile")
	}
	limits, err := normalizeLimits(request.Limits)
	if err != nil {
		return limits, err
	}
	work.record.ApplicableLimits = &limits
	work.record.Phase = "input-length"
	if uint64(len(original)) > limits.ImageBytes {
		return limits, failure("resource-limit-image")
	}
	work.record.InputBoundValidated = true
	work.record.Phase = "request-bounds"
	if err := validateIdentityStorage(request.Original); err != nil {
		return limits, err
	}
	if len(request.Operations) == 0 || uint64(len(request.Operations)) > limits.Operations {
		return limits, failure("resource-limit-operations")
	}
	if uint64(len(request.Label)) > limits.DiagnosticBytes {
		return limits, failure("resource-limit-metadata")
	}
	descriptionBytes, selectedBytes, resolvedBytes, selectedCount := uint64(len(request.Label)), uint64(0), uint64(0), uint64(0)
	for _, operation := range request.Operations {
		if uint64(len(operation.Name)) > limits.DiagnosticBytes || len(operation.Kind) > 16 || len(operation.AppliesTo) > 64 || len(operation.Locator.Domain) > 16 || uint64(len(operation.Prerequisites)) > limits.Operations {
			return limits, failure("resource-limit-metadata")
		}
		if uint64(len(operation.Expected)) > limits.TargetBytes || uint64(len(operation.Replacement)) > limits.TargetBytes {
			return limits, failure("resource-limit-target")
		}
		descriptionBytes += uint64(len(operation.Name)+len(operation.Kind)+len(operation.AppliesTo)+len(operation.Locator.Domain)+len(operation.Expected)+len(operation.Replacement)) + 128 + 8*uint64(len(operation.Prerequisites))
		if descriptionBytes > limits.PlanBytes {
			return limits, failure("resource-limit-plan")
		}
		if operation.Selected {
			if uint64(len(operation.Expected)) > limits.TotalTargetBytes-selectedBytes {
				return limits, failure("resource-limit-target")
			}
			selectedBytes += uint64(len(operation.Expected))
			resolvedBytes += uint64(len(operation.Expected)+len(operation.Replacement)) + 512 + 8*uint64(len(operation.Prerequisites))
			selectedCount++
		}
	}
	// Conservative existing plan storage is reserved before any operation copy,
	// candidate allocation or canonical encoding, instead of after those writes.
	planBytes := uint64(8+len(ContractVersion)+8+len(ModelProfile)+8+len(ModelGuest)) + 72 + 6*8 + 8 + 2*uint64(len(request.Operations)) + 8 + 80*selectedCount
	if resolvedBytes > limits.PlanBytes || planBytes > limits.PlanBytes-resolvedBytes {
		return limits, failure("resource-limit-plan")
	}
	return limits, nil
}

func planRequestHeader(plan *ResolvedPlan) PlanRequest {
	if plan == nil {
		return PlanRequest{Contract: ContractVersion, Profile: ModelProfile, Guest: ModelGuest, Limits: DefaultLimits()}
	}
	return PlanRequest{Contract: ContractVersion, Profile: ModelProfile, Guest: ModelGuest, Original: plan.original, Limits: plan.limits}
}

// Validate a resolved plan's bounded storage before reconstructing or cloning
// it. This protects execution even from package-local corruption controls.
func preflightResolvedPlan(original []byte, plan *ResolvedPlan, work *modelProcessing) error {
	if plan == nil {
		return failure("missing-resolved-plan")
	}
	work.record.Phase = "request-policy"
	limits, err := normalizeLimits(plan.limits)
	if err != nil {
		return err
	}
	work.record.ApplicableLimits = &limits
	work.record.Phase = "input-length"
	if uint64(len(original)) > limits.ImageBytes {
		return failure("resource-limit-image")
	}
	work.record.InputBoundValidated = true
	work.record.Phase = "request-bounds"
	if len(plan.id) > 64 {
		return failure("resource-limit-metadata")
	}
	if err := validateIdentityStorage(plan.original); err != nil {
		return err
	}
	if len(plan.selection) == 0 || uint64(len(plan.selection)) > limits.Operations || len(plan.operations) == 0 || uint64(len(plan.operations)) > limits.Operations {
		return failure("resource-limit-operations")
	}
	var storage, targetBytes uint64
	for _, operation := range plan.operations {
		if len(operation.ID) > 64 || len(operation.Kind) > 16 || len(operation.Region) > 16 || len(operation.Locator.Domain) > 16 || uint64(len(operation.Prerequisites)) > limits.Operations {
			return failure("resource-limit-metadata")
		}
		if err := validateIdentityStorage(operation.Input); err != nil {
			return err
		}
		if err := validateIdentityStorage(operation.Output); err != nil {
			return err
		}
		if uint64(len(operation.Expected)) > limits.TargetBytes || uint64(len(operation.Replacement)) > limits.TargetBytes || uint64(len(operation.Expected)) > limits.TotalTargetBytes-targetBytes {
			return failure("resource-limit-target")
		}
		targetBytes += uint64(len(operation.Expected))
		storage += uint64(len(operation.Expected)+len(operation.Replacement)) + 512 + 8*uint64(len(operation.Prerequisites))
	}
	planBytes := uint64(8+len(ContractVersion)+8+len(ModelProfile)+8+len(ModelGuest)) + 72 + 6*8 + 8 + 2*uint64(len(plan.selection)) + 8 + 80*uint64(len(plan.operations))
	if storage > limits.PlanBytes || planBytes > limits.PlanBytes-storage {
		return failure("resource-limit-plan")
	}
	return nil
}

func validateReceiptStorage(receipt TransformationReceipt, limits ResourceLimits) error {
	for _, value := range []string{receipt.ID, receipt.Contract, receipt.Profile, receipt.Guest, receipt.PlanID, receipt.Outcome} {
		if len(value) > 64 {
			return failure("resource-limit-metadata")
		}
	}
	if err := validateIdentityStorage(receipt.Original); err != nil {
		return err
	}
	if err := validateIdentityStorage(receipt.Final); err != nil {
		return err
	}
	if uint64(len(receipt.Selection)) > limits.Operations || uint64(len(receipt.Stages)) > limits.Operations {
		return failure("resource-limit-operations")
	}
	// Retained receipts have a separate fixed bound matching the profile's
	// maximum canonical-plan extent. Reduced plan budgets restrict planning,
	// not the size of the independently reconstructed diagnostic receipt.
	storage := uint64(1024 + 2*len(receipt.Selection))
	for _, stage := range receipt.Stages {
		if len(stage.ID) > 64 || len(stage.OperationID) > 64 || len(stage.Region) > 16 || len(stage.Locator.Domain) > 16 || len(stage.Validation) > 64 {
			return failure("resource-limit-metadata")
		}
		if err := validateIdentityStorage(stage.Input); err != nil {
			return err
		}
		if err := validateIdentityStorage(stage.Output); err != nil {
			return err
		}
		if uint64(len(stage.Expected)) > 2*limits.TargetBytes || uint64(len(stage.Observed)) > 2*limits.TargetBytes || uint64(len(stage.Replacement)) > 2*limits.TargetBytes || uint64(len(stage.Changed)) > limits.TargetBytes {
			return failure("resource-limit-receipt")
		}
		storage += uint64(1024 + len(stage.Expected) + len(stage.Observed) + len(stage.Replacement) + 16*len(stage.Changed))
		if storage > DefaultLimits().PlanBytes {
			return failure("resource-limit-receipt")
		}
	}
	return nil
}
