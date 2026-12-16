//go:build darwin || linux

package main

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"
	"syscall"
	"testing"
	"time"

	"github.com/RecastIR/forge/tools/internal/research"
)

// The test binary is a real child process; no LLVM or native success is mocked.
func TestCommandHelper(t *testing.T) {
	for index, arg := range os.Args {
		if arg != "--probe-helper" || index+1 == len(os.Args) {
			continue
		}
		switch os.Args[index+1] {
		case "partial":
			fmt.Fprint(os.Stdout, "before interruption\n")
			fmt.Fprint(os.Stderr, "retained diagnostic\n")
			if err := os.WriteFile(os.Args[index+2], nil, 0600); err != nil {
				panic(err)
			}
			time.Sleep(4 * time.Second)
			os.Exit(0)
		case "descriptor":
			dir := "/dev/fd"
			if runtime.GOOS == "linux" {
				dir = "/proc/self/fd"
			}
			info, err := os.Stat(os.Args[index+2])
			if err != nil {
				panic(err)
			}
			entries, err := os.ReadDir(dir)
			if err != nil {
				panic(err)
			}
			for _, e := range entries {
				f, err := os.Stat(filepath.Join(dir, e.Name()))
				if err == nil && os.SameFile(f, info) {
					os.Exit(87)
				}
			}
			fmt.Fprint(os.Stdout, "exact out\n")
			fmt.Fprint(os.Stderr, "exact err\n")
			os.Exit(0)
		case "positive":
			fmt.Print("observed\n")
			os.Exit(0)
		case "wrapper-crash":
			fmt.Fprint(os.Stderr, "undefined symbol build1_direct_b\nclang: error: linker command failed due to signal")
			os.Exit(1)
		case "high-exit":
			fmt.Fprint(os.Stderr, "undefined symbol build1_direct_b")
			os.Exit(139)
		case "expected-rejection":
			fmt.Fprint(os.Stderr, "undefined symbol build1_direct_b")
			os.Exit(1)
		case "write-file":
			if err := os.WriteFile(os.Args[index+2], []byte("produced bytes"), 0o600); err != nil {
				panic(err)
			}
			os.Exit(0)
		case "wrong-failure":
			fmt.Fprint(os.Stderr, "permission denied")
			os.Exit(1)
		case "false-success":
			fmt.Fprint(os.Stderr, "undefined symbol build1_direct_b")
			os.Exit(0)
		case "signal":
			fmt.Fprint(os.Stderr, "undefined symbol build1_direct_b")
			if err := syscall.Kill(os.Getpid(), syscall.SIGKILL); err != nil {
				panic(err)
			}
			select {}
		case "writer":
			// Independent cooperative cutoff. Removing the private directory
			// or losing the test process can never leave an indefinite writer.
			dir := os.Args[index+2]
			fmt.Fprint(os.Stdout, "writer ready\n")
			if err := os.WriteFile(filepath.Join(dir, "ready"), nil, 0600); err != nil {
				panic(err)
			}
			for until := time.Now().Add(4 * time.Second); time.Now().Before(until); {
				if _, err := os.Stat(dir); err != nil {
					break
				}
				time.Sleep(5 * time.Millisecond)
			}
			os.Exit(0)
		case "descendant":
			dir := os.Args[index+2]
			child, err := os.StartProcess(os.Args[0], []string{os.Args[0], "-test.run=^TestCommandHelper$", "--", "--probe-helper", "writer", dir},
				&os.ProcAttr{Files: []*os.File{os.Stdin, os.Stdout, os.Stderr}})
			if err != nil {
				panic(err)
			}
			for until := time.Now().Add(3 * time.Second); ; {
				if _, err := os.Stat(filepath.Join(dir, "ready")); err == nil {
					break
				}
				if time.Now().After(until) {
					panic("writer failed to rendezvous")
				}
				time.Sleep(time.Millisecond)
			}
			if err := child.Release(); err != nil {
				panic(err)
			}
			fmt.Fprint(os.Stderr, "undefined symbol build1_direct_b")
			os.Exit(1)
		case "linger":
			time.Sleep(4 * time.Second)
			os.Exit(0)
		case "environment":
			code, err := runCapture(options{root: os.Args[index+2], output: os.Args[index+3], sdk: "macosx"})
			if err != nil {
				fmt.Fprintln(os.Stderr, err)
			}
			os.Exit(code)
		default:
			t.Fatalf("unknown helper scenario %q", os.Args[index+1])
		}
	}
}

