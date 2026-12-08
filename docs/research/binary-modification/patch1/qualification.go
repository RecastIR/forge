package main

import (
	"bytes"
	"encoding/binary"
	"encoding/json"
	"fmt"
	"reflect"
)

const QualificationContractVersion = "PATCH.1a/qualification-model-v2"
const QualificationObserverVersion = "PATCH.1a/state-observer-model-v2"
const qualificationComparison = "exact-typed-model-state-v1"
const qualificationScope = "research-only-single-MOV-state-model"

// This is an observation model for the five-byte fixture instruction. These
// fields are Go values, not native registers, a Forge context or execution
// evidence. It neither admits an instruction nor updates the CPU inventory.
type QualificationState struct {
	GPR            [16]uint64 `json:"gpr_rax_rcx_rdx_rbx_rsp_rbp_rsi_rdi_r8_to_r15"`
	Flags          [7]bool    `json:"flags_cf_pf_af_zf_sf_of_df"`
	MemoryBase     uint64     `json:"memory_base"`
	Memory         [16]byte   `json:"memory"`
	PC             uint64     `json:"pc"`
	MemoryReads    uint64     `json:"memory_reads"`
	MemoryWrites   uint64     `json:"memory_writes"`
	APIEvents      uint64     `json:"api_events"`
	ResourceEvents uint64     `json:"resource_events"`
	Completion     string     `json:"completion"`
	Fault          string     `json:"fault"`
}

type QualificationContract struct {
	ID                   string                    `json:"id"`
	Version              string                    `json:"version"`
	Scope                string                    `json:"scope"`
	Role                 string                    `json:"role"`
	Input                ImageIdentity             `json:"input"`
	Original             ImageIdentity             `json:"original"`
	Transformation       *TransformationProvenance `json:"transformation"`
	ConfigurationID      string                    `json:"configuration_id"`
	Observer             string                    `json:"observer"`
	Comparison           string                    `json:"comparison"`
	Initial              QualificationState        `json:"initial"`
	Expected             QualificationState        `json:"expected"`
	RequiredObservations []string                  `json:"required_observations"`
}

type QualificationBinding struct {
	ContractVersion string                    `json:"contract_version"`
	ConfigurationID string                    `json:"configuration_id"`
	Input           ImageIdentity             `json:"input"`
	Original        ImageIdentity             `json:"original"`
	Transformation  *TransformationProvenance `json:"transformation"`
	Role            string                    `json:"role"`
	Scope           string                    `json:"scope"`
	Observer        string                    `json:"observer"`
	Comparison      string                    `json:"comparison"`
}

type QualificationObservation struct {
	Binding   QualificationBinding `json:"binding"`
	Initial   QualificationState   `json:"initial"`
	Final     QualificationState   `json:"final"`
	Observed  []string             `json:"observed"`
	authority *qualificationAuthority
}

type qualificationAuthority struct {
	original       []byte
	transformation *TransformationResult
}

type QualificationAuthorityView struct {
	Kind           string                    `json:"kind"`
	OriginalBytes  []byte                    `json:"original_bytes,omitempty"`
	Transformation *TransformationResultView `json:"transformation,omitempty"`
}

func (observation QualificationObservation) MarshalJSON() ([]byte, error) {
	type view QualificationObservation
	var authority *QualificationAuthorityView
	if observation.authority != nil {
		authority = &QualificationAuthorityView{Kind: "original-input", OriginalBytes: bytes.Clone(observation.authority.original)}
		if observation.authority.transformation != nil {
			transformation := observation.authority.transformation.View()
			authority = &QualificationAuthorityView{Kind: "successful-transformation", Transformation: &transformation}
		}
	}
	return json.Marshal(struct {
		view
		Authority *QualificationAuthorityView `json:"actual_authority"`
	}{view(observation), authority})
}

type QualificationCase struct {
	Case               string                   `json:"case"`
	ExpectedAssessment string                   `json:"expected_assessment"`
	ActualAssessment   string                   `json:"actual_assessment"`
	MeetsExpectation   bool                     `json:"meets_expectation"`
	Contract           QualificationContract    `json:"contract"`
	Observation        QualificationObservation `json:"observation"`
}

