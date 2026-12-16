//go:build darwin || linux

package main

import (
	"context"
	"fmt"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"syscall"
	"testing"
	"time"
)

// Only the status and membership samples are scripted. The fixture always
// consumes exactly one real, harmless child's wait status and checks absence.
// No synthetic group or status can authorize an actual signal.
type terminalCase struct {
	name, primary string
	samples       []*termination
	wait          *termination
	extra         []int // one-based membership calls with a second witness
	conflicts     string
	stop, retired bool
}

func TestTerminalOwner(t *testing.T) {
	zero, seven := &termination{}, &termination{Code: 7}
	killed := &termination{Code: -1, Signal: 9}
	other := &termination{Code: -1, Signal: 15}
	for _, tc := range []terminalCase{
		{name: "C01-natural", primary: "exited", samples: []*termination{zero, zero}, wait: zero, retired: true},
		{name: "C02-timeout", primary: "timeout", samples: []*termination{nil, zero, zero}, wait: zero, retired: true},
		{name: "C03-cancel", primary: "cancelled", samples: []*termination{nil, nil, zero, zero}, wait: zero, retired: true},
		{name: "C04-authority-settle", primary: "timeout", samples: []*termination{nil, zero, seven}, wait: seven, conflicts: "settle=changed,reap=changed"},
		{name: "C05-authority-wait", primary: "cancelled", samples: []*termination{nil, nil, zero, zero}, wait: seven, conflicts: "reap=changed"},
		{name: "C06-settle-wait", primary: "timeout", samples: []*termination{nil, nil, zero}, wait: seven, stop: true, conflicts: "reap=changed"},
		{name: "C07-authority", primary: "exited", samples: []*termination{zero, seven, zero}, wait: zero, extra: []int{1}, conflicts: "authority=changed"},
		{name: "C07-settle", primary: "exited", samples: []*termination{zero, seven}, wait: zero, conflicts: "settle=changed"},
		{name: "C08-signal", primary: "exited", samples: []*termination{zero, killed}, wait: zero, conflicts: "settle=changed"},
		{name: "C08-two-signals", primary: "signaled", samples: []*termination{killed, other}, wait: killed, conflicts: "settle=changed"},
		{name: "C09-gone", primary: "timeout", samples: []*termination{nil, zero, nil}, wait: zero, conflicts: "settle=disappeared"},
		{name: "C09-authority", primary: "exited", samples: []*termination{zero, nil, zero}, wait: zero, extra: []int{1}, conflicts: "authority=disappeared"},
		{name: "C10-intermediate", primary: "timeout", samples: []*termination{nil, nil, zero, zero, seven}, wait: seven, extra: []int{2, 3}, stop: true, conflicts: "settle=changed,reap=changed"},
		{name: "C10-gone", primary: "timeout", samples: []*termination{nil, nil, zero, nil}, wait: zero, extra: []int{2}, stop: true, conflicts: "settle=disappeared"},
		{name: "C10-compressed", primary: "timeout", samples: []*termination{nil, nil, killed, killed, killed, killed}, wait: killed, extra: []int{2, 3, 4}, stop: true, retired: true},
		{name: "C11-latched", primary: "timeout", samples: []*termination{nil, zero, seven}, wait: zero, conflicts: "settle=changed"},
		{name: "C12-absent", primary: "timeout", samples: []*termination{nil, nil, zero}, wait: seven, stop: true, conflicts: "reap=changed"},
		{name: "C14-stream", primary: "exited", samples: []*termination{zero, seven}, wait: zero, conflicts: "settle=changed"},
		{name: "C15-negative", primary: "exited", samples: []*termination{{Code: 1}, zero}, wait: &termination{Code: 1}, conflicts: "settle=changed"},
		{name: "C16-observer", primary: "observation_failure", samples: []*termination{nil, zero}, wait: seven, conflicts: "reap=changed"},
		{name: "C17-build", primary: "exited", samples: []*termination{zero, zero}, wait: seven, conflicts: "reap=changed"},
	} {
		t.Run(tc.name, func(t *testing.T) {
			c := testCapture(t)
			ctx, cancel := context.WithCancel(c.ctx)
			defer cancel()
			c.ctx = ctx
			if tc.primary == "timeout" {
				c.timeout = 0
			}
			calls, members, stops, waits, probes := 0, 0, 0, 0, 0
			// Deliberately reuse the observer's storage across samples.
			var scratch termination
			c.ops.Exit = func(int) (*termination, error) {
				calls++
				if calls > len(tc.samples) {
					return nil, syscall.EIO
				}
				// The first pending poll triggers cancellation. The owner
				// makes its final primary sample on the next iteration.
				if calls == 1 && tc.primary == "cancelled" {
					cancel()
				}
				if calls == 1 && tc.primary == "observation_failure" {
					return nil, syscall.EIO
				}
				x := tc.samples[calls-1]
				if x == nil {
					return nil, nil
				}
				scratch = *x
				return &scratch, nil
			}
			c.ops.Members = func(pid int, _ time.Time) ([]int, error) {
				members++
				if slices.Contains(tc.extra, members) {
					return []int{pid, pid + 1}, nil
				}
				return []int{pid}, nil
			}
			c.ops.Stop = func(int) error { stops++; return nil }
			c.ops.Reap = func(pid int) (*termination, error) {
				if waits != 0 {
					return nil, syscall.ECHILD
				}
				actual, err := nativeOps().Reap(pid)
				if actual == nil || err != nil {
					return actual, err
				}
				waits++
				if (tc.name == "C15-negative" && actual.Code != 1) || (tc.name != "C15-negative" && actual.Code != 0) {
					t.Errorf("unexpected fixture status %v", actual)
				}
				scratch = *tc.wait
				return &scratch, nil
			}
			c.ops.Absence = func(pid int) error { probes++; return nativeOps().Absence(pid) }
			label, args, rejection := "sample", helper(t, "positive"), ""
			if tc.name == "C15-negative" {
				args, rejection = helper(t, "expected-rejection"), "undefined symbol.*build1_direct_b"
			}
			if tc.name == "C17-build" {
				label = "build-runner"
			}
			_, err := c.run(label, args, rejection)
			row := c.report.Commands[0]
			var conflicts []string
			for _, s := range row.Owner.Steps {
				if s.Conflict != "" {
					conflicts = append(conflicts, s.Operation+"="+string(s.Conflict))
					if s.Lost || s.Error == "" {
						t.Error("conflict conflated with lost authority or missing error")
					}
				}
			}
			got := strings.Join(conflicts, ",")
			t.Logf("terminal-boundary=%s samples=%d stops=%d waits=%d probes=%d conflicts=%s retired=%t streams=%s", tc.name, calls, stops, waits, probes, got, row.Owner.Retired, row.Streams)
			logOwnership(t, row)
			if calls != len(tc.samples) || waits != 1 || probes != 1 || stops > 1 || (stops == 1) != tc.stop {
				t.Fatalf("incorrect terminal boundary calls")
			}
			if strings.HasPrefix(tc.name, "C10-") {
				polls := 0
				for _, step := range row.Owner.Steps {
					if step.Operation == "settlement_poll" {
						polls++
						if step.Exit == nil || *step.Exit != *tc.samples[2] {
							t.Fatal("missing first settlement status")
						}
					}
				}
				if polls != 1 {
					t.Fatal("missing or repeated intermediate evidence")
				}
			}
			if got != tc.conflicts {
				t.Fatalf("terminal conflict evidence: got %q want %q", got, tc.conflicts)
			}
			if row.Owner.Retired != tc.retired {
				t.Fatal("retirement failure not latched")
			}
			if row.Owner.Primary != tc.primary || row.TimedOut != (tc.primary == "timeout") || row.Owner.Cancelled != (tc.primary == "cancelled") ||
				(row.ReturnCode == nil) != (tc.samples[0] == nil) || row.ReturnCode != nil && *row.ReturnCode != tc.samples[0].Code {
				t.Fatal("primary result changed")
			}
			if row.Passed != (tc.name == "C01-natural") || (err == nil) != row.Passed {
				t.Fatal("command acceptance changed")
			}
			if !tc.retired {
				if row.Streams != "partial" || row.Stdout.SHA256 != "" || row.Stderr.SHA256 != "" || len(row.Outputs) != 0 {
					t.Fatal("published contradictory streams")
				}
				for _, stream := range []artifact{row.Stdout, row.Stderr} {
					if _, err := os.Stat(filepath.Join(c.output, stream.Path)); err != nil {
						t.Fatal(err)
					}
				}
				if _, err := c.run("forbidden", args, ""); err == nil || len(c.report.Commands) != 1 {
					t.Fatal("reused capture")
				}
				if c.beginExperiment("preconditions") == nil || c.finish() == nil || len(c.report.RetainedFiles) != 0 {
					t.Fatal("published incomplete inventory or resumed experiments")
				}
			} else if row.Streams != "retained" {
				t.Fatal("lost stable stream identities")
			}
			if ok, err := replayOwnership(row); err != nil || ok != row.Passed {
				t.Fatalf("owner/replay mismatch %t %v", ok, err)
			}
		})
	}
}