func TestRemainingDescendantCannotQualifyNegativeControl(t *testing.T) {
	root, err := filepath.Abs("../..")
	if err != nil {
		t.Fatal(err)
	}
	c, err := newCapture(root, t.TempDir(), "macosx")
	if err != nil {
		t.Fatal(err)
	}
	_, err = c.run("descendant", helper(t, "descendant", t.TempDir()), `undefined symbol.*build1_direct_b`)
	row := c.report.Commands[0]
	if err == nil || row.Passed || !row.Owner.Retired || row.ReturnCode == nil || *row.ReturnCode != 1 ||
		!containsStep(row, "kill") || !containsStep(row, "absent") {
		t.Fatalf("expected a rejected command and a retired writer: %+v", row)
	}
	if _, err := replayOwnership(row); err != nil {
		t.Fatal(err)
	}
	logOwnership(t, row)
}

func helper(t *testing.T, scenario string, extra ...string) []string {
	t.Helper()
	binary, err := os.Executable()
	if err != nil {
		t.Fatal(err)
	}
	return append([]string{binary, "-test.run=^TestCommandHelper$", "--", "--probe-helper", scenario}, extra...)
}

func TestPositiveCommandRetainsExactRawObservation(t *testing.T) {
	root, err := filepath.Abs("../..")
	if err != nil {
		t.Fatal(err)
	}
	c, err := newCapture(root, t.TempDir(), "macosx")
	if err != nil {
		t.Fatal(err)
	}
	value, err := c.run("positive", helper(t, "positive"), "")
	if err != nil || value != "observed" {
		t.Fatalf("value %q, error %v", value, err)
	}
	path := filepath.Join(c.output, "positive.stdout")
	raw, err := os.ReadFile(path)
	if err != nil || string(raw) != "observed\n" {
		t.Fatalf("raw %q, error %v", raw, err)
	}
	hash, err := research.FileSHA256(path)
	if err != nil || c.report.Commands[0].Stdout.SHA256 != hash {
		t.Fatalf("stdout hash mismatch: %v", err)
	}
}

func TestUnexpectedFailuresCannotQualifyNegativeControls(t *testing.T) {
	for _, scenario := range []string{"wrong-failure", "false-success", "signal", "wrapper-crash", "high-exit"} {
		t.Run(scenario, func(t *testing.T) {
			root, err := filepath.Abs("../..")
			if err != nil {
				t.Fatal(err)
			}
			c, err := newCapture(root, t.TempDir(), "macosx")
			if err != nil {
				t.Fatal(err)
			}
			_, err = c.run(scenario, helper(t, scenario), `undefined symbol.*build1_direct_b`)
			if err == nil || c.report.Commands[0].Passed {
				t.Fatalf("unexpected pass for %s", scenario)
			}
			if scenario == "signal" && (c.report.Commands[0].ReturnCode == nil || *c.report.Commands[0].ReturnCode >= 0) {
				t.Fatal("signal was not retained as a signal outcome")
			}
		})
	}
}

func TestUnselectedLLVMIsBlockedInsteadOfANegativePass(t *testing.T) {
	root, err := filepath.Abs("../..")
	if err != nil {
		t.Fatal(err)
	}
	output := filepath.Join(t.TempDir(), "capture")
	argv := helper(t, "environment", root, output)
	data, err := exec.Command(argv[0], argv[1:]...).CombinedOutput()
	exit, ok := err.(*exec.ExitError)
	if !ok || exit.ExitCode() != 2 {
		t.Fatalf("expected blocked exit 2; error %v, output %s", err, data)
	}
	raw, err := os.ReadFile(filepath.Join(output, "receipt.json"))
	if err != nil {
		t.Fatal(err)
	}
	var report receipt
	if err := json.Unmarshal(raw, &report); err != nil {
		t.Fatal(err)
	}
	if report.Status != "blocked" || len(report.Configurations) != 2 {
		t.Fatalf("unexpected blocked result: %+v", report)
	}
	for _, item := range report.Configurations {
		if item.Status != "not_run" {
			t.Fatalf("unexpected configuration outcome: %+v", item)
		}
	}
	for _, item := range report.Commands {
		if strings.Contains(item.Label, "missing-unit") || strings.Contains(item.Label, "musttail") {
			t.Fatalf("unavailable tool produced native evidence: %+v", item)
		}
	}
}

