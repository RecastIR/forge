package q5b

import (
	"encoding/json"
	"slices"
	"strings"
	"testing"
)

const driver = "dev/native_console#0"
const publicationID = "dev/native_console#1584"

type waitingLane struct {
	Driver, Request, Use, Tail string
	Start                      int64 `json:"start_ns"`
	Arrival                    int64 `json:"enqueue_ns"`
}

type probeRule struct {
	Source, Request, Purpose string
	Enqueue                  int64 `json:"enqueue_ns"`
	Cancel                   int64 `json:"cancel_ns"`
}

type ownership struct {
	Focal  struct{ Request, Driver string }
	Waiter struct{ Source, Request, Driver string }
	Probes []probeRule
}

func (r *record) inject(id, purpose string) {
	p := r.probe
	insist(p != nil && p.Request == id && p.Purpose == purpose && p.Enqueue == r.at, "unsupported queue probe "+id)
	r.request(id)
}

// Reconcile the actual enqueues before any adverse alteration to cleanup.
// Drivers that started but never reached the FIFO still owe retirement.
func (t *table) reconcile(r *record, source string, started bool) (seq, []string) {
	d := t.cfg.Synthetic.Dispatch
	f, w := t.roles.Focal, t.roles.Waiter
	insist(f.Request == d.Focal && f.Driver == driver, "console binding")
	var owners []string
	if started {
		owners = []string{driver, d.Companion}
	}
	participants := seq{}
	seen := map[string]bool{}
	for _, entry := range r.queue {
		q := entry.(seq)
		at, id, op := q[0].(int64), q[1].(string), q[2].(string)
		if op != "enqueue" {
			continue
		}
		insist(started && !seen[id], "queue participant "+id)
		seen[id] = true
		switch id {
		case f.Request:
			participants = append(participants, seq{at, id, "driver", f.Driver})
		case w.Request:
			insist(source == w.Source && len(r.wait) > 3 && r.wait[0] == id && r.wait[3] == at, "waiter binding")
			owners = append(owners, w.Driver)
			participants = append(participants, seq{at, id, "driver", w.Driver})
		case d.Cheap:
			insist(r.probe != nil && id == r.probe.Request && at == r.probe.Enqueue, "unbound probe "+id)
			participants = append(participants, seq{at, id, "queue-only-probe", nil})
		default:
			panic("unclassified enqueue " + id)
		}
	}
	insist(seen[w.Request] == (source == w.Source) && seen[w.Request] == (r.wait != nil), "image ownership")
	if r.probe != nil {
		r.checkProbe(t.plan[d.Cheap], t.plan[d.Focal].window())
	}
	return participants, owners
}

func (r *record) checkProbe(borrowed *row, primary int64) {
	p := r.probe
	insist(borrowed != nil && borrowed.ID == p.Request && borrowed.Identity.Kind == "rejected-lift" &&
		borrowed.window() == 10*sec && borrowed.window() < primary, "probe cost")
	want := []string{"enqueue", "cancel"}
	if p.Purpose == "fifo" {
		want = []string{"enqueue", "bypass", "cancel"}
	}
	var ops []string
	for _, raw := range r.queue {
		q := raw.(seq)
		if q[1] == p.Request {
			ops = append(ops, q[2].(string))
			if q[2] == "cancel" {
				insist(q[0] == r.cut && r.cut == p.Cancel, "probe cancellation")
			}
		}
	}
	insist(slices.Equal(ops, want), "probe transitions")
	for _, item := range r.launches {
		insist(item.(seq)[0] != p.Request, "probe launch")
	}
	for _, item := range r.events {
		label := item.(seq)[0].(string)
		insist(!strings.HasPrefix(label, "image_") && !strings.HasPrefix(label, p.Request), "probe service")
	}
}

