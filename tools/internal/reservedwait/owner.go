//go:build darwin || linux

// Package reservedwait holds a direct child's exclusive wait through group
// settlement. Only the acquiring goroutine may operate on the reserved PID.
package reservedwait

import (
	"context"
	"errors"
	"fmt"
	"os"
	"os/signal"
	"slices"
	"syscall"
	"time"
)

// A negative code denotes signal death. Nil means no terminal observation.
type Termination struct {
	Code   int `json:"code"`
	Signal int `json:"signal"`
}

type Conflict string

func (c Conflict) Error() string { return "terminal status " + string(c) }

type Observation struct {
	Conflict  Conflict     `json:"terminal_conflict,omitempty"`
	Operation string       `json:"operation"`
	Lost      bool         `json:"ownership_lost,omitempty"`
	Exit      *Termination `json:"exit,omitempty"`
	Members   []int        `json:"members,omitempty"`
	Error     string       `json:"error,omitempty"`
}

type Trace struct {
	PID          int           `json:"pid,omitempty"`
	Primary      string        `json:"primary"`
	Cancelled    bool          `json:"cancelled"`
	Steps        []Observation `json:"steps"`
	Retired      bool          `json:"retired"`
	RetirementNS int64         `json:"retirement_ns"`
}

// Platform is supplied by the adapter per invocation. Start either fails
// before acquisition or transfers the identity and handle release together.
// Synthetic platforms must supply every operation. There are no defaults.
type Platform struct {
	Now        func() time.Time
	Pause      func(context.Context, time.Duration)
	Ignored    func() bool
	OpenInput  func() (*os.File, error)
	CloseInput func(*os.File) error
	Start      func(string, []string, *os.ProcAttr) (int, func() error, error)
	Exit       func(int) (*Termination, error)
	Members    func(int, time.Time) ([]int, error)
	Stop       func(int) error
	Reap       func(int) (*Termination, error)
	Absence    func(int) error
}

// Launch borrows only descriptors 1 and 2. AfterStart drops parent copies
// of child-only descriptors, even on a definitive launch failure.
type Launch struct {
	Path, Dir      string
	Args, Env      []string
	Stdout, Stderr *os.File
	Session        bool
	AfterStart     func() error
}

// Limits keeps the execution cutoff, cancellation request and retirement
// deadline distinct. Execution bounds the primary wait from admission. A nil
// Execution leaves scheduling to the caller. A non-nil zero duration still
// requires the final primary observation at the cutoff. Cancellation only
// latches a stop request. Retirement starts once and never extends Enclosing.
//
// A nonzero Enclosing is a hard completion boundary. Admission reserves the
// whole Retirement allowance before it and refuses acquisition when the
// execution window and that allowance cannot both fit. No lifecycle
// observation or intervention is issued at or after the boundary. Reaching
// it before settlement leaves retirement unresolved. Local descriptors and
// the process handle are still released, but neither discharges the wait.
type Limits struct {
	Execution  *time.Duration
	Retirement time.Duration
	Enclosing  time.Time
	Overrun    error
}

func Native() Platform {
	return Platform{
		Now: time.Now,
		Pause: func(ctx context.Context, d time.Duration) {
			select {
			case <-ctx.Done():
			case <-time.After(d):
			}
		},
		Ignored:    func() bool { return signal.Ignored(syscall.SIGCHLD) },
		OpenInput:  func() (*os.File, error) { return os.Open(os.DevNull) },
		CloseInput: (*os.File).Close,
		Start: func(path string, args []string, attr *os.ProcAttr) (int, func() error, error) {
			child, err := os.StartProcess(path, args, attr)
			if err != nil {
				return 0, nil, err
			}
			return child.Pid, child.Release, nil
		},
		Exit:    observeExit,
		Members: observeMembers,
		Stop:    func(pid int) error { return syscall.Kill(-pid, syscall.SIGKILL) },
		Reap:    reapOnce,
		Absence: func(pid int) error { return syscall.Kill(-pid, 0) },
	}
}

