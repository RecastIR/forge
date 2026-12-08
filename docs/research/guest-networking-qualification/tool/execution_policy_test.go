package main

import (
	"context"
	"encoding/json"
	"errors"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"
	"testing"
	"time"
)

func TestExecutionDiagnosticPolicy(t *testing.T) {
	for _, diagnostic := range []string{
		"==4242==ERROR: AddressSanitizer: heap-use-after-free\n",
		"native.cpp:20:3: runtime error: signed integer overflow\n",
		"native cleanup failed\n",
		"unexpected model diagnostic\n",
		" \n",
	} {
		execution := commandRecord{Name: "execute", Stderr: diagnostic}
		if !commandOK(execution) {
			t.Fatal("control no longer preserves successful status")
		}
		if err := validateExecutionDiagnostics(execution); !errors.Is(err, errUnexpectedExecutionDiagnostics) {
			t.Fatalf("diagnostic %q: %v", diagnostic, err)
		}
		if execution.Stderr != diagnostic {
			t.Fatal("policy changed the retained diagnostic")
		}
	}
	if err := validateExecutionDiagnostics(commandRecord{Name: "execute"}); err != nil {
		t.Fatal(err)
	}
}

func TestDiagnosticFailureOutcome(t *testing.T) {
	raw, err := json.Marshal(produceModelV3())
	if err != nil {
		t.Fatal(err)
	}
	execution := commandRecord{Name: "execute", Stdout: string(raw), Stderr: "unexpected model diagnostic\n"}
	// Only version dispatch and outcome semantics are under test here. These
	// empty provenance records cannot pass the full producer/receipt validator.
	failed := receipt{Schema: 2, ProducerContract: strengthenedGoContract, GoInventory: &goSourceInventory{}, DriverBuild: &goDriverBuild{}, Profile: "model-go", Observations: raw, Outcome: "failed", FailureStage: executionDiagnosticFailureStage, Failure: validateExecutionDiagnostics(execution).Error()}
	n, err := validateDiagnosticFailureOutcome(failed, execution)
	if err != nil || n != 15 {
		t.Fatalf("valid diagnostic failure: observations=%d error=%v", n, err)
	}
	t.Log("NET-N18 stage-level precursor accepted: synthetic new-model diagnostic failure; not a native capture or historical producer rewrite")
	mutations := []struct {
		name string
		edit func(*receipt, *commandRecord)
		want string
	}{
		{"NET-N18-promoted-outcome", func(r *receipt, c *commandRecord) { r.Outcome = "passed"; r.FailureStage = ""; r.Failure = "" }, "diagnostic execution failure stage/outcome"},
		{"discarded-normalized-output", func(r *receipt, c *commandRecord) { r.Observations = json.RawMessage("null") }, "diagnostic failure raw/normalized observation disagreement"},
		{"incorrect-failure-label", func(r *receipt, c *commandRecord) { r.Failure = "execute exit=0 timeout=false" }, "diagnostic execution failure stage/outcome"},
		{"incorrect-stage", func(r *receipt, c *commandRecord) { r.FailureStage = "execute" }, "diagnostic execution failure stage/outcome"},
		{"nonzero-status", func(r *receipt, c *commandRecord) { c.Exit = 1 }, "diagnostic execution failure stage/outcome"},
		{"timeout", func(r *receipt, c *commandRecord) { c.TimedOut = true }, "diagnostic execution failure stage/outcome"},
		{"discarded-stderr", func(r *receipt, c *commandRecord) { c.Stderr = "" }, "diagnostic execution failure stage/outcome"},
		{"incomplete-model-stdout", func(r *receipt, c *commandRecord) { c.Stdout = "{"; r.Observations = json.RawMessage("null") }, "unsupported diagnostic failure contract"},
	}
	for _, mutation := range mutations {
		t.Run(mutation.name, func(t *testing.T) {
			r, c := failed, execution
			mutation.edit(&r, &c)
			if _, err := validateDiagnosticFailureOutcome(r, c); err == nil || !strings.Contains(err.Error(), mutation.want) {
				t.Fatalf("expected %q, got %v", mutation.want, err)
			}
			if mutation.name == "NET-N18-promoted-outcome" {
				if err := validateExecutionDiagnostics(c); !errors.Is(err, errUnexpectedExecutionDiagnostics) {
					t.Fatalf("promoted outcome evaded success policy: %v", err)
				}
			}
		})
	}
}

