package q5b

import (
	"bytes"
	"encoding/hex"
	"encoding/json"
	"os"
	"path/filepath"
	"testing"
)

type stimulus struct {
	ID, Change string
	Event      event
}
type event struct {
	Ahead                             int64  `json:"companion_ahead_ns"`
	DriverNS                          *int64 `json:"driver_ns"`
	DriverOpen                        bool   `json:"driver_open"`
	Unconfirmed                       bool   `json:"driver_unconfirmed"`
	Waiter                            bool
	Wait                              waitingLane
	Authority, Clock, Missing, Action string
	Generation                        int64
	Queue                             int64 `json:"queue_ns"`
	Post                              int64 `json:"post_ns"`
	Prework                           int64 `json:"prework_ns"`
	Final                             int64 `json:"final_extra_ns"`
	Custody                           int64 `json:"custody_extra_ns"`
	Companion                         int64 `json:"companion_ns"`
	Primary                           int64 `json:"primary_ns"`
	Publication                       int64 `json:"publication_ns"`
	Delay                             int64 `json:"use_delay_ns"`
}
type table struct {
	resultMatches bool
	cfg           limits
	roles         ownership
	plan          map[string]*row
	rights        map[string]*journal
}
type decision struct {
	stage, reason, account, id string
	deficit                    int64
}
type record struct {
	at, cut                         int64
	stack                           alarm
	pending                         []string
	probe                           *probeRule
	late, owners, wait              seq
	checks, events, queue, launches seq
	proof                           seq
	stop                            decision
}

func (r *record) interval(label string, at, span int64) int64 {
	end := add(at, span)
	r.events = append(r.events, seq{label, at, end})
	return end
}

type budget struct {
	d                                                                          scenario
	e                                                                          event
	primary, use, cleanup, enq, remaining, anchor, deadline, job, jobEnd, wall int64
	why                                                                        string
}

// Recompute the disjoint suffix at the point of consumption. Unknown costs
// remain null for every affected account.
func (costs budget) check(r *record, stage string, now int64) bool {
	d, e := costs.d, costs.e
	b, cleanup := d.Hold, costs.cleanup
	id, window := d.Focal, costs.primary
	reserves := times{"use.drain": b["drain"], "use.settlement": cleanup - b["drain"]}
	if stage == "use" {
		id, window = d.Use, costs.use
	} else {
		reserves["build.drain"] = b["drain"]
		reserves["build.settlement"] = cleanup - b["drain"]
		reserves["first_use"] = costs.use
	}
	accounts, failures := seq{}, seq{}
	account := func(name string, anchor, expires int64) {
		items := obj{}
		cost := add(now, window)
		unknown := false
		for k, n := range reserves {
			if k == e.Missing || (e.Missing == "settlement" && (k == "build.settlement" || k == "use.settlement")) {
				items[k] = nil
				unknown = true
			} else {
				items[k] = n
				cost = add(cost, n)
			}
		}
		var slack any
		if name == "permit" && costs.why != "" {
			accounts = append(accounts, seq{name, anchor, nil, window, items, nil})
			failures = append(failures, seq{name, costs.why, int64(0)})
			return
		}
		if unknown {
			failures = append(failures, seq{name, "unknown", int64(0)})
		} else {
			slack = expires - cost
			if cost > expires {
				failures = append(failures, seq{name, "insufficient", cost - expires})
			}
		}
		accounts = append(accounts, seq{name, anchor, expires, window, items, slack})
	}
	account("permit", costs.enq, add(costs.enq, costs.remaining))
	for _, name := range []string{"assertions", "teardown", "publication"} {
		reserves[name] = b[name]
	}
	account("suite", costs.anchor, costs.deadline)
	reserves["driver_cleanup"] = cleanup
	for _, name := range []string{"required_job_suffix", "transfer", "readback", "finalization"} {
		reserves[name] = b[name]
	}
	reserves["finalization"] = add(reserves["finalization"], e.Final)
	account("job", costs.job, costs.jobEnd)
	reserves["custody"] = add(b["custody"], e.Custody)
	account("allocation", 0, costs.wall)
	r.checks = append(r.checks, seq{stage, id, now, accounts, failures})
	if len(failures) > 0 {
		fail := failures[0].(seq)
		// The original suite owns the child's missing settlement as well.
		if e.Missing == "settlement" {
			fail = failures[1].(seq)
		}
		return r.refuse(stage, fail[1].(string), fail[0].(string), id, fail[2].(int64))
	}
	return true
}