// errBoundary marks a lifecycle operation refused at the enclosing boundary.
var errBoundary = fmt.Errorf("enclosing boundary reached: %w", context.DeadlineExceeded)

// bounded refuses every lifecycle observation and intervention at or after
// a hard enclosing boundary. The check precedes the call. Input closure and
// handle release are local cleanup and are not wrapped.
func (p Platform) bounded(outer time.Time) Platform {
	if outer.IsZero() {
		return p
	}
	refused := func() bool { return !p.Now().Before(outer) }
	exit, members, stop, reap, absence := p.Exit, p.Members, p.Stop, p.Reap, p.Absence
	p.Exit = func(pid int) (*Termination, error) {
		if refused() {
			return nil, errBoundary
		}
		return exit(pid)
	}
	p.Members = func(pid int, until time.Time) ([]int, error) {
		if refused() {
			return nil, errBoundary
		}
		return members(pid, until)
	}
	p.Stop = func(pid int) error {
		if refused() {
			return errBoundary
		}
		return stop(pid)
	}
	p.Reap = func(pid int) (*Termination, error) {
		if refused() {
			return nil, errBoundary
		}
		return reap(pid)
	}
	p.Absence = func(pid int) error {
		if refused() {
			return errBoundary
		}
		return absence(pid)
	}
	return p
}

func reapOnce(pid int) (*Termination, error) {
	var status syscall.WaitStatus
	got, err := syscall.Wait4(pid, &status, syscall.WNOHANG, nil)
	if err != nil || got == 0 {
		return nil, err
	}
	if got != pid {
		return nil, fmt.Errorf("unexpected wait identity %d", got)
	}
	if status.Exited() {
		return &Termination{Code: status.ExitStatus()}, nil
	}
	if status.Signaled() {
		return &Termination{Code: -1, Signal: int(status.Signal())}, nil
	}
	return nil, fmt.Errorf("unexpected nonterminal wait status %d", status)
}

// Owner is returned only after closure. Terminal describes primary
// execution only. A first terminal observed during cleanup stays in Trace.
// Cutoff ends primary execution. It is zero when no execution limit or
// enclosing boundary applies. Retiring and Until bound the one retirement.
type Owner struct {
	Trace                            Trace
	Terminal                         *Termination
	TimedOut                         bool
	Started, Cutoff, Retiring, Until time.Time

	ops                  Platform
	limits               Limits
	release              func() error
	ctx                  context.Context
	closed, lost, sealed bool
	firstTerminal        *Termination
	err                  error
}

func (o *Owner) First() *Termination {
	if o.firstTerminal == nil {
		return nil
	}
	v := *o.firstTerminal
	return &v
}

// bindTerminal takes a snapshot before calling any other observer. Only the
// first terminal result is authoritative, even if it arrived after a timeout.
// A failed query says nothing about whether a reserved result disappeared.
func (o *Owner) bindTerminal(exit *Termination, err error) (*Termination, error) {
	if err != nil {
		return nil, err
	}
	if exit == nil {
		if o.firstTerminal != nil {
			return nil, Conflict("disappeared")
		}
		return nil, nil
	}

	snapshot := *exit
	if o.firstTerminal == nil {
		o.firstTerminal = &snapshot
	} else if snapshot != *o.firstTerminal {
		return &snapshot, Conflict("changed")
	}
	return o.firstTerminal, nil
}

func (o *Owner) record(op string, exit *Termination, members []int, err error) {
	step := Observation{Operation: op, Exit: exit, Members: slices.Clone(members)}
	if err != nil {
		step.Error = err.Error()
		step.Conflict, _ = err.(Conflict)
		o.err = errors.Join(o.err, fmt.Errorf("%s: %w", op, err))
		if errors.Is(err, syscall.ECHILD) {
			step.Lost = true
			o.lost = true
		}
	}
	r := &o.Trace
	r.Steps = append(r.Steps, step)
}

