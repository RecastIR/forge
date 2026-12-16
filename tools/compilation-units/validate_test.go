//go:build darwin || linux

package main

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"reflect"
	"strings"
	"syscall"
	"testing"
)

// These records exercise evidence rejection only. They do not execute LLVM,
// manufacture native qualification, or close any BUILD1-NATIVE obligation.
func completeInventoryForTest() receipt {
	report := receipt{Status: "passed", Experiments: expectedExperiments(),
		Configurations: []configuration{{Optimization: "O0", Status: "passed"}, {Optimization: "O2", Status: "passed"}}}
	for index := range report.Experiments {
		report.Experiments[index].Status = "passed"
	}
	return report
}

func TestOfflineInventoryRejectsIncompleteAndContradictoryConfigurations(t *testing.T) {
	if err := validateInventory(completeInventoryForTest()); err != nil {
		t.Fatalf("inventory shape alone was invalid: %v", err)
	}
	controls := []struct {
		name   string
		mutate func(*receipt)
	}{
		{"missing-O0", func(r *receipt) { r.Configurations = r.Configurations[1:] }},
		{"missing-O2", func(r *receipt) { r.Configurations = r.Configurations[:1] }},
		{"duplicate-configuration", func(r *receipt) { r.Configurations = append(r.Configurations, r.Configurations[0]) }},
		{"missing-required-negative", func(r *receipt) { r.Experiments = append(r.Experiments[:2], r.Experiments[3:]...) }},
		{"duplicate-experiment", func(r *receipt) { r.Experiments = append(r.Experiments, r.Experiments[1]) }},
		{"interrupted-experiment", func(r *receipt) {
			r.Experiments[1].Status, r.Experiments[1].Reasons = "interrupted", []string{"signal"}
		}},
		{"failed-configuration-successful-summary", func(r *receipt) { r.Configurations[1].Status = "failed" }},
		{"negative-before-positive", func(r *receipt) {
			r.Experiments[1].Status, r.Experiments[1].Reasons = "failed", []string{"positive failed"}
			r.Configurations[0].Status = "failed"
			r.Status = "failed"
		}},
		{"guest-scope-promotion", func(r *receipt) { r.GuestSemanticsQualified = true }},
	}
	for _, control := range controls {
		t.Run(control.name, func(t *testing.T) {
			report := completeInventoryForTest()
			control.mutate(&report)
			if err := validateInventory(report); err == nil {
				t.Fatal("contradictory inventory was accepted")
			}
		})
	}
}

func TestOfflineInventoryRetainsO2AfterO0Failure(t *testing.T) {
	report := receipt{Status: "failed", Error: "O0 command failed", Experiments: expectedExperiments(),
		Configurations: []configuration{{Optimization: "O0", Status: "failed"}, {Optimization: "O2", Status: "not_run"}}}
	for index := range report.Experiments {
		report.Experiments[index].Reasons = []string{"Fail-fast before this experiment."}
	}
	report.Experiments[0].Status, report.Experiments[0].Reasons = "passed", nil
	report.Experiments[1].Status, report.Experiments[1].Reasons = "failed", []string{"O0 command failed"}
	if err := validateInventory(report); err != nil {
		t.Fatalf("explicit fail-fast accounting was rejected: %v", err)
	}
}

