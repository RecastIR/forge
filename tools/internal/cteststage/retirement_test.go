package cteststage

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"io"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"github.com/RecastIR/forge/tools/internal/ctestadmission"
	rw "github.com/RecastIR/forge/tools/internal/reservedwait"
	"github.com/RecastIR/forge/tools/internal/reservedwait/testkit"
)

func TestQ3bCTest(t *testing.T) {
	if testkit.R7Retirement != ctestRetirement {
		t.Fatal("script retirement policy")
	}
	testkit.Exercise(t, "R7", func(t *testing.T, x *testkit.Script) {
		var p process
		err := p.runReserved(x.Context, x.Platform, rw.Launch{}, nil, nil)
		r := p.Lifecycle
		x.Trace, x.Code, x.Timeout = r.Trace, p.Exit, r.TimedOut
		x.Budget, x.Elapsed = r.BudgetNS, r.ElapsedNS
		x.Cutoff, x.Retiring, x.Boundary = r.CutoffNS, r.RetiringNS, r.BoundaryNS
		_, bounded := x.Context.Deadline()
		switch {
		case x.Case == "R7-no-room":
			if p.PID != 0 || x.Releases != 0 || r.BudgetNS != 0 {
				t.Fatal("admitted without a reserved window")
			}
		case p.PID == 0:
		case !bounded:
			if r.BudgetNS != int64(ctestRetirement) {
				t.Fatal("R7 retirement window")
			}
		default:
			boundaryWindow(t, x.Case, r)
		}
		switch x.Case {
		case "R7-acquire-expiry", "R7-exhausted", "R7-stalled":
			if p.settled() || r.Trace.Retired || x.Releases != 1 || err == nil {
				t.Fatal("unresolved retirement reported as settled")
			}
		}
		x.Eligible = err == nil && p.settled() && p.status() == 0
		if p.Exit != nil && *p.Exit != 0 && err == nil {
			t.Fatal("primary failure lost")
		}
	})
}

// Every acquired boundary case reserves the allowance after the cutoff and
// ends retirement no later than the boundary.
func boundaryWindow(t *testing.T, name string, r *retirement) {
	t.Helper()
	allowance := int64(ctestRetirement)
	if r.BoundaryNS == 0 || r.CutoffNS == 0 || r.CutoffNS+allowance > r.BoundaryNS {
		t.Fatal("retirement allowance not reserved")
	}
	if r.RetiringNS == 0 || r.RetiringNS+r.BudgetNS > r.BoundaryNS {
		t.Fatal("retirement extends the enclosing boundary")
	}
	switch name {
	case "R7-delayed", "R7-acquire":
		if r.BudgetNS <= 0 || r.BudgetNS >= allowance || r.RetiringNS+r.BudgetNS != r.BoundaryNS {
			t.Fatal("capped retirement window")
		}
	case "R7-acquire-expiry":
		if r.BudgetNS > 0 {
			t.Fatal("retirement opened after the boundary")
		}
	default:
		if r.BudgetNS != allowance {
			t.Fatal("reserved retirement window")
		}
	}
}