func TestTerminalRepeatC13(t *testing.T) {
	args := helper(t, "positive")
	row := command{Argv: args, Directory: t.TempDir(), Executable: toolIdentity{Path: args[0]}}
	o := processOwner{ops: nativeOps(), row: &row}
	calls := 0
	o.ops.Exit = func(int) (*termination, error) { calls++; return &termination{Code: calls - 1}, nil }
	o.ops.Stop = func(int) error { t.Error("unexpected signal"); return syscall.EPERM }
	f, err := os.CreateTemp(row.Directory, "stream")
	if err != nil {
		t.Fatal(err)
	}
	initial := o.run(context.Background(), 5*time.Second, f, f)
	if err := f.Close(); err != nil {
		t.Fatal(err)
	}
	if initial == nil || row.Owner.Retired || !containsStep(row, "absent") {
		t.Fatal("expected a failed, discharged owner")
	}
	n := len(row.Owner.Steps)
	o.ops = processOps{} // any additional platform operation would panic
	for range 3 {
		if o.owner.Close() != initial || len(row.Owner.Steps) != n {
			t.Fatal("retirement was not idempotent")
		}
	}
}

// Hand-built records do not consult the owner. All expected errors are
// operation-local. In particular a late failure must not excuse an earlier
// unmarked mismatch, including one in a failed command.
func TestTerminalReplay(t *testing.T) {
	zero, seven := &termination{}, &termination{Code: 7}
	killed := &termination{Code: -1, Signal: 9}
	leader := []int{41}
	group := []int{41, 42}
	authority := observation{Operation: "authority", Exit: zero}
	recheck := observation{Operation: "recheck", Members: leader}
	pause := observation{Operation: "settlement_poll", Exit: zero}
	extra := observation{Operation: "additional", Members: group}
	settle := observation{Operation: "settle", Exit: zero, Members: leader}
	wait := observation{Operation: "reap", Exit: zero}
	stop := observation{Operation: "kill"}
	running := observation{Operation: "authority"}
	changed := func(op string, x *termination) observation {
		return observation{Operation: op, Exit: x, Conflict: "changed", Error: "terminal status changed"}
	}
	gone := observation{Operation: "settle", Conflict: "disappeared", Error: "terminal status disappeared"}
	failed := observation{Operation: "settle", Error: "input/output error"}
	membershipError := observation{Operation: "settle", Exit: zero, Error: "membership failed"}
	expired := observation{Operation: "settle", Exit: zero, Members: group, Error: "context deadline exceeded"}
	type record struct {
		id, primary      string
		steps            []observation
		reap             observation
		retired, invalid bool
	}
	for _, tc := range []record{
		{"C01", "exited", []observation{settle}, wait, true, false},
		{"C02", "timeout", []observation{authority, recheck, settle}, wait, true, false},
		{"C03", "cancelled", []observation{authority, recheck, settle}, wait, true, false},
		{"C04", "timeout", []observation{authority, recheck, changed("settle", seven)}, changed("reap", seven), false, false},
		{"C04-hidden", "timeout", []observation{authority, recheck, {Operation: "settle", Exit: seven, Members: leader}}, observation{Operation: "reap", Exit: seven}, true, true},
		{"C05", "timeout", []observation{authority, recheck, failed}, changed("reap", seven), false, false},
		{"C05-hidden", "cancelled", []observation{authority, recheck, failed}, observation{Operation: "reap", Exit: seven}, false, true},
		{"C06", "timeout", []observation{running, stop, settle}, changed("reap", seven), false, false},
		{"C06-hidden", "timeout", []observation{running, stop, settle}, observation{Operation: "reap", Exit: seven}, true, true},
		{"C07", "exited", []observation{changed("settle", seven)}, wait, false, false},
		{"C07-authority", "exited", []observation{changed("authority", seven), settle}, wait, false, false},
		{"C07-stop", "exited", []observation{changed("authority", seven), stop, settle}, wait, false, true},
		{"C08", "exited", []observation{changed("settle", killed)}, wait, false, false},
		{"C08-hidden", "timeout", []observation{{Operation: "authority", Exit: killed}, recheck, {Operation: "settle", Exit: &termination{Code: -1, Signal: 15}, Members: leader}}, observation{Operation: "reap", Exit: &termination{Code: -1, Signal: 15}}, true, true},
		{"C09", "cancelled", []observation{authority, recheck, gone}, wait, false, false},
		{"C09-hidden", "timeout", []observation{authority, recheck, {Operation: "settle", Error: gone.Error}}, wait, false, true},
		{"C09-unmarked", "exited", []observation{{Operation: "authority"}, stop, settle}, wait, true, true},
		{"C10", "timeout", []observation{running, stop, pause, extra, changed("settle", seven)}, wait, false, false},
		{"C10-gone", "timeout", []observation{running, stop, pause, extra, gone}, wait, false, false},
		{"C10-compressed", "timeout", []observation{running, stop, pause, extra, settle}, wait, true, false},
		{"C10-hidden", "timeout", []observation{running, stop, pause, extra, {Operation: "settle", Exit: seven, Members: leader}}, observation{Operation: "reap", Exit: seven}, true, true},
		{"C10-no-status", "timeout", []observation{running, stop, extra, settle}, wait, true, true},
		{"C10-no-members", "timeout", []observation{running, stop, pause, settle}, wait, true, true},
		{"C10-misplaced", "timeout", []observation{running, stop, extra, pause, settle}, wait, true, true},
		{"C10-empty", "timeout", []observation{running, stop, {Operation: "settlement_poll"}, extra, settle}, wait, true, true},
		{"C11", "timeout", []observation{authority, recheck, changed("settle", seven)}, wait, false, false},
		{"C11-false-confirmation", "timeout", []observation{authority, recheck, changed("settle", seven)}, wait, true, true},
		{"C12", "exited", []observation{settle}, changed("reap", seven), false, false},
		{"C13-duplicate", "exited", []observation{settle, wait}, wait, true, true},
		{"C16-observer", "observation_failure", []observation{membershipError}, changed("reap", seven), false, false},
		{"expired", "timeout", []observation{running, stop, pause, extra, expired}, wait, false, false},
		{"expired-missing-poll", "timeout", []observation{running, stop, expired}, wait, false, true},
		{"members-without-terminal", "timeout", []observation{running, stop, {Operation: "settle", Members: leader, Error: "input/output error"}}, wait, false, true},
		{"first-at-reap", "observation_failure", []observation{failed}, wait, false, false},
		{"conflict-as-lost", "timeout", []observation{authority, recheck, {Operation: "settle", Conflict: "changed", Error: "terminal status changed", Exit: seven, Lost: true}}, wait, false, true},
		{"spurious", "exited", []observation{changed("settle", zero)}, wait, false, true},
		{"spurious-diagnostic", "exited", []observation{{Operation: "settle", Error: "terminal status changed", Exit: zero}}, wait, false, true},
	} {
		t.Run(tc.id, func(t *testing.T) {
			row := command{Label: "fixture", TimedOut: tc.primary == "timeout", Owner: ownership{PID: 41, Primary: tc.primary, Cancelled: tc.primary == "cancelled", Retired: tc.retired, RetirementNS: 100}}
			obs := observation{Operation: "observe"}
			if tc.primary == "exited" {
				obs.Exit = zero
				code := 0
				row.ReturnCode = &code
			}
			if tc.primary == "observation_failure" {
				obs.Error = "input/output error"
			}
			members := leader
			if tc.primary == "exited" && tc.steps[0].Operation == "authority" {
				members = group
			}
			steps := []observation{{Operation: "acquire"}, obs, {Operation: "members", Members: members}}
			steps = append(steps, tc.steps...)
			row.Owner.Steps = append(steps, observation{Operation: "seal"}, tc.reap, observation{Operation: "absent"}, observation{Operation: "release"})
			eligible, err := replayOwnership(row)
			t.Logf("replay-boundary=%s eligible=%t error=%v", tc.id, eligible, err)
			if (err != nil) != tc.invalid || eligible != (tc.id == "C01") {
				t.Fatalf("terminal replay decision: %t %v", eligible, err)
			}
		})
	}
}