func (t *table) simulate(s stimulus, source string) (data, summary obj) {
	d := t.cfg.Synthetic.Dispatch
	a := d.Actual
	e := s.Event
	primary, use := t.plan[d.Focal].window(), t.plan[d.Use].window()
	suite := t.plan["dev/native_console#0"].window()
	var reset int64
	// Private adverse producers. No change to the independently committed input.
	switch s.Change {
	case "handoff":
		reset = d.After["handoff"]
	case "omit":
		e.Queue = 0
	case "companion":
		e.Companion = t.plan[d.Companion].window() - sec
	case "prework":
		e.Prework = 0
	case "finalization":
		e.Final = 0
	case "settled":
		e.Authority = d.Authority.Source
	case "assume":
		e.Missing = ""
	case "generation":
		e.Generation = d.Authority.Generation
	case "continue":
		e.Action = ""
	case "shorten":
		primary -= 2_000_000
	case "early":
		e.Primary--
	case "", "delay-stop", "gap-start", "expiry-start", "replace-stop", "omit-driver", "duplicate-driver-cost", "substitute-driver", "premature", "credit-unconfirmed", "reset-cleanup", "early-confirm":
	default:
		panic("unknown change")
	}
	j := t.rights[e.Authority]
	r := record{checks: seq{}, events: seq{}, queue: seq{}, launches: seq{}, proof: j.evidence(), late: seq{}, owners: seq{}}
	// Two original false-success controls deliberately remove the injection.
	if !(s.ID == "grant-bypass" && s.Change == "continue" || s.ID == "ignore-child" && s.Change == "settled") {
		for i := range t.roles.Probes {
			if p := &t.roles.Probes[i]; p.Source == source {
				insist(r.probe == nil, "conflicting probes")
				r.probe = p
			}
		}
	}

	var start, stackStart, other, deadline, published, fixtureEnd int64
	var assertion, released, openChild bool
	var w waitingLane
	cleanup := t.cfg.Cleanup

	defer func() {
		if x := recover(); x != nil {
			if _, ok := x.(overflow); !ok {
				panic(x)
			}
			r.refuse("enqueue", "overflow", "job", d.Focal, 0)
		}
		state, continuation := j.closeProof(t.rights[d.Authority.Nonstart], len(r.launches), d.Authority.Source)
		if len(r.launches) > 0 && !released {
			action := "released"
			if state == "held" {
				action = "held"
			}
			r.transition(r.at, d.Focal, action)
		}
		stop := r.stop
		done := stop.stage == "complete"
		var first any
		if !done {
			first = seq{r.cut, stop.stage, stop.reason, stop.account, stop.id}
		}
		if start > 0 && !done {
			if published == 0 {
				reason := ""
				if openChild {
					reason = "child-outstanding"
				} else if e.DriverOpen {
					reason = "missing-observation"
				}
				r.retire("driver_cleanup", driver, min(r.cut, deadline), r.at, a["driver_cleanup"], cleanup, reason)
			}
			observed := min(other, r.cut)
			if r.stack.at != 0 && r.stack.at <= r.cut {
				observed = other
			}
			r.interval(d.Companion, stackStart, observed-stackStart)
			r.retire("companion_cleanup", d.Companion, min(observed, add(stackStart, t.plan[d.Companion].window())), observed, a["driver_cleanup"], cleanup, "")
		}
		if e.Waiter {
			r.interval("image_prefix", w.Start, w.Arrival-w.Start)
			r.interval("image_wait", w.Arrival, r.cut-w.Arrival)
			r.retire("image_cleanup", w.Driver, r.cut, r.cut, a["driver_cleanup"], cleanup, "")
		}
		semantic, completeness, capacity := "failed", "incomplete", "blocked"
		if done {
			semantic, completeness, capacity = "passed", "complete", stop.reason
		}
		blocked := seq{}
		for _, id := range []string{d.Focal, d.Use}[len(r.launches):] {
			blocked = append(blocked, seq{id, stop.reason})
		}
		if !done {
			if published == 0 {
				for _, id := range []string{"dev/native_console#1582", "dev/native_console#1583", publicationID} {
					blocked = append(blocked, seq{id, stop.reason})
				}
			}
			blocked = append(blocked, seq{"remaining-job", stop.reason})
		}
		data = obj{"checks": r.checks, "events": r.events, "queue": r.queue, "launches": r.launches,
			"authority": r.proof, "continuation": continuation, "assertion_passed": assertion, "nonstarts": blocked,
			"stop": first, "watchdogs": r.late, "retirements": r.owners, "waiter": r.wait, "q4a": state}
		summary = obj{"decision": seq{stop.stage, stop.reason, stop.account, stop.deficit, len(r.launches)},
			"occurrence": stop.id, "semantic": semantic, "completeness": completeness, "capacity": capacity,
			"clearance": false, "closed": true}
		participants, expected := t.reconcile(&r, source, start > 0)
		data["participants"] = participants
		r.sealCosts(data, summary, d.Shared, s.Change, expected)
	}()

	job := r.interval("job_offset", 0, d.Before["job_offset"])
	r.at = job
	for _, label := range []string{"preparation", "build", "fixtures", "external_queue", "gap", "prework"} {
		span := d.Before[label]
		if label == "prework" {
			span = e.Prework
		}
		if label == "fixtures" {
			label = d.Shared
		}
		r.at = r.interval(label, r.at, span)
		if label == d.Shared {
			fixtureEnd = r.at
		}
	}
	start = r.at
	anchor := add(start, reset)
	deadline = add(anchor, suite)
	insist(e.Ahead >= 0 && e.Ahead <= start, "companion offset")
	stackStart = start - e.Ahead
	insist(stackStart >= fixtureEnd, "fixture order")
	other = add(stackStart, e.Companion)
	r.stack = r.watchdog(d.Companion, "companion", "dev/guest_stack", add(stackStart, t.plan[d.Companion].window()), other)
	if s.Change == "replace-stop" {
		r.stack.at = deadline
	}
	for _, k := range []string{"message", "handoff", "enqueue"} {
		next := add(start, d.After[k])
		if !r.through(r.interval(k, r.at, next-r.at)) {
			return
		}
	}
	enq := r.at
	if e.Clock != d.Authority.Domain {
		r.refuse("enqueue", "clock", "suite", d.Focal, 0)
		return
	}
	remaining, why := j.remaining(e.Generation, d)
	jobEnd := add(job, units(t.cfg.Caps["macos-dev"], sec))
	wall := units(t.cfg.Synthetic.Allocation, sec)
	costs := budget{d, e, primary, use, cleanup, enq, remaining, anchor, deadline, job, jobEnd, wall, why}
	if !costs.check(&r, "enqueue", r.at) {
		return
	}
	r.request(d.Focal)
	if e.Action == "duplicate" {
		r.transition(r.at, d.Use, "duplicate")
		r.refuse("enqueue", "one-pending", "permit", d.Use, 0)
		return
	}
	if e.Action == "bypass" {
		r.inject(d.Cheap, "fifo")
	}
	gate := func(label, stage string, span int64) bool {
		if span < 0 {
			return r.refuse(stage, "reversed", "suite", d.Focal, 0)
		}
		return r.through(r.interval(label, r.at, span)) && costs.check(&r, stage, r.at)
	}
	if !gate("wait", "grant", e.Queue) {
		return
	}
	if e.Action == "bypass" {
		r.transition(r.at, d.Cheap, "bypass")
		r.refuse("grant", "fifo", "permit", d.Cheap, 0)
		return
	}
	if e.Action == "cancel" {
		r.refuse("grant", "cancelled", "permit", d.Focal, 0)
		return
	}
	// An already scheduled cancellation at this instant also defeats grant.
	if e.Action != "stop" || e.Post != 0 {
		insist(r.admit(d.Focal, "grant"), "grant closed")
	}
	if !gate("construction", "start", e.Post) {
		return
	}
	if e.Action == "stop" {
		r.refuse("start", "cancelled", "permit", d.Focal, 0)
		return
	}
	r.pending = nil
	insist(r.admit(d.Focal, "start"), "start closed")
	child := func(id string, duration, limit int64, held bool) bool {
		begin := r.at
		expiry := add(begin, limit)
		observed := r.interval(id, begin, duration)
		end := add(min(observed, expiry), cleanup)
		r.launches = append(r.launches, seq{id, begin, expiry, end})
		if e.Waiter && id == d.Focal {
			w = e.Wait
			insist(w.Start >= fixtureEnd && w.Arrival > begin && w.Arrival < min(expiry, observed), "waiter placement")
			t.waiter(&r, costs, w)
		}
		timer := r.watchdog(id, "primary", "command", expiry, observed)
		if s.Change == "delay-stop" {
			timer.at = add(observed, a["drain"], a["settlement"])
		}
		r.through(observed, timer)
		if id == d.Use {
			assertion = t.resultMatches && observed < expiry
		}
		r.through(r.interval(id+".drain", r.at, a["drain"]), timer)
		if held {
			openChild = true
			r.events = append(r.events, seq{id + ".settlement", r.at, nil})
			return r.refuse("settlement", "unconfirmed", "permit", id, 0)
		}
		r.through(r.interval(id+".settlement", r.at, a["settlement"]), timer)
		insist(r.at < end, "child retirement")
		return r.stop.stage == ""
	}
	if !child(d.Focal, e.Primary, primary, false) || !gate("use_delay", "use", e.Delay) {
		return
	}
	state, _ := j.closeProof(t.rights[d.Authority.Nonstart], 2, d.Authority.Source)
	if state == "held" {
		r.inject(d.Cheap, "cancellation")
	}
	if !child(d.Use, a["first_use"], use, state == "held") {
		return
	}
	r.transition(r.at, d.Focal, "released")
	released = true
	for _, name := range []string{"assertions", "teardown"} {
		if !r.through(r.interval(name, r.at, a[name])) {
			return
		}
	}
	published = r.interval("publication", r.at, e.Publication)
	r.through(published, r.watchdog(publicationID, "publication", "suite", deadline, published))
	origin := min(published, deadline)
	if r.stop.stage != "" {
		origin = min(origin, r.cut)
	}
	if s.Change == "reset-cleanup" {
		origin = published
	}
	span := a["driver_cleanup"]
	if e.DriverNS != nil {
		span = *e.DriverNS
	}
	reason := ""
	if e.Unconfirmed {
		reason = "unconfirmed"
	}
	r.retire("driver_cleanup", driver, origin, published, span, cleanup, reason)
	end := add(published, span)
	if !r.through(end) {
		return
	}
	if end >= add(origin, cleanup) {
		r.refuse("retirement", "late", "job", driver, end-add(origin, cleanup))
		return
	}
	if reason != "" {
		r.refuse("retirement", reason, "job", driver, 0)
		return
	}
	if !r.through(max(end, other)) {
		return
	}
	r.interval(d.Companion, stackStart, other-stackStart)
	r.retire("companion_cleanup", d.Companion, other, other, a["driver_cleanup"], cleanup, "")
	r.at = max(r.at, add(other, a["driver_cleanup"]))
	for _, name := range []string{"required_job_suffix", "transfer", "readback", "finalization"} {
		r.at = r.interval(name, r.at, a[name])
	}
	insist(r.at < jobEnd, "job close")
	r.at = r.interval("custody", r.at, a["custody"])
	insist(r.at < wall, "wall close")
	target := units(t.cfg.Targets["dev_console"][1], sec)
	if published-anchor > target {
		r.stop = decision{"complete", "review", "suite", publicationID, published - anchor - target}
	} else {
		r.stop = decision{"complete", "fit", "", "", 0}
	}
	return
}