// The FIFO owns only the admission decision. A closure cannot dispose of
// a running child, consume an earlier intent or issue a second grant.
func (r *record) admit(id, action string) bool {
	if r.stop.stage != "" || (r.probe != nil && id == r.probe.Request && action != "enqueue") {
		return false
	}
	r.transition(r.at, id, action)
	return true
}

func (r *record) transition(at int64, id, what string) {
	if n := len(r.queue); n > 0 {
		insist(r.queue[n-1].(seq)[0].(int64) <= at, "queue order")
	}
	r.queue = append(r.queue, seq{at, id, what})
}

func (r *record) request(id string) {
	insist(r.admit(id, "enqueue"), "enqueue closed")
	r.pending = append(r.pending, id)
}

func (r *record) close(at int64, why decision) {
	if r.stop.stage != "" {
		return
	}
	r.stop = why
	r.cut = at
	r.transition(at, "*", "stop")
	for _, id := range r.pending {
		r.transition(at, id, "cancel")
	}
	r.pending = nil
}

func (r *record) refuse(stage, reason, account, id string, deficit int64) bool {
	r.close(r.at, decision{stage, reason, account, id, deficit})
	return false
}

type alarm struct {
	at    int64
	cause decision
}

// Process due timers before returning control to any admission point.
// Simultaneous expiries follow the frozen plan order (console, then stack).
func (r *record) through(until int64, alarms ...alarm) bool {
	insist(until >= r.at, "reversed clock")
	var first alarm
	for _, a := range append(alarms, r.stack) {
		if a.at > 0 && a.at <= until && (first.at == 0 || a.at < first.at) {
			first = a
		}
	}
	if first.at != 0 {
		r.close(first.at, first.cause)
	}
	r.at = until
	return r.stop.stage == ""
}

func (r *record) watchdog(id, stage, account string, expiry, observation int64) alarm {
	if observation < expiry {
		return alarm{}
	}
	r.late = append(r.late, seq{id, expiry, observation, observation - expiry})
	return alarm{expiry, decision{stage, "watchdog", account, id, observation - expiry}}
}

func (t *table) waiter(r *record, b budget, w waitingLane) {
	d := b.d
	lane, link, use, tail := t.plan[w.Driver], t.plan[w.Request], t.plan[w.Use], t.plan[w.Tail]
	insist(lane.Identity.Kind == "driver" && slices.Contains(lane.After, d.Shared) &&
		link.Identity.Kind == "link" && use.Identity.Kind == "guest-return" && len(use.Inputs.Products) == 1 &&
		slices.Equal(use.After, []string{link.ID}) && slices.Equal(tail.After, []string{use.ID}), "image edge")
	for _, ref := range use.Inputs.Products {
		insist(ref == link.ID, "first use")
	}
	slots := t.cfg.Workers["dev"]
	locks := map[string]bool{}
	for _, id := range []string{driver, d.Companion, w.Driver} {
		var props struct {
			Cost   int64    `json:"PROCESSORS"`
			Serial string   `json:"RUN_SERIAL"`
			Locks  []string `json:"RESOURCE_LOCK"`
		}
		must(json.Unmarshal(t.plan[id].Inputs.Properties, &props))
		slots -= max(1, props.Cost)
		insist(slots >= 0 && props.Serial != "TRUE", "waiter slot")
		for _, k := range props.Locks {
			insist(!locks[k], "waiter lock")
			locks[k] = true
		}
	}
	protected := add(link.window(), use.window(), b.cleanup, b.cleanup)
	suffix := add(tail.window(), b.cleanup, d.Hold["assertions"], d.Hold["teardown"], d.Hold["publication"])
	need := add(w.Arrival, protected, suffix)
	job := add(need, b.cleanup, d.Hold["required_job_suffix"], d.Hold["transfer"], d.Hold["readback"], d.Hold["finalization"])
	end := add(w.Start, lane.window())
	insist(w.Start <= w.Arrival && need <= end && job <= b.jobEnd && add(job, d.Hold["custody"]) <= b.wall, "waiter budget")
	r.wait = seq{w.Request, w.Use, w.Start, w.Arrival, end, protected, suffix, end - need, b.jobEnd - job, b.wall - job - d.Hold["custody"]}
	insist(r.through(w.Arrival), "late waiter")
	r.request(w.Request)
}