// Handle release is local cleanup. Only a confirmed retirement may lift the
// build-root claim or acknowledge success, even if the error were lost.
func TestQ3b1Settlement(t *testing.T) {
	cases := []string{"normal", "C05-persistent", "C07-reuse", "C07-timeout", "R7-acquire-expiry", "R7-exhausted", "R7-stalled"}
	for _, name := range cases {
		t.Run(name, func(t *testing.T) {
			x := testkit.New(t, name, false)
			var p process
			err := p.runReserved(x.Context, x.Platform, rw.Launch{}, nil, nil)
			settled := name == "normal"
			if x.Releases != 1 || p.Lifecycle.Trace.Retired != settled || p.settled() != settled || (err == nil) != settled {
				t.Fatal("handle release confused with settlement", p, err)
			}
			r := observation{Make: process{Exit: new(int)}, Registration: p, FullRegistration: p, Execution: p}
			evidence := func() error { return nil }
			for _, l := range []Live{{RegistrationOnly: true}, {Fixture: true}} {
				if r.mayRelease(l, "dev", err, nil, evidence) != settled || r.mayRelease(l, "dev", nil, nil, evidence) != settled {
					t.Fatal("unsettled release", l)
				}
			}
			for _, registrationOnly := range []bool{false, true} {
				for _, e := range []error{err, nil} {
					if (r.acknowledgement(registrationOnly, e) == 0) != settled {
						t.Fatal("unsettled acknowledgement", registrationOnly, e)
					}
				}
			}

			// Admissible up to the settlement guard: successful Make, a live
			// context, a real plan and a lock on its directory. The live claim
			// is deliberately absent, so the lock check after the guard fails
			// visibly. Reaching that diagnostic is the sentinel.
			l, plan := liveFixture(t)
			lock, e := os.Open(plan.dir)
			if e != nil {
				t.Fatal(e)
			}
			defer lock.Close()

			for _, e := range []error{err, nil} {
				var stderr bytes.Buffer
				o := Owner{Stderr: &stderr, Now: time.Now}
				record := r
				a := operation{plan: plan, live: l, lock: lock, record: &record}
				result := o.liveOutcome(context.Background(), &a, &publication{now: time.Now}, time.Now(), e)
				reached := strings.Contains(stderr.String(), "missing live claim")

				if settled && !reached {
					t.Fatal("settled run did not reach verification", result, stderr.String())
				}
				if !settled && (reached || result.Status == 0 || result.Oracle != nil) {
					t.Fatal("unsettled admission", result, e)
				}
			}
		})
	}
}

func TestQ3bStreams(t *testing.T) {
	records := map[string]process{}
	for _, name := range []string{"complete", "delayed-writer", "deadline", "overflow", "denied"} {
		t.Run(name, func(t *testing.T) {
			x := testkit.New(t, "normal", false)
			var p process
			var buf inventoryBuffer
			drops := 0
			l := rw.Launch{AfterStart: func() error { drops++; return nil }}
			finish := func(until time.Time) (inventoryBuffer, error) {
				if drops != 1 || x.Releases != 1 || until.Sub(x.Now) > ctestRetirement {
					t.Fatal("invalid drain order")
				}
				var data inventoryBuffer
				switch name {
				case "deadline":
					x.Now = until.Add(time.Nanosecond)
				case "delayed-writer":
					return data, context.DeadlineExceeded
				case "denied":
					return data, io.ErrUnexpectedEOF
				case "overflow":
					_, err := data.Write(make([]byte, ctestadmission.MaxConfiguredBytes+1))
					return data, err
				}
				_, err := data.Write([]byte("exact\n"))
				return data, err
			}
			err := p.runReserved(x.Context, x.Platform, l, &buf, finish)
			records[name] = p
			good := name == "complete"
			r := observation{Registration: p, Execution: p}
			if (err == nil) != good || p.settled() != good || r.releasable(Live{RegistrationOnly: true}, "dev") != good || r.releasable(Live{Fixture: true}, "dev") != good || r.releasable(Live{}, "dev") || r.releasable(Live{RegistrationOnly: true}, "release") {
				t.Fatal("unsafe stream disposition", p, err)
			}
			if good && buf.data.String() != "exact\n" {
				t.Fatal("inventory changed")
			}
			if p.Exit == nil || *p.Exit != 0 {
				t.Fatal("cleanup replaced status")
			}
		})
	}
	if dir := os.Getenv("Q3B_OUT"); dir != "" {
		raw, err := json.Marshal(records)
		if err != nil {
			t.Fatal(err)
		}
		if err = os.WriteFile(filepath.Join(dir, "streams.json"), raw, 0600); err != nil {
			t.Fatal(err)
		}
	}
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	result := collect(bytes.NewBufferString("listing"), cancel)
	if err := <-result.done; err != nil {
		t.Fatal(err)
	}
	data := result.take()
	if data.data.String() != "listing" || ctx.Err() != nil {
		t.Fatal("collector lost bytes")
	}
	bad := collect(io.LimitReader(failedReader{}, 1), cancel)
	if !errors.Is(<-bad.done, io.ErrUnexpectedEOF) || ctx.Err() == nil {
		t.Fatal("missing stream cancellation")
	}
}

