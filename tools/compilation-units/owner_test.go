//go:build darwin || linux

package main

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"os/signal"
	"path/filepath"
	"runtime"
	"slices"
	"strings"
	"syscall"
	"testing"
	"time"
)

func logOwnership(t *testing.T, row command) {
	t.Helper()
	raw, err := json.Marshal(row.Owner)
	if err != nil {
		t.Fatal(err)
	}
	t.Logf("trace %s primary=%v streams=%s passed=%t %s", row.Label, row.Owner.Primary, row.Streams, row.Passed, raw)
}

func checkFailure(t *testing.T, c *capture, err error) command {
	t.Helper()
	row := c.report.Commands[0]
	logOwnership(t, row)
	if err == nil || row.Passed || row.ValidationError == "" {
		t.Fatalf("accepted failure: %+v", row)
	}
	if _, err := replayOwnership(row); err != nil {
		t.Fatal(err)
	}
	return row
}

func TestOwnerConstruction(t *testing.T) {
	for _, phase := range []string{"before", "after", "launch", "cancel"} {
		t.Run(phase, func(t *testing.T) {
			c := testCapture(t)
			args := helper(t, "positive")
			switch phase {
			case "before":
				c.ops.OpenInput = func() (*os.File, error) { return nil, syscall.EMFILE }
			case "after":
				c.ops.CloseInput = func(f *os.File) error { return errors.Join(f.Close(), syscall.EIO) }
			case "launch":
				path := filepath.Join(c.output, "invalid-format")
				if err := os.WriteFile(path, []byte("invalid executable"), 0700); err != nil {
					t.Fatal(err)
				}
				args = []string{path}
			case "cancel":
				ctx, cancel := context.WithCancel(c.ctx)
				cancel()
				c.ctx = ctx
			}
			_, err := c.run("construct", args, "")
			row := checkFailure(t, c, err)
			want := map[string]string{"before": "owner_failure", "after": "owner_failure", "launch": "launch_failure", "cancel": "cancelled"}[phase]
			if row.Owner.Primary != want || (phase == "after") != containsStep(row, "reap") || row.ReturnCode != nil {
				t.Fatal("incorrect acquisition rollback")
			}
		})
	}
}

func TestOwnerRendezvous(t *testing.T) {
	for _, when := range []string{"acquired", "partial", "natural", "deadline", "retiring", "absence", "interrupted-syscalls"} {
		t.Run(when, func(t *testing.T) {
			c := testCapture(t)
			ctx, cancel := context.WithCancel(c.ctx)
			defer cancel()
			c.ctx = ctx
			args := helper(t, "positive")
			marker := filepath.Join(t.TempDir(), "writer")
			if when == "acquired" || when == "partial" || when == "retiring" || when == "deadline" {
				args = helper(t, "partial", marker)
			}
			if when == "deadline" {
				c.timeout = 200 * time.Millisecond
			}
			first := true
			stopCount := 0
			c.ops.Exit = func(pid int) (*termination, error) {
				if first {
					first = false
					switch when {
					case "acquired":
						cancel()
					case "interrupted-syscalls":
						return nil, syscall.EINTR
					case "partial", "retiring":
						for until := time.Now().Add(2 * time.Second); ; {
							if _, err := os.Stat(marker); err == nil {
								break
							}
							if time.Now().After(until) {
								t.Error("missing writer rendezvous")
								break
							}
							time.Sleep(time.Millisecond)
						}
						cancel()
					}
				}
				x, err := nativeOps().Exit(pid)
				if x != nil && when == "natural" {
					cancel()
				}
				return x, err
			}
			native := nativeOps()
			c.ops.Stop = func(pid int) error {
				stopCount++
				if when == "retiring" {
					cancel()
					cancel()
				}
				return native.Stop(pid)
			}
			c.ops.Absence = func(pid int) error {
				if when == "absence" {
					cancel()
					cancel()
				}
				return native.Absence(pid)
			}
			if when == "interrupted-syscalls" {
				firstWait := true
				c.ops.Reap = func(pid int) (*termination, error) {
					if firstWait {
						firstWait = false
						return nil, syscall.EINTR
					}
					return native.Reap(pid)
				}
				interrupted := true
				c.ops.Members = func(pid int, until time.Time) ([]int, error) {
					if interrupted {
						interrupted = false
						return nil, syscall.EINTR
					}
					return native.Members(pid, until)
				}
			}
			_, err := c.run("interrupt", args, "")
			row := c.report.Commands[0]
			if when == "interrupted-syscalls" {
				if err != nil || !row.Passed {
					t.Fatal(err)
				}
				return
			}
			checkFailure(t, c, err)
			if !row.Owner.Retired || !containsStep(row, "absent") || row.Streams != "retained" {
				t.Fatal("valid settlement missing")
			}
			if when == "natural" || when == "absence" {
				if row.ReturnCode == nil || *row.ReturnCode != 0 || !row.Owner.Cancelled || stopCount != 0 {
					t.Fatal("natural exit was replaced")
				}
			} else {
				if stopCount != 1 || row.ReturnCode != nil || row.TimedOut != (when == "deadline") || row.Owner.Cancelled == (when == "deadline") {
					t.Fatal("incorrect stop authority or attribution")
				}
				if when == "partial" || when == "retiring" {
					for name, want := range map[string]string{"stdout": "before interruption\n", "stderr": "retained diagnostic\n"} {
						data, err := os.ReadFile(filepath.Join(c.output, "interrupt."+name))
						if err != nil || string(data) != want {
							t.Fatalf("partial stream lost: %s %v", data, err)
						}
					}
				}
			}
		})
	}
}

