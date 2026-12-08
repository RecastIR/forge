package main

import (
	"fmt"
	"reflect"
	"testing"
)

func qualificationPositive(t *testing.T) (QualificationContract, QualificationObservation) {
	t.Helper()
	rows, err := QualificationExperiments()
	if err != nil {
		t.Fatal(err)
	}
	for _, row := range rows {
		if row.Case == "E6-correct-modified-behavior" {
			if row.ActualAssessment != "accepted-model-observations" {
				t.Fatal(row.ActualAssessment)
			}
			return row.Contract, row.Observation
		}
	}
	t.Fatal("missing positive modified contract")
	return QualificationContract{}, QualificationObservation{}
}

func TestQualificationFiniteInventory(t *testing.T) {
	expected := loadReviewedInventory(t).Qualification
	rows, err := QualificationExperiments()
	if err != nil {
		t.Fatal(err)
	}
	if len(rows) != len(expected) {
		t.Fatalf("got %d cases, want %d", len(rows), len(expected))
	}
	seen := map[string]bool{}
	for _, row := range rows {
		t.Run(row.Case, func(t *testing.T) {
			wanted, known := expected[row.Case]
			if !known || seen[row.Case] || row.ExpectedAssessment != wanted || row.ActualAssessment != wanted || !row.MeetsExpectation {
				t.Fatalf("unexpected or duplicated outcome: %+v", row)
			}
			seen[row.Case] = true
		})
	}
	original, modified := rows[0], rows[1]
	if original.Observation.Final.GPR[0] != 40 || modified.Observation.Final.GPR[0] != 42 {
		t.Fatal("original and modified expectations no longer have independent constants")
	}
	if original.Contract.ID == modified.Contract.ID || original.Contract.ConfigurationID == modified.Contract.ConfigurationID || original.Contract.Input.ID == modified.Contract.Input.ID {
		t.Fatal("original and modified identities collapsed")
	}
	if original.Observation.Initial != modified.Observation.Initial || modified.Observation.Initial.GPR[0]>>32 == 0 {
		t.Fatal("initialization lost its independent parent-register control")
	}
}

func TestQualificationRejectsPreservedStateCorruption(t *testing.T) {
	contract, positive := qualificationPositive(t)
	for index := 1; index < 16; index++ {
		t.Run(fmt.Sprintf("gpr-%d", index), func(t *testing.T) {
			corrupt := positive
			corrupt.Final.GPR[index] ^= 1
			if got := AssessQualification(contract, corrupt); got != "mismatch-preserved-register" {
				t.Fatal(got)
			}
			if corrupt.Final.GPR[0] != 42 {
				t.Fatal("negative control lost the intended fix")
			}
		})
	}
	for index := 0; index < 7; index++ {
		t.Run(fmt.Sprintf("flag-%d", index), func(t *testing.T) {
			corrupt := positive
			corrupt.Final.Flags[index] = !corrupt.Final.Flags[index]
			if got := AssessQualification(contract, corrupt); got != "mismatch-preserved-flags" {
				t.Fatal(got)
			}
		})
	}
	for index := 0; index < 16; index++ {
		t.Run(fmt.Sprintf("memory-%d", index), func(t *testing.T) {
			corrupt := positive
			corrupt.Final.Memory[index] ^= 1
			if got := AssessQualification(contract, corrupt); got != "mismatch-preserved-memory" {
				t.Fatal(got)
			}
		})
	}
	cases := []struct {
		name, expected string
		mutate         func(*QualificationState)
	}{
		{"memory-address", "mismatch-preserved-memory", func(s *QualificationState) { s.MemoryBase++ }},
		{"memory-read", "mismatch-unexpected-effects", func(s *QualificationState) { s.MemoryReads++ }},
		{"memory-write", "mismatch-unexpected-effects", func(s *QualificationState) { s.MemoryWrites++ }},
		{"api-event", "mismatch-unexpected-effects", func(s *QualificationState) { s.APIEvents++ }},
		{"resource-event", "mismatch-unexpected-effects", func(s *QualificationState) { s.ResourceEvents++ }},
		{"pc", "mismatch-control-or-completion", func(s *QualificationState) { s.PC++ }},
		{"completion", "mismatch-control-or-completion", func(s *QualificationState) { s.Completion = "timeout" }},
		{"fault", "mismatch-control-or-completion", func(s *QualificationState) { s.Fault = "access-fault" }},
		{"upper-rax", "mismatch-intended-result", func(s *QualificationState) { s.GPR[0] |= uint64(1) << 63 }},
	}
	for _, test := range cases {
		t.Run(test.name, func(t *testing.T) {
			corrupt := positive
			test.mutate(&corrupt.Final)
			if got := AssessQualification(contract, corrupt); got != test.expected {
				t.Fatal(got)
			}
		})
	}
}

