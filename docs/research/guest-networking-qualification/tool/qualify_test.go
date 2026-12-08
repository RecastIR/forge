package main

import (
	"archive/zip"
	"bytes"
	"encoding/json"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestModelCausalControls(t *testing.T) {
	raw, e := json.Marshal(produceModel())
	if e != nil {
		t.Fatal(e)
	}
	if n, e := validateModel(raw); e != nil || n != 13 {
		t.Fatalf("model n=%d err=%v", n, e)
	}
	controls, e := modelControls()
	if e != nil {
		t.Fatal(e)
	}
	if len(controls) != 22 {
		t.Fatalf("controls=%d", len(controls))
	}
}
func TestMissingTypedFieldCannotBecomeFalse(t *testing.T) {
	raw, _ := json.Marshal(produceModel())
	altered := strings.Replace(string(raw), `"cancel_requested":false,`, "", 1)
	if _, e := validateModel([]byte(altered)); e == nil {
		t.Fatal("accepted missing false field")
	}
	altered = strings.Replace(string(raw), `"process_open":true`, `"process_open":1`, 1)
	if _, e := validateModel([]byte(altered)); e == nil {
		t.Fatal("accepted bool/integer substitution")
	}
	altered = strings.Replace(string(raw), `"schema":2`, `"schema":2,"schema":2`, 1)
	if _, e := validateModel([]byte(altered)); e == nil {
		t.Fatal("accepted duplicate key")
	}
}
func TestCrossPlatformCommandPaths(t *testing.T) {
	r := receipt{Profile: "windows-release", GOOS: "windows", Workspace: `D:\a\forge\forge`, Output: `D:\temp\net1`}
	c, e := buildCommand(r)
	if e != nil {
		t.Fatal(e)
	}
	if c.Argv[7] != `D:\a\forge\forge\docs\research\guest-networking-qualification\native.cpp` {
		t.Fatalf("source path=%q", c.Argv[7])
	}
	if c.TimeoutSeconds != 120 || c.Environment["CL"] != "" {
		t.Fatal("build contract")
	}
}
func TestNonNativeCannotSatisfyHostProfile(t *testing.T) {
	r := receipt{Profile: "darwin-release", GOOS: "linux", GOARCH: "amd64", Instrumentation: "none"}
	if e := validateHost(r); e == nil {
		t.Fatal("Linux accepted as Darwin")
	}
}

func TestDarwinHistoricalTupleRejectsContradiction(t *testing.T) {
	r := receipt{Profile: "darwin-release", GOOS: "darwin", GOARCH: "arm64", Instrumentation: "none", Workspace: "/capture/source", Output: "/capture/output", HostEnvironment: envMap(), Hosted: hostedMap()}
	for k := range r.HostEnvironment {
		r.HostEnvironment[k] = ""
	}
	r.HostEnvironment["DEVELOPER_DIR"] = "/Applications/Xcode_26.6.app/Contents/Developer"
	r.HostEnvironment["ImageOS"] = "macos26"
	outputs := map[string]string{
		"go-identity":       "go version go1.26.5 darwin/arm64\n",
		"host-identity":     "Darwin 25.6.0 arm64\n",
		"compiler-identity": "Apple clang version 21.0.0 (clang-2100.1.1.101)\nTarget: arm64-apple-darwin25.6.0\n",
		"os-identity":       "ProductName:\tmacOS\nProductVersion:\t26.7.2\nBuildVersion:\t25G332\n",
		"sdk-path":          "/Applications/Xcode_26.6.app/Contents/Developer/Platforms/MacOSX.platform/Developer/SDKs/MacOSX26.5.sdk\n",
		"sdk-identity":      "26.5\n", "sdk-build-identity": "25F70\n",
		"xcode-identity": "Xcode 26.6\nBuild version 17F113\n",
	}
	r.Commands = prefixCommands(r)
	for i := range r.Commands {
		r.Commands[i].Stdout = outputs[r.Commands[i].Name]
	}
	if e := validateHost(r); e != nil {
		t.Fatal(e)
	}
	for i := range r.Commands {
		if r.Commands[i].Name == "sdk-build-identity" {
			r.Commands[i].Stdout = "25FAKE\n"
		}
	}
	if e := validateHost(r); e == nil {
		t.Fatal("accepted unrelated SDK build")
	}
}

func TestSanitizerExecutionEnvironmentIsExplicit(t *testing.T) {
	r := receipt{Profile: "darwin-asan", GOOS: "darwin", Output: "/capture/output", Workspace: "/capture/source"}
	c := executeCommand(r)
	if c.Environment["ASAN_OPTIONS"] != "detect_leaks=0:halt_on_error=1" || c.Environment["UBSAN_OPTIONS"] != "halt_on_error=1:print_stacktrace=1" {
		t.Fatal("sanitizer options not bound")
	}
	expected := executeCommand(r)
	c.Environment["UBSAN_OPTIONS"] = "halt_on_error=0"
	if sameCommand(c, expected) {
		t.Fatal("accepted sanitizer recovery override")
	}
}

func TestHostedProfileAndEventBinding(t *testing.T) {
	root := t.TempDir()
	call := func(args ...string) string {
		t.Helper()
		b, e := git(root, args...)
		if e != nil {
			t.Fatal(e)
		}
		return strings.TrimSpace(string(b))
	}
	call("init", "--quiet")
	call("config", "user.name", "NET.1 Test")
	call("config", "user.email", "net1-test@example.invalid")
	call("config", "commit.gpgsign", "false")
	workflow := ".github/workflows/net1-research.yml"
	if e := os.MkdirAll(filepath.Join(root, ".github", "workflows"), 0755); e != nil {
		t.Fatal(e)
	}
	if e := os.WriteFile(filepath.Join(root, filepath.FromSlash(workflow)), []byte("name: fixed test policy\n"), 0644); e != nil {
		t.Fatal(e)
	}
	call("add", ".")
	call("commit", "--quiet", "-m", "base")
	base := call("rev-parse", "HEAD")
	if e := os.WriteFile(filepath.Join(root, "note.md"), []byte("head\n"), 0644); e != nil {
		t.Fatal(e)
	}
	call("add", ".")
	call("commit", "--quiet", "-m", "head")
	head := call("rev-parse", "HEAD")
	tree := call("rev-parse", "HEAD^{tree}")
	merge := call("commit-tree", tree, "-p", base, "-p", head, "-m", "synthetic")
	r := receipt{Profile: "windows-release", Producer: head, Hosted: map[string]string{
		"GITHUB_ACTIONS": "true", "GITHUB_RUN_ID": "1", "GITHUB_RUN_ATTEMPT": "1",
		"GITHUB_JOB": "windows", "GITHUB_REPOSITORY": "RecastIR/forge", "GITHUB_EVENT_NAME": "pull_request",
		"GITHUB_WORKFLOW_REF": "RecastIR/forge/" + workflow + "@refs/pull/1/merge",
		"event_head":          head, "event_base": base, "event_number": "1", "GITHUB_SHA": merge,
	}}
	contract := producerContract{Workflow: workflow}
	if e := validateHosted(root, r, contract); e != nil {
		t.Fatal(e)
	}
	mutations := map[string]string{
		"GITHUB_JOB":          "macos-dev",
		"GITHUB_WORKFLOW_REF": "RecastIR/forge/" + workflow + "@refs/heads/unrelated",
		"event_base":          strings.Repeat("a", 40),
		"event_number":        "2",
		"GITHUB_SHA":          head,
	}
	for key, value := range mutations {
		original := r.Hosted[key]
		r.Hosted[key] = value
		if e := validateHosted(root, r, contract); e == nil {
			t.Errorf("accepted substituted %s", key)
		}
		r.Hosted[key] = original
	}
	// A synthetic merge with correct parents can still execute a different policy.
	if e := os.WriteFile(filepath.Join(root, filepath.FromSlash(workflow)), []byte("name: substituted policy\n"), 0644); e != nil {
		t.Fatal(e)
	}
	call("add", ".")
	otherTree := call("write-tree")
	r.Hosted["GITHUB_SHA"] = call("commit-tree", otherTree, "-p", base, "-p", head, "-m", "substituted workflow")
	if e := validateHosted(root, r, contract); e == nil || !strings.Contains(e.Error(), "executed policy") {
		t.Fatalf("policy replacement rejection: %v", e)
	}
}

// These inputs are synthetic validator cases, not native observations.
func TestWindowsBooleanOptionReturnedWidth(t *testing.T) {
	cases := []struct {
		name     string
		length   int
		storage  string
		decoded  int64
		accepted bool
	}{
		{"one-byte-ignores-unreturned-storage", 1, "01a5ff10", 1, true},
		{"four-byte-decodes-whole-value", 4, "01000000", 1, true},
		{"unadmitted-two-byte-width", 2, "01000000", 1, false},
		{"one-byte-raw-decoded-disagreement", 1, "00a5ff10", 1, false},
		{"four-byte-high-bits-matter", 4, "01010000", 1, false},
	}
	for _, test := range cases {
		t.Run(test.name, func(t *testing.T) {
			values := map[string]json.RawMessage{}
			input := map[string]any{"accepted_nodelay_query_return": 0, "accepted_nodelay_query_error": 0,
				"accepted_nodelay_query_level": 6, "accepted_nodelay_query_option": 1,
				"accepted_nodelay_query_requested_length": 4, "accepted_nodelay_query_returned_length": test.length,
				"accepted_nodelay_query_storage_hex": test.storage}
			for k, v := range input {
				b, e := json.Marshal(v)
				if e != nil {
					t.Fatal(e)
				}
				values[k] = b
			}
			facts := nativeFacts{values: values, used: map[string]bool{}}
			validateBooleanQuery(&facts, "accepted_nodelay", 6, 1, test.decoded)
			e := facts.finish()
			if (e == nil) != test.accepted {
				t.Fatalf("accepted=%t error=%v", test.accepted, e)
			}
		})
	}
}

// Synthetic provider records exercise the binding contract. They establish no
// native observation or hosted execution claim.
func TestIndependentProviderProvenance(t *testing.T) {
	root := t.TempDir()
	producer := strings.Repeat("a", 40)
	r := receipt{CaptureID: "windows-release-aaaaaaaaaaaa-run123-attempt1", Profile: "windows-release", Producer: producer, Outcome: "passed", Hosted: map[string]string{
		"GITHUB_ACTIONS": "true", "GITHUB_RUN_ID": "123", "GITHUB_RUN_ATTEMPT": "1",
		"GITHUB_HEAD_REF": "research/test", "GITHUB_JOB": "windows", "event_number": "71",
		"event_base": strings.Repeat("b", 40),
	}}
	raw, e := json.Marshal(r)
	if e != nil {
		t.Fatal(e)
	}
	write := func(name string, data []byte) provenanceFile {
		t.Helper()
		relative := "provenance/synthetic/" + name
		full := filepath.Join(root, filepath.FromSlash(relative))
		if e := os.MkdirAll(filepath.Dir(full), 0755); e != nil {
			t.Fatal(e)
		}
		if e := os.WriteFile(full, data, 0644); e != nil {
			t.Fatal(e)
		}
		return provenanceFile{Path: relative, SHA256: digest(data)}
	}
	writeJSON := func(name string, value any) provenanceFile {
		t.Helper()
		b, e := json.Marshal(value)
		if e != nil {
			t.Fatal(e)
		}
		return write(name, b)
	}
	var archive bytes.Buffer
	writer := zip.NewWriter(&archive)
	member, e := writer.Create("receipt.json")
	if e != nil {
		t.Fatal(e)
	}
	if _, e = member.Write(raw); e != nil {
		t.Fatal(e)
	}
	if e = writer.Close(); e != nil {
		t.Fatal(e)
	}
	binding := hostedCapture{CaptureID: r.CaptureID, ReceiptSHA256: digest(raw), RunID: 123, RunAttempt: 1, JobID: 456, ArtifactID: 789, Archive: write("artifact.zip", archive.Bytes()), ReceiptMember: "receipt.json"}
	run := map[string]any{
		"id": 123, "run_attempt": 1, "head_sha": producer, "head_branch": "research/test",
		"path": ".github/workflows/net1-research.yml", "event": "pull_request",
		"repository":    map[string]any{"id": 99, "full_name": "RecastIR/forge"},
		"pull_requests": []any{map[string]any{"number": 71, "head": map[string]any{"sha": producer}, "base": map[string]any{"sha": r.Hosted["event_base"]}}},
		"status":        "in_progress", "conclusion": nil,
	}
	binding.RunMetadata = writeJSON("run.json", run)
	job := map[string]any{
		"id": 456, "run_id": 123, "run_attempt": 1, "head_sha": producer, "name": "windows", "labels": []string{"windows-2022"},
		"status": "in_progress", "conclusion": nil,
		"steps": []providerStep{
			{Name: "Capture native Windows x64 Winsock observations", Status: "completed", Conclusion: "success", Number: 6},
			{Name: "Run actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02", Status: "completed", Conclusion: "success", Number: 7},
		},
	}
	binding.JobsMetadata = writeJSON("jobs.json", map[string]any{"total_count": 1, "jobs": []any{job}})
	artifact := providerArtifact{ID: 789, Name: "net1-windows-1", Digest: "sha256:" + binding.Archive.SHA256, Size: int64(archive.Len())}
	artifact.WorkflowRun.ID = 123
	artifact.WorkflowRun.RepositoryID = 99
	artifact.WorkflowRun.HeadSHA = producer
	binding.ArtifactsMetadata = writeJSON("artifacts.json", providerArtifacts{Total: 1, Artifacts: []providerArtifact{artifact}})
	if e = validateHostedProvenance(root, r, raw, binding); e != nil {
		t.Fatal(e)
	}
	controls, e := hostedProvenanceControls(root, r, raw, binding)
	if e != nil || len(controls) != 2 {
		t.Fatalf("controls=%d err=%v", len(controls), e)
	}
	// Later unrelated CI failure must not rewrite the successful capture outcome.
	run["status"] = "completed"
	run["conclusion"] = "failure"
	job["status"] = "completed"
	job["conclusion"] = "failure"
	binding.RunMetadata = writeJSON("run.json", run)
	binding.JobsMetadata = writeJSON("jobs.json", map[string]any{"total_count": 1, "jobs": []any{job}})
	if e = validateHostedProvenance(root, r, raw, binding); e != nil {
		t.Fatalf("outer CI status contaminated capture: %v", e)
	}
	// Even a digest-consistent new envelope cannot replace archived receipt bytes.
	changed := append(append([]byte(nil), raw...), '\n')
	replaced := binding
	replaced.ReceiptSHA256 = digest(changed)
	if e = validateHostedProvenance(root, r, changed, replaced); e == nil || !strings.Contains(e.Error(), "artifact receipt bytes") {
		t.Fatalf("archive member mismatch: %v", e)
	}
	artifact.Size++
	binding.ArtifactsMetadata = writeJSON("artifacts.json", providerArtifacts{Total: 1, Artifacts: []providerArtifact{artifact}})
	if e = validateHostedProvenance(root, r, raw, binding); e == nil || !strings.Contains(e.Error(), "archive size") {
		t.Fatalf("archive size mismatch: %v", e)
	}
	artifact.Size--
	binding.ArtifactsMetadata = writeJSON("artifacts.json", providerArtifacts{Total: 1, Artifacts: []providerArtifact{artifact}})
	// A capture-stage failure is different from unrelated enclosing failure.
	job["steps"].([]providerStep)[0].Conclusion = "failure"
	binding.JobsMetadata = writeJSON("jobs.json", map[string]any{"total_count": 1, "jobs": []any{job}})
	if e = validateHostedProvenance(root, r, raw, binding); e == nil || !strings.Contains(e.Error(), "capture-stage outcome") {
		t.Fatalf("capture outcome mismatch: %v", e)
	}
}

func retainedFirstDarwin(t *testing.T) receipt {
	t.Helper()
	raw, e := os.ReadFile("../evidence/darwin-release-f4cfc24-failed/receipt.json")
	if e != nil {
		t.Fatal(e)
	}
	var r receipt
	if e = decodeExact(raw, &r); e != nil {
		t.Fatal(e)
	}
	return r
}

func TestNativeProducerSchemaContract(t *testing.T) {
	// Synthetic source snippets exercise the explicit current version marker.
	source := []byte("constexpr int observationSchema = 2;\n")
	if version, e := nativeSourceSchema(source, digest(source)); e != nil || version != 2 {
		t.Fatalf("current source contract: version=%d err=%v", version, e)
	}
	if _, e := nativeSourceSchema(source, strings.Repeat("0", 64)); e == nil {
		t.Fatal("accepted substituted source digest")
	}
	for _, invalid := range [][]byte{
		[]byte("constexpr int observationSchema = 3;\n"),
		[]byte("// no reviewed schema marker\n"),
		append(append([]byte(nil), source...), source...),
	} {
		if _, e := nativeSourceSchema(invalid, digest(invalid)); e == nil {
			t.Fatal("accepted unregistered source version")
		}
	}
	root, e := repository()
	if e != nil {
		t.Fatal(e)
	}
	original, e := git(root, "show", firstNetworkingProducer+":"+scopeRoot+"/native.cpp")
	if e != nil {
		t.Fatal(e)
	}
	if version, e := nativeSourceSchema(original, firstNativeSourceSHA256); e != nil || version != 1 {
		t.Fatalf("historical source contract: version=%d err=%v", version, e)
	}
	r := retainedFirstDarwin(t)
	raw := []byte(r.Commands[len(r.Commands)-1].Stdout)
	if e := validateNativeSourceSchema(root, r, raw); e != nil {
		t.Fatal(e)
	}
	lines := bytes.Split(raw[:len(raw)-1], []byte{'\n'})
	for i, line := range lines {
		var row nativeRow
		if e = decodeExact(line, &row); e != nil {
			t.Fatal(e)
		}
		row.Schema = 2
		lines[i], e = json.Marshal(row)
		if e != nil {
			t.Fatal(e)
		}
	}
	changed := append(bytes.Join(lines, []byte{'\n'}), '\n')
	if e := validateNativeSourceSchema(root, r, changed); e == nil || !strings.Contains(e.Error(), "committed producer") {
		t.Fatalf("cross-producer observation version: %v", e)
	}
}

func TestHistoricalDarwinSemanticFailure(t *testing.T) {
	r := retainedFirstDarwin(t)
	raw := []byte(r.Commands[len(r.Commands)-1].Stdout)
	if count, e := validateFirstDarwinSemanticFailure(r, raw); e != nil || count != 10 {
		t.Fatalf("historical ten-row failed characterization: n=%d err=%v", count, e)
	}
	if r.Outcome != "failed" || string(r.Observations) != "null" {
		t.Fatal("historical replay promoted original outcome")
	}
	for _, field := range []string{"outcome", "reason", "source"} {
		changed := retainedFirstDarwin(t)
		switch field {
		case "outcome":
			changed.Outcome = "passed"
		case "reason":
			changed.Failure = "different original failure"
		case "source":
			changed.Sources[scopeRoot+"/tool/native_semantics.go"] = strings.Repeat("0", 64)
		}
		if _, e := validateFirstDarwinSemanticFailure(changed, raw); e == nil {
			t.Errorf("accepted changed historical %s", field)
		}
	}
	for _, scenario := range []string{"NET-H01", "NET-H08"} {
		changed, e := changeNative(raw, scenario, func(values map[string]json.RawMessage) {
			if scenario == "NET-H01" {
				values["accepted_nodelay"] = json.RawMessage("0")
			} else {
				values["send_total"] = json.RawMessage("0")
			}
		})
		if e != nil {
			t.Fatal(e)
		}
		_, e = validateFirstDarwinSemanticFailure(r, changed)
		expected := scenario
		if scenario == "NET-H01" {
			expected = "original Boolean rejection"
		}
		if e == nil || !strings.Contains(e.Error(), expected) {
			t.Errorf("historical raw mutation %s: %v", scenario, e)
		}
	}
	lines := bytes.Split(raw[:len(raw)-1], []byte{'\n'})
	short := append(bytes.Join(lines[:len(lines)-1], []byte{'\n'}), '\n')
	if _, e := validateFirstDarwinSemanticFailure(r, short); e == nil || !strings.Contains(e.Error(), "inventory") {
		t.Fatalf("historical later row omitted: %v", e)
	}
}

func TestSecondHistoricalDarwinSemanticFailure(t *testing.T) {
	receiptBytes, e := os.ReadFile("../evidence/darwin-release-1bb869a-failed/receipt.json")
	if e != nil {
		t.Fatal(e)
	}
	var r receipt
	if e = decodeExact(receiptBytes, &r); e != nil {
		t.Fatal(e)
	}
	raw := []byte(r.Commands[len(r.Commands)-1].Stdout)
	if count, e := validateSecondDarwinSemanticFailure(r, raw); e != nil || count != 11 {
		t.Fatalf("historical eleven-row failed characterization: n=%d err=%v", count, e)
	}
	if r.Outcome != "failed" || string(r.Observations) != "null" {
		t.Fatal("historical replay promoted original outcome")
	}
	for _, field := range []string{"outcome", "reason", "source"} {
		var changed receipt
		if e = decodeExact(receiptBytes, &changed); e != nil {
			t.Fatal(e)
		}
		switch field {
		case "outcome":
			changed.Outcome = "passed"
		case "reason":
			changed.Failure = "different original failure"
		case "source":
			changed.Sources[scopeRoot+"/tool/native_semantics.go"] = strings.Repeat("0", 64)
		}
		if _, e := validateSecondDarwinSemanticFailure(changed, raw); e == nil {
			t.Errorf("accepted changed second historical %s", field)
		}
	}
	for _, scenario := range []string{"NET-H02b", "NET-H08"} {
		changed, e := changeNative(raw, scenario, func(values map[string]json.RawMessage) {
			if scenario == "NET-H02b" {
				values["failed_getpeername_error"] = json.RawMessage("57")
			} else {
				values["send_total"] = json.RawMessage("0")
			}
		})
		if e != nil {
			t.Fatal(e)
		}
		expectedReason := scenario
		if scenario == "NET-H02b" {
			expectedReason = "original peer-error rejection"
		}
		if _, e = validateSecondDarwinSemanticFailure(r, changed); e == nil || !strings.Contains(e.Error(), expectedReason) {
			t.Errorf("second historical raw mutation %s: %v", scenario, e)
		}
	}
	lines := bytes.Split(raw[:len(raw)-1], []byte{'\n'})
	short := append(bytes.Join(lines[:len(lines)-1], []byte{'\n'}), '\n')
	if _, e := validateSecondDarwinSemanticFailure(r, short); e == nil || !strings.Contains(e.Error(), "inventory") {
		t.Fatalf("second historical later row omitted: %v", e)
	}
}
