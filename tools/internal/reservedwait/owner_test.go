//go:build darwin || linux

package reservedwait

import (
	"context"
	"errors"
	"syscall"
	"testing"
	"time"
)

func TestQ3bSealed(t *testing.T) {
	for _, o := range []*Owner{{sealed: true}, {lost: true}} {
		o.ops.Now = func() time.Time { t.Fatal("post-seal observation"); return time.Time{} }
		o.stopIfNeeded(time.Unix(1, 0))
		if len(o.Trace.Steps) != 0 {
			t.Fatal("post-seal request accepted")
		}
	}
}

func TestQ3bCancellationWindow(t *testing.T) {
	ctx, cancel := context.WithCancel(context.Background())
	cancel()
	now := time.Unix(1, 0)
	o := Owner{ctx: ctx, Trace: Trace{PID: 41}, limits: Limits{Retirement: time.Millisecond}}
	o.release = func() error { return nil }
	o.ops.Now = func() time.Time { return now }
	o.ops.Exit = func(int) (*Termination, error) {
		now = now.Add(time.Millisecond)
		return &Termination{}, nil
	}
	o.ops.Members = func(int, time.Time) ([]int, error) { return []int{41}, nil }
	o.ops.Reap = func(int) (*Termination, error) { return &Termination{}, nil }
	o.ops.Absence = func(int) error { return syscall.ESRCH }
	o.waitForOutcome()
	if o.Close() == nil || o.Trace.Retired || o.Until != time.Unix(1, 0).Add(time.Millisecond) {
		t.Fatal("cancellation reset the budget")
	}
}

func TestQ3bWaitEvents(t *testing.T) {
	for _, v := range []struct {
		code, status    int32
		valid, terminal bool
	}{
		{1, 0, true, true}, {1, 256, false, false}, {2, 9, true, true}, {3, 15, true, true}, {4, 0, true, false}, {5, 0, true, false}, {6, 0, true, false}, {7, 0, false, false},
	} {
		x, err := waitIDOutcome(41, int32(syscall.SIGCHLD), v.code, 41, v.status)
		if (err == nil) != v.valid || (x != nil) != v.terminal {
			t.Fatal(v, x, err)
		}
	}
	if _, err := waitIDOutcome(41, int32(syscall.SIGCHLD), 1, 42, 0); err == nil {
		t.Fatal("accepted another identity")
	}
}

func TestQ3b1Admission(t *testing.T) {
	now := time.Unix(1, 0)
	second, hour := time.Second, time.Hour
	for _, c := range []struct {
		execution *time.Duration
		outer     time.Time
		cutoff    time.Time
		refused   bool
	}{
		{nil, time.Time{}, time.Time{}, false},
		{&second, time.Time{}, now.Add(time.Second), false},
		{nil, now.Add(6 * time.Second), now.Add(time.Second), false},
		{&second, now.Add(6 * time.Second), now.Add(time.Second), false},
		{&second, now.Add(hour), now.Add(time.Second), false},
		{&hour, now.Add(6 * time.Second), time.Time{}, true},
		{nil, now.Add(5 * time.Second), time.Time{}, true},
		{nil, now, time.Time{}, true},
		{nil, now.Add(-time.Second), time.Time{}, true},
	} {
		o := Owner{limits: Limits{Execution: c.execution, Retirement: 5 * time.Second, Enclosing: c.outer}}
		o.ops.Now = func() time.Time { return now }
		err := o.admit()
		if (err != nil) != c.refused || !errors.Is(err, context.DeadlineExceeded) && c.refused {
			t.Fatal("admission", c, err)
		}
		if !c.refused && !o.Cutoff.Equal(c.cutoff) {
			t.Fatal("cutoff", c, o.Cutoff)
		}
	}
}

func TestQ3b1Bounded(t *testing.T) {
	now := time.Unix(1, 0)
	calls := 0
	count := func() { calls++ }
	p := Platform{Now: func() time.Time { return now },
		Exit:    func(int) (*Termination, error) { count(); return nil, nil },
		Members: func(int, time.Time) ([]int, error) { count(); return nil, nil },
		Stop:    func(int) error { count(); return nil },
		Reap:    func(int) (*Termination, error) { count(); return nil, nil },
		Absence: func(int) error { count(); return nil }}
	if q := p.bounded(time.Time{}); q.Exit == nil || q.Stop == nil {
		t.Fatal("unbounded platform changed")
	}
	q := p.bounded(now.Add(time.Millisecond))
	exercise := func() []error {
		_, a := q.Exit(41)
		_, b := q.Members(41, now)
		c := q.Stop(41)
		_, d := q.Reap(41)
		e := q.Absence(41)
		return []error{a, b, c, d, e}
	}
	for _, err := range exercise() {
		if err != nil {
			t.Fatal("refused before the boundary", err)
		}
	}
	now = now.Add(time.Millisecond)
	for _, err := range exercise() {
		if !errors.Is(err, errBoundary) {
			t.Fatal("lifecycle call at the boundary", err)
		}
	}
	if calls != 5 {
		t.Fatal("boundary check after the call", calls)
	}
}
