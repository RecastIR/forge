package cteststage

import (
	"context"
	"crypto/sha256"
	"encoding/json/v2"
	"errors"
	"fmt"
	"os"
	"slices"
	"strings"
	"syscall"
	"time"

	"github.com/RecastIR/forge/tools/internal/reservedwait"
)

// RunLive never decodes replay observations. Only one report is live at once.
func (o Owner) RunLive(ctx context.Context, l Live) int {
	scopes := []string{l.Scope}
	if l.Scope == "native" {
		scopes = []string{"dev", "sanitize"}
	}
	if l.Scope == "release" && !slices.Equal(strings.Split(strings.TrimSuffix(strings.TrimPrefix(l.ReleaseFilter, "^("), ")$"), "|"), o.Selection.Release) {
		fmt.Fprintln(o.Stderr, "Release filter differs from the original selection")
		return 2
	}
	for _, preset := range scopes {
		if ctx.Err() != nil {
			return 130
		}
		p, err := l.plan(preset)
		if err != nil {
			fmt.Fprintln(o.Stderr, err)
			return 2
		}
		if err := l.authorized(p); err != nil {
			fmt.Fprintln(o.Stderr, err)
			return 2
		}
		if status := o.liveStage(ctx, l, p); status != 0 {
			return status
		}
	}
	if ctx.Err() != nil {
		return 130
	}
	return 0
}

func (o Owner) liveStage(ctx context.Context, l Live, p plan) int {
	dir := l.Evidence + "/" + p.Gate
	if err := os.Mkdir(dir, 0700); err != nil {
		fmt.Fprintln(o.Stderr, err)
		return 5
	}
	start := o.Now()
	pub := publication{Config: l.Config, now: o.Now}
	pub.Timing = p.Timing
	if p.Provision {
		pub.write(pub.Timing, "stage\tseconds\texit_code\n", true)
		if pub.err != nil {
			fmt.Fprintln(o.Stderr, pub.err)
			return 5
		}
	}
	stat := p.directory.Sys().(*syscall.Stat_t)
	r := observation{Revision: l.Revision, SourceSHA: l.SourceSHA, Directory: p.dir, Preset: p.Gate, Config: p.config, RunID: l.RunID,
		RegistrationOnly: l.RegistrationOnly, Fixture: l.Fixture, Device: uint64(stat.Dev), Inode: stat.Ino, Workers: p.Workers}
	a := operation{plan: p, live: l, record: &r, platform: reservedwait.Native()}
	err := a.run(ctx, o)
	if a.lock != nil {
		defer a.lock.Close()
	}
	if err != nil {
		r.Failure = err.Error()
		if _, writeErr := fmt.Fprintln(o.Stderr, "live CTest:", err); writeErr != nil {
			pub.failure(writeErr)
		}
	}
	// The Python workflow emits configure/build timings. Never replay them.
	if e := r.Execution; e.Exit != nil {
		label := p.Gate + " " + p.config + " CTest"
		elapsed := e.Completed.Sub(e.Started).Seconds()
		pub.write(pub.Summary, fmt.Sprintf("- %s took %.1fs (exit %d)\n", label, elapsed, *e.Exit), false)
		pub.write(pub.Timing, fmt.Sprintf("%s\t%.1f\t%d\n", label, elapsed, *e.Exit), false)
	}
	var result Result
	if l.RegistrationOnly {
		result.External = r.Make.status()
		result.Status = result.External
		if ctx.Err() != nil {
			result.Status = 130
		} else if err == nil {
			if check := a.check(); check != nil {
				err = check
				r.Failure = check.Error()
			}
		}
		if err != nil && result.Status == 0 {
			result.Status = 1
		}
		result = pub.finish(result, o.Stderr)
	} else {
		result = o.liveOutcome(ctx, &a, &pub, start, err)
	}
	r.Status, r.External, r.Inspection, r.Oracle = result.Status, result.External, result.Inspection, result.Oracle
	// A lack of guest markers alone cannot settle an interrupted producer.
	// Only the intact, normally completed path releases a claim.
	if _, claimErr := os.Lstat(p.dir + "/.ctest-unsettled"); !errors.Is(claimErr, os.ErrNotExist) {
		r.Quarantined = true
	}
	if a.lock != nil {
		r.Quarantined = !r.mayRelease(l, p.Gate, err, ctx.Err(), a.checkEvidence)
		if r.Quarantined && r.Status == 0 {
			r.Failure = "settlement unverified, preserve this build and use a fresh root"
			fmt.Fprintln(o.Stderr, r.Failure)
			r.Status = 1
		}
	}
	raw, e := json.Marshal(r, json.Deterministic(true))
	if e == nil {
		e = writeNew(dir+"/outcome.json", append(raw, '\n'))
	}
	if e != nil {
		fmt.Fprintln(o.Stderr, e)
		if r.Status == 0 {
			return 5
		}
	}
	if e == nil && a.lock != nil && !r.Quarantined {
		if ctx.Err() != nil {
			return 130
		}
		if e = a.verifyLock(a.lock); e == nil {
			e = a.claim.verify()
		}
		if e == nil {
			e = os.Remove(p.dir + "/.ctest-unsettled")
		}
		if e != nil {
			fmt.Fprintln(o.Stderr, e)
			return 5
		}
	}
	return r.Status
}

