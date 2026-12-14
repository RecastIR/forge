//go:build darwin || linux

package main

import (
	"context"
	"errors"
	"fmt"
	"os"
	"os/exec"
	"syscall"
	"time"

	"github.com/RecastIR/forge/tools/internal/reservedwait"
)

const retirementBudget = time.Second

// These names and fields preserve the coupled native v5 and preparation
// v3 representation. Only the BUILD validator interprets their eligibility.
type termination = reservedwait.Termination
type observation = reservedwait.Observation
type ownership = reservedwait.Trace
type terminalConflict = reservedwait.Conflict
type processOps = reservedwait.Platform

func nativeOps() processOps { return reservedwait.Native() }

type processOwner struct {
	ops   processOps
	row   *command
	owner *reservedwait.Owner
}

func (o *processOwner) run(ctx context.Context, timeout time.Duration, stdout, stderr *os.File) error {
	row := o.row
	// Preserve Cmd's argv[0], directory-sensitive PWD and inherited environment.
	cmd := exec.Command(row.Executable.Path, row.Argv[1:]...)
	cmd.Dir = row.Directory
	launch := reservedwait.Launch{Path: cmd.Path, Args: cmd.Args, Dir: cmd.Dir, Env: cmd.Environ(),
		Stdout: stdout, Stderr: stderr, Session: true}
	owner, err := o.ops.Run(ctx, launch, reservedwait.Limits{Execution: &timeout, Retirement: retirementBudget, Overrun: errors.New("retirement exceeded one second")})
	o.owner = owner
	row.Owner, row.TimedOut = owner.Trace, owner.TimedOut
	if row.Owner.Primary == "launch_failure" {
		row.Error = row.Owner.Steps[0].Error
	}
	if x := owner.Terminal; x != nil {
		code := x.Code
		row.ReturnCode = &code
		if x.Signal != 0 {
			row.Error = fmt.Sprintf("signal: %s", syscall.Signal(x.Signal))
		} else if code != 0 {
			row.Error = fmt.Sprintf("exit status %d", code)
		}
	}
	return err
}

func clean(r ownership) bool {
	return r.Retired && !r.Cancelled && r.Primary == "exited" && !r.Intervened()
}
