package main

import (
	"encoding/json"
	"errors"
	"fmt"
)

const executionDiagnosticFailureStage = "execute-diagnostics"

var errUnexpectedExecutionDiagnostics = errors.New("execution stderr must be empty")

// Only the specimen's execute stage uses this policy. Compiler and host-probe
// diagnostics retain their own command contracts; commandOK stays unchanged.
func validateExecutionDiagnostics(execution commandRecord) error {
	if execution.Stderr != "" {
		return fmt.Errorf("%w: observed %d bytes", errUnexpectedExecutionDiagnostics, len(execution.Stderr))
	}
	return nil
}

// The caller first admits the strengthened producer and receipt schema. This
// function validates the failed execution outcome, without assigning a new
// failure stage to any historical producer. A model result is atomic; native
// stdout may contain a semantically valid completed prefix. Unsupported output
// remains in the receipt, but does not become qualified by having a diagnostic.
func validateDiagnosticFailureOutcome(r receipt, execution commandRecord) (int, error) {
	diagnostic := validateExecutionDiagnostics(execution)
	if r.Outcome != "failed" || r.FailureStage != executionDiagnosticFailureStage ||
		execution.Name != "execute" || !commandOK(execution) || diagnostic == nil || r.Failure != diagnostic.Error() {
		return 0, errors.New("diagnostic execution failure stage/outcome")
	}
	observations, n, err := normalizedForReceipt([]byte(execution.Stdout), r, false)
	if err != nil {
		return 0, fmt.Errorf("unsupported diagnostic failure contract: invalid completed observations: %w", err)
	}
	if !equalJSON(observations, r.Observations) {
		return 0, errors.New("diagnostic failure raw/normalized observation disagreement")
	}
	return n, nil
}

// These controls deliberately bypass the independent immutable provider archive
// check. Each altered receipt gets a matching ledger digest, so rejection must
// occur at the execution-diagnostic policy rather than an enclosing hash check.
func executionDiagnosticControls(root string, original receipt, contract producerContract) ([]controlResult, error) {
	if original.Outcome != "passed" {
		return nil, nil
	}
	if len(original.Commands) == 0 || original.Commands[len(original.Commands)-1].Name != "execute" {
		return nil, errors.New("diagnostic control requires an executed specimen")
	}
	encode := func(r receipt) ([]byte, ledgerEntry, error) {
		raw, err := json.Marshal(r)
		entry := ledgerEntry{ID: r.CaptureID, Path: "evidence/development-diagnostic-control/receipt.json", SHA256: digest(raw), Producer: r.Producer, Profile: r.Profile, Outcome: r.Outcome}
		return raw, entry, err
	}
	originalRaw, originalEntry, err := encode(original)
	if err != nil {
		return nil, err
	}
	expectedCount, err := validateBoundReceipt(root, originalRaw, originalEntry, contract)
	if err != nil {
		return nil, fmt.Errorf("clean diagnostic control premise: %w", err)
	}
	controls := []controlResult{{Name: original.CaptureID + "/execution-diagnostics/clean", Result: "accepted", Reason: fmt.Sprintf("receipt command and semantic layers: %d observations; empty execution stderr", expectedCount)}}
	type mutation struct{ name, stderr string }
	var mutations []mutation
	switch original.Profile {
	case "darwin-asan":
		mutations = []mutation{
			{"NET-N14-ASan", "==4242==ERROR: AddressSanitizer: heap-use-after-free on address 0x1234\n"},
			{"NET-N15-UBSan-zero-exit", "native.cpp:20:3: runtime error: signed integer overflow: 2147483647 + 1 cannot be represented in type 'int'\n"},
		}
	case "windows-release", "darwin-release", "linux-portability":
		mutations = []mutation{{"NET-N16-native-cleanup", "NET.1 native cleanup failed: retained socket close obligation\n"}}
	case "model-go":
		mutations = []mutation{{"NET-N17-model-stderr", "NET.1 model emitted an unexpected execution diagnostic\n"}}
	default:
		return nil, fmt.Errorf("unregistered diagnostic control profile %q", original.Profile)
	}
	reject := func(name string, r receipt) error {
		raw, entry, err := encode(r)
		if err != nil {
			return err
		}
		_, err = validateBoundReceipt(root, raw, entry, contract)
		if !errors.Is(err, errUnexpectedExecutionDiagnostics) {
			return fmt.Errorf("diagnostic control %s did not reject at execution-diagnostic policy: %v", name, err)
		}
		controls = append(controls, controlResult{Name: original.CaptureID + "/execution-diagnostics/" + name, Result: "rejected", Reason: "execution-diagnostic policy after recomputed receipt/ledger digest, with valid stdout and normalized observations: " + err.Error()})
		return nil
	}
	for _, mutation := range mutations {
		var changed receipt
		if err := decodeExact(originalRaw, &changed); err != nil {
			return nil, err
		}
		changed.Commands[len(changed.Commands)-1].Stderr = mutation.stderr
		if err := reject(mutation.name, changed); err != nil {
			return nil, err
		}
	}
	if original.Schema == 2 {
		// This is a synthetic failed outcome derived from the qualified current
		// producer contract, never a new native observation or historical rewrite.
		var failed receipt
		if err := decodeExact(originalRaw, &failed); err != nil {
			return nil, err
		}
		execution := &failed.Commands[len(failed.Commands)-1]
		execution.Stderr = "NET.1 execution emitted an unexpected diagnostic before successful exit\n"
		failed.Outcome = "failed"
		failed.FailureStage = executionDiagnosticFailureStage
		failed.Failure = validateExecutionDiagnostics(*execution).Error()
		raw, entry, err := encode(failed)
		if err != nil {
			return nil, err
		}
		if n, err := validateBoundReceipt(root, raw, entry, contract); err != nil || n != expectedCount {
			return nil, fmt.Errorf("NET-N18 diagnostic-failure premise: observations=%d, error=%v", n, err)
		}
		controls = append(controls, controlResult{Name: original.CaptureID + "/execution-diagnostics/NET-N18-failed-premise", Result: "accepted", Reason: "new producer command, semantic and diagnostic-failure layers; synthetic failed outcome preserves actual stdout and normalized observations"})
		failed.Outcome = "passed"
		failed.FailureStage = ""
		failed.Failure = ""
		if err := reject("NET-N18-promoted-diagnostic-failure", failed); err != nil {
			return nil, err
		}
	}
	return controls, nil
}