func TestOfflineProcessOutcomesRejectDiagnosticOnlySuccess(t *testing.T) {
	one := 1
	baseline := command{Label: "O0-missing-unit", State: "passed", Passed: true,
		ReturnCode: &one, Error: "exit status 1", Owner: normalTrace(1), Streams: "retained"}
	diagnostic := []byte("Undefined symbols for architecture arm64: build1_direct_b\n")
	if !processOutcome(baseline, diagnostic) {
		t.Fatal("normal intended rejection was rejected by the raw outcome classifier")
	}
	controls := []struct {
		name   string
		mutate func(*command)
		text   string
	}{
		{"unrelated-nonzero", func(*command) {}, "permission denied"},
		{"signal-with-diagnostic", func(r *command) { code := -1; r.ReturnCode = &code; r.Error = "signal: killed" }, string(diagnostic)},
		{"success-with-diagnostic", func(r *command) { code := 0; r.ReturnCode = &code; r.Error = "" }, string(diagnostic)},
		{"timeout", func(r *command) { r.TimedOut = true }, string(diagnostic)},
		{"remaining-descendant", func(r *command) { r.Owner.Steps[2].Members = []int{41, 42} }, string(diagnostic)},
		{"cleanup-not-established", func(r *command) { r.Owner.Steps[3].Error = "settlement failed" }, string(diagnostic)},
		{"uninspectable-group", func(r *command) { r.Owner.Steps[6].Error = "permission denied" }, string(diagnostic)},
		{"missing-tool", func(r *command) {
			r.ReturnCode = nil
			r.Error = "executable not found"
			r.Owner = ownership{Primary: "not_started"}
		}, string(diagnostic)},
		{"changed-input", func(r *command) { r.ValidationError = "input changed while command ran" }, string(diagnostic)},
		{"wrapped-crash", func(*command) {}, string(diagnostic) + "clang: linker command failed due to signal\n"},
		{"high-wrapper-exit", func(r *command) { code := 139; r.ReturnCode = &code; r.Error = "exit status 139" }, string(diagnostic)},
	}
	for _, control := range controls {
		t.Run(control.name, func(t *testing.T) {
			row := baseline
			row.Owner = normalTrace(1)
			control.mutate(&row)
			if processOutcome(row, []byte(control.text)) {
				t.Fatal("unexpected outcome qualified as an intended rejection")
			}
		})
	}
}

func retainedBlockedCaptureForTest(t *testing.T) *capture {
	t.Helper()
	root, err := filepath.Abs("../..")
	if err != nil {
		t.Fatal(err)
	}
	c, err := newCapture(root, t.TempDir(), "macosx")
	if err != nil {
		t.Fatal(err)
	}
	if err := c.beginExperiment("preconditions"); err != nil {
		t.Fatal(err)
	}
	if _, err := c.run("repository-revision", []string{"git", "rev-parse", "HEAD"}, ""); err != nil {
		t.Fatal(err)
	}
	c.report.Reasons = []string{"Native tools deliberately unselected for this blocked-replay control."}
	if err := c.endExperiment("blocked", c.report.Reasons...); err != nil {
		t.Fatal(err)
	}
	if err := c.finish(); err != nil {
		t.Fatal(err)
	}
	return c
}

func TestOfflineReplayKeepsRealBlockedCaptureUnqualified(t *testing.T) {
	c := retainedBlockedCaptureForTest(t)
	result, err := verifyCapture(c.root, c.output)
	if err != nil || result.NativeQualified || result.Status != "blocked" {
		t.Fatalf("blocked evidence was misclassified: %+v, %v", result, err)
	}
	for _, obligation := range result.Obligations {
		if obligation.Status == "qualified" {
			t.Fatalf("blocked evidence qualified %s", obligation.Obligation)
		}
	}
}

func TestOfflineReplayRejectsMissingRawObservation(t *testing.T) {
	c := retainedBlockedCaptureForTest(t)
	if err := os.Remove(filepath.Join(c.output, "repository-revision.stdout")); err != nil {
		t.Fatal(err)
	}
	delete(c.report.RetainedFiles, "repository-revision.stdout")
	if err := c.save(); err != nil {
		t.Fatal(err)
	}
	if _, err := verifyCapture(c.root, c.output); err == nil {
		t.Fatal("missing raw observation was hidden by removing its inventory entry")
	}
}