func TestTerminalCapture(t *testing.T) {
	c := testCapture(t)
	// This deliberately failed, unbound precondition is a receipt fixture.
	// Keep it independent of Git availability in the minimal Linux image.
	// Neither this PATH nor these bytes participate in producer preparation.
	bin := t.TempDir()
	script := []byte("#!/bin/sh\nprintf 'terminal fixture\\n'\n")
	if err := os.WriteFile(filepath.Join(bin, "git"), script, 0700); err != nil {
		t.Fatal(err)
	}
	t.Setenv("PATH", bin)

	calls := 0
	c.ops.Exit = func(int) (*termination, error) {
		calls++
		if calls == 1 {
			return &termination{}, nil
		}
		return &termination{Code: 7}, nil
	}
	c.ops.Stop = func(int) error { t.Error("unexpected stop"); return syscall.EPERM }
	err := c.experiment("preconditions", func() error {
		_, err := c.run("repository-revision", []string{"git", "rev-parse", "HEAD"}, "")
		return err
	})
	if err == nil || c.finish() == nil {
		t.Fatal("failed to retain contradiction")
	}
	row := &c.report.Commands[0]
	data, err := os.ReadFile(filepath.Join(c.output, row.Stdout.Path))
	if err != nil || string(data) != "terminal fixture\n" || row.Streams != "partial" || !containsStep(*row, "absent") {
		t.Fatalf("missing partial evidence: %q %v", data, err)
	}
	original := *row
	for _, id := range []string{"C16-honest", "C14-final", "C15-passed", "C15-concealed"} {
		t.Run(id, func(t *testing.T) {
			*row = original
			row.Owner.Steps = slices.Clone(original.Owner.Steps)
			switch id {
			case "C14-final":
				row.Streams = "retained"
				var err error
				row.Stdout, err = c.identify(filepath.Join(c.output, row.Stdout.Path))
				if err != nil {
					t.Fatal(err)
				}
				row.Stderr, err = c.identify(filepath.Join(c.output, row.Stderr.Path))
				if err != nil {
					t.Fatal(err)
				}
			case "C15-passed":
				row.Passed, row.State, row.ValidationError = true, "passed", ""
			case "C15-concealed":
				row.Owner.Steps[3].Conflict = ""
				row.Owner.Steps[3].Error = ""
			}
			if err := c.save(); err != nil {
				t.Fatal(err)
			}
			result, err := verifyCapture(c.root, c.output)
			if id == "C16-honest" {
				if err != nil || result.Status != "failed" || result.NativeQualified {
					t.Fatalf("honest failure lost: %+v, %v", result, err)
				}
			} else if err == nil {
				t.Fatal("invalid evidence accepted")
			}
			t.Logf("capture-boundary=%s qualified=%t error=%v", id, result.NativeQualified, err)
		})
	}
}