func (r *record) retire(label, id string, origin, begin, span, allowance int64, reason string) {
	cutoff := add(origin, allowance)
	var start, finish any
	state := "open"
	if reason == "" || reason == "unconfirmed" {
		start = begin
		end := r.interval(label, begin, span)
		finish = end
		state = "confirmed"
		if end >= cutoff {
			state = "late"
			reason = "cutoff"
		} else if reason != "" {
			state = "unconfirmed"
		}
	}
	r.owners = append(r.owners, seq{id, cutoff, start, finish, state, reason})
}

// Charge each exclusive interval once. Include the physical child instead
// of adding it to a second copy of the enclosing driver's elapsed time.
func (r *record) costs(shared string) obj {
	var busy, workers, retired, retireWall, high, cleanupHigh, end int64
	spans := slices.Clone(r.events)
	slices.SortStableFunc(spans, func(a, b any) int {
		x, y := a.(seq)[1].(int64), b.(seq)[1].(int64)
		if x < y {
			return -1
		}
		if x > y {
			return 1
		}
		return 0
	})
	for _, item := range spans {
		v := item.(seq)
		if v[2] == nil {
			continue
		}
		name, lo, hi := v[0].(string), v[1].(int64), v[2].(int64)
		end = max(end, hi)
		if name == "job_offset" || name == "custody" {
			continue
		}
		busy = add(busy, max(0, hi-max(lo, high)))
		high = max(high, hi)
		weight := int64(1)
		switch name {
		case "build":
			weight = 3
		case shared:
			weight = 2
		case "external_queue", "gap", "prework":
			weight = 0
		}
		if weight > 0 {
			workers = add(workers, units(hi-lo, weight))
		}
		if strings.HasSuffix(name, "_cleanup") || strings.HasSuffix(name, ".drain") || strings.HasSuffix(name, ".settlement") {
			retired = add(retired, hi-lo)
			retireWall = add(retireWall, max(0, hi-max(lo, cleanupHigh)))
			cleanupHigh = max(cleanupHigh, hi)
		}
	}
	return obj{"job_observed_ns": busy, "job_end_ns": high, "allocation_end_ns": end, "worker_ns": workers,
		"retirement_wall_ns": retireWall, "retirement_worker_ns": retired}
}

func refused(f func()) (why any) {
	defer func() { why = recover() }()
	f()
	return nil
}

func TestClosure(t *testing.T) {
	probe := record{probe: &probeRule{Request: "comparison", Purpose: "fifo"}}
	probe.inject("comparison", "fifo")
	if probe.admit("comparison", "grant") || probe.admit("comparison", "start") {
		t.Fatal("queue probe admitted")
	}

	var owners table
	owners.cfg.Synthetic.Dispatch.Focal, owners.cfg.Synthetic.Dispatch.Cheap = "focal", "cheap"
	owners.roles.Focal.Request, owners.roles.Focal.Driver = "focal", driver
	owners.roles.Waiter.Request = "image"
	for _, c := range []struct {
		why   string
		queue seq
	}{
		{"unclassified enqueue other", seq{seq{int64(1), "focal", "enqueue"}, seq{int64(1), "other", "enqueue"}}},
		{"queue participant focal", seq{seq{int64(1), "focal", "enqueue"}, seq{int64(2), "focal", "enqueue"}}},
		{"unbound probe cheap", seq{seq{int64(1), "focal", "enqueue"}, seq{int64(1), "cheap", "enqueue"}}},
	} {
		if why := refused(func() { owners.reconcile(&record{queue: c.queue}, "", true) }); why != c.why {
			t.Fatal("accepted participant", c.why, why)
		}
	}

	r := record{}
	r.request("granted")
	r.request("queued")
	r.through(1)
	if !r.admit("granted", "grant") {
		t.Fatal("premature refusal")
	}
	a := alarm{5, decision{"primary", "watchdog", "command", "child", 0}}
	r.stack = alarm{4, decision{"companion", "watchdog", "suite", "stack", 1}}
	if !r.through(3, a) {
		t.Fatal("premature stop")
	}
	for _, at := range []int64{4, 5, 6} {
		if r.through(at, a) || r.admit("queued", "grant") || r.admit("granted", "start") || r.admit("fresh", "enqueue") {
			t.Fatal("admission during retirement", at)
		}
	}
	if r.cut != 4 || len(r.pending) != 0 || len(r.queue) != 6 || r.stop.id != "stack" {
		t.Fatal("earliest stop must close once")
	}
	for _, item := range r.queue[4:] {
		if item.(seq)[0] != int64(4) || item.(seq)[2] != "cancel" {
			t.Fatal(item)
		}
	}
}