// Run transfers exclusive authority at Start. Cancellation only latches
// a request. There is no independent cancellation callback or Cmd.Wait.
func (p Platform) Run(ctx context.Context, l Launch, limits Limits) (*Owner, error) {
	o := &Owner{ops: p.bounded(limits.Enclosing), ctx: ctx, limits: limits, Trace: Trace{Steps: []Observation{}}}
	err := o.run(l)
	o.closed = true
	o.err = err
	o.ops = Platform{}
	o.ctx = nil
	o.release = nil
	return o, err
}

func (o *Owner) run(l Launch) (err error) {
	r := &o.Trace
	// An owned pipe writer must also close on a pre-launch refusal.
	defer func() {
		if l.AfterStart != nil {
			err = errors.Join(err, l.AfterStart())
		}
	}()
	if o.ctx.Err() != nil {
		r.Primary, r.Cancelled = "cancelled", true
		return o.ctx.Err()
	}
	if o.ops.Ignored() {
		r.Primary = "owner_failure"
		return errors.New("ignored SIGCHLD cannot reserve child identity")
	}
	stdin, err := o.ops.OpenInput()
	if err != nil {
		r.Primary = "owner_failure"
		return err
	}
	refusal := o.admit()
	if o.ctx.Err() != nil {
		r.Primary, r.Cancelled = "cancelled", true
		return errors.Join(o.ctx.Err(), o.ops.CloseInput(stdin))
	}
	if refusal != nil {
		r.Primary = "owner_failure"
		return errors.Join(refusal, o.ops.CloseInput(stdin))
	}
	r.PID, o.release, err = o.ops.Start(l.Path, l.Args, &os.ProcAttr{Dir: l.Dir, Env: l.Env, Files: []*os.File{stdin, l.Stdout, l.Stderr},
		Sys: &syscall.SysProcAttr{Setsid: l.Session, Setpgid: !l.Session}})
	if err == nil {
		o.Started = o.ops.Now()
	}
	closeErr := o.ops.CloseInput(stdin)
	if l.AfterStart != nil {
		closeErr = errors.Join(closeErr, l.AfterStart())
		l.AfterStart = nil
	}
	if err != nil {
		r.Primary = "launch_failure"
		o.record("launch", nil, nil, err)
		return errors.Join(o.err, closeErr)
	}
	o.record("acquire", nil, nil, closeErr)
	if r.PID <= 1 || closeErr != nil {
		r.Primary = "owner_failure"
		if r.PID <= 1 {
			o.lost = true
			o.err = errors.Join(o.err, errors.New("invalid leader identity"))
		}
	} else {
		o.waitForOutcome()
	}
	return o.Close()
}

// admit fixes the execution cutoff before acquisition. Under an enclosing
// boundary the cutoff is no later than the boundary less the retirement
// allowance, so execution cannot consume the reserved window.
func (o *Owner) admit() error {
	now := o.ops.Now()
	if d := o.limits.Execution; d != nil {
		o.Cutoff = now.Add(*d)
	}
	outer := o.limits.Enclosing
	if outer.IsZero() {
		return nil
	}
	latest := outer.Add(-o.limits.Retirement)
	if !now.Before(latest) || !o.Cutoff.IsZero() && o.Cutoff.After(latest) {
		return fmt.Errorf("execution and %v retirement do not fit before the enclosing boundary: %w",
			o.limits.Retirement, context.DeadlineExceeded)
	}
	if o.Cutoff.IsZero() {
		o.Cutoff = latest
	}
	return nil
}