func TestOfflineReplayRejectsChangedObserverEvenAfterRehash(t *testing.T) {
	c := retainedBlockedCaptureForTest(t)
	relative := "docs/research/compilation-units/support.ll"
	path := filepath.Join(c.output, "inputs", filepath.FromSlash(relative))
	raw, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	raw = []byte(strings.Replace(string(raw), "i64 %direct, 51", "i64 %direct, 52", 1))
	if err := os.Chmod(path, 0o600); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(path, raw, 0o600); err != nil {
		t.Fatal(err)
	}
	hash := sha256.Sum256(raw)
	c.report.Inputs[relative] = hex.EncodeToString(hash[:])
	c.report.RetainedFiles["inputs/"+relative] = hex.EncodeToString(hash[:])
	if err := c.save(); err != nil {
		t.Fatal(err)
	}
	if _, err := verifyCapture(c.root, c.output); err == nil || !strings.Contains(err.Error(), "unreviewed or missing fixture") {
		t.Fatalf("changed observer was not substantively rejected after hash repair: %v", err)
	}
}

func TestOfflineHistoricalPreflightsCannotBePromoted(t *testing.T) {
	root, err := filepath.Abs("../..")
	if err != nil {
		t.Fatal(err)
	}
	for _, name := range []string{"python-preflight", "go-preflight", "go-preflight-reviewed"} {
		t.Run(name, func(t *testing.T) {
			directory := filepath.Join(root, "docs/research/compilation-units/evidence", name)
			result, err := verifyCapture(root, directory)
			if err != nil || result.NativeQualified || result.Status != "blocked" {
				t.Fatalf("historical blocked result was not retained: %+v, %v", result, err)
			}
			raw, err := os.ReadFile(filepath.Join(directory, "receipt.json"))
			if err != nil {
				t.Fatal(err)
			}
			changed := strings.Replace(string(raw), `"status": "blocked"`, `"status": "passed"`, 1)
			if changed == string(raw) {
				t.Fatal("historical mutation did not change the intended field")
			}
			if _, err := verifyHistoricalCapture(directory, []byte(changed), newValidationResult("historical-control")); err == nil {
				t.Fatal("rewritten historical status was accepted")
			}
		})
	}
}

func TestOfflineJSONAndPathAmbiguitiesAreRejected(t *testing.T) {
	for _, raw := range []string{`{"status":"blocked","status":"passed"}`, `{"nested":{"x":1,"x":2}}`, `{} {}`} {
		if err := rejectDuplicateJSONKeys([]byte(raw)); err == nil {
			t.Fatalf("ambiguous receipt accepted: %s", raw)
		}
	}
	if err := rejectDuplicateJSONKeys([]byte(`{"rows":[{"x":1},{"x":2}]}`)); err != nil {
		t.Fatal(err)
	}
	for _, path := range []string{"../outside", "/outside", "a/../outside", ""} {
		if _, err := retainedPath(t.TempDir(), path); err == nil {
			t.Fatalf("unsafe artifact path accepted: %q", path)
		}
	}
}

func linkObservationForTest() (receipt, command, string) {
	report := receipt{Configuration: map[string]string{"sdk_path": "/SDK with space", "sdk_version": "26.0.0"}, Tools: map[string]toolIdentity{"linker": {Path: "/tool chain/ld"}}}
	row := command{Label: "O0-link", Argv: []string{"/clang", "-v", "/capture/O0/support.o", "/capture/O0/unit-a.o", "/capture/O0/unit-b.o", "-o", "/capture/O0/probe"}}
	raw := `Apple clang version 20.0.0
 "/tool chain/ld" -arch arm64 -platform_version macos 11.0.0 26.0 -syslibroot "/SDK with space" -undefined error -o /capture/O0/probe /capture/O0/support.o /capture/O0/unit-a.o /capture/O0/unit-b.o -lSystem
`
	return report, row, raw
}