func TestQualificationBindsAllConfigurationDimensions(t *testing.T) {
	contract, positive := qualificationPositive(t)
	mutations := []struct {
		name   string
		mutate func(*QualificationBinding)
	}{
		{"contract", func(b *QualificationBinding) { b.ContractVersion = "other" }},
		{"version", func(b *QualificationBinding) { b.ContractVersion += ".future" }},
		{"configuration", func(b *QualificationBinding) { b.ConfigurationID = "other" }},
		{"input", func(b *QualificationBinding) { b.Input.ID = "other" }},
		{"content", func(b *QualificationBinding) { b.Input.Content.SHA256 = "other" }},
		{"length", func(b *QualificationBinding) { b.Input.Content.Length++ }},
		{"guest", func(b *QualificationBinding) { b.Input.Guest = "windows-x86" }},
		{"plan", func(b *QualificationBinding) { b.Transformation.PlanID = "other" }},
		{"receipt", func(b *QualificationBinding) { b.Transformation.ReceiptID = "other" }},
		{"original", func(b *QualificationBinding) { b.Original.ID = "other" }},
		{"role", func(b *QualificationBinding) { b.Role = "original-behavior" }},
		{"scope", func(b *QualificationBinding) { b.Scope = "native-execution" }},
		{"observer", func(b *QualificationBinding) { b.Observer = "return-value-only" }},
		{"comparison", func(b *QualificationBinding) { b.Comparison = "ignore-preserved-state" }},
	}
	for _, mutation := range mutations {
		t.Run(mutation.name, func(t *testing.T) {
			corrupt := positive
			provenance := *positive.Binding.Transformation
			corrupt.Binding.Transformation = &provenance
			mutation.mutate(&corrupt.Binding)
			if got := AssessQualification(contract, corrupt); got != "rejected-qualification-applicability" {
				t.Fatal(got)
			}
		})
	}
	original, _, err := qualificationFixture()
	if err != nil {
		t.Fatal(err)
	}
	wrongInput, err := ObserveOriginal(original)
	if err != nil {
		t.Fatal(err)
	}
	wrongInput.Final.GPR[0] = 42
	if got := AssessQualification(contract, wrongInput); got != "rejected-qualification-applicability" {
		t.Fatalf("correct result masked wrong observed input: %s", got)
	}
}

func TestQualificationRequiresEveryObservation(t *testing.T) {
	contract, positive := qualificationPositive(t)
	for index, name := range positive.Observed {
		t.Run(name, func(t *testing.T) {
			missing := positive
			missing.Observed = append([]string{}, positive.Observed[:index]...)
			missing.Observed = append(missing.Observed, positive.Observed[index+1:]...)
			if got := AssessQualification(contract, missing); got != "incomplete-required-observation" {
				t.Fatal(got)
			}
		})
	}
	duplicate := positive
	duplicate.Observed = append(append([]string{}, positive.Observed...), "gpr")
	if got := AssessQualification(contract, duplicate); got != "rejected-observation-schema" {
		t.Fatal(got)
	}
	unknown := positive
	unknown.Observed = append(append([]string{}, positive.Observed...), "pretend-architectural-observation")
	if got := AssessQualification(contract, unknown); got != "rejected-observation-schema" {
		t.Fatal(got)
	}
	wrongInitial := positive
	wrongInitial.Initial.GPR[4]++
	if got := AssessQualification(contract, wrongInitial); got != "rejected-initial-state" {
		t.Fatal(got)
	}
}

func TestQualificationOriginalContractCannotBecomeModifiedOracle(t *testing.T) {
	rows, err := QualificationExperiments()
	if err != nil {
		t.Fatal(err)
	}
	original := rows[0]
	before := original.Contract
	changed := original.Contract
	changed.Expected.GPR[0] = 42
	changed.ID = qualificationContractID(changed)
	observation := original.Observation
	observation.Final.GPR[0] = 42
	if got := AssessQualification(changed, observation); got != "rejected-qualification-contract" {
		t.Fatalf("rehashing an altered original expectation hid semantic mismatch: %s", got)
	}
	if !reflect.DeepEqual(original.Contract, before) || AssessQualification(original.Contract, original.Observation) != "accepted-model-observations" {
		t.Fatal("original contract or observation was mutated")
	}
	for _, role := range []string{"", "native-windows", "forge-baseline", "forge-o2", "future"} {
		if _, err := qualificationContract(before.Input, nil, role); err == nil {
			t.Fatalf("modeled profile admitted %q", role)
		}
	}
}
