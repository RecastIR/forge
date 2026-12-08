//go:build darwin || linux

package main

import (
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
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
		case "positive":
			fmt.Print("observed\n")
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
		case "descendant":
			child := exec.Command(os.Args[0], "-test.run=^TestCommandHelper$", "--", "--probe-helper", "linger")
			child.Stdout, child.Stderr = os.Stdout, os.Stderr
			if err := child.Start(); err != nil {
				panic(err)
			}
			fmt.Fprint(os.Stderr, "undefined symbol build1_direct_b")
			os.Exit(1)
		case "linger":
			time.Sleep(30 * time.Second)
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
	_, err = c.run("descendant", helper(t, "descendant"), `undefined symbol.*build1_direct_b`)
	row := c.report.Commands[0]
	if row.Cleanup.ProcessGroup > 0 {
		t.Cleanup(func() { _ = syscall.Kill(-row.Cleanup.ProcessGroup, syscall.SIGKILL) })
	}
	if err == nil || row.Passed || row.Cleanup.Presence != "present" || !row.Cleanup.StopRequested {
		t.Fatalf("remaining descendant was not retained as failed infrastructure: %+v", row)
	}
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
	for _, scenario := range []string{"wrong-failure", "false-success", "signal"} {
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