func (a *operation) run(ctx context.Context, o Owner) error {
	m, err := o.startMake(ctx, a.live, a.plan)
	if err != nil {
		return err
	}
	// A lost enclosing owner requests cancellation. Only the CTest owner can intervene.
	child, cancel := context.WithCancel(ctx)
	defer cancel()
	go func() {
		select {
		case <-m.done:
			cancel()
		case <-child.Done():
		}
	}()
	a.lock, a.state, err = receive(m.link)
	r := a.record
	if err == nil {
		r.Owner = a.state.PID
		raw, _ := json.Marshal(a.state.Environment, json.Deterministic(true))
		r.EnvironmentSHA = fmt.Sprintf("%x", sha256.Sum256(raw))
		err = a.preflight(child, o)
		if a.live.RegistrationOnly {
			if err == nil {
				err = a.check()
			}
		} else {
			if err == nil {
				err = a.execute(child, o)
			}
		}
	}
	_, ack := fmt.Fprintln(m.link, r.acknowledgement(a.live.RegistrationOnly, err))
	m.link.Close()
	<-m.done
	r.Make = m.outcome
	return errors.Join(err, ack)
}

// mayRelease is the only path that lifts a build-root claim. Real guest
// settlement requires independent evidence. Registration and bounded
// synthetic fixtures are the only releasable operations. An unresolved
// retirement keeps the claim even when every other check passes. Handle
// release and descriptor closure are local cleanup, never settlement.
func (r *observation) mayRelease(l Live, gate string, err, cancelled error, evidence func() error) bool {
	if err != nil || cancelled != nil || r.Status != 0 || r.Make.status() != 0 {
		return false
	}
	return r.releasable(l, gate) && (l.RegistrationOnly || evidence() == nil)
}

// acknowledgement is the status reported to Make. A zero exit without
// confirmed retirement cannot acknowledge success. A successful
// registration-only operation has always settled its listing. Check that
// directly rather than relying on the error alone.
func (r *observation) acknowledgement(registrationOnly bool, err error) int {
	if registrationOnly && err == nil && r.Registration.settled() {
		return 0
	}
	if r.Execution.Exit != nil && (*r.Execution.Exit != 0 || r.Execution.settled()) {
		return *r.Execution.Exit
	}
	if r.Registration.Exit != nil && *r.Registration.Exit != 0 {
		return *r.Registration.Exit
	}
	return 1
}

func (o Owner) liveOutcome(ctx context.Context, a *operation, pub *publication, start time.Time, err error) Result {
	r := a.record
	name := a.Gate
	if name == "dev" {
		name = "debug"
	}
	status := r.Make.status()
	if status == 0 {
		status = r.Execution.status()
	}
	if ctx.Err() != nil && (r.Make.Exit == nil || *r.Make.Exit == 0 || *r.Make.Exit == -int(syscall.SIGKILL)) &&
		(r.Execution.Exit == nil || *r.Execution.Exit <= 0) {
		status = 130
	}
	result := Result{Preset: a.Gate, External: status, Status: status}
	if r.Execution.Exit == nil || !r.Execution.settled() || ctx.Err() != nil || a.lock == nil {
		if result.Status == 0 {
			result.Status = 1
		}
		pub.record(name, start, result.Status)
		return pub.finish(result, o.Stderr)
	}
	if e := a.verifyLock(a.lock); e != nil {
		if result.Status == 0 {
			result.Status = 1
		}
		fmt.Fprintln(o.Stderr, e)
		pub.record(name, start, result.Status)
		return pub.finish(result, o.Stderr)
	}
	row := Completion{Preset: a.Gate, RunID: a.RunID, BuildRoot: a.live.BuildRoot, ReportSHA: r.ReportSHA, PreflightSHA: r.PreflightSHA}
	verify := func() error {
		if err != nil && status == 0 {
			return err
		}
		return a.checkEvidence()
	}
	if e := verify(); e != nil {
		r.Failure = e.Error()
		row.ReportSHA = ""
	}
	before := time.Now()
	result = o.finishStage(ctx, a.live.Config, row, result, pub, a.dir, name, start, verify, r)
	r.Publication = time.Since(before).Nanoseconds() - r.Admission - r.Recheck
	return result
}
