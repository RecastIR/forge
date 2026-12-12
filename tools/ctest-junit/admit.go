package main

import (
	"io"
	"os"

	"github.com/RecastIR/forge/tools/internal/ctestadmission"
	"github.com/RecastIR/forge/tools/internal/ctestpublish"
)

const admissionUsage = "ctest-junit --admit --preset dev|sanitize|release --run-id ID --inventory FILE -- REPORT"

// Keep the spelling fixed for independent validation by the sealed owner.
// The report and captured configuration never select repository policy.
func admit(args []string) ctestadmission.Outcome {
	if len(args) != 9 || args[1] != "--preset" || args[3] != "--run-id" || args[5] != "--inventory" || args[7] != "--" {
		return ctestadmission.Outcome{Status: 2, Kind: "invocation", Code: "usage", Detail: admissionUsage}
	}
	selection, err := policySelections()
	if err != nil {
		return ctestadmission.Outcome{Status: 5, Kind: "internal", Code: "selection_data", Detail: err.Error()}
	}
	return selection.Admit(ctestadmission.Request{Preset: args[2], RunID: args[4], Inventory: args[6], Report: args[8]})
}

func publish(out ctestadmission.Outcome, stderr io.Writer) int {
	return ctestpublish.Publish(out, os.Getenv("GITHUB_STEP_SUMMARY"), stderr)
}
