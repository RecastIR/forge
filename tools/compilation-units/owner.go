//go:build darwin || linux

package main

import (
	"context"
	"errors"
	"fmt"
	"os"
	"os/exec"
	"os/signal"
	"syscall"
	"time"
)

const retirementBudget = time.Second

// A negative code denotes signal death. Nil means no terminal observation.
type termination struct {
	Code   int `json:"code"`
	Signal int `json:"signal"`
}

type terminalConflict string

func (c terminalConflict) Error() string { return "terminal status " + string(c) }

type observation struct {
	Conflict  terminalConflict `json:"terminal_conflict,omitempty"`
	Operation string           `json:"operation"`
	Lost      bool             `json:"ownership_lost,omitempty"`
	Exit      *termination     `json:"exit,omitempty"`
	Members   []int            `json:"members,omitempty"`
	Error     string           `json:"error,omitempty"`
}

type ownership struct {
	PID          int           `json:"pid,omitempty"`
	Primary      string        `json:"primary"`
	Cancelled    bool          `json:"cancelled"`
	Steps        []observation `json:"steps"`
	Retired      bool          `json:"retired"`
	RetirementNS int64         `json:"retirement_ns"`
}

// No callbacks own a PID. The capture goroutine alone drives this object,
// including rollback after a successful StartProcess. Tests substitute specific
// observations per instance, never global signal handlers or wait functions.
type processOps struct {
	openInput  func() (*os.File, error)
	closeInput func(*os.File) error
	exit       func(int) (*termination, error)
	members    func(int, time.Time) ([]int, error)
	stop       func(int) error
	reap       func(int) (*termination, error)
	absence    func(int) error
}

func nativeOps() processOps {
	return processOps{
		openInput: func() (*os.File, error) { return os.Open(os.DevNull) }, closeInput: (*os.File).Close,
		exit: observeExit, members: observeMembers,
		stop:    func(pid int) error { return syscall.Kill(-pid, syscall.SIGKILL) },
		reap:    reapOnce,
		absence: func(pid int) error { return syscall.Kill(-pid, 0) },
	}
}

func reapOnce(pid int) (*termination, error) {
	var status syscall.WaitStatus
	got, err := syscall.Wait4(pid, &status, syscall.WNOHANG, nil)
	if err != nil || got == 0 {
		return nil, err
	}
	if got != pid {
		return nil, fmt.Errorf("unexpected wait identity %d", got)
	}
	if status.Exited() {
		return &termination{Code: status.ExitStatus()}, nil
	}
	if status.Signaled() {
		return &termination{Code: -1, Signal: int(status.Signal())}, nil
	}
	return nil, fmt.Errorf("unexpected nonterminal wait status %d", status)
}

type processOwner struct {
	ops                  processOps
	row                  *command
	child                *os.Process
	ctx                  context.Context
	closed, lost, sealed bool
	firstTerminal        *termination
	err                  error
}

// bindTerminal takes a snapshot before calling any other observer. Only the
// first terminal result is authoritative, even if it arrived after a timeout.
// A failed query says nothing about whether a reserved result disappeared.
func (o *processOwner) bindTerminal(exit *termination, err error) (*termination, error) {
	if err != nil {
		return nil, err
	}
	if exit == nil {
		if o.firstTerminal != nil {
			return nil, terminalConflict("disappeared")
		}
		return nil, nil
	}

	snapshot := *exit
	if o.firstTerminal == nil {
		o.firstTerminal = &snapshot
	} else if snapshot != *o.firstTerminal {
		return &snapshot, terminalConflict("changed")
	}
	return o.firstTerminal, nil
}

func (o *processOwner) record(op string, exit *termination, members []int, err error) {
	step := observation{Operation: op, Exit: exit, Members: members}
	if err != nil {
		step.Error = err.Error()
		step.Conflict, _ = err.(terminalConflict)
		o.err = errors.Join(o.err, fmt.Errorf("%s: %w", op, err))
		if errors.Is(err, syscall.ECHILD) {
			step.Lost = true
			o.lost = true
		}
	}
	r := &o.row.Owner
	r.Steps = append(r.Steps, step)
}

func (o *processOwner) run(ctx context.Context, timeout time.Duration, stdout, stderr *os.File) error {
	o.ctx = ctx
	row := o.row
	r := &row.Owner
	if ctx.Err() != nil {
		r.Primary, r.Cancelled = "cancelled", true
		return ctx.Err()
	}
	if signal.Ignored(syscall.SIGCHLD) {
		r.Primary = "owner_failure"
		return errors.New("ignored SIGCHLD cannot reserve child identity")
	}
	stdin, err := o.ops.openInput()
	if err != nil {
		r.Primary = "owner_failure"
		return err
	}
	// Preserve Cmd's argv[0], directory-sensitive PWD and inherited environment.
	cmd := exec.Command(row.Executable.Path, row.Argv[1:]...)
	cmd.Dir = row.Directory
	deadline := time.Now().Add(timeout)
	if ctx.Err() != nil {
		r.Primary, r.Cancelled = "cancelled", true
		return errors.Join(ctx.Err(), stdin.Close())
	}
	o.child, err = os.StartProcess(cmd.Path, cmd.Args, &os.ProcAttr{Dir: cmd.Dir, Env: cmd.Environ(),
		Files: []*os.File{stdin, stdout, stderr}, Sys: &syscall.SysProcAttr{Setsid: true}})
	closeErr := o.ops.closeInput(stdin)
	if err != nil {
		r.Primary, row.Error = "launch_failure", err.Error()
		o.record("launch", nil, nil, err)
		return errors.Join(o.err, closeErr)
	}
	r.PID = o.child.Pid
	o.record("acquire", nil, nil, closeErr)
	if r.PID <= 1 || closeErr != nil {
		r.Primary = "owner_failure"
		if r.PID <= 1 {
			o.lost = true
			o.err = errors.Join(o.err, errors.New("invalid leader identity"))
		}
	} else {
		o.waitForOutcome(deadline)
	}
	return o.retire()
}