// The additional challenges change one claimed observation or rule. Derive
// the ledger, costs, aggregate disposition and seal from the changed copy.
func (r *record) sealCosts(data, summary obj, shared, change string, expected []string) {
	// Verify the honest owner set before injecting any omission or substitution.
	insist(len(expected) == len(r.owners), "missing retirement")
	for i, id := range expected {
		v := r.owners[i].(seq)
		insist(v[0] == id, "retirement owner")
		if v[4] == "open" {
			insist(v[2] == nil && v[3] == nil && v[5] != "", "open reason")
			continue
		}
		matched := 0
		label := []string{"driver_cleanup", "companion_cleanup", "image_cleanup"}[i]
		for _, raw := range r.events {
			event := raw.(seq)
			if event[0] == label {
				insist(event[1] == v[2] && event[2] == v[3], "interval differs")
				matched++
			}
		}
		insist(matched == 1, "cleanup charge")
	}

	switch change {
	case "omit-driver", "duplicate-driver-cost", "substitute-driver":
		for i, x := range r.events {
			v := x.(seq)
			if v[0] != "driver_cleanup" {
				continue
			}
			switch change {
			case "omit-driver":
				r.events = slices.Delete(r.events, i, i+1)
				r.owners = r.owners[1:]
			case "duplicate-driver-cost":
				r.events = append(r.events, v)
				r.owners = append(r.owners, r.owners[0])
			case "substitute-driver":
				v[0] = "companion_cleanup"
				r.owners[0].(seq)[0] = r.owners[1].(seq)[0]
			}
			break
		}
	case "gap-start", "expiry-start":
		at := r.cut
		if change == "gap-start" {
			at = add(at, 50_000_000)
		}
		id := r.wait[0].(string)
		r.queue = slices.Insert(r.queue, len(r.queue)-1, any(seq{at, id, "start"}))
		r.events = append(r.events, seq{id, at, nil})
		data["foreign_start"] = seq{id, at, "outstanding"}
	}
	data["events"], data["retirements"], data["queue"] = r.events, r.owners, r.queue
	data["costs"] = r.costs(shared)
	settlement := data["q4a"].(string)
	var closeAt int64
	for _, x := range r.owners {
		v := x.(seq)
		if v[4] != "confirmed" {
			settlement = "held"
		}
		if v[3] != nil {
			closeAt = max(closeAt, v[3].(int64))
		}
	}
	if data["foreign_start"] != nil {
		settlement = "held"
	}
	if change == "premature" || change == "credit-unconfirmed" {
		settlement = "confirmed"
	}
	if change == "early-confirm" {
		closeAt = r.owners[0].(seq)[2].(int64)
	}
	summary["settlement"] = settlement
	summary["settled_ns"] = nil
	if settlement == "confirmed" && len(r.owners) > 0 {
		summary["settled_ns"] = closeAt
	}
	summary["ledger"] = digest(canonical(data))
}