func (o *Owner) waitForOutcome() {
	r := &o.Trace
	cutoff := o.Cutoff
	for {
		// A stop request always gets a final non-consuming observation. Preserve
		// a visible natural exit even when admission is vetoed by a concurrent stop.
		r.Cancelled = o.ctx.Err() != nil
		o.TimedOut = !cutoff.IsZero() && !o.ops.Now().Before(cutoff)
		// Under a boundary the cutoff opens the reserved window, so the final
		// sample is charged to retirement like the last one after a stop.
		if r.Cancelled && o.limits.Execution == nil || o.TimedOut && !o.limits.Enclosing.IsZero() {
			o.beginRetirement()
		}
		exit, err := o.bindTerminal(o.ops.Exit(r.PID))
		if exit != nil || err != nil {
			o.TimedOut = !cutoff.IsZero() && !o.ops.Now().Before(cutoff)
			r.Cancelled = o.ctx.Err() != nil
		}
		if errors.Is(err, syscall.EINTR) && !o.TimedOut && !r.Cancelled {
			continue
		}
		if exit != nil || err != nil || r.Cancelled || o.TimedOut {
			o.record("observe", exit, nil, err)
			switch {
			case errors.Is(err, errBoundary):
				// The owner withheld the sample. Execution ran out of time.
				r.Primary = "timeout"
			case err != nil:
				r.Primary = "observation_failure"
			case exit != nil:
				o.Terminal = exit
				r.Primary = "exited"
				if exit.Signal != 0 {
					r.Primary = "signaled"
				}
			case r.Cancelled:
				r.Primary = "cancelled"
			default:
				r.Primary = "timeout"
			}
			return
		}
		delay := time.Millisecond
		if !cutoff.IsZero() {
			delay = min(delay, max(0, cutoff.Sub(o.ops.Now())))
		}
		o.ops.Pause(o.ctx, delay)
	}
}

func retryInterrupted[T any](now func() time.Time, until time.Time, f func(int) (T, error), pid int) (T, error) {
	for {
		v, err := f(pid)
		if !errors.Is(err, syscall.EINTR) || !now().Before(until) {
			return v, err
		}
	}
}

func lone(pid int, members []int) bool { return len(members) == 1 && members[0] == pid }

func (o *Owner) membersBefore(until time.Time) ([]int, error) {
	return retryInterrupted(o.ops.Now, until, func(pid int) ([]int, error) {
		if !o.ops.Now().Before(until) {
			return nil, context.DeadlineExceeded
		}
		return o.ops.Members(pid, until)
	}, o.Trace.PID)
}

func (o *Owner) stopIfNeeded(until time.Time) {
	if o.sealed || o.lost {
		return
	}
	r := &o.Trace
	pid := r.PID
	members, err := o.membersBefore(until)
	o.record("members", nil, members, err)
	if err != nil || o.lost || r.Primary == "observation_failure" {
		return
	}
	if o.firstTerminal != nil && lone(pid, members) {
		return
	}

	// Check exclusive wait authority immediately before destructive use. A
	// natural exit between cancellation and this check is a secondary fact.
	exit, err := o.bindTerminal(retryInterrupted(o.ops.Now, until, o.ops.Exit, pid))
	o.record("authority", exit, nil, err)
	if err != nil || o.lost || o.sealed {
		return
	}
	if exit != nil {
		// The last descendant may already have retired.
		members, err = o.membersBefore(until)
		o.record("recheck", nil, members, err)
		if err != nil || lone(pid, members) {
			return
		}
	}
	if !o.ops.Now().Before(until) {
		o.record("stop_expired", nil, nil, context.DeadlineExceeded)
		return
	}
	o.record("kill", nil, nil, o.ops.Stop(pid))
}

// Confirmation requires both the exited reserved leader and no other group
// members. Repeated polling shares the original deadline with reap and absence.
func (o *Owner) settle(until time.Time) {
	pid := o.Trace.PID
	witnessed := false
	for {
		exit, err := o.bindTerminal(retryInterrupted(o.ops.Now, until, o.ops.Exit, pid))
		var members []int
		if err == nil && exit != nil {
			if !o.ops.Now().Before(until) {
				o.record("settle", exit, nil, context.DeadlineExceeded)
				return
			}
			members, err = o.membersBefore(until)
		}
		if err == nil && len(members) > 1 && !witnessed {
			// Every non-final terminal poll has another member. Save the
			// first such sample once. Any change ends polling at settle.
			o.record("settlement_poll", exit, nil, nil)
			o.record("additional", nil, members, nil)
			witnessed = true
		}
		if err != nil || exit != nil && lone(pid, members) {
			o.record("settle", exit, members, err)
			return
		}
		if !o.pauseUntil(until) {
			o.record("settle", exit, members, context.DeadlineExceeded)
			return
		}
	}
}

