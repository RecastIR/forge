// Package testkit supplies deterministic observations to the two adapters'
// tests. No operation falls through to a real process or system clock.
package testkit

import (
	"context"
	"encoding/json"
	"os"
	"path/filepath"
	"strings"
	"syscall"
	"testing"
	"time"

	rw "github.com/RecastIR/forge/tools/internal/reservedwait"
)

const cases = `normal nonzero signal interrupted pending-wait before ignored launch after pre-cancel cancel race observe
C05-member C05-persistent C05-denied C05-stop-denied C05-final-denied
C06-changed C06-gone C06-reap C06-poll C07-lost C07-authority C07-reap C07-reuse C07-release C07-timeout
BUILD-timeout BUILD-F1
R7-no-room R7-cutoff R7-early-cancel R7-delayed R7-race R7-acquire R7-acquire-expiry R7-exhausted R7-stalled`

// R7Retirement mirrors the private CTest allowance. The R7 adapter test
// requires equality, so a policy change cannot silently move the scripts.
const R7Retirement = 5 * time.Second

type Sample struct {
	Case                               string
	Trace                              rw.Trace
	Code                               *int
	Timeout, Eligible                  bool
	Budget, Elapsed                    int64
	Stops, Consumed, Absence, Releases int
	Operations                         []string
	// Offsets from acquisition. Zero means the clock does not apply.
	Cutoff, Retiring, Boundary int64 `json:",omitzero"`
}

type clockContext struct {
	context.Context
	end time.Time
}

func (c clockContext) Deadline() (time.Time, bool) { return c.end, true }

type Script struct {
	Sample
	Platform rw.Platform
	Context  context.Context
	Cancel   context.CancelFunc
	Now      time.Time
}