type failedReader struct{}

func (failedReader) Read([]byte) (int, error) { return 0, io.ErrUnexpectedEOF }

func TestQ3bPartial(t *testing.T) {
	var c collection
	if _, err := c.Write([]byte("prefix")); err != nil {
		t.Fatal(err)
	}
	prefix := c.take()
	if _, err := c.Write([]byte("late")); err == nil || prefix.data.String() != "prefix" {
		t.Fatal("late writer changed evidence")
	}
}

func TestQ3bOutcome(t *testing.T) {
	for _, tc := range []struct {
		makeStatus, code int
		cancel           bool
		want             int
	}{
		{0, 0, true, 130}, {0, 7, true, 7}, {2, 0, true, 2}, {0, 0, false, 5}, {0, -15, false, 143},
	} {
		ctx, cancel := context.WithCancel(context.Background())
		if tc.cancel {
			cancel()
		}
		r := &observation{Make: process{Exit: &tc.makeStatus}, Execution: process{Exit: &tc.code, Error: "unconfirmed", Lifecycle: &retirement{}}}
		o := Owner{Stderr: io.Discard, Now: time.Now}
		result := o.liveOutcome(ctx, &operation{record: r}, &publication{now: time.Now}, time.Now(), errors.New("unconfirmed"))
		cancel()
		if result.Status != tc.want || result.Oracle != nil {
			t.Fatal(tc, result)
		}
	}
}

func TestQ3bWriterRelease(t *testing.T) {
	for _, name := range []string{"before", "ignored", "pre-cancel", "launch", "after", "normal"} {
		x := testkit.New(t, name, false)
		var p process
		var out inventoryBuffer
		drops := 0
		l := rw.Launch{AfterStart: func() error {
			drops++
			if name == "normal" {
				return io.ErrClosedPipe
			}
			return nil
		}}
		err := p.runReserved(x.Context, x.Platform, l, &out, func(until time.Time) (inventoryBuffer, error) {
			if drops != 1 || until.IsZero() != (x.Releases == 0) {
				t.Fatal("writer lifetime", name)
			}
			return inventoryBuffer{}, nil
		})
		if err == nil || p.settled() || drops != 1 {
			t.Fatal("false success", name)
		}
	}
}

