// This command runs a fixed research specification inventory. It accepts no
// user image, recipe, executable hook or production compiler configuration.
package main

import (
	"encoding/json"
	"fmt"
	"os"
)

const ResearchBaseline = "9860bc2bac5a7536ffa863abd8b00b4685ccf24b"

type IntegrationLane struct {
	ID     string `json:"id"`
	Status string `json:"status"`
	Reason string `json:"reason"`
}

type ModelReport struct {
	Schema             string              `json:"schema"`
	Baseline           string              `json:"baseline"`
	Contract           string              `json:"contract"`
	Identity           string              `json:"identity_version"`
	Qualification      string              `json:"qualification_contract"`
	Profile            string              `json:"profile"`
	Guest              string              `json:"guest"`
	Limits             ResourceLimits      `json:"limits"`
	Core               []CoreCase          `json:"core_cases"`
	QualificationCases []QualificationCase `json:"qualification_cases"`
	Lanes              []IntegrationLane   `json:"unexecuted_lanes"`
	Passed             bool                `json:"all_model_expectations_met"`
	Limitations        []string            `json:"limitations"`
}

func fixedIntegrationLanes() []IntegrationLane {
	return []IntegrationLane{
		{"forge-original", "not-executed", "Research model only; ordinary Forge PE admission and recovery not invoked."},
		{"forge-derived", "not-executed", "Production immutable derived-input integration does not exist at the audited baseline."},
		{"windows-reference", "not-executed", "No Windows reference execution is performed by this research specification."},
		{"darwin-original", "not-executed", "No unmodified Forge-produced macOS ARM64 artifact is executed."},
		{"darwin-derived", "not-executed", "No modified Forge-produced macOS ARM64 artifact is executed."},
		{"publication-failure", "not-executed", "Private-buffer atomicity does not exercise filesystem output replacement or crash durability."},
		{"sealed-code", "not-executed", "MEM.G10 enforcement and runtime access-path qualification remain owning-track obligations."},
	}
}

func buildModelReport() (ModelReport, error) {
	qualification, err := QualificationExperiments()
	if err != nil {
		return ModelReport{}, err
	}
	report := ModelReport{
		Schema: "PATCH.1/observations-v1", Baseline: ResearchBaseline,
		Contract: ContractVersion, Identity: IdentityVersion,
		Qualification: QualificationContractVersion, Profile: ModelProfile,
		Guest: ModelGuest, Limits: DefaultLimits(), Core: CoreExperiments(),
		QualificationCases: qualification, Lanes: fixedIntegrationLanes(), Passed: true,
		Limitations: []string{
			"All instruction, transaction and qualification observations are bounded Go models, not native guest execution.",
			"The independent synthetic PE specimen and finite metadata inventory do not establish general PE parsing or ordinary-data classification.",
			"Original and modified modeled observations remain separate; no CPU support ledger or production admission is updated.",
			"Transformation identity and reproducible bytes do not establish reproducible native compilation, execution attestation or distribution rights.",
			"No production compiler/runtime, workflow, public manifest, cache, dynamic mutation or new target support is introduced.",
		},
	}
	for _, row := range report.Core {
		report.Passed = report.Passed && row.Passed
	}
	for _, row := range report.QualificationCases {
		report.Passed = report.Passed && row.MeetsExpectation
	}
	if len(report.Core) == 0 || len(report.QualificationCases) == 0 {
		report.Passed = false
	}
	return report, nil
}

func main() {
	if len(os.Args) != 1 {
		fmt.Fprintln(os.Stderr, "PATCH.1 runs a fixed research inventory; no image or recipe arguments are accepted")
		os.Exit(2)
	}
	report, err := buildModelReport()
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
	encoder := json.NewEncoder(os.Stdout)
	encoder.SetIndent("", "  ")
	if err := encoder.Encode(report); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
	if !report.Passed {
		os.Exit(1)
	}
}
