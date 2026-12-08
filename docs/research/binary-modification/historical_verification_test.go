package main

import (
	"bytes"
	"encoding/json"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"sort"
	"strings"
	"testing"
)

const testHistoricalProducer = "b6b73f563a9b8921a256526b09217b259a3f64ba"
const testHistoricalBaseline = "800a1d745473c676c4ab978b728bf84ac67e60b2"
const testHistoricalCapture = "b95fd0b1277b5ac79233b6fa5bedec29e55f7d84"
const testHistoricalPackage = "docs/research/binary-modification"

func historicalTestEnvironment(extra ...string) []string {
	replaced := map[string]bool{}
	for _, value := range extra {
		replaced[strings.SplitN(value, "=", 2)[0]] = true
	}
	var environment []string
	for _, value := range os.Environ() {
		if !replaced[strings.SplitN(value, "=", 2)[0]] {
			environment = append(environment, value)
		}
	}
	return append(environment, extra...)
}

func historicalTestGit(t *testing.T, repository string, input []byte, arguments ...string) []byte {
	t.Helper()
	if repository != "" {
		arguments = append([]string{"-C", repository}, arguments...)
	}
	command := exec.Command("git", arguments...)
	command.Env = historicalTestEnvironment("GIT_NO_LAZY_FETCH=1", "GIT_NO_REPLACE_OBJECTS=1", "GIT_TERMINAL_PROMPT=0")
	command.Stdin = bytes.NewReader(input)
	var stderr bytes.Buffer
	command.Stderr = &stderr
	output, err := command.Output()
	if err != nil {
		t.Fatalf("git %v: %v\n%s\n%s", arguments, err, output, stderr.String())
	}
	return output
}

func historicalTestOptions(t *testing.T) HistoricalOptions {
	t.Helper()
	source, err := filepath.Abs(".")
	if err != nil {
		t.Fatal(err)
	}
	repository := strings.TrimSpace(string(historicalTestGit(t, source, nil, "rev-parse", "--show-toplevel")))
	return HistoricalOptions{Source: source, Output: filepath.Join(source, "evidence", "linux-x86_64-v1"), History: repository, ApplicabilityRevision: testHistoricalProducer}
}

func historicalTestEvidence(t *testing.T, options HistoricalOptions) HistoricalOptions {
	t.Helper()
	output := filepath.Join(t.TempDir(), "relocated-evidence")
	copyEvidence(t, options.Output, output)
	options.Output = output
	return options
}

func historicalTestReceipt(t *testing.T, output string, change func(*Receipt)) {
	t.Helper()
	path := filepath.Join(output, "receipt.json")
	raw, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	var receipt Receipt
	if err := json.Unmarshal(raw, &receipt); err != nil {
		t.Fatal(err)
	}
	change(&receipt)
	if err := writeJSON(path, receipt); err != nil {
		t.Fatal(err)
	}
}

func historicalTestOutcome(t *testing.T, options HistoricalOptions, want int) *HistoricalValidation {
	t.Helper()
	result, err := verifyHistorical(options)
	if got := evidenceExitCode(err); got != want {
		t.Fatalf("historical outcome = %d, want %d: %v", got, want, err)
	}
	if want == 0 && (result == nil || result.Integrity != "valid") {
		t.Fatalf("successful replay lacks valid historical integrity: %+v", result)
	}
	if want == 2 && !isIncomplete(err) {
		t.Fatalf("missing history was not classified as incomplete: %v", err)
	}
	return result
}