func diagnosticTestAuthorities(t *testing.T) (string, ledger, contracts, string) {
	t.Helper()
	root, err := repository()
	if err != nil {
		t.Fatal(err)
	}
	l, c, directory, err := loadAuthorities(filepath.Join(root, filepath.FromSlash(scopeRoot), "captures.json"))
	if err != nil {
		t.Fatal(err)
	}
	return root, l, c, directory
}

func TestExecutionDiagnosticsBoundReceipts(t *testing.T) {
	root, l, c, directory := diagnosticTestAuthorities(t)
	passed, failed := 0, 0
	for _, entry := range l.Entries {
		t.Run(entry.ID, func(t *testing.T) {
			raw, err := safeRead(directory, entry.Path)
			if err != nil {
				t.Fatal(err)
			}
			var r receipt
			if err := decodeExact(raw, &r); err != nil {
				t.Fatal(err)
			}
			contract, err := findContract(c, r)
			if err != nil {
				t.Fatal(err)
			}
			if _, err := validateBoundReceipt(root, raw, entry, contract); err != nil {
				t.Fatal(err)
			}
			if r.Outcome == "failed" {
				failed++
				t.Logf("historical failed receipt remains valid: stage=%s outcome=%s", r.FailureStage, r.Outcome)
				return
			}
			passed++
			controls, err := executionDiagnosticControls(root, r, contract)
			if err != nil {
				t.Fatal(err)
			}
			if len(controls) < 2 {
				t.Fatal("missing clean and diagnostic controls")
			}
			for _, control := range controls {
				t.Logf("%s: %s; %s", control.Name, control.Result, control.Reason)
			}
		})
	}
	if passed < 6 || failed < 5 {
		t.Fatalf("historical receipts omitted: passed=%d failed=%d", passed, failed)
	}
}

func TestExecutionDiagnosticStageBoundaries(t *testing.T) {
	root, l, c, directory := diagnosticTestAuthorities(t)
	for _, entry := range l.Entries {
		if entry.Profile != "darwin-asan" || entry.Outcome != "passed" {
			continue
		}
		raw, err := safeRead(directory, entry.Path)
		if err != nil {
			t.Fatal(err)
		}
		var original receipt
		if err := decodeExact(raw, &original); err != nil {
			t.Fatal(err)
		}
		contract, err := findContract(c, original)
		if err != nil {
			t.Fatal(err)
		}
		for _, stage := range []string{"build", "compiler-identity"} {
			t.Run(stage, func(t *testing.T) {
				var r receipt
				if err := decodeExact(raw, &r); err != nil {
					t.Fatal(err)
				}
				found := false
				for i := range r.Commands {
					if r.Commands[i].Name != stage {
						continue
					}
					found = true
					if stage == "build" {
						r.Commands[i].Stderr += "clang: warning: bounded development control\n"
					} else {
						// Preserve the exact identity text while exercising a probe
						// that writes it to stderr, as real compilers can do.
						r.Commands[i].Stderr = r.Commands[i].Stdout + r.Commands[i].Stderr
						r.Commands[i].Stdout = ""
					}
				}
				if !found {
					t.Fatal("stage missing")
				}
				changed, err := json.Marshal(r)
				if err != nil {
					t.Fatal(err)
				}
				bound := entry
				bound.SHA256 = digest(changed)
				if _, err := validateBoundReceipt(root, changed, bound, contract); err != nil {
					t.Fatalf("execution policy leaked into %s stage: %v", stage, err)
				}
			})
		}
		return
	}
	t.Fatal("retained successful Darwin ASan receipt missing")
}

