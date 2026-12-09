package main

import (
	"encoding/binary"
	"fmt"
	"reflect"
)

const QualificationContractVersion = "PATCH.1/qualification-model-v1"
const QualificationObserverVersion = "PATCH.1/state-observer-model-v1"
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

type QualificationBinding struct {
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

type QualificationObservation struct {
	Binding  QualificationBinding `json:"binding"`
	Initial  QualificationState   `json:"initial"`
	Final    QualificationState   `json:"final"`
	Observed []string             `json:"observed"`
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
	e.text(contract.Input.ID)
	e.text(contract.PlanID)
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
func qualificationContract(image ImageIdentity, planID, role string) (QualificationContract, error) {
	if role != "original-behavior" && role != "modified-behavior" {
		return QualificationContract{}, fmt.Errorf("unsupported qualification role %q", role)
	}
	if image.ID == "" || role == "modified-behavior" && planID == "" || role == "original-behavior" && planID != "" {
		return QualificationContract{}, fmt.Errorf("incomplete or contradictory qualification identity")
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
		Input: image, PlanID: planID, Observer: QualificationObserverVersion,
		Comparison: qualificationComparison, Initial: initial, Expected: expected,
		RequiredObservations: qualificationRequiredObservations(),
	}
	contract.ConfigurationID = qualificationConfigurationID(contract)
	contract.ID = qualificationContractID(contract)
	return contract, nil
}

func qualificationBinding(contract QualificationContract) QualificationBinding {
	return QualificationBinding{
		ContractID: contract.ID, ContractVersion: contract.Version,
		ConfigurationID: contract.ConfigurationID, Input: contract.Input,
		PlanID: contract.PlanID, Role: contract.Role, Scope: contract.Scope,
		Observer: contract.Observer, Comparison: contract.Comparison,
	}
}

// This fixture-specific evaluator models one bounded transition; it is not an
// x86 decoder or execution engine. Input identity is observed from the actual
// supplied bytes rather than copied from the expected contract.
func qualificationObserve(image []byte, contract QualificationContract) (QualificationObservation, error) {
	identity, err := IdentifyImage(image)
	if err != nil {
		return QualificationObservation{}, err
	}
	if image[ModelTextOffset] != 0xb8 {
		return QualificationObservation{}, fmt.Errorf("unsupported modeled encoding")
	}
	state := qualificationInitialState()
	observation := QualificationObservation{
		Binding: qualificationBinding(contract), Initial: state,
		Observed: qualificationRequiredObservations(),
	}
	observation.Binding.Input = identity
	state.GPR[0] = uint64(binary.LittleEndian.Uint32(image[ModelTextOffset+1 : ModelTextOffset+5]))
	state.PC += 5
	state.Completion = "instruction-boundary"
	observation.Final = state
	return observation, nil
}

// The caller supplies the independently selected expected contract. A receipt
// cannot select its own comparison by relabeling its role, image or contract.
func AssessQualification(expected QualificationContract, observation QualificationObservation) string {
	canonical, err := qualificationContract(expected.Input, expected.PlanID, expected.Role)
	if err != nil || !reflect.DeepEqual(expected, canonical) {
		return "rejected-qualification-contract"
	}
	if observation.Binding != qualificationBinding(expected) {
		return "rejected-qualification-applicability"
	}
	if len(observation.Observed) > len(expected.RequiredObservations) {
		return "rejected-observation-schema"
	}
	seen := make(map[string]bool, len(observation.Observed))
	for _, name := range observation.Observed {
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

func qualificationFixture() ([]byte, []byte, string, error) {
	original := SyntheticImage()
	request, err := DefaultRequest(original)
	if err != nil {
		return nil, nil, "", err
	}
	plan, _, err := ResolvePlan(original, request)
	if err != nil {
		return nil, nil, "", err
	}
	derived, _, err := ExecutePlan(original, plan, nil)
	if err != nil {
		return nil, nil, "", err
	}
	return original, derived.Bytes(), plan.ID(), nil
}

// QualificationExperiments retains the complete finite E6 inventory, including
// raw modeled state for failures. None of these outcomes is native execution,
// original Windows evidence or Forge instruction qualification.
func QualificationExperiments() ([]QualificationCase, error) {
	original, derived, planID, err := qualificationFixture()
	if err != nil {
		return nil, err
	}
	originalID, err := IdentifyImage(original)
	if err != nil {
		return nil, err
	}
	derivedID, err := IdentifyImage(derived)
	if err != nil {
		return nil, err
	}
	originalContract, err := qualificationContract(originalID, "", "original-behavior")
	if err != nil {
		return nil, err
	}
	modifiedContract, err := qualificationContract(derivedID, planID, "modified-behavior")
	if err != nil {
		return nil, err
	}
	originalObservation, err := qualificationObserve(original, originalContract)
	if err != nil {
		return nil, err
	}
	modifiedObservation, err := qualificationObserve(derived, modifiedContract)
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