// This store contains only immutable objects needed by the selected producer
// and capture. Omitting one object exercises partial history without removing
// anything from the real repository or depending on its object alternates.
func historicalTestPartialStore(t *testing.T, source, omit string) string {
	t.Helper()
	store := filepath.Join(t.TempDir(), "history.git")
	historicalTestGit(t, "", nil, "init", "--bare", "--quiet", store)
	objects := map[string]string{}
	commits := []string{testHistoricalBaseline, testHistoricalProducer, testHistoricalCapture}
	ancestry := historicalTestGit(t, source, nil, "rev-list", testHistoricalCapture)
	commits = append(commits, strings.Fields(string(ancestry))...)
	for _, commit := range commits {
		objects[commit] = "commit"
	}
	for _, revision := range []string{testHistoricalProducer, testHistoricalCapture} {
		for _, path := range []string{"", "docs", "docs/research"} {
			specification := revision + ":" + path
			if path == "" {
				specification = revision + "^{tree}"
			}
			object := strings.TrimSpace(string(historicalTestGit(t, source, nil, "rev-parse", specification)))
			objects[object] = "tree"
		}
		inventory := historicalTestGit(t, source, nil, "ls-tree", "-r", "-t", "-z", "--full-tree", revision, testHistoricalPackage)
		for _, record := range bytes.Split(inventory, []byte{0}) {
			if len(record) == 0 {
				continue
			}
			header, _, ok := bytes.Cut(record, []byte{'\t'})
			fields := strings.Fields(string(header))
			if !ok || len(fields) != 3 || (fields[1] != "tree" && fields[1] != "blob") {
				t.Fatalf("unexpected historical object inventory entry %q", record)
			}
			objects[fields[2]] = fields[1]
		}
	}
	for _, object := range sortedKeys(objects) {
		if object == omit {
			continue
		}
		kind := objects[object]
		raw := historicalTestGit(t, source, nil, "cat-file", kind, object)
		written := strings.TrimSpace(string(historicalTestGit(t, store, raw, "hash-object", "-w", "--literally", "-t", kind, "--stdin")))
		if written != object {
			t.Fatalf("copied historical %s has identity %s, expected %s (%d bytes)", kind, written, object, len(raw))
		}
	}
	if omit != testHistoricalCapture {
		historicalTestGit(t, store, nil, "update-ref", "refs/heads/reviewed", testHistoricalCapture)
	}
	historicalTestGit(t, store, nil, "symbolic-ref", "HEAD", "refs/heads/reviewed")
	return store
}

func historicalTestCompleteStore(t *testing.T, options HistoricalOptions) string {
	t.Helper()
	store := filepath.Join(t.TempDir(), "independent-history.git")
	historicalTestGit(t, "", nil, "init", "--bare", "--quiet", store)
	historicalTestGit(t, store, nil, "-c", "protocol.file.allow=always", "fetch", "--quiet", "--no-tags", options.History, testHistoricalCapture+":refs/heads/reviewed")
	bundle := filepath.Join(options.Source, "producer.bundle")
	historicalTestGit(t, store, nil, "fetch", "--quiet", bundle, "refs/research/patch0-producer:refs/research/patch0-producer")
	historicalTestGit(t, store, nil, "symbolic-ref", "HEAD", "refs/heads/reviewed")
	if _, err := os.Stat(filepath.Join(store, "objects", "info", "alternates")); !os.IsNotExist(err) {
		t.Fatalf("independent history unexpectedly depends on object alternates: %v", err)
	}
	return store
}

func historicalTestCommit(t *testing.T, repository, tree, parent string) string {
	t.Helper()
	command := exec.Command("git", "-C", repository, "commit-tree", tree, "-p", parent, "-m", "Historical replay regression fixture")
	command.Env = historicalTestEnvironment("GIT_NO_LAZY_FETCH=1", "GIT_NO_REPLACE_OBJECTS=1", "GIT_AUTHOR_NAME=PATCH test", "GIT_AUTHOR_EMAIL=patch-test@example.invalid", "GIT_COMMITTER_NAME=PATCH test", "GIT_COMMITTER_EMAIL=patch-test@example.invalid", "GIT_AUTHOR_DATE=2026-12-08T00:00:00Z", "GIT_COMMITTER_DATE=2026-12-08T00:00:00Z")
	raw, err := command.CombinedOutput()
	if err != nil {
		t.Fatalf("create isolated historical test commit: %v\n%s", err, raw)
	}
	return strings.TrimSpace(string(raw))
}

