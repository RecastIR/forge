package main

import (
	"encoding/binary"
	"reflect"
)

const LegacyQualificationSource = "9a3a1a770b0b8c5a5fa6fd0235464c1737d0fc67"

// These private v1 records freeze only the bounded positive reproduction of
// F1. They intentionally inherit plan identity from the expected contract.
// The exact original package was also executed separately at the source above;
// its source identities, added test and raw outputs are retained in the capture.
// Nothing here can construct a corrected QualificationObservation.
type LegacyQualificationContract struct {
	ID                   string             `json:"id"`
	Version              string             `json:"version"`
	Scope                string             `json:"scope"`
	Role                 string             `json:"role"`
	Input                ImageIdentity      `json:"input"`
	PlanID               string             `json:"plan_id"`
	ConfigurationID      string             `json:"configuration_id"`
	Observer             string             `json:"observer"`
	Comparison           string             `json:"comparison"`
	Initial              QualificationState `json:"initial"`
	Expected             QualificationState `json:"expected"`
	RequiredObservations []string           `json:"required_observations"`
}

type LegacyQualificationBinding struct {
	ContractID      string        `json:"contract_id"`
	ContractVersion string        `json:"contract_version"`
	ConfigurationID string        `json:"configuration_id"`
	Input           ImageIdentity `json:"input"`
	PlanID          string        `json:"plan_id"`
	Role            string        `json:"role"`
	Scope           string        `json:"scope"`
	Observer        string        `json:"observer"`
	Comparison      string        `json:"comparison"`
}

type LegacyQualificationObservation struct {
	Binding  LegacyQualificationBinding `json:"binding"`
	Initial  QualificationState         `json:"initial"`
	Final    QualificationState         `json:"final"`
	Observed []string                   `json:"observed"`
}

type LegacyProvenanceReproduction struct {
	SourceRevision  string                         `json:"source_revision"`
	Required        LegacyQualificationContract    `json:"required_contract"`
	Observed        LegacyQualificationObservation `json:"observed_under_a_from_b"`
	ActualPlanID    string                         `json:"actual_plan_id"`
	ActualReceiptID string                         `json:"actual_receipt_id"`
	Assessment      string                         `json:"assessment"`
}

func legacyRequiredV1(input ImageIdentity, planID string) LegacyQualificationContract {
	initial := qualificationInitialState()
	expected := initial
	expected.GPR[0], expected.PC, expected.Completion = 42, initial.PC+5, "instruction-boundary"
	contract := LegacyQualificationContract{
		Version: "PATCH.1/qualification-model-v1", Scope: qualificationScope,
		Role: "modified-behavior", Input: input, PlanID: planID,
		Observer: "PATCH.1/state-observer-model-v1", Comparison: qualificationComparison,
		Initial: initial, Expected: expected, RequiredObservations: qualificationRequiredObservations(),
	}
	var config identityEncoder
	for _, value := range []string{contract.Version, contract.Scope, contract.Role, input.ID, planID, contract.Observer, contract.Comparison} {
		config.text(value)
	}
	contract.ConfigurationID = newIdentity("qualification-configuration", config.bytes)
	var identity identityEncoder
	identity.text(contract.ConfigurationID)
	encodeQualificationState(&identity, initial)
	encodeQualificationState(&identity, expected)
	identity.number(uint64(len(contract.RequiredObservations)))
	for _, name := range contract.RequiredObservations {
		identity.text(name)
	}
	contract.ID = newIdentity("qualification-contract", identity.bytes)
	return contract
}

func legacyBindingV1(contract LegacyQualificationContract) LegacyQualificationBinding {
	return LegacyQualificationBinding{
		ContractID: contract.ID, ContractVersion: contract.Version, ConfigurationID: contract.ConfigurationID,
		Input: contract.Input, PlanID: contract.PlanID, Role: contract.Role, Scope: contract.Scope,
		Observer: contract.Observer, Comparison: contract.Comparison,
	}
}

func reproduceLegacyProvenance(a, b *TransformationResult) (LegacyProvenanceReproduction, error) {
	required := legacyRequiredV1(a.derived.Identity(), a.plan.ID())
	image := b.derived.Bytes()
	identity, err := IdentifyImage(image)
	if err != nil {
		return LegacyProvenanceReproduction{}, err
	}
	// Frozen original defect: only input identity is independently observed;
	// the plan and configuration are copied from the expectation.
	observed := LegacyQualificationObservation{Binding: legacyBindingV1(required), Initial: qualificationInitialState(), Observed: qualificationRequiredObservations()}
	observed.Binding.Input = identity
	observed.Final = observed.Initial
	observed.Final.GPR[0] = uint64(binary.LittleEndian.Uint32(image[ModelTextOffset+1 : ModelTextOffset+5]))
	observed.Final.PC += 5
	observed.Final.Completion = "instruction-boundary"
	assessment := "historical-reproduction-failed"
	if observed.Binding == legacyBindingV1(required) && observed.Initial == required.Initial && observed.Final == required.Expected && reflect.DeepEqual(observed.Observed, required.RequiredObservations) {
		assessment = "accepted-model-observations"
	}
	return LegacyProvenanceReproduction{LegacyQualificationSource, required, observed, b.plan.ID(), b.receipt.ID, assessment}, nil
}