func (o *processOwner) waitForOutcome(deadline time.Time) {
	row := o.row
	r := &row.Owner
	for {
		// A stop request always gets a final non-consuming observation. Preserve
		// a visible natural exit even when admission is vetoed by a concurrent stop.
		r.Cancelled = o.ctx.Err() != nil
		row.TimedOut = !time.Now().Before(deadline)
		exit, err := o.bindTerminal(o.ops.exit(r.PID))
		if exit != nil || err != nil {
			row.TimedOut = !time.Now().Before(deadline)
			r.Cancelled = o.ctx.Err() != nil
		}
		if errors.Is(err, syscall.EINTR) && !row.TimedOut && !r.Cancelled {
			continue
		}
		if exit != nil || err != nil || r.Cancelled || row.TimedOut {
			o.record("observe", exit, nil, err)
			switch {
			case err != nil:
				r.Primary = "observation_failure"
			case exit != nil:
				code := exit.Code
				row.ReturnCode = &code
				r.Primary = "exited"
				if exit.Signal != 0 {
					r.Primary = "signaled"
					row.Error = fmt.Sprintf("signal: %s", syscall.Signal(exit.Signal))
				} else if code != 0 {
					row.Error = fmt.Sprintf("exit status %d", code)
				}
			case r.Cancelled:
				r.Primary = "cancelled"
			default:
				r.Primary = "timeout"
			}
			return
		}
		select {
		case <-o.ctx.Done():
		case <-time.After(min(time.Millisecond, max(0, time.Until(deadline)))):
		}
	}
}

func retryInterrupted[T any](until time.Time, f func(int) (T, error), pid int) (T, error) {
	for {
		v, err := f(pid)
		if !errors.Is(err, syscall.EINTR) || !time.Now().Before(until) {
			return v, err
		}
	}
}

func lone(pid int, members []int) bool { return len(members) == 1 && members[0] == pid }

func (o *processOwner) membersBefore(until time.Time) ([]int, error) {
	return retryInterrupted(until, func(pid int) ([]int, error) {
		if !time.Now().Before(until) {
			return nil, context.DeadlineExceeded
		}
		return o.ops.members(pid, until)
	}, o.row.Owner.PID)
}

func (o *processOwner) stopIfNeeded(until time.Time) {
	r := &o.row.Owner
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
	exit, err := o.bindTerminal(retryInterrupted(until, o.ops.exit, pid))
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
	if !time.Now().Before(until) {
		o.record("stop_expired", nil, nil, context.DeadlineExceeded)
		return
	}
	o.record("kill", nil, nil, o.ops.stop(pid))
}

// Confirmation requires both the exited reserved leader and no other group
// members. Repeated polling shares the original deadline with reap and absence.
func (o *processOwner) settle(until time.Time) {
	pid := o.row.Owner.PID
	witnessed := false
	for {
		exit, err := o.bindTerminal(retryInterrupted(until, o.ops.exit, pid))
		var members []int
		if err == nil && exit != nil {
			if !time.Now().Before(until) {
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
		if !pauseUntil(until) {
			o.record("settle", exit, members, context.DeadlineExceeded)
			return
		}
	}
}

func pauseUntil(until time.Time) bool {
	remaining := time.Until(until)
	if remaining <= 0 {
		return false
	}
	time.Sleep(min(remaining, 2*time.Millisecond))
	return time.Now().Before(until)
}

func (o *processOwner) finishWait(until time.Time) bool {
	for {
		exit, err := retryInterrupted(until, o.ops.reap, o.row.Owner.PID)
		if err == nil && exit == nil {
			if pauseUntil(until) {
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

func (o *processOwner) confirmAbsence(until time.Time) {
	for {
		err := o.ops.absence(o.row.Owner.PID)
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
			if pauseUntil(until) {
				continue
			}
		}
		o.record("absent", nil, nil, err)
		return
	}
}

func (o *processOwner) retire() error {
	if o.closed {
		return o.err
	}
	started := time.Now()
	until := started.Add(retirementBudget)
	r := &o.row.Owner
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
	o.record("release", nil, nil, o.child.Release())
	r.RetirementNS = time.Since(started).Nanoseconds()
	if r.RetirementNS > retirementBudget.Nanoseconds() {
		o.err = errors.Join(o.err, errors.New("retirement exceeded one second"))
	}
	r.Cancelled = r.Cancelled || o.ctx.Err() != nil
	r.Retired = o.err == nil && !o.lost
	o.closed = true
	return o.err
}

func (r ownership) clean() bool {
	if !r.Retired || r.Cancelled || r.Primary != "exited" {
		return false
	}
	for _, s := range r.Steps {
		if s.Operation == "additional" || s.Operation == "kill" || s.Operation == "members" && !lone(r.PID, s.Members) {
			return false
		}
	}
	return true
}