func TestHistoricalReplayRejectsDifferentProducerWithIdenticalSources(t *testing.T) {
	options := historicalTestEvidence(t, historicalTestOptions(t))
	options.History = historicalTestCompleteStore(t, options)
	tree := strings.TrimSpace(string(historicalTestGit(t, options.History, nil, "rev-parse", testHistoricalProducer+"^{tree}")))
	alternate := historicalTestCommit(t, options.History, tree, testHistoricalProducer)
	if alternate == testHistoricalProducer {
		t.Fatal("alternate producer must have a distinct commit identity")
	}
	for _, revision := range []string{testHistoricalCapture, alternate} {
		t.Run(revision[:8], func(t *testing.T) {
			candidate := historicalTestEvidence(t, options)
			historicalTestReceipt(t, candidate.Output, func(receipt *Receipt) { receipt.ProducerCommit = revision })
			historicalTestOutcome(t, candidate, 1)
		})
	}
}

func TestHistoricalReplayDistinguishesUnavailableObjects(t *testing.T) {
	options := historicalTestOptions(t)
	t.Run("available-bounded-history", func(t *testing.T) {
		candidate := options
		candidate.History = historicalTestPartialStore(t, options.History, "")
		historicalTestOutcome(t, candidate, 0)
	})
	objects := map[string]string{
		"baseline-commit": testHistoricalBaseline,
		"producer-commit": testHistoricalProducer,
		"capture-commit":  testHistoricalCapture,
		"producer-tree":   strings.TrimSpace(string(historicalTestGit(t, options.History, nil, "rev-parse", testHistoricalProducer+":"+testHistoricalPackage))),
		"producer-blob":   strings.TrimSpace(string(historicalTestGit(t, options.History, nil, "rev-parse", testHistoricalProducer+":"+testHistoricalPackage+"/capture.go"))),
		"capture-blob":    strings.TrimSpace(string(historicalTestGit(t, options.History, nil, "rev-parse", testHistoricalCapture+":"+testHistoricalPackage+"/evidence/linux-x86_64-v1/native-probe"))),
	}
	for name, object := range objects {
		t.Run(name, func(t *testing.T) {
			candidate := options
			candidate.History = historicalTestPartialStore(t, options.History, object)
			_, err := verifyHistorical(candidate)
			if evidenceExitCode(err) != 2 || !isIncomplete(err) || !strings.Contains(err.Error(), object) {
				t.Fatalf("missing object %s should identify that subject as incomplete: %v", object, err)
			}
		})
	}
}

func TestHistoricalReplayRejectsSourceContradictions(t *testing.T) {
	options := historicalTestOptions(t)
	for _, rehash := range []bool{false, true} {
		name := "contradicted-recorded-source"
		if rehash {
			name = "substituted-archive-with-recomputed-digest"
		}
		t.Run(name, func(t *testing.T) {
			candidate := historicalTestEvidence(t, options)
			if rehash {
				path := filepath.Join(candidate.Output, "producer", "fixture.go")
				raw, err := os.ReadFile(path)
				if err != nil {
					t.Fatal(err)
				}
				raw = append(raw, []byte("\n// Contradictory archived producer.\n")...)
				if err := os.WriteFile(path, raw, 0o644); err != nil {
					t.Fatal(err)
				}
				historicalTestReceipt(t, candidate.Output, func(receipt *Receipt) { receipt.Producer["fixture.go"] = identity(raw) })
			} else {
				historicalTestReceipt(t, candidate.Output, func(receipt *Receipt) {
					wrong := receipt.Producer["fixture.go"]
					wrong.SHA256 = strings.Repeat("0", 64)
					receipt.Producer["fixture.go"] = wrong
				})
			}
			historicalTestOutcome(t, candidate, 1)
		})
	}
}

