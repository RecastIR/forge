//go:build darwin || linux

package reservedwait

import (
	"context"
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
	o.waitForOutcome(time.Time{})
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