func TestOwnerUnconfirmed(t *testing.T) {
	for _, failure := range []string{"members", "observer", "settle", "denied", "present", "absence", "replacement", "negative", "lost"} {
		t.Run(failure, func(t *testing.T) {
			c := testCapture(t)
			args := helper(t, "positive")
			expectation := ""
			if failure == "negative" {
				args = helper(t, "expected-rejection")
				expectation = `undefined symbol.*build1_direct_b`
			}
			calls, requests := 0, 0
			c.ops.Stop = func(int) error { requests++; return syscall.EPERM }
			c.ops.Members = func(pid int, until time.Time) ([]int, error) {
				calls++
				switch failure {
				case "members":
					return nil, syscall.EPERM
				case "settle":
					if calls > 1 {
						return nil, syscall.EIO
					}
				case "denied":
					if calls <= 2 {
						return []int{pid, pid + 1}, nil
					}
				}
				return nativeOps().Members(pid, until)
			}
			if failure == "observer" || failure == "lost" {
				first := true
				c.ops.Exit = func(pid int) (*termination, error) {
					x, err := nativeOps().Exit(pid)
					if first && x != nil {
						first = false
						if failure == "lost" {
							// Consume this owned child once at the test boundary.
							// The production owner must detect ECHILD and stop.
							if x, err := nativeOps().Reap(pid); err != nil || x == nil {
								t.Error(err)
							}
							return nativeOps().Exit(pid)
						}
						return nil, syscall.EIO
					}
					return x, err
				}
			}
			c.ops.Absence = func(pid int) error {
				switch failure {
				case "absence", "negative":
					return syscall.EPERM
				case "present":
					return nil
				case "replacement":
					path := filepath.Join(c.output, "failure.stdout")
					if err := os.Rename(path, path+".original"); err != nil {
						t.Error(err)
					}
					if err := os.WriteFile(path, []byte("observed\n"), 0600); err != nil {
						t.Error(err)
					}
				}
				return nativeOps().Absence(pid)
			}
			started := time.Now()
			_, err := c.run("failure", args, expectation)
			row := checkFailure(t, c, err)
			if elapsed := time.Since(started); elapsed > 4*time.Second {
				t.Fatal("unbounded cleanup", elapsed)
			}
			if (requests == 1) != (failure == "denied") || requests > 1 {
				t.Fatal("speculative or repeated termination")
			}
			if failure == "lost" && (containsStep(row, "reap") || containsStep(row, "absent")) {
				t.Fatal("identity reused after ownership loss")
			}
			if failure != "observer" && failure != "lost" {
				want := 0
				if failure == "negative" {
					want = 1
				}
				if row.ReturnCode == nil || *row.ReturnCode != want {
					t.Fatal("primary exit replaced")
				}
			}
			if row.Owner.Retired != (failure == "replacement") || row.Streams != "partial" || row.Stdout.SHA256 != "" || row.Stderr.SHA256 != "" {
				t.Fatal("unconfirmed evidence was finalized")
			}
			if _, err := c.run("another", helper(t, "positive"), ""); err == nil || len(c.report.Commands) != 1 {
				t.Fatal("reused uncertain capture")
			}
			if err := c.finish(); err == nil || len(c.report.RetainedFiles) != 0 {
				t.Fatal("unstable evidence published")
			}
		})
	}
}