func New(t *testing.T, name string, build bool) *Script {
	t.Helper()
	ctx, cancel := context.WithCancel(context.Background())
	t.Cleanup(cancel)
	x := &Script{Sample: Sample{Case: name}, Context: ctx, Cancel: cancel, Now: time.Unix(1, 0)}
	// Boundary scripts put the cutoff 2 ms after the origin unless noted.
	// Admission must leave the whole allowance between cutoff and boundary.
	var end time.Time
	switch name {
	case "R7-no-room":
		end = x.Now.Add(2 * time.Millisecond)
	case "R7-early-cancel":
		end = x.Now.Add(time.Hour)
	case "R7-cutoff", "R7-delayed", "R7-race", "R7-acquire", "R7-acquire-expiry", "R7-exhausted", "R7-stalled":
		end = x.Now.Add(R7Retirement + 2*time.Millisecond)
	}
	if !end.IsZero() {
		x.Context = clockContext{ctx, end}
	}
	cutoff := end.Add(-R7Retirement)
	// A lifecycle operation issued at or after the boundary fails the test.
	lifecycle := func() {
		if !end.IsZero() && !x.Now.Before(end) {
			t.Fatal("enclosing boundary ignored")
		}
	}
	// These children run until stopped and then die by SIGKILL.
	running := strings.HasPrefix(name, "R7-") && name != "R7-race" && name != "R7-no-room"
	stopped, stalled := false, false
	if name == "pre-cancel" {
		cancel()
	}
	note := func(op string) {
		x.Operations = append(x.Operations, op)
		x.Now = x.Now.Add(10 * time.Microsecond)
	}
	var scratch rw.Termination
	status := func(n int) (*rw.Termination, error) {
		scratch = rw.Termination{Code: n}
		if n < 0 {
			scratch = rw.Termination{Code: -1, Signal: -n}
		}
		return &scratch, nil
	}
	normal := 0
	switch name {
	case "nonzero", "race":
		normal = 7
	case "signal":
		normal = -15
	}
	var polls, groups, waits int
	x.Platform = rw.Platform{
		Now:     func() time.Time { return x.Now },
		Pause:   func(_ context.Context, d time.Duration) { x.Now = x.Now.Add(d) },
		Ignored: func() bool { return name == "ignored" },
		OpenInput: func() (*os.File, error) {
			note("open")
			if name == "before" {
				return nil, syscall.EMFILE
			}
			return nil, nil
		},
		CloseInput: func(*os.File) error {
			note("close")
			if name == "after" {
				return syscall.EIO
			}
			return nil
		},
		Start: func(_ string, _ []string, attr *os.ProcAttr) (int, func() error, error) {
			note("start")
			if attr.Sys.Setsid != build || attr.Sys.Setpgid == build || len(attr.Files) != 3 {
				t.Fatal("launch policy")
			}
			if name == "launch" {
				return 0, nil, syscall.ENOEXEC
			}
			switch name {
			case "cancel":
				cancel()
			case "R7-acquire":
				x.Now = cutoff.Add(time.Millisecond)
			case "R7-acquire-expiry":
				x.Now = end.Add(time.Millisecond)
			}
			return 41, func() error {
				note("release")
				x.Releases++
				if name == "C07-release" {
					return syscall.EIO
				}
				return nil
			}, nil
		},
		Exit: func(pid int) (*rw.Termination, error) {
			lifecycle()
			polls++
			if polls < 6 {
				note("exit")
			}
			switch name {
			case "C07-lost":
				return nil, syscall.ECHILD
			case "C07-authority":
				if polls == 2 {
					return nil, syscall.ECHILD
				}
			case "interrupted":
				if polls == 1 {
					return nil, syscall.EINTR
				}
			case "observe":
				if polls == 1 {
					return nil, syscall.EIO
				}
			case "race":
				cancel()
			case "after":
				if polls == 1 {
					return nil, nil
				}
			case "cancel", "BUILD-timeout":
				if polls <= 2 {
					return nil, nil
				}
			case "BUILD-F1":
				if polls == 1 {
					return nil, nil
				}
				if polls > 2 {
					return status(7)
				}
			case "C06-changed":
				if polls == 2 {
					return status(-9)
				}
			case "C06-gone":
				if polls == 2 {
					return nil, nil
				}
			case "C06-poll":
				if polls == 4 {
					return status(7)
				}
			case "R7-race":
				if x.Now.Before(cutoff) {
					return nil, nil
				}
			}
			if !running {
				return status(normal)
			}
			if name == "R7-early-cancel" && polls == 1 {
				cancel()
			}
			if name == "R7-delayed" && polls == 1 {
				x.Now = cutoff.Add(3 * time.Millisecond)
			}
			if !stopped {
				return nil, nil
			}
			if name == "R7-stalled" && !stalled {
				stalled = true
				x.Now = end.Add(time.Millisecond)
			}
			return status(-9)
		},
		Members: func(pid int, until time.Time) ([]int, error) {
			lifecycle()
			groups++
			if groups < 6 {
				note("members")
			}
			switch name {
			case "C05-denied":
				if groups == 1 {
					return nil, syscall.EPERM
				}
			case "C05-persistent", "R7-exhausted":
				return []int{pid, 42}, nil
			case "C05-member", "C05-stop-denied", "C07-authority":
				if groups <= 2 {
					return []int{pid, 42}, nil
				}
			case "C06-poll":
				if groups <= 3 {
					return []int{pid, 42}, nil
				}
			}
			return []int{pid}, nil
		},
		Stop: func(pid int) error {
			lifecycle()
			note("stop")
			if x.Consumed != 0 || pid != 41 {
				t.Fatal("invalid destructive authority")
			}
			x.Stops++
			stopped = true
			if name == "C05-stop-denied" {
				return syscall.EPERM
			}
			return nil
		},
		Reap: func(pid int) (*rw.Termination, error) {
			lifecycle()
			waits++
			if waits < 5 {
				note("wait")
			}
			switch name {
			case "pending-wait":
				if waits == 1 {
					return nil, syscall.EINTR
				}
				if waits == 2 {
					return nil, nil
				}
			case "C07-timeout":
				return nil, nil
			case "C07-reap":
				return nil, syscall.ECHILD
			}
			x.Consumed++
			if x.Consumed > 1 {
				t.Fatal("second consuming wait")
			}
			if name == "C06-reap" || name == "BUILD-F1" {
				return status(7)
			}
			if running {
				return status(-9)
			}
			return status(normal)
		},
		Absence: func(pid int) error {
			lifecycle()
			note("absence")
			x.Absence++
			if name == "C05-final-denied" {
				return syscall.EPERM
			}
			if name == "C07-reuse" {
				return nil
			}
			return syscall.ESRCH
		},
	}
	return x
}

func Exercise(t *testing.T, consumer string, run func(*testing.T, *Script)) {
	var rows []Sample
	for _, name := range strings.Fields(cases) {
		if strings.HasPrefix(name, "BUILD-") && consumer != "BUILD" || strings.HasPrefix(name, "R7-") && consumer != "R7" {
			continue
		}
		t.Run(name, func(t *testing.T) {
			x := New(t, name, consumer == "BUILD")
			run(t, x)
			acquired := x.Trace.PID != 0
			if (name == "C07-lost" || name == "C07-authority") && (x.Consumed != 0 || x.Absence != 0) {
				t.Fatal("consumed after authority loss")
			}
			if acquired != (x.Releases == 1) || x.Consumed != x.Absence || x.Stops > 1 {
				t.Fatal("inconsistent release or consumption", x.Sample)
			}
			if (name == "normal" || name == "interrupted" || name == "pending-wait") != x.Eligible {
				t.Fatal("incorrect command eligibility", x.Sample)
			}
			rows = append(rows, x.Sample)
		})
	}
	if dest := os.Getenv("Q3B_OUT"); dest != "" {
		data, err := json.MarshalIndent(rows, "", "  ")
		if err != nil {
			t.Fatal(err)
		}
		if err = os.WriteFile(filepath.Join(dest, consumer+".json"), data, 0600); err != nil {
			t.Fatal(err)
		}
	}
}