func testCapture(t *testing.T) *capture {
	t.Helper()
	root, err := filepath.Abs("../..")
	if err != nil {
		t.Fatal(err)
	}
	c, err := newCapture(root, t.TempDir(), "macosx")
	if err != nil {
		t.Fatal(err)
	}
	return c
}

func TestExpectedRejectionRequiresNormalExitAndRetainsStreams(t *testing.T) {
	c := testCapture(t)
	_, err := c.run("expected", helper(t, "expected-rejection"), `undefined symbol.*build1_direct_b`)
	row := c.report.Commands[0]
	if err != nil || !row.Passed || row.State != "passed" || row.ReturnCode == nil || *row.ReturnCode != 1 || !row.Owner.Retired {
		t.Fatalf("expected normal rejection: %+v, %v", row, err)
	}
	if row.Stderr.Size == 0 || row.Stdout.Size != 0 || row.Executable.SHA256 == "" {
		t.Fatalf("missing exact process observations: %+v", row)
	}
}

func TestTimeoutAndMissingToolCannotPassNegativeControl(t *testing.T) {
	for _, scenario := range []string{"timeout", "missing-tool"} {
		t.Run(scenario, func(t *testing.T) {
			c := testCapture(t)
			c.timeout = 40 * time.Millisecond
			argv := helper(t, "linger")
			if scenario == "missing-tool" {
				argv = []string{filepath.Join(c.output, "absent-tool")}
			}
			_, err := c.run(scenario, argv, `undefined symbol.*build1_direct_b`)
			row := c.report.Commands[0]
			if err == nil || row.Passed || row.State != "failed" || row.Stdout.SHA256 == "" || row.Stderr.SHA256 == "" {
				t.Fatalf("unqualified outcome became successful or lost evidence: %+v, %v", row, err)
			}
			if scenario == "timeout" && !row.TimedOut {
				t.Fatal("timeout missing")
			}
			if scenario == "missing-tool" && (row.ReturnCode != nil || row.Owner.PID != 0) {
				t.Fatal("launch error masqueraded as exit")
			}
		})
	}
}

func TestInputsAreBoundBeforeAndAfterConsumer(t *testing.T) {
	for _, timing := range []string{"before", "during"} {
		t.Run(timing, func(t *testing.T) {
			c := testCapture(t)
			input := c.input("support.ll")
			argv := helper(t, "positive")
			if timing == "before" {
				if err := os.Chmod(input, 0o600); err != nil {
					t.Fatal(err)
				}
				if err := os.WriteFile(input, []byte("different bytes"), 0o600); err != nil {
					t.Fatal(err)
				}
			} else {
				if err := os.Chmod(input, 0o600); err != nil {
					t.Fatal(err)
				}
				argv = helper(t, "write-file", input)
			}
			_, err := c.runBound("consume", argv, "", []string{input}, nil)
			if err == nil || c.report.Commands[0].Passed {
				t.Fatal("changed input accepted")
			}
			if c.report.Commands[0].Stdout.SHA256 == "" {
				t.Fatal("failed input binding lost process evidence")
			}
		})
	}
}

func TestGeneratedArtifactIsBoundAcrossConsumers(t *testing.T) {
	c := testCapture(t)
	output := filepath.Join(c.output, "generated")
	if _, err := c.runBound("produce", helper(t, "write-file", output), "", nil, []string{output}); err != nil {
		t.Fatal(err)
	}
	if _, err := c.runBound("consume", helper(t, "positive"), "", []string{output}, nil); err != nil {
		t.Fatal(err)
	}
	if c.report.Commands[0].Outputs[0] != c.report.Commands[1].Inputs[0] {
		t.Fatal("producer/consumer identities differ")
	}
	if err := os.WriteFile(output, []byte("changed after production"), 0o600); err != nil {
		t.Fatal(err)
	}
	if _, err := c.runBound("stale", helper(t, "positive"), "", []string{output}, nil); err == nil {
		t.Fatal("stale generated artifact accepted")
	}
	if err := c.finish(); err == nil {
		t.Fatal("retained changed artifact accepted")
	}
}