func descriptorCount(t *testing.T) int {
	t.Helper()
	dir := "/dev/fd"
	if runtime.GOOS == "linux" {
		dir = "/proc/self/fd"
	}
	entries, err := os.ReadDir(dir)
	if err != nil {
		t.Fatal(err)
	}
	return len(entries)
}

func TestOwnerResources(t *testing.T) {
	c := testCapture(t)
	if _, err := c.run("warmup", helper(t, "positive"), ""); err != nil {
		t.Fatal(err)
	}
	before, workers := descriptorCount(t), runtime.NumGoroutine()
	for i := 0; i < 12; i++ {
		if _, err := c.run(fmt.Sprintf("resource-%d", i), helper(t, "positive"), ""); err != nil {
			t.Fatal(err)
		}
	}
	after, remaining := descriptorCount(t), runtime.NumGoroutine()
	t.Logf("12 repetitions descriptors %d -> %d goroutines %d -> %d", before, after, workers, remaining)
	if after != before || remaining > workers {
		t.Fatal("resources retained across commands")
	}
}

// Count actual boundary calls independently of the producer trace. All
// destructive requests are intercepted, and only the first real wait is
// forwarded. Even a broken overlay therefore cannot target a released PID.
func TestInstrumentedRetirement(t *testing.T) {
	for _, mode := range []string{"ordinary", "cancel", "cleanup-failure", "negative"} {
		t.Run(mode, func(t *testing.T) {
			c := testCapture(t)
			ctx, cancel := context.WithCancel(c.ctx)
			defer cancel()
			c.ctx = ctx
			var events []string
			reaped := false
			c.ops.Exit = func(pid int) (*termination, error) {
				if reaped {
					return nil, syscall.ECHILD
				}
				x, err := nativeOps().Exit(pid)
				if x != nil {
					events = append(events, "exit")
					if mode == "cancel" {
						cancel()
					}
				}
				return x, err
			}
			c.ops.Members = func(pid int, until time.Time) ([]int, error) {
				events = append(events, "members")
				if reaped {
					return nil, syscall.ECHILD
				}
				return nativeOps().Members(pid, until)
			}
			c.ops.Stop = func(int) error {
				events = append(events, "destructive-intent")
				return syscall.EPERM
			}
			c.ops.Reap = func(pid int) (*termination, error) {
				events = append(events, "wait")
				if reaped {
					return nil, syscall.ECHILD
				}
				x, err := nativeOps().Reap(pid)
				reaped = x != nil
				return x, err
			}
			c.ops.Absence = func(pid int) error {
				events = append(events, "probe")
				if mode == "cleanup-failure" || mode == "negative" {
					return syscall.EPERM
				}
				return nativeOps().Absence(pid)
			}
			scenario, expectation := "positive", ""
			if mode == "negative" {
				scenario = "expected-rejection"
				expectation = `undefined symbol.*build1_direct_b`
			}
			_, err := c.run("instrument", helper(t, scenario), expectation)
			row := c.report.Commands[0]
			t.Logf("boundary=%s events=%s retired=%t streams=%s accepted=%t", mode, strings.Join(events, ","), row.Owner.Retired, row.Streams, row.Passed)
			want := []string{"exit", "members", "exit", "members", "wait", "probe"}
			if !slices.Equal(events, want) {
				t.Fatal("boundary ordering mismatch")
			}
			if mode == "ordinary" && err != nil || mode != "ordinary" && err == nil {
				t.Fatal("invalid command acceptance")
			}
			if mode == "cleanup-failure" {
				if row.ReturnCode == nil || *row.ReturnCode != 0 {
					t.Fatal("primary lost")
				}
				if row.Stdout.SHA256 != "" || row.Streams != "partial" {
					t.Fatal("unstable identity")
				}
			}
			if mode == "negative" && (row.Passed || row.ReturnCode == nil || *row.ReturnCode != 1) {
				t.Fatal("failed negative falsely qualified")
			}
		})
	}
}

