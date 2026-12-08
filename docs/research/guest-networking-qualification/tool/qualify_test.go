package main

import (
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