func TestDiagnosticFailureRetainsCompletedNativePrefix(t *testing.T) {
	_, l, c, directory := diagnosticTestAuthorities(t)
	for _, entry := range l.Entries {
		if entry.Profile != "windows-release" || entry.Outcome != "failed" {
			continue
		}
		raw, err := safeRead(directory, entry.Path)
		if err != nil {
			t.Fatal(err)
		}
		var r receipt
		if err := decodeExact(raw, &r); err != nil {
			t.Fatal(err)
		}
		if _, err := findContract(c, r); err != nil {
			t.Fatal(err)
		}
		execution := r.Commands[len(r.Commands)-1]
		if n, err := validateNative([]byte(execution.Stdout), r.Profile, false); err != nil || n != 2 {
			t.Fatalf("historical completed native prefix: rows=%d error=%v", n, err)
		}
		// Stage-level synthetic control only. The original receipt retains its
		// execute/exit-2 failure and is separately validated without alteration.
		execution.Exit = 0
		execution.Stderr = "native cleanup emitted a diagnostic after the completed prefix\n"
		r.FailureStage = executionDiagnosticFailureStage
		r.Failure = validateExecutionDiagnostics(execution).Error()
		if n, err := validateDiagnosticFailureOutcome(r, execution); err != nil || n != 2 {
			t.Fatalf("completed prefix lost: rows=%d error=%v", n, err)
		}
		execution.Stdout += "{"
		if _, err := validateDiagnosticFailureOutcome(r, execution); err == nil || !strings.Contains(err.Error(), "unsupported diagnostic failure contract") {
			t.Fatalf("incomplete native row incorrectly qualified: %v", err)
		}
		return
	}
	t.Fatal("historical failed Windows prefix missing")
}

// This test deliberately executes the reviewed verifier rather than re-creating
// its old predicate in current code. The immutable sources are copied into a
// temporary standard-library-only module, and no committed evidence is edited.
func TestReviewedVerifierExecutionDiagnosticGap(t *testing.T) {
	const baseline = "51441f27fefc1b92aca82694b93d811118979075"
	root, err := repository()
	if err != nil {
		t.Fatal(err)
	}
	directory := t.TempDir()
	for _, name := range []string{"go.mod", "qualify.go", "model.go", "native_semantics.go"} {
		raw, err := git(root, "show", baseline+":"+scopeRoot+"/tool/"+name)
		if err != nil {
			t.Fatal(err)
		}
		if err := os.WriteFile(filepath.Join(directory, name), raw, 0600); err != nil {
			t.Fatal(err)
		}
	}
	if err := os.WriteFile(filepath.Join(directory, "diagnostic_repro_test.go"), []byte(reviewedDiagnosticProbe), 0600); err != nil {
		t.Fatal(err)
	}
	ctx, cancel := context.WithTimeout(context.Background(), 60*time.Second)
	defer cancel()
	goExecutable := filepath.Join(runtime.GOROOT(), "bin", "go")
	if runtime.GOOS == "windows" {
		goExecutable += ".exe"
	}
	command := exec.CommandContext(ctx, goExecutable, "test", "-count=1", "-run", "TestDiagnosticBaselineProbe", "-v", ".")
	command.Dir = directory
	for _, item := range os.Environ() {
		key := strings.SplitN(item, "=", 2)[0]
		switch key {
		case "NET1_REPRO_ROOT", "GOWORK", "GOFLAGS", "GOENV", "CGO_ENABLED", "GOTOOLCHAIN":
			continue
		}
		command.Env = append(command.Env, item)
	}
	command.Env = append(command.Env, "NET1_REPRO_ROOT="+root, "GOWORK=off", "GOFLAGS=", "GOENV=off", "CGO_ENABLED=0", "GOTOOLCHAIN=local")
	output, err := command.CombinedOutput()
	if err != nil {
		t.Fatalf("reviewed verifier reproduction: %v\n%s", err, output)
	}
	t.Logf("exact historical verifier reproduction:\n%s", output)
}