func TestHistoricalReplayKeepsApplicabilitySeparate(t *testing.T) {
	options := historicalTestOptions(t)
	options.History = historicalTestCompleteStore(t, options)
	unchanged := historicalTestOutcome(t, options, 0)
	if unchanged.Applicability.Status != "unchanged" {
		t.Fatalf("original producer applicability = %+v", unchanged.Applicability)
	}
	path := testHistoricalPackage + "/fixture.go"
	original := historicalTestGit(t, options.History, nil, "cat-file", "blob", testHistoricalProducer+":"+path)
	changed := append(original, []byte("\n// Current producer changed independently of historical capture.\n")...)
	blob := strings.TrimSpace(string(historicalTestGit(t, options.History, changed, "hash-object", "-w", "--stdin")))
	historicalTestGit(t, options.History, nil, "read-tree", testHistoricalProducer)
	historicalTestGit(t, options.History, nil, "update-index", "--add", "--cacheinfo", "100644,"+blob+","+path)
	tree := strings.TrimSpace(string(historicalTestGit(t, options.History, nil, "write-tree")))
	target := historicalTestCommit(t, options.History, tree, testHistoricalProducer)
	options.ApplicabilityRevision = target
	result := historicalTestOutcome(t, options, 0)
	if result.Applicability.Status != "changed" || result.Applicability.Revision != target || !contains(result.Applicability.ChangedPaths, path) {
		t.Fatalf("source change was not reported independently: %+v", result.Applicability)
	}
	options.ApplicabilityRevision = strings.Repeat("1", 40)
	unknown := historicalTestOutcome(t, options, 0)
	if unknown.Applicability.Status != "unknown" {
		t.Fatalf("unavailable applicability revision should leave history valid and applicability unknown: %+v", unknown.Applicability)
	}
}

func historicalTestRelocatedSource(t *testing.T, source string) string {
	t.Helper()
	research := filepath.Join(t.TempDir(), "relocated-checkout", "docs", "research")
	destination := filepath.Join(research, "binary-modification")
	entries, err := os.ReadDir(source)
	if err != nil {
		t.Fatal(err)
	}
	for _, entry := range entries {
		name := entry.Name()
		if entry.IsDir() || (!strings.HasSuffix(name, ".go") && !strings.HasSuffix(name, ".py") && name != "contract.json") {
			continue
		}
		raw, err := os.ReadFile(filepath.Join(source, name))
		if err != nil {
			t.Fatal(err)
		}
		if err := writeFile(filepath.Join(destination, name), raw); err != nil {
			t.Fatal(err)
		}
	}
	for _, name := range []string{"evidence_revisions.py"} {
		raw, err := os.ReadFile(filepath.Join(source, "..", name))
		if err != nil {
			t.Fatal(err)
		}
		if err := writeFile(filepath.Join(research, name), raw); err != nil {
			t.Fatal(err)
		}
	}
	fixture, err := os.ReadFile(filepath.Join(source, "fixtures", "native-probe.c"))
	if err != nil {
		t.Fatal(err)
	}
	if err := writeFile(filepath.Join(destination, "fixtures", "native-probe.c"), fixture); err != nil {
		t.Fatal(err)
	}
	return destination
}