func qualificationInitialState() QualificationState {
	state := QualificationState{
		Flags:      [7]bool{true, false, true, false, true, true, false},
		MemoryBase: 0x70001000,
		Memory:     [16]byte{0x71, 0x92, 0x13, 0xb4, 0x25, 0xd6, 0x37, 0xf8, 0x49, 0xaa, 0x5b, 0xcc, 0x6d, 0xee, 0x7f, 0x80},
		PC:         0x140001000,
		Completion: "before-instruction",
		Fault:      "none",
	}
	for index := range state.GPR {
		state.GPR[index] = 0x1122334400000000 + uint64(index)*0x1020304
	}
	state.GPR[0] = 0xfedcba9876543210
	state.GPR[4] = 0x70002000
	return state
}

func qualificationRequiredObservations() []string {
	return []string{
		"initial-state", "gpr", "flags", "memory-base", "memory-bytes",
		"pc", "memory-reads", "memory-writes", "api-events", "resource-events",
		"completion", "fault",
	}
}

func encodeQualificationState(e *identityEncoder, state QualificationState) {
	for _, value := range state.GPR {
		e.number(value)
	}
	for _, value := range state.Flags {
		e.boolean(value)
	}
	e.number(state.MemoryBase)
	e.blob(state.Memory[:])
	e.number(state.PC)
	e.number(state.MemoryReads)
	e.number(state.MemoryWrites)
	e.number(state.APIEvents)
	e.number(state.ResourceEvents)
	e.text(state.Completion)
	e.text(state.Fault)
}

func qualificationConfigurationID(contract QualificationContract) string {
	var e identityEncoder
	e.text(contract.Version)
	e.text(contract.Scope)
	e.text(contract.Role)
	e.text(contract.Original.ID)
	e.text(contract.Input.ID)
	e.boolean(contract.Transformation != nil)
	if contract.Transformation != nil {
		e.text(contract.Transformation.Contract)
		e.text(contract.Transformation.Original.ID)
		e.text(contract.Transformation.Derived.ID)
		e.text(contract.Transformation.PlanID)
		e.text(contract.Transformation.ReceiptID)
	}
	e.text(contract.Observer)
	e.text(contract.Comparison)
	return newIdentity("qualification-configuration", e.bytes)
}

func qualificationContractID(contract QualificationContract) string {
	var e identityEncoder
	e.text(contract.ConfigurationID)
	encodeQualificationState(&e, contract.Initial)
	encodeQualificationState(&e, contract.Expected)
	e.number(uint64(len(contract.RequiredObservations)))
	for _, name := range contract.RequiredObservations {
		e.text(name)
	}
	return newIdentity("qualification-contract", e.bytes)
}

// Expectations are authored independently from the observed instruction bytes.
// The original remains 40; only the separately selected modified contract says
// 42. Neither a recorded outcome nor the transformed immediate chooses it.
func qualificationContract(image ImageIdentity, transformation *TransformationProvenance, role string) (QualificationContract, error) {
	if role != "original-behavior" && role != "modified-behavior" {
		return QualificationContract{}, fmt.Errorf("unsupported qualification role")
	}
	if err := validateIdentityStorage(image); err != nil {
		return QualificationContract{}, err
	}
	if image.ID == "" || role == "modified-behavior" && transformation == nil || role == "original-behavior" && transformation != nil {
		return QualificationContract{}, fmt.Errorf("incomplete or contradictory qualification identity")
	}
	original := image
	if transformation != nil {
		if err := validateIdentityStorage(transformation.Original); err != nil {
			return QualificationContract{}, err
		}
		if err := validateIdentityStorage(transformation.Derived); err != nil {
			return QualificationContract{}, err
		}
		if transformation.Contract != ContractVersion || transformation.Original.ID == "" || transformation.Derived != image || len(transformation.PlanID) != 64 || len(transformation.ReceiptID) != 64 {
			return QualificationContract{}, fmt.Errorf("incomplete or contradictory transformation requirement")
		}
		owned := *transformation
		transformation, original = &owned, owned.Original
	}
	initial := qualificationInitialState()
	expected := initial
	expected.GPR[0] = 40
	if role == "modified-behavior" {
		expected.GPR[0] = 42
	}
	expected.PC += 5
	expected.Completion = "instruction-boundary"
	contract := QualificationContract{
		Version: QualificationContractVersion, Scope: qualificationScope, Role: role,
		Input: image, Original: original, Transformation: transformation, Observer: QualificationObserverVersion,
		Comparison: qualificationComparison, Initial: initial, Expected: expected,
		RequiredObservations: qualificationRequiredObservations(),
	}
	contract.ConfigurationID = qualificationConfigurationID(contract)
	contract.ID = qualificationContractID(contract)
	return contract, nil
}

