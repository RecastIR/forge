package cteststage

import (
	"context"
	"errors"
	"fmt"
	"io"
	"os"
	"sync"
	"syscall"
	"time"

	"github.com/RecastIR/forge/tools/internal/reservedwait"
)

// Experimental private CTest policy. Make owns its own independent wait.
const ctestRetirement = 5 * time.Second

type retirement struct {
	Trace               reservedwait.Trace
	BudgetNS, ElapsedNS int64
	// Offsets from acquisition. Zero means the clock does not apply.
	CutoffNS, RetiringNS, BoundaryNS int64 `json:",omitzero"`
	TimedOut                         bool
	Routing                          string
	Complete                         bool
}

func (p process) settled() bool {
	return p.Lifecycle != nil && p.Lifecycle.Complete
}

func (r observation) releasable(l Live, gate string) bool {
	if !r.Registration.settled() || r.Registration.status() != 0 {
		return false
	}
	if gate == "release" && !l.Fixture && (!r.FullRegistration.settled() || r.FullRegistration.status() != 0) {
		return false
	}
	return l.RegistrationOnly || l.Fixture && r.Execution.settled() && r.Execution.status() == 0
}

// The collecting goroutine owns the read loop. At expiry the owner can
// detach a stable prefix without waiting for a blocked writer or exposing
// the live buffer. Only the owner closes the read descriptor.
type collection struct {
	mu     sync.Mutex
	buf    inventoryBuffer
	done   chan error
	closed bool
}

func (c *collection) Write(p []byte) (int, error) {
	c.mu.Lock()
	defer c.mu.Unlock()
	if c.closed {
		return 0, io.ErrClosedPipe
	}
	return c.buf.Write(p)
}

func (c *collection) take() inventoryBuffer {
	c.mu.Lock()
	defer c.mu.Unlock()
	c.closed = true
	return c.buf
}

func collect(r io.Reader, cancel context.CancelFunc) *collection {
	c := &collection{done: make(chan error, 1)}
	go func() {
		_, err := io.Copy(c, r)
		if err != nil {
			cancel()
		}
		c.done <- err
	}()
	return c
}

type drain func(time.Time) (inventoryBuffer, error)

// The drain measures its remaining window on the owner's clock.
func inventoryPipe(cancel context.CancelFunc, now func() time.Time) (*os.File, drain, error) {
	r, w, err := os.Pipe()
	if err != nil {
		return nil, nil, err
	}
	// Refuse a non-pollable read end before acquiring any child.
	if err = r.SetReadDeadline(time.Time{}); err != nil {
		return nil, nil, errors.Join(err, r.Close(), w.Close())
	}
	collector := collect(r, cancel)
	return w, func(until time.Time) (inventoryBuffer, error) {
		// Even pre-acquisition refusal closes the writer in Run.
		if until.IsZero() {
			return collector.take(), r.Close()
		}
		// A collector that already finished wins without racing the timer.
		select {
		case err := <-collector.done:
			return collector.take(), errors.Join(err, r.Close())
		default:
		}
		timer := time.NewTimer(max(0, until.Sub(now())))
		defer timer.Stop()
		select {
		case err := <-collector.done:
			return collector.take(), errors.Join(err, r.Close())
		case <-timer.C:
			return collector.take(), errors.Join(context.DeadlineExceeded, r.Close())
		}
	}, nil
}

func (a *operation) runCTest(ctx context.Context, p *process, exe string, args []string, stdout, stderr io.Writer) error {
	diagnostic, ok := stderr.(*os.File)
	if !ok || diagnostic == nil {
		return errors.New("CTest requires inherited stderr")
	}
	if a.platform.Start == nil {
		return errors.New("CTest platform not bound")
	}
	launch := reservedwait.Launch{Path: exe, Args: args, Dir: a.live.Source, Env: environment(a.state.Environment), Stderr: diagnostic}
	switch out := stdout.(type) {
	case *os.File:
		if out == nil {
			return errors.New("missing CTest stdout")
		}
		launch.Stdout = out
		return p.runReserved(ctx, a.platform, launch, nil, nil)
	case *inventoryBuffer:
		child, cancel := context.WithCancel(ctx)
		defer cancel()
		writer, finish, err := inventoryPipe(cancel, a.platform.Now)
		if err != nil {
			return err
		}
		launch.Stdout, launch.AfterStart = writer, writer.Close
		err = p.runReserved(child, a.platform, launch, out, finish)
		if err != nil && out.data.Len() > 0 {
			name := "inventory.partial"
			if p == &a.record.FullRegistration {
				name = "registered.partial"
			}
			err = errors.Join(err, writeNew(a.live.Evidence+"/"+a.Gate+"/"+name, out.data.Bytes()))
		}
		return err
	default:
		return errors.New("unsupported CTest stream routing")
	}
}

func offset(from, at time.Time) int64 {
	if at.IsZero() {
		return 0
	}
	return at.Sub(from).Nanoseconds()
}

// Keep the primary CTest exit separate from the consumed cleanup status.
// In particular cancellation before a terminal sample leaves Exit absent.
// A context deadline is R7's hard completion boundary. The owner reserves
// the retirement allowance before it and never acts at or after it.
func (p *process) runReserved(ctx context.Context, platform reservedwait.Platform, launch reservedwait.Launch, out *inventoryBuffer, finish drain) error {
	p.Argv = launch.Args
	outer, _ := ctx.Deadline()
	owner, cleanup := platform.Run(ctx, launch, reservedwait.Limits{Retirement: ctestRetirement, Enclosing: outer})
	r := &retirement{Trace: owner.Trace, TimedOut: owner.TimedOut, Routing: "inherited"}
	p.Lifecycle = r
	p.PID, p.Started = owner.Trace.PID, owner.Started
	if !owner.Started.IsZero() {
		r.CutoffNS, r.RetiringNS = offset(owner.Started, owner.Cutoff), offset(owner.Started, owner.Retiring)
		r.BoundaryNS = offset(owner.Started, outer)
	}
	var primary error
	if x := owner.Terminal; x != nil {
		code := x.Code
		if x.Signal != 0 {
			code = -x.Signal
			primary = fmt.Errorf("signal: %s", syscall.Signal(x.Signal))
		} else if code != 0 {
			primary = fmt.Errorf("exit status %d", code)
		}
		p.Exit = &code
	}
	var streamErr error
	if finish != nil {
		r.Routing = "inventory"
		*out, streamErr = finish(owner.Until)
	}
	p.Completed = platform.Now()
	if !owner.Retiring.IsZero() {
		r.BudgetNS = owner.Until.Sub(owner.Retiring).Nanoseconds()
		r.ElapsedNS = p.Completed.Sub(owner.Retiring).Nanoseconds()
		if r.BudgetNS <= 0 || r.ElapsedNS > r.BudgetNS || r.ElapsedNS < owner.Trace.RetirementNS {
			cleanup = errors.Join(cleanup, context.DeadlineExceeded)
		}
	}
	r.Complete = ctx.Err() == nil && !owner.Trace.Cancelled && owner.Trace.Retired && !owner.Trace.Intervened() && !r.TimedOut && cleanup == nil && streamErr == nil && p.Exit != nil
	if !r.Complete && cleanup == nil && streamErr == nil {
		cleanup = errors.New("unconfirmed CTest completion")
	}
	err := errors.Join(primary, ctx.Err(), streamErr, cleanup)
	if err != nil {
		p.Error = err.Error()
	}
	return err
}