func TestExpectedInventorySurvivesEarlyInputFailure(t *testing.T) {
	root, output := t.TempDir(), t.TempDir()
	c, err := newCapture(root, output, "macosx")
	if err == nil || c == nil {
		t.Fatal("expected missing source input failure")
	}
	data, err := os.ReadFile(filepath.Join(output, "receipt.json"))
	if err != nil {
		t.Fatal(err)
	}
	var report receipt
	if err := json.Unmarshal(data, &report); err != nil {
		t.Fatal(err)
	}
	if len(report.Experiments) != 8 || len(report.Configurations) != 2 {
		t.Fatal("inventory was not retained before acquisition")
	}
	for _, row := range report.Experiments {
		if row.Status != "not_run" {
			t.Fatalf("unexpected attempted experiment: %+v", row)
		}
	}
}

func TestFailFastPreservesO2AndNegativeInventory(t *testing.T) {
	c := testCapture(t)
	if err := c.experiment("preconditions", func() error { return nil }); err != nil {
		t.Fatal(err)
	}
	err := c.experiment("O0-positive", func() error {
		_, err := c.run("O0-test-failure", helper(t, "wrong-failure"), "")
		return err
	})
	if err == nil {
		t.Fatal("expected O0 failure")
	}
	c.report.Error = err.Error()
	if err := c.finish(); err != nil {
		t.Fatal(err)
	}
	if c.report.Status != "failed" || c.report.Configurations[0].Status != "failed" || c.report.Configurations[1].Status != "not_run" {
		t.Fatalf("bad failure accounting: %+v", c.report.Configurations)
	}
	for _, row := range c.report.Experiments[2:] {
		if row.Status != "not_run" || len(row.Reasons) == 0 {
			t.Fatalf("remaining inventory disappeared: %+v", row)
		}
	}
}

func TestInterruptedCommandCannotCompleteCapture(t *testing.T) {
	c := testCapture(t)
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	c.ctx = ctx
	go func() { time.Sleep(40 * time.Millisecond); cancel() }()
	err := c.experiment("O0-positive", func() error {
		_, err := c.run("interrupt", helper(t, "linger"), "")
		return err
	})
	if err == nil {
		t.Fatal("expected interruption")
	}
	c.report.Error = err.Error()
	if err := c.finish(); err != nil {
		t.Fatal(err)
	}
	if c.report.Status != "interrupted" || c.report.Commands[0].State != "interrupted" || c.report.Configurations[0].Status != "interrupted" {
		t.Fatal("interruption lost")
	}
	if c.report.Commands[0].Passed || c.report.Configurations[1].Status != "not_run" {
		t.Fatal("interruption falsely completed inventory")
	}
}

func TestPositiveOnlyCannotCompleteRequiredInventory(t *testing.T) {
	c := testCapture(t)
	if err := c.experiment("O0-positive", func() error { return nil }); err != nil {
		t.Fatal(err)
	}
	if err := c.finish(); err != nil {
		t.Fatal(err)
	}
	if c.report.Status == "passed" || c.report.Configurations[0].Status == "passed" {
		t.Fatal("missing negatives falsely qualified")
	}
}

func TestDuplicateExperimentCannotReplaceFailure(t *testing.T) {
	c := testCapture(t)
	if err := c.experiment("O0-positive", func() error { return errors.New("initial failure") }); err == nil {
		t.Fatal("expected failure")
	}
	if err := c.experiment("O0-positive", func() error { return nil }); err == nil {
		t.Fatal("duplicate attempt overwrote historical failure")
	}
	if c.report.Experiments[1].Status != "failed" {
		t.Fatal("failure was replaced")
	}
}

func containsStep(row command, op string) bool {
	for _, s := range row.Owner.Steps {
		if s.Operation == op {
			return true
		}
	}
	return false
}

// Confirm the old ordering without invoking its group cleanup or signaling
// any numeric identity. The child is gone from this parent's wait set.
func TestRunReleasesWaitAuthority(t *testing.T) {
	child := exec.Command("/bin/sh", "-c", "exit 0")
	child.SysProcAttr = &syscall.SysProcAttr{Setsid: true}
	if err := child.Run(); err != nil {
		t.Fatal(err)
	}
	if _, err := nativeOps().Exit(child.ProcessState.Pid()); !errors.Is(err, syscall.ECHILD) {
		t.Fatalf("expected consumed status: %v", err)
	}
}