func TestOwnerRepeatedRetirementAndFiles(t *testing.T) {
	dir := t.TempDir()
	sentinel, err := os.CreateTemp(dir, "owned")
	if err != nil {
		t.Fatal(err)
	}
	defer sentinel.Close()
	args := helper(t, "descriptor", sentinel.Name())
	row := command{Argv: args, Executable: toolIdentity{Path: args[0]}, Directory: dir}
	owner := processOwner{ops: nativeOps(), row: &row}
	waits := 0
	owner.ops.Reap = func(pid int) (*termination, error) {
		waits++
		return nativeOps().Reap(pid)
	}
	owner.ops.Stop = func(int) error { t.Error("unnecessary destructive request"); return syscall.EPERM }
	out, err := os.CreateTemp(dir, "stdout")
	if err != nil {
		t.Fatal(err)
	}
	diagnostic, err := os.CreateTemp(dir, "stderr")
	if err != nil {
		out.Close()
		t.Fatal(err)
	}
	err = owner.run(context.Background(), 5*time.Second, out, diagnostic)
	if err := errors.Join(err, out.Close(), diagnostic.Close()); err != nil {
		t.Fatal(err)
	}
	n := len(row.Owner.Steps)
	for range 3 {
		if err := owner.owner.Close(); err != nil {
			t.Fatal(err)
		}
	}
	if waits != 1 || n != len(row.Owner.Steps) || row.ReturnCode == nil || *row.ReturnCode != 0 {
		t.Fatal("repeated wait, inherited owner descriptor or changed retirement")
	}
	for name, want := range map[string]string{out.Name(): "exact out\n", diagnostic.Name(): "exact err\n"} {
		data, err := os.ReadFile(name)
		if err != nil || string(data) != want {
			t.Fatalf("stream: %q, %v", data, err)
		}
	}
}

func TestOwnerBoundaryChanges(t *testing.T) {
	for _, mode := range []string{"late-member", "never-settles", "deadline-observation", "late-cancel"} {
		t.Run(mode, func(t *testing.T) {
			c := testCapture(t)
			ctx, cancel := context.WithCancel(c.ctx)
			defer cancel()
			c.ctx = ctx
			calls := 0
			c.ops.Members = func(pid int, until time.Time) ([]int, error) {
				calls++
				if mode == "late-member" && calls == 2 || mode == "never-settles" && calls >= 2 {
					return []int{pid, pid + 1}, nil
				}
				return nativeOps().Members(pid, until)
			}
			if mode == "deadline-observation" {
				c.timeout = 100 * time.Millisecond
				c.ops.Exit = func(pid int) (*termination, error) {
					if calls == 0 {
						awaitObservation(t, pid, termination{})
						time.Sleep(c.timeout)
					}
					return nativeOps().Exit(pid)
				}
			}
			start := time.Now()
			_, err := c.run("race", []string{"/bin/sh", "-c", "exit 0"}, "")
			if mode == "late-cancel" {
				if err != nil {
					t.Fatal(err)
				}
				cancel()
				if err := c.finish(); err != nil || c.report.Status != "interrupted" {
					t.Fatal("late cancellation lost", err)
				}
				return
			}
			row := checkFailure(t, c, err)
			if row.ReturnCode == nil || *row.ReturnCode != 0 || row.TimedOut != (mode == "deadline-observation") {
				t.Fatal("lost original command outcome")
			}
			if row.Owner.Retired != (mode != "never-settles") || !containsStep(row, "reap") || containsStep(row, "kill") {
				t.Fatal("invalid settlement")
			}
			if mode == "never-settles" && time.Since(start) > 3*time.Second {
				t.Fatal("cleanup was not bounded")
			}
		})
	}
}