// runCTest routes listing stdout through the owned pipe and borrows the
// inherited descriptors directly. A failed listing keeps its prefix under
// the gate, named for the listing that failed. Refusals precede launch.
func TestQ3b1Routing(t *testing.T) {
	for _, c := range []struct {
		name, script, partial string
		full, inherited       bool
	}{
		{"inventory", "normal", "", false, false},
		{"registration-failure", "nonzero", "inventory.partial", false, false},
		{"full-failure", "nonzero", "registered.partial", true, false},
		{"inherited", "normal", "", false, true},
		{"inherited-failure", "nonzero", "", false, true},
	} {
		t.Run(c.name, func(t *testing.T) {
			dir := t.TempDir()
			if err := os.Mkdir(dir+"/dev", 0700); err != nil {
				t.Fatal(err)
			}
			diagnostic := createFile(t, dir+"/stderr")
			x := testkit.New(t, c.script, false)
			start := x.Platform.Start
			x.Platform.Start = func(path string, args []string, attr *os.ProcAttr) (int, func() error, error) {
				if attr.Files[2] != diagnostic {
					t.Fatal("stderr not inherited")
				}
				if _, err := attr.Files[1].WriteString("listing\n"); err != nil {
					t.Fatal(err)
				}
				return start(path, args, attr)
			}
			a := routed(dir, x.Platform)
			p := &a.record.Registration
			if c.full {
				p = &a.record.FullRegistration
			}
			var buf inventoryBuffer
			var stdout io.Writer = &buf
			if c.inherited {
				stdout = createFile(t, dir+"/stdout")
			}
			err := a.runCTest(context.Background(), p, "/inert", []string{"ctest"}, stdout, diagnostic)
			good := c.script == "normal"
			routing := map[bool]string{false: "inventory", true: "inherited"}[c.inherited]
			// A nonzero listing still settles. Only its status fails.
			if (err == nil) != good || !p.settled() || p.Lifecycle.Routing != routing || x.Releases != 1 {
				t.Fatal("routing outcome", p, err)
			}
			listing := buf.data.String()
			if c.inherited {
				raw, e := os.ReadFile(dir + "/stdout")
				if e != nil {
					t.Fatal(e)
				}
				listing = string(raw)
			}
			if listing != "listing\n" {
				t.Fatal("listing bytes changed", listing)
			}
			entries, e := os.ReadDir(dir + "/dev")
			if e != nil {
				t.Fatal(e)
			}
			if c.partial == "" && len(entries) != 0 || c.partial != "" && (len(entries) != 1 || entries[0].Name() != c.partial) {
				t.Fatal("partial listing misplaced", entries)
			}
			if c.partial != "" {
				if raw, e := os.ReadFile(dir + "/dev/" + c.partial); e != nil || string(raw) != "listing\n" {
					t.Fatal("partial listing changed", e)
				}
			}
		})
	}
	dir := t.TempDir()
	diagnostic := createFile(t, dir+"/stderr")
	for name, refused := range map[string]func(*operation) error{
		"writer": func(a *operation) error {
			return a.runCTest(context.Background(), &a.record.Registration, "/inert", nil, &bytes.Buffer{}, diagnostic)
		},
		"nil-stdout": func(a *operation) error {
			return a.runCTest(context.Background(), &a.record.Registration, "/inert", nil, (*os.File)(nil), diagnostic)
		},
		"stderr": func(a *operation) error {
			return a.runCTest(context.Background(), &a.record.Registration, "/inert", nil, &inventoryBuffer{}, io.Discard)
		},
		"platform": func(a *operation) error {
			a.platform = rw.Platform{}
			return a.runCTest(context.Background(), &a.record.Registration, "/inert", nil, &inventoryBuffer{}, diagnostic)
		},
	} {
		x := testkit.New(t, "normal", false)
		a := routed(dir, x.Platform)
		if refused(a) == nil || len(x.Operations) != 0 || a.record.Registration.Lifecycle != nil {
			t.Fatal("unsupported routing reached launch", name)
		}
	}
}

func routed(dir string, platform rw.Platform) *operation {
	a := &operation{record: &observation{}, platform: platform}
	a.Gate, a.live.Evidence, a.live.Source = "dev", dir, dir
	return a
}

func createFile(t *testing.T, path string) *os.File {
	t.Helper()
	f, err := os.OpenFile(path, os.O_RDWR|os.O_CREATE|os.O_EXCL, 0600)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { f.Close() })
	return f
}

// The drain measures its window on the owner's clock, not the system clock.
func TestQ3b1Drain(t *testing.T) {
	origin := time.Unix(1, 0)
	now := func() time.Time { return origin }
	_, cancel := context.WithCancel(context.Background())
	defer cancel()
	w, finish, err := inventoryPipe(cancel, now)
	if err != nil {
		t.Fatal(err)
	}
	if _, err = w.WriteString("listing\n"); err != nil {
		t.Fatal(err)
	}
	if err = w.Close(); err != nil {
		t.Fatal(err)
	}
	// On the system clock this deadline passed long ago.
	data, err := finish(origin.Add(2 * time.Second))
	if err != nil || data.data.String() != "listing\n" {
		t.Fatal("drain used the system clock", err)
	}
	w, finish, err = inventoryPipe(cancel, now)
	if err != nil {
		t.Fatal(err)
	}
	defer w.Close()
	if _, err = finish(origin); !errors.Is(err, context.DeadlineExceeded) {
		t.Fatal("expired drain waited for its writer", err)
	}
}