func TestActualLinkInvocationRequiresExactObjectsAndTools(t *testing.T) {
	report, row, raw := linkObservationForTest()
	if err := validateLinkInvocation(report, row, raw); err != nil {
		t.Fatalf("quoted actual invocation was rejected: %v", err)
	}
	for name, changed := range map[string]string{
		"another-linker":       strings.Replace(raw, "/tool chain/ld", "/tool chain/other-ld", 1),
		"missing-object":       strings.Replace(raw, " /capture/O0/unit-b.o", "", 1),
		"another-object":       strings.Replace(raw, "/capture/O0/unit-b.o", "/other/unit-b.o", 1),
		"extra-object":         strings.Replace(raw, " -lSystem", " /injected.o -lSystem", 1),
		"another-executable":   strings.Replace(raw, "/capture/O0/probe", "/capture/O0/stale-probe", 1),
		"another-sdk":          strings.Replace(raw, "/SDK with space", "/other SDK", 1),
		"another-sdk-version":  strings.Replace(raw, "11.0.0 26.0", "11.0.0 25.0", 1),
		"another-architecture": strings.Replace(raw, "-arch arm64", "-arch x86_64", 1),
		"another-deployment":   strings.Replace(raw, "macos 11.0.0", "macos 12.0.0", 1),
		"relaxed-undefined":    strings.Replace(raw, "-undefined error", "-undefined dynamic_lookup", 1),
		"duplicate-link":       raw + raw,
		"unterminated-quote":   raw + "\n \"/tool chain/ld",
		"hidden-filelist":      strings.Replace(raw, " -lSystem", " -filelist /hidden/list -lSystem", 1),
		"response-file":        strings.Replace(raw, " -lSystem", " @/hidden/response -lSystem", 1),
		"forced-archive":       strings.Replace(raw, " -lSystem", " -force_load /hidden/library.a -lSystem", 1),
		"extra-archive":        strings.Replace(raw, " -lSystem", " /hidden/library.a -lSystem", 1),
		"extra-bitcode":        strings.Replace(raw, " -lSystem", " /hidden/library.bc -lSystem", 1),
		"extensionless-input":  strings.Replace(raw, " -lSystem", " /hidden/operand -lSystem", 1),
		"unexpected-library":   strings.Replace(raw, " -lSystem", " -lrogue -lSystem", 1),
		"unsafe-library-path":  strings.Replace(raw, " -lSystem", " -L /hidden -lSystem", 1),
	} {
		t.Run(name, func(t *testing.T) {
			if err := validateLinkInvocation(report, row, changed); err == nil {
				t.Fatal("contradictory actual link invocation was accepted")
			}
		})
	}
}

func TestQuotedInvocationDoesNotEvaluateShellSyntax(t *testing.T) {
	actual, err := quotedInvocation(`"/bin/ld" "$(touch bad)" 'literal $value' "space and \\\"quote"`)
	if err != nil || len(actual) != 4 || actual[1] != "$(touch bad)" || actual[2] != "literal $value" {
		t.Fatalf("quoted arguments were not decoded literally: %#v, %v", actual, err)
	}
}

func TestNativeContractRejectsDifferentConfigurationAndArtifact(t *testing.T) {
	tool := toolIdentity{Path: "/tools/llc", SHA256: strings.Repeat("a", 64), Size: 42}
	report := receipt{Configuration: map[string]string{"capture_directory": "/capture", "repository_root": "/root"}, Tools: map[string]toolIdentity{"llc": tool}}
	contract := nativeCommandContracts(report)["O0-object-unit-a"]
	row := command{Label: "O0-object-unit-a", Experiment: "O0-positive", Passed: true, State: "passed", Directory: "/root", Executable: tool,
		Argv: append([]string{tool.Path}, contract.argv...), Inputs: []artifact{{Path: contract.inputs[0]}}, Outputs: []artifact{{Path: contract.outputs[0]}}}
	if err := validateNativeCommand(report, row, contract); err != nil {
		t.Fatal(err)
	}
	for _, mutation := range []func(*command){
		func(r *command) { r.Argv[1] = "-O2" },
		func(r *command) { r.Inputs[0].Path = "O2/unit-a.bc" },
		func(r *command) { r.Outputs[0].Path = "O2/unit-a.o" },
		func(r *command) { r.Executable.SHA256 = strings.Repeat("b", 64) },
		func(r *command) { r.Experiment = "O2-positive" },
	} {
		encoded, err := json.Marshal(row)
		if err != nil {
			t.Fatal(err)
		}
		var changed command
		if err := json.Unmarshal(encoded, &changed); err != nil {
			t.Fatal(err)
		}
		mutation(&changed)
		if err := validateNativeCommand(report, changed, contract); err == nil {
			t.Fatalf("changed native consumer contract was accepted: %+v", changed)
		}
	}
}