func TestInterruptedPublication(t *testing.T) {
	c := testCapture(t)
	if err := c.beginExperiment("preconditions"); err != nil {
		t.Fatal(err)
	}
	c.ops.Absence = func(pid int) error {
		// Simulate a publication fault after launch. The last atomic
		// snapshot must still declare an incomplete command.
		if err := os.Mkdir(filepath.Join(c.output, "receipt.json.tmp"), 0700); err != nil {
			t.Fatal(err)
		}
		return nativeOps().Absence(pid)
	}
	if _, err := c.run("repository-revision", []string{"git", "rev-parse", "HEAD"}, ""); err == nil {
		t.Fatal("ignored publication failure")
	}
	result, err := verifyCapture(c.root, c.output)
	if err != nil || result.Status != "running" || result.NativeQualified {
		t.Fatalf("lost incomplete receipt: %+v %v", result, err)
	}
	if _, err := c.run("retry", helper(t, "positive"), ""); err == nil {
		t.Fatal("retried after failed publication")
	}
}

func TestOwnerSignalCancellation(t *testing.T) {
	c := testCapture(t)
	ctx, stop := commandContext()
	defer stop()
	c.ctx = ctx
	delivered := make(chan os.Signal, 2)
	signal.Notify(delivered, syscall.SIGINT, syscall.SIGTERM)
	defer signal.Stop(delivered)
	send := func(sig syscall.Signal) {
		if err := syscall.Kill(os.Getpid(), sig); err != nil {
			t.Error(err)
			return
		}
		select {
		case got := <-delivered:
			if got != sig {
				t.Errorf("unexpected signal %v", got)
			}
		case <-time.After(time.Second):
			t.Errorf("undelivered %v", sig)
		}
	}
	first := true
	c.ops.Exit = func(pid int) (*termination, error) {
		if first {
			first = false
			send(syscall.SIGINT)
			select {
			case <-ctx.Done():
			case <-time.After(time.Second):
				t.Error("context failed to stop")
			}
		}
		return nativeOps().Exit(pid)
	}
	native := nativeOps()
	c.ops.Stop = func(pid int) error {
		send(syscall.SIGTERM)
		return native.Stop(pid)
	}
	_, err := c.run("signals", helper(t, "linger"), "")
	row := checkFailure(t, c, err)
	if row.Owner.Primary != "cancelled" || !row.Owner.Retired || !containsStep(row, "kill") || row.State != "interrupted" {
		t.Fatal("stop bypassed command owner")
	}
}

// Live-only rendezvous used by the delayed primary sample control.
func awaitObservation(t *testing.T, pid int, want termination) {
	t.Helper()
	for until := time.Now().Add(3 * time.Second); time.Now().Before(until); {
		got, err := nativeOps().Exit(pid)
		if errors.Is(err, syscall.EINTR) || (err == nil && got == nil) {
			time.Sleep(time.Millisecond)
			continue
		}
		if err != nil || got == nil || *got != want {
			t.Fatalf("observeExit(%d): got %+v, %v, want %+v", pid, got, err, want)
		}
		again, err := nativeOps().Exit(pid)
		if err != nil || again == nil || *again != want {
			t.Fatalf("status was not reserved: %+v, %v", again, err)
		}
		return
	}
	t.Fatal("missing exit observation")
}