func TestHistoricalReplaySurvivesRelocationAndCompiledProducerChanges(t *testing.T) {
	options := historicalTestEvidence(t, historicalTestOptions(t))
	options.History = historicalTestCompleteStore(t, options)
	options.Source = historicalTestRelocatedSource(t, options.Source)
	historicalTestOutcome(t, options, 0)

	// Recompile the verifier with changed current producer implementations.
	// Mutating files after Go compiled this test alone would not expose a hidden
	// dependency on already-compiled current model helpers.
	functions := map[string][]string{
		"capture.go": {"loadContract"},
		"fixture.go": {"fixture", "inspectImage", "resolveTarget", "targetExperiments", "transformConstant"},
		"models.go":  {"coherenceExperiments", "applyCodePolicy", "compose", "compositionExperiments"},
	}
	for name, names := range functions {
		path := filepath.Join(options.Source, name)
		raw, err := os.ReadFile(path)
		if err != nil {
			t.Fatal(err)
		}
		lines := strings.Split(string(raw), "\n")
		for _, function := range names {
			found := false
			for i, line := range lines {
				if strings.HasPrefix(line, "func "+function+"(") && strings.HasSuffix(line, "{") {
					lines[i] += "\n panic(\"current producer helper must not implement historical replay: " + function + "\")"
					found = true
					break
				}
			}
			if !found {
				t.Fatalf("current producer helper %s changed; update this independence control deliberately", function)
			}
		}
		if err := os.WriteFile(path, []byte(strings.Join(lines, "\n")), 0o644); err != nil {
			t.Fatal(err)
		}
	}
	if err := os.WriteFile(filepath.Join(options.Source, "contract.json"), []byte("{\"current_contract_changed\":true}\n"), 0o644); err != nil {
		t.Fatal(err)
	}

	// Only replay dependencies are available on PATH. GCC, objdump and the
	// original execution paths are not needed, and retained native code is never run.
	bin := filepath.Join(t.TempDir(), "replay-tools")
	if err := os.Mkdir(bin, 0o755); err != nil {
		t.Fatal(err)
	}
	for _, name := range []string{"git", "python3"} {
		tool, err := exec.LookPath(name)
		if err != nil {
			t.Fatal(err)
		}
		if err := os.Symlink(tool, filepath.Join(bin, name)); err != nil {
			t.Fatal(err)
		}
	}
	goTool := filepath.Join(runtime.GOROOT(), "bin", "go")
	verifier := filepath.Join(t.TempDir(), "patch-replay")
	command := exec.Command(goTool, "build", "-o", verifier, ".")
	command.Dir = options.Source
	command.Env = historicalTestEnvironment("GO111MODULE=off", "GOTOOLCHAIN=local", "GOPROXY=off", "GOSUMDB=off", "CGO_ENABLED=0", "PATH="+bin)
	output, err := command.CombinedOutput()
	if err != nil {
		t.Fatalf("build relocated verifier with changed producer helpers: %v\n%s", err, output)
	}
	run := func(t *testing.T, candidate HistoricalOptions, want int) string {
		t.Helper()
		report := filepath.Join(t.TempDir(), "relocated-replay.json")
		command := exec.Command(verifier, "verify", "-source", candidate.Source, "-out", candidate.Output, "-history", candidate.History, "-applicability", candidate.ApplicabilityRevision, "-report", report)
		command.Dir = candidate.Source
		command.Env = historicalTestEnvironment("PATH=" + bin)
		output, err := command.CombinedOutput()
		code := 0
		if err != nil {
			failure, ok := err.(*exec.ExitError)
			if !ok {
				t.Fatalf("launch relocated verifier: %v", err)
			}
			code = failure.ExitCode()
		}
		if code != want {
			t.Fatalf("built verifier exit = %d, want %d: %s", code, want, output)
		}
		if want != 0 {
			if _, err := os.Stat(report); !os.IsNotExist(err) {
				t.Fatalf("failed replay created a successful validation record: %v", err)
			}
		}
		return report
	}
	report := run(t, options, 0)
	raw, err := os.ReadFile(report)
	if err != nil {
		t.Fatal(err)
	}
	var replay HistoricalValidation
	if err := json.Unmarshal(raw, &replay); err != nil {
		t.Fatal(err)
	}
	if replay.Integrity != "valid" {
		t.Fatalf("changed current producer invalidated history: %+v", replay)
	}
	t.Run("built-cli-invalid", func(t *testing.T) {
		candidate := historicalTestEvidence(t, options)
		historicalTestReceipt(t, candidate.Output, func(receipt *Receipt) { receipt.ProducerCommit = testHistoricalCapture })
		run(t, candidate, 1)
	})
	t.Run("built-cli-incomplete", func(t *testing.T) {
		candidate := options
		candidate.History = filepath.Join(t.TempDir(), "unavailable-history.git")
		run(t, candidate, 2)
	})
}

func TestHistoricalReplayDoesNotModifyRetainedEvidence(t *testing.T) {
	options := historicalTestOptions(t)
	before := map[string]Identity{}
	err := filepath.WalkDir(options.Output, func(path string, entry os.DirEntry, err error) error {
		if err != nil || entry.IsDir() {
			return err
		}
		raw, err := os.ReadFile(path)
		if err != nil {
			return err
		}
		before[path] = identity(raw)
		return nil
	})
	if err != nil {
		t.Fatal(err)
	}
	historicalTestOutcome(t, options, 0)
	paths := make([]string, 0, len(before))
	for path := range before {
		paths = append(paths, path)
	}
	sort.Strings(paths)
	for _, path := range paths {
		raw, err := os.ReadFile(path)
		if err != nil || identity(raw) != before[path] {
			t.Fatalf("historical validation modified its retained input %s", path)
		}
	}
}