func TestExecutedArtifactMustMatchBoundInput(t *testing.T) {
	report := receipt{Configuration: map[string]string{"capture_directory": "/capture", "repository_root": "/root"}}
	contract := nativeCommandContracts(report)["O0-execute"]
	row := command{Label: "O0-execute", Experiment: "O0-positive", Passed: true, State: "passed", Directory: "/root",
		Argv: contract.argv, Inputs: []artifact{{Path: "O0/probe", SHA256: strings.Repeat("a", 64), Size: 128}},
		Executable: toolIdentity{Path: "/capture/O0/probe", SHA256: strings.Repeat("a", 64), Size: 128}}
	if err := validateNativeCommand(report, row, contract); err != nil {
		t.Fatal(err)
	}
	row.Executable.SHA256 = strings.Repeat("b", 64)
	if err := validateNativeCommand(report, row, contract); err == nil {
		t.Fatal("executing a different executable was accepted")
	}
}

func TestNativePreconditionsRejectWrongHostAndToolchain(t *testing.T) {
	for name, host := range map[string]map[string]string{
		"linux-host":   {"system": "linux", "machine": "amd64", "go": goVersion},
		"intel-darwin": {"system": "darwin", "machine": "amd64", "go": goVersion},
		"wrong-go":     {"system": "darwin", "machine": "arm64", "go": "go1.26.5"},
	} {
		t.Run(name, func(t *testing.T) {
			if err := validateNativeEnvironment(t.TempDir(), receipt{Host: host}, nil); err == nil {
				t.Fatal("unqualified host/toolchain was accepted")
			}
		})
	}
}

func TestOfflineSubstantiveFailureIsNotJustHashRejection(t *testing.T) {
	c := retainedBlockedCaptureForTest(t)
	row := &c.report.Commands[0]
	code := 0
	row.ReturnCode, row.Passed, row.State = &code, true, "passed"
	row.TimedOut = true
	if err := c.finish(); err != nil {
		t.Fatal(err)
	}
	if _, err := verifyCapture(c.root, c.output); err == nil || !strings.Contains(err.Error(), "raw process outcome") {
		t.Fatalf("contradictory outcome with unchanged valid hashes was not rejected: %v", err)
	}
}

func TestNativeCommandInventoryIsConfigurationComplete(t *testing.T) {
	contracts := nativeCommandContracts(receipt{Configuration: map[string]string{"capture_directory": "/capture"}, Tools: map[string]toolIdentity{}})
	for _, level := range []string{"O0", "O2"} {
		for _, suffix := range []string{"verify-support", "verify-unit-a", "verify-unit-b", "object-support", "object-unit-a", "object-unit-b", "inspect-unit-a", "inspect-unit-b", "link", "inspect-executable", "execute", "missing-unit", "duplicate-support"} {
			if _, exists := contracts[level+"-"+suffix]; !exists {
				t.Fatalf("missing native command %s-%s", level, suffix)
			}
		}
	}
	if len(contracts) != 30 || !reflect.DeepEqual(contracts["O2-opt-unit-a"].outputs, []string{"O2/unit-a.bc"}) {
		t.Fatal(fmt.Sprintf("unexpected required native inventory: %d", len(contracts)))
	}
}