const reviewedDiagnosticProbe = `package main

import (
 "encoding/json"
 "os"
 "path/filepath"
 "testing"
)

func TestDiagnosticBaselineProbe(t *testing.T) {
 root := os.Getenv("NET1_REPRO_ROOT")
 if root == "" { t.Fatal("NET1_REPRO_ROOT absent") }
 packageRoot := filepath.Join(root, filepath.FromSlash(scopeRoot))
 originalRaw, err := os.ReadFile(filepath.Join(packageRoot,"evidence/darwin-asan-4c8fdb4/receipt.json"))
 if err != nil { t.Fatal(err) }
 var original receipt
 if err = decodeExact(originalRaw,&original); err != nil { t.Fatal(err) }
 rawContracts, err := git(root,"show","51441f27fefc1b92aca82694b93d811118979075:"+scopeRoot+"/contracts.json")
 if err != nil { t.Fatal(err) }
 var historical contracts
 if err = decodeExact(rawContracts,&historical); err != nil { t.Fatal(err) }
 contract, err := findContract(historical,original)
 if err != nil { t.Fatal(err) }
 n, err := validateReceipt(root,original,contract)
 if err != nil { t.Fatal(err) }
 if n != 11 { t.Fatalf("clean rows=%d",n) }
 originalExec := original.Commands[len(original.Commands)-1]
 if originalExec.Exit != 0 || originalExec.TimedOut || originalExec.Stderr != "" { t.Fatal("original not clean successful execution") }
 provenanceRaw, err := git(root,"show","51441f27fefc1b92aca82694b93d811118979075:"+scopeRoot+"/hosted-provenance.json")
 if err != nil { t.Fatal(err) }
 var provenance hostedProvenance
 if err = decodeExact(provenanceRaw,&provenance); err != nil { t.Fatal(err) }
 binding, err := hostedBinding(provenance,original,originalRaw)
 if err != nil { t.Fatal(err) }
 if err = validateHostedProvenance(packageRoot,original,originalRaw,binding); err != nil { t.Fatal(err) }
 t.Logf("baseline=%s original_capture=%s original_receipt_sha256=%s rows=%d original_artifact=accepted", "51441f27fefc1b92aca82694b93d811118979075", original.CaptureID,digest(originalRaw),n)
 for _, diagnostic := range []struct{name,text string}{
  {"ASan","==4242==ERROR: AddressSanitizer: heap-use-after-free on address 0x1234\n"},
  {"UBSan","native.cpp:20:3: runtime error: signed integer overflow: 2147483647 + 1 cannot be represented in type 'int'\n"},
 } {
  t.Run(diagnostic.name,func(t *testing.T){
   var altered receipt
   if err := decodeExact(originalRaw,&altered); err != nil { t.Fatal(err) }
   altered.Commands[len(altered.Commands)-1].Stderr=diagnostic.text
   raw,err:=json.Marshal(altered)
   if err!=nil { t.Fatal(err) }
   entry:=ledgerEntry{ID:altered.CaptureID,Path:"evidence/development-mutation/receipt.json",SHA256:digest(raw),Producer:altered.Producer,Profile:altered.Profile,Outcome:altered.Outcome}
   directN,err:=validateReceipt(root,altered,contract)
   if err!=nil || directN!=11 {t.Fatalf("expected reproduced false pass: direct rows=%d error=%v",directN,err)}
   boundN,err:=validateBoundReceipt(root,raw,entry,contract)
   if err!=nil || boundN!=11 {t.Fatalf("expected recomputed-digest false pass: bound rows=%d error=%v",boundN,err)}
   alteredBinding:=binding
   alteredBinding.ReceiptSHA256=digest(raw)
   archiveErr:=validateHostedProvenance(packageRoot,altered,raw,alteredBinding)
   if archiveErr==nil || archiveErr.Error()!="artifact receipt bytes differ from registered receipt" {t.Fatalf("artifact result=%v",archiveErr)}
   t.Logf("mutation=%s receipt_sha256=%s exit=0 timeout=false raw_and_normalized_unchanged=true validateReceipt=ACCEPTED(%d) validateBoundReceipt=ACCEPTED(%d) immutable_provider_archive=REJECTED(%s)",diagnostic.name,digest(raw),directN,boundN,archiveErr)
  })
 }
}
`