// Here no observation returns a terminal status until the real consuming
// wait. Pending and interrupted waits don't say the child disappeared.
func TestTerminalFirstAtWait(t *testing.T) {
	for _, fail := range []bool{true, false} {
		t.Run(fmt.Sprintf("observer-error-%t", fail), func(t *testing.T) {
			args := helper(t, "positive")
			row := command{Argv: args, Directory: t.TempDir(), Executable: toolIdentity{Path: args[0]}}
			o := processOwner{ops: nativeOps(), row: &row}
			o.ops.Stop = func(int) error { t.Error("unexpected signal"); return syscall.EPERM }
			if fail {
				o.ops.Exit = func(int) (*termination, error) { return nil, syscall.EIO }
			}
			calls := 0
			o.ops.Reap = func(pid int) (*termination, error) {
				calls++
				if calls == 1 {
					return nil, syscall.EINTR
				}
				if calls == 2 {
					return nil, nil
				}
				return nativeOps().Reap(pid)
			}
			f, err := os.CreateTemp(row.Directory, "streams")
			if err != nil {
				t.Fatal(err)
			}
			err = o.run(context.Background(), 5*time.Second, f, f)
			if closeErr := f.Close(); closeErr != nil {
				t.Fatal(closeErr)
			}
			if (err != nil) != fail || o.owner.First() == nil || *o.owner.First() != (termination{}) || (row.ReturnCode == nil) != fail || !containsStep(row, "absent") {
				t.Fatalf("lost wait evidence: %+v", row)
			}
			if ok, err := replayOwnership(row); err != nil || ok == fail {
				t.Fatalf("wait replay: %t %v", ok, err)
			}
		})
	}
}