func TestNativeCommandsCannotHideUnderPreconditions(t *testing.T) {
	tool := toolIdentity{Path: "/tools/opt", SHA256: strings.Repeat("a", 64), Size: 42}
	report := receipt{Configuration: map[string]string{"capture_directory": "/capture", "repository_root": "/root"},
		Tools: map[string]toolIdentity{"opt": tool}, Experiments: expectedExperiments()}
	contract := nativeCommandContracts(report)["O0-verify-support"]
	row := command{Label: "O0-verify-support", Experiment: "preconditions", Passed: true, State: "passed", Directory: "/root",
		Argv: []string{"/different-program", "--fake-observation"}, Executable: tool,
		Inputs: []artifact{{Path: contract.inputs[0]}}}
	report.Commands = []command{row}
	// All hashes may be recomputed: the command's label and owning experiment
	// still cannot redefine which producer/arguments establish native evidence.
	if err := validateCompletedExperiments(t.TempDir(), report, map[string]command{row.Label: row}); err == nil || !strings.Contains(err.Error(), "different experiment") {
		t.Fatalf("native command escaped validation by claiming precondition ownership: %v", err)
	}
	row.Label = "unreviewed-command"
	if err := validatePreconditionCommand(report, row); err == nil {
		t.Fatal("unknown precondition command was accepted")
	}
}

func TestFailedNativeLaunchRetainsItsAttemptWithoutInventingOutput(t *testing.T) {
	tool := toolIdentity{Path: "/tools/llc", SHA256: strings.Repeat("a", 64), Size: 42}
	report := receipt{Configuration: map[string]string{"capture_directory": "/capture", "repository_root": "/root"}, Tools: map[string]toolIdentity{"llc": tool}}
	contract := nativeCommandContracts(report)["O0-object-unit-a"]
	row := command{Label: "O0-object-unit-a", Experiment: "O0-positive", State: "failed", Directory: "/root",
		Argv: append([]string{tool.Path}, contract.argv...), ValidationError: "executable file disappeared"}
	if err := validateNativeCommand(report, row, contract); err != nil {
		t.Fatalf("failed launch incorrectly required invented outputs or execution: %v", err)
	}
	row.Passed, row.State = true, "passed"
	if err := validateNativeCommand(report, row, contract); err == nil {
		t.Fatal("unavailable tool was accepted as a successful experiment")
	}
}

func TestCommandOrderPreservesPreconditionsAndInspectionBeforeLink(t *testing.T) {
	labels := []string{"repository-revision", "tool-xcrun", "find-clang", "tool-clang", "find-linker", "tool-linker", "tool-xcodebuild",
		"sdk-path", "sdk-version", "sdk-build-version", "tool-opt", "tool-llc", "tool-llvm-objdump", "O0-verify-support", "O0-object-support",
		"O0-verify-unit-a", "O0-object-unit-a", "O0-inspect-unit-a", "O0-verify-unit-b", "O0-object-unit-b", "O0-inspect-unit-b", "O0-link", "O0-inspect-executable", "O0-execute"}
	rows := make([]command, len(labels))
	for index, label := range labels {
		rows[index] = command{Label: label}
	}
	if err := validateCommandOrder(rows); err != nil {
		t.Fatal(err)
	}
	for name, pair := range map[string][2]int{
		"tool-version-after-native": {10, 13}, "inspection-after-link": {20, 21}, "execution-before-final-inspection": {22, 23},
	} {
		t.Run(name, func(t *testing.T) {
			changed := append([]command{}, rows...)
			changed[pair[0]], changed[pair[1]] = changed[pair[1]], changed[pair[0]]
			if err := validateCommandOrder(changed); err == nil {
				t.Fatal("reordered raw observations were accepted")
			}
		})
	}
}

func normalTrace(code int) ownership {
	x := &termination{Code: code}
	return ownership{PID: 41, Primary: "exited", RetirementNS: 1, Retired: true, Steps: []observation{
		{Operation: "acquire"}, {Operation: "observe", Exit: x}, {Operation: "members", Members: []int{41}},
		{Operation: "settle", Exit: x, Members: []int{41}}, {Operation: "seal"}, {Operation: "reap", Exit: x}, {Operation: "absent"}, {Operation: "release"},
	}}
}