func qualificationBinding(contract QualificationContract) QualificationBinding {
	var transformation *TransformationProvenance
	if contract.Transformation != nil {
		owned := *contract.Transformation
		transformation = &owned
	}
	return QualificationBinding{
		ContractVersion: contract.Version,
		ConfigurationID: contract.ConfigurationID, Input: contract.Input,
		Original: contract.Original, Transformation: transformation, Role: contract.Role, Scope: contract.Scope,
		Observer: contract.Observer, Comparison: contract.Comparison,
	}
}

// This fixture-specific evaluator models one bounded transition; it is not an
// x86 decoder or execution engine. Input identity is observed from the actual
// supplied bytes rather than copied from the expected contract.
func ObserveOriginal(image []byte) (QualificationObservation, error) {
	identity, err := IdentifyImage(image)
	if err != nil {
		return QualificationObservation{}, err
	}
	authority := &qualificationAuthority{original: bytes.Clone(image)}
	binding := actualQualificationBinding(identity, nil, "original-behavior")
	return observeModeledState(image, binding, authority), nil
}

func ObserveModified(result *TransformationResult) (QualificationObservation, error) {
	if result == nil {
		return QualificationObservation{}, failure("missing-transformation-provenance")
	}
	owned, err := ValidateTransformationResult(result.original, result.plan, result.derived, &result.receipt)
	if err != nil {
		return QualificationObservation{}, err
	}
	provenance := owned.Provenance()
	authority := &qualificationAuthority{transformation: owned}
	binding := actualQualificationBinding(provenance.Derived, &provenance, "modified-behavior")
	return observeModeledState(owned.derived.data, binding, authority), nil
}

// Configuration facts come only from actual input/result authority. No expected
// contract, expected result or selected plan label enters either observer.
func actualQualificationBinding(input ImageIdentity, transformation *TransformationProvenance, role string) QualificationBinding {
	original := input
	if transformation != nil {
		original = transformation.Original
	}
	configuration := QualificationContract{Version: QualificationContractVersion, Scope: qualificationScope,
		Role: role, Input: input, Original: original, Transformation: transformation,
		Observer: QualificationObserverVersion, Comparison: qualificationComparison}
	configuration.ConfigurationID = qualificationConfigurationID(configuration)
	return qualificationBinding(configuration)
}

func observeModeledState(image []byte, binding QualificationBinding, authority *qualificationAuthority) QualificationObservation {
	state := qualificationInitialState()
	observation := QualificationObservation{
		Binding: binding, Initial: state, Observed: qualificationRequiredObservations(), authority: authority,
	}
	state.GPR[0] = uint64(binary.LittleEndian.Uint32(image[ModelTextOffset+1 : ModelTextOffset+5]))
	state.PC += 5
	state.Completion = "instruction-boundary"
	observation.Final = state
	return observation
}

func (authority *qualificationAuthority) binding() (QualificationBinding, error) {
	if authority == nil {
		return QualificationBinding{}, failure("missing-observation-provenance")
	}
	if authority.transformation != nil {
		if len(authority.original) != 0 {
			return QualificationBinding{}, failure("contradictory-observation-role")
		}
		actual, err := ValidateTransformationResult(authority.transformation.original, authority.transformation.plan, authority.transformation.derived, &authority.transformation.receipt)
		if err != nil {
			return QualificationBinding{}, err
		}
		provenance := actual.Provenance()
		return actualQualificationBinding(provenance.Derived, &provenance, "modified-behavior"), nil
	}
	identity, err := IdentifyImage(authority.original)
	if err != nil {
		return QualificationBinding{}, err
	}
	return actualQualificationBinding(identity, nil, "original-behavior"), nil
}