func predicate(id string) bool {
	path := filepath.Join(os.Getenv("Q5_RECORDS"), "parent", "expected.jsonl.gz")
	matched := false
	scan(path, true, func(_ int, b []byte) {
		if !bytes.Contains(b, []byte(id)) {
			return
		}
		var observation struct {
			ID     string
			Expect struct {
				Status         int
				Stdout, Stderr string
			}
		}
		must(json.Unmarshal(b, &observation))
		if observation.ID != id {
			return
		}
		result := observation.Expect
		data, err := hex.DecodeString(result.Stdout)
		must(err)
		diagnostic, err := hex.DecodeString(result.Stderr)
		must(err)
		matched = result.Status == 125 && len(data) == 4*112 && bytes.Contains(diagnostic, []byte("unsupported guest memory query"))
	})
	return matched
}

func TestDispatch(t *testing.T) {
	var src table
	read("limits.json", &src.cfg)
	read("ownership.json", &src.roles)
	src.resultMatches = predicate(src.cfg.Synthetic.Dispatch.Use)
	if !src.resultMatches {
		t.Fatal("Q5a first-use observation")
	}
	src.plan = map[string]*row{}
	rows, _ := records("parent")
	for _, r := range rows {
		src.plan[r.ID] = r
	}
	src.rights = map[string]*journal{src.cfg.Synthetic.Dispatch.Authority.Nonstart: nil}
	var inputs []stimulus
	path := os.Getenv("Q5_EVENTS")
	scan(path, false, func(_ int, b []byte) {
		var s stimulus
		must(json.Unmarshal(b, &s))
		src.rights[s.Event.Authority] = nil
		inputs = append(inputs, s)
	})
	traces(src.rights)
	emit("dispatch.gz", func(send func(any)) {
		scan(path, false, func(i int, b []byte) {
			s := inputs[i]
			var raw struct{ Event json.RawMessage }
			must(json.Unmarshal(b, &raw))
			source := digest(raw.Event)
			data, summary := src.simulate(s, source)
			result := obj{"id": s.ID, "source": source, "data": data, "summary": summary}
			result["seal"] = digest(canonical(result))
			send(result)
		})
	})
}