func TestOfflineOwnershipSensitivity(t *testing.T) {
	for name, change := range map[string]func(*command){
		"premature":            func(c *command) { s := c.Owner.Steps; s[3], s[5] = s[5], s[3] },
		"duplicate":            func(c *command) { c.Owner.Steps = append(c.Owner.Steps, c.Owner.Steps[5]) },
		"missing":              func(c *command) { c.Owner.Steps = append(c.Owner.Steps[:5], c.Owner.Steps[6:]...) },
		"no-settlement":        func(c *command) { c.Owner.Steps = append(c.Owner.Steps[:3], c.Owner.Steps[4:]...) },
		"post-release":         func(c *command) { c.Owner.Steps = append(c.Owner.Steps, observation{Operation: "kill"}) },
		"denied":               func(c *command) { c.Owner.Steps[6].Error = "denied" },
		"cancel":               func(c *command) { c.Owner.Cancelled = true },
		"unsettled-stream":     func(c *command) { c.Streams = "partial" },
		"mismatched-status":    func(c *command) { c.Owner.Steps[5].Exit = &termination{Code: 1} },
		"concealed-descendant": func(c *command) { c.Owner.Steps[2].Members = append(c.Owner.Steps[2].Members, c.Owner.PID+1) },
		"invalid-duration":     func(c *command) { c.Owner.RetirementNS = 1000000001 },
		"no-authority":         func(c *command) { c.Owner.Steps[1].Lost = true },
	} {
		t.Run(name, func(t *testing.T) {
			c := retainedBlockedCaptureForTest(t)
			change(&c.report.Commands[0])
			if err := c.save(); err != nil {
				t.Fatal(err)
			}
			if _, err := verifyCapture(c.root, c.output); err == nil {
				t.Fatal("accepted contradictory process record")
			}
		})
	}
}

func FuzzRetirementReplay(f *testing.F) {
	f.Add([]byte{0, 1, 2, 3, 4, 5, 6, 7}, false, false)
	f.Add([]byte{0, 1, 5, 2, 3, 4, 6, 7}, true, false)
	f.Fuzz(func(t *testing.T, order []byte, timeout, cancel bool) {
		if len(order) > 32 {
			return
		}
		r := normalTrace(0)
		s := r.Steps
		r.Steps = []observation{}
		for _, idx := range order {
			r.Steps = append(r.Steps, s[int(idx)%len(s)])
		}
		r.Cancelled = cancel
		code := 0
		row := command{Owner: r, ReturnCode: &code, TimedOut: timeout, Streams: "retained"}
		if processOutcome(row, nil) != (!timeout && !cancel && reflect.DeepEqual(r.Steps, s)) {
			t.Fatal("receipt replay admitted invalid sequence or rejected intact sequence")
		}
	})
}

func TestFailedRetirementReplay(t *testing.T) {
	c := testCapture(t)
	c.ops.Absence = func(int) error { return syscall.EPERM }
	if err := c.experiment("preconditions", func() error {
		_, err := c.run("repository-revision", []string{"git", "rev-parse", "HEAD"}, "")
		return err
	}); err == nil {
		t.Fatal("expected failed retirement")
	}
	if err := c.finish(); err == nil {
		t.Fatal("expected preserved capture")
	}
	result, err := verifyCapture(c.root, c.output)
	if err != nil || result.Status != "failed" || result.NativeQualified {
		t.Fatalf("honest failure not replayable: %+v %v", result, err)
	}
	row := &c.report.Commands[0]
	row.Owner.Steps = append(row.Owner.Steps[:5], row.Owner.Steps[6:]...)
	if err := c.save(); err != nil {
		t.Fatal(err)
	}
	if _, err := verifyCapture(c.root, c.output); err == nil {
		t.Fatal("missing reap hidden by subsequent failure")
	}
}

func TestFailedTraceStillRequiresPredecessors(t *testing.T) {
	zero := 0
	for _, late := range []string{"release", "lost-at-reap"} {
		row := command{Owner: normalTrace(0), ReturnCode: &zero}
		row.Owner.Retired = false
		s := row.Owner.Steps
		if late == "release" {
			s[2].Members = []int{41, 42}
			s[7].Error = "release failure"
		} else {
			row.Owner.Steps = []observation{s[0], s[1], s[4], {Operation: "reap", Lost: true, Error: "no child"}, s[7]}
		}
		if _, err := replayOwnership(row); err == nil {
			t.Fatalf("%s masked an earlier omission", late)
		}
	}
}
