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
	testkit.Exercise(t, "R7", func(t *testing.T, x *testkit.Script) {
		var p process
		err := p.runReserved(x.Context, x.Platform, rw.Launch{}, nil, nil)
		r := p.Lifecycle
		x.Trace, x.Code, x.Timeout = r.Trace, p.Exit, r.TimedOut
		x.Budget, x.Elapsed = r.BudgetNS, r.ElapsedNS
		if p.PID != 0 {
			if x.Case == "R7-expiry" {
				if r.BudgetNS >= int64(2*time.Millisecond) || p.settled() {
					t.Fatal("enclosing expiry ignored")
				}
			} else if r.BudgetNS != int64(5*time.Second) {
				t.Fatal("R7 retirement window")
			}
		}
		x.Eligible = err == nil && p.settled() && p.status() == 0
		if p.Exit != nil && *p.Exit != 0 && err == nil {
			t.Fatal("primary failure lost")
		}
	})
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