// The caller supplies the independently selected expected contract. A receipt
// cannot select its own comparison by relabeling its role, image or contract.
func AssessQualification(expected QualificationContract, observation QualificationObservation) string {
	canonical, err := qualificationContract(expected.Input, expected.Transformation, expected.Role)
	if err != nil || !reflect.DeepEqual(expected, canonical) {
		return "rejected-qualification-contract"
	}
	actualBinding, err := observation.authority.binding()
	if err != nil {
		return "rejected-observation-provenance"
	}
	if !reflect.DeepEqual(observation.Binding, actualBinding) || !reflect.DeepEqual(actualBinding, qualificationBinding(expected)) {
		return "rejected-qualification-applicability"
	}
	if len(observation.Observed) > len(expected.RequiredObservations) {
		return "rejected-observation-schema"
	}
	seen := make(map[string]bool, len(observation.Observed))
	for _, name := range observation.Observed {
		if len(name) > 64 {
			return "rejected-observation-schema"
		}
		if seen[name] {
			return "rejected-observation-schema"
		}
		seen[name] = true
	}
	for _, required := range expected.RequiredObservations {
		if !seen[required] {
			return "incomplete-required-observation"
		}
	}
	if len(seen) != len(expected.RequiredObservations) {
		return "rejected-observation-schema"
	}
	if observation.Initial != expected.Initial {
		return "rejected-initial-state"
	}
	actual, wanted := observation.Final, expected.Expected
	if actual.GPR[0] != wanted.GPR[0] {
		return "mismatch-intended-result"
	}
	for index := 1; index < len(actual.GPR); index++ {
		if actual.GPR[index] != wanted.GPR[index] {
			return "mismatch-preserved-register"
		}
	}
	if actual.Flags != wanted.Flags {
		return "mismatch-preserved-flags"
	}
	if actual.MemoryBase != wanted.MemoryBase || actual.Memory != wanted.Memory {
		return "mismatch-preserved-memory"
	}
	if actual.MemoryReads != 0 || actual.MemoryWrites != 0 || actual.APIEvents != 0 || actual.ResourceEvents != 0 {
		return "mismatch-unexpected-effects"
	}
	if actual.PC != wanted.PC || actual.Completion != wanted.Completion || actual.Fault != wanted.Fault {
		return "mismatch-control-or-completion"
	}
	return "accepted-model-observations"
}

func qualificationFixture() ([]byte, *TransformationResult, error) {
	original := SyntheticImage()
	request, err := DefaultRequest(original)
	if err != nil {
		return nil, nil, err
	}
	result, err := resultFromRequest(original, request)
	return original, result, err
}

// QualificationExperiments retains the complete finite E6 inventory, including
// raw modeled state for failures. None of these outcomes is native execution,
// original Windows evidence or Forge instruction qualification.
func QualificationExperiments() ([]QualificationCase, error) {
	original, result, err := qualificationFixture()
	if err != nil {
		return nil, err
	}
	originalID, err := IdentifyImage(original)
	if err != nil {
		return nil, err
	}
	originalContract, err := qualificationContract(originalID, nil, "original-behavior")
	if err != nil {
		return nil, err
	}
	provenance := result.Provenance()
	modifiedContract, err := qualificationContract(provenance.Derived, &provenance, "modified-behavior")
	if err != nil {
		return nil, err
	}
	originalObservation, err := ObserveOriginal(original)
	if err != nil {
		return nil, err
	}
	modifiedObservation, err := ObserveModified(result)
	if err != nil {
		return nil, err
	}
	rows := []QualificationCase{}
	add := func(name, expected string, contract QualificationContract, observation QualificationObservation) {
		actual := AssessQualification(contract, observation)
		rows = append(rows, QualificationCase{name, expected, actual, actual == expected, contract, observation})
	}
	add("E6-original-behavior", "accepted-model-observations", originalContract, originalObservation)
	add("E6-correct-modified-behavior", "accepted-model-observations", modifiedContract, modifiedObservation)

	corrupt := modifiedObservation
	corrupt.Final.GPR[3] ^= 1
	add("E6-intended-fix-preserved-RBX-corruption", "mismatch-preserved-register", modifiedContract, corrupt)
	incorrect := modifiedObservation
	incorrect.Final.GPR[0] = 43
	add("E6-incorrect-modified-result", "mismatch-intended-result", modifiedContract, incorrect)
	missing := modifiedObservation
	missing.Observed = []string{"initial-state", "gpr", "memory-base", "memory-bytes", "pc", "memory-reads", "memory-writes", "api-events", "resource-events", "completion", "fault"}
	add("E6-missing-required-flags", "incomplete-required-observation", modifiedContract, missing)
	relabeled := originalObservation
	relabeled.Binding.Role = "modified-behavior"
	add("E6-original-evidence-relabeled-modified", "rejected-qualification-applicability", modifiedContract, relabeled)
	upperBits := modifiedObservation
	upperBits.Final.GPR[0] |= 0xfedcba9800000000
	add("E6-correct-EAX-uncleared-RAX", "mismatch-intended-result", modifiedContract, upperBits)
	completion := modifiedObservation
	completion.Final.PC++
	add("E6-correct-result-wrong-continuation", "mismatch-control-or-completion", modifiedContract, completion)
	return rows, nil
}