// The membership query failed after a successful non-consuming sample.
// Its error must not discard that first status or excuse a different wait.
func TestTerminalMembershipError(t *testing.T) {
	c := testCapture(t)
	calls := 0
	c.ops.Exit = func(int) (*termination, error) {
		calls++
		if calls == 1 {
			return nil, syscall.EIO
		}
		return &termination{Code: 7}, nil
	}
	n := 0
	c.ops.Members = func(pid int, _ time.Time) ([]int, error) {
		n++
		if n == 1 {
			return []int{pid}, nil
		}
		return nil, syscall.EPERM
	}
	c.ops.Stop = func(int) error { t.Error("unexpected stop"); return syscall.EPERM }
	_, err := c.run("membership", helper(t, "positive"), "")
	row := checkFailure(t, c, err)
	if row.Owner.Primary != "observation_failure" || row.ReturnCode != nil || row.Owner.Retired || row.Streams != "partial" {
		t.Fatal("primary or stream handling")
	}
	seen := false
	for _, s := range row.Owner.Steps {
		if s.Operation == "settle" && s.Exit != nil && s.Exit.Code == 7 && s.Error != "" {
			seen = true
		}
		if s.Operation == "reap" && seen && s.Exit != nil && s.Exit.Code == 0 && s.Conflict == "changed" {
			return
		}
	}
	t.Fatal("membership failure hid terminal observation")
}
