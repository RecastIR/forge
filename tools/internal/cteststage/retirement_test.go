package cteststage

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"io"
	"os"
	"path/filepath"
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
	for _, name := range []string{"normal", "C05-persistent", "R7-acquire-expiry", "R7-exhausted", "R7-stalled"} {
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
			if settled {
				return
			}
			o := Owner{Stderr: io.Discard, Now: time.Now}
			result := o.liveOutcome(context.Background(), &operation{record: &r}, &publication{now: time.Now}, time.Now(), err)
			if result.Status == 0 || result.Oracle != nil {
				t.Fatal("unsettled admission", result)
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