func (o *Owner) pauseUntil(until time.Time) bool {
	remaining := until.Sub(o.ops.Now())
	if remaining <= 0 {
		return false
	}
	o.ops.Pause(context.Background(), min(remaining, 2*time.Millisecond))
	return o.ops.Now().Before(until)
}

func (o *Owner) finishWait(until time.Time) bool {
	for {
		exit, err := retryInterrupted(o.ops.Now, until, o.ops.Reap, o.Trace.PID)
		if err == nil && exit == nil {
			if o.pauseUntil(until) {
				continue
			}
			err = errors.New("direct child unreaped at retirement deadline")
		}
		// WNOHANG without a consumed status is pending, not a new
		// non-consuming observation. Still probe absence on conflict.
		if exit != nil {
			exit, err = o.bindTerminal(exit, err)
		}
		o.record("reap", exit, nil, err)
		return exit != nil
	}
}

func (o *Owner) confirmAbsence(until time.Time) {
	for {
		err := o.ops.Absence(o.Trace.PID)
		if errors.Is(err, syscall.ESRCH) {
			o.record("absent", nil, nil, nil)
			return
		}
		if err == nil {
			// Occupancy after release is ambiguous. Do not let a subsequent
			// ESRCH erase that observation or send another signal.
			err = errors.New("group present after reap")
		}
		if errors.Is(err, syscall.EINTR) {
			if o.pauseUntil(until) {
				continue
			}
		}
		o.record("absent", nil, nil, err)
		return
	}
}

// Starting this clock twice must never extend retirement. The direct
// CTest path charges its last cancellation observation to this same window.
// The enclosing cap never moves later. Admission reserved the allowance.
func (o *Owner) beginRetirement() {
	if !o.Retiring.IsZero() {
		return
	}
	started := o.ops.Now()
	until := started.Add(o.limits.Retirement)
	if outer := o.limits.Enclosing; !outer.IsZero() && outer.Before(until) {
		until = outer
	}
	o.Retiring, o.Until = started, until
}

// Close is inert on the returned owner, including after lost authority.
func (o *Owner) Close() error {
	if o.closed || o.release == nil {
		return o.err
	}
	o.beginRetirement()
	started, until := o.Retiring, o.Until
	r := &o.Trace
	if !o.lost {
		o.stopIfNeeded(until)
	}
	if !o.lost {
		o.settle(until)
	}
	o.sealed = true
	o.record("seal", nil, nil, nil)
	if !o.lost && o.finishWait(until) {
		o.confirmAbsence(until)
	}
	// Release closes any Go-owned pidfd. It does not reap or discharge an
	// outstanding wait obligation. Never use Process.Pid after this call.
	o.record("release", nil, nil, o.release())
	r.RetirementNS = o.ops.Now().Sub(started).Nanoseconds()
	if r.RetirementNS > until.Sub(started).Nanoseconds() || !until.After(started) {
		overrun := o.limits.Overrun
		if overrun == nil {
			overrun = context.DeadlineExceeded
		}
		o.err = errors.Join(o.err, overrun)
	}
	r.Cancelled = r.Cancelled || o.ctx.Err() != nil
	r.Retired = o.err == nil && !o.lost
	o.closed = true
	return o.err
}

// Intervened reports adverse group evidence independently of retirement.
func (r Trace) Intervened() bool {
	for _, s := range r.Steps {
		if s.Operation == "additional" || s.Operation == "kill" || s.Operation == "members" && !lone(r.PID, s.Members) {
			return true
		}
	}
	return false
}
