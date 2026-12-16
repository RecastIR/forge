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
	plan          map[string]*row
	rights        map[string]*journal
}
type decision struct {
	stage, reason, account, id string
	deficit                    int64
}
type record struct {
	checks, events, queue, launches seq
	proof                           seq
	stop                            decision
}

func (r *record) interval(label string, at, span int64) int64 {
	end := add(at, span)
	r.events = append(r.events, seq{label, at, end})
	return end
}
func (r *record) refuse(stage, reason, account, id string, deficit int64) bool {
	r.stop = decision{stage, reason, account, id, deficit}
	return false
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

func (t *table) simulate(s stimulus) (data, summary obj) {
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
	case "":
	default:
		panic("unknown change")
	}
	j := t.rights[e.Authority]
	r := record{checks: seq{}, events: seq{}, queue: seq{}, launches: seq{}, proof: j.evidence()}
	var now, job, start, enq, other int64
	var settled, continuation string
	var assertion bool
	defer func() {
		if x := recover(); x != nil {
			if _, ok := x.(overflow); !ok {
				panic(x)
			}
			r.refuse("enqueue", "overflow", "job", d.Focal, 0)
		}
		if settled == "" {
			settled, continuation = j.closeProof(t.rights[d.Authority.Nonstart], len(r.launches), d.Authority.Source)
		}
		stop := r.stop
		if start > 0 && other == 0 {
			observed := min(add(start, e.Companion), now)
			r.interval(d.Companion, start, observed-start)
			r.interval("companion_cleanup", observed, a["driver_cleanup"])
		}
		semantic, completeness, capacity := "failed", "incomplete", "blocked"
		if stop.stage == "complete" {
			semantic, completeness, capacity = "passed", "complete", "fit"
			if stop.reason == "review" {
				capacity = "review"
			}
		}
		blocked := seq{}
		for _, id := range []string{d.Focal, d.Use}[len(r.launches):] {
			blocked = append(blocked, seq{id, stop.reason})
		}
		if stop.stage != "complete" {
			if stop.stage != "publication" && stop.stage != "companion" {
				for _, id := range []string{"dev/native_console#1582", "dev/native_console#1583", "dev/native_console#1584"} {
					blocked = append(blocked, seq{id, stop.reason})
				}
			}
			blocked = append(blocked, seq{"remaining-job", stop.reason})
		}
		data = obj{"checks": r.checks, "events": r.events, "queue": r.queue, "launches": r.launches,
			"authority": r.proof, "continuation": continuation, "assertion_passed": assertion, "nonstarts": blocked}
		summary = obj{"decision": seq{stop.stage, stop.reason, stop.account, stop.deficit, len(r.launches)},
			"occurrence": stop.id, "semantic": semantic, "completeness": completeness, "capacity": capacity,
			"settlement": settled, "clearance": false, "closed": true, "ledger": digest(canonical(data))}
	}()
	job = r.interval("job_offset", 0, d.Before["job_offset"])
	now = job
	for _, label := range []string{"preparation", "build", "fixtures", "external_queue", "gap", "prework"} {
		span := d.Before[label]
		if label == "prework" {
			span = e.Prework
		}
		if label == "fixtures" {
			label = d.Shared
		}
		now = r.interval(label, now, span)
	}
	start = now
	for _, k := range []string{"message", "handoff", "enqueue"} {
		next := add(start, d.After[k])
		insist(next >= now, "launcher order")
		now = r.interval(k, now, next-now)
	}
	enq = now
	if e.Clock != d.Authority.Domain {
		r.refuse("enqueue", "clock", "suite", d.Focal, 0)
		return
	}
	remaining, why := j.remaining(e.Generation, d)
	cleanup := t.cfg.Cleanup
	anchor := add(start, reset)
	deadline := add(anchor, suite)
	jobEnd := add(job, units(t.cfg.Caps["macos-dev"], sec))
	wall := units(t.cfg.Synthetic.Allocation, sec)
	costs := budget{d, e, primary, use, cleanup, enq, remaining, anchor, deadline, job, jobEnd, wall, why}
	check := func(stage string) bool { return costs.check(&r, stage, now) }
	if !check("enqueue") {
		return
	}
	q := func(id, action string) { r.queue = append(r.queue, seq{now, id, action}) }
	q(d.Focal, "enqueue")
	pending := []string{d.Focal}
	released := false
	defer func() {
		if r.stop.stage != "complete" {
			q("*", "stop")
		}
		for _, id := range pending {
			q(id, "cancel")
		}
		if len(r.launches) > 0 && !released {
			if settled == "" {
				settled, continuation = j.closeProof(t.rights[d.Authority.Nonstart], len(r.launches), d.Authority.Source)
			}
			if settled == "confirmed" {
				q(d.Focal, "released")
			} else {
				q(d.Focal, "held")
			}
		}
	}()
	if e.Action == "duplicate" {
		q(d.Use, "duplicate")
		r.refuse("enqueue", "one-pending", "permit", d.Use, 0)
		return
	}
	if e.Action == "bypass" {
		insist(t.plan[d.Cheap].window() < primary, "cheap request")
		pending = append(pending, d.Cheap)
		q(d.Cheap, "enqueue")
	}
	if e.Queue < 0 {
		r.refuse("grant", "reversed", "suite", d.Focal, 0)
		return
	}
	now = r.interval("wait", now, e.Queue)
	if !check("grant") {
		return
	}
	next := d.Focal
	if e.Action == "bypass" {
		next = d.Cheap
	}
	if next != pending[0] {
		q(next, "bypass")
		r.refuse("grant", "fifo", "permit", next, 0)
		return
	}
	if e.Action == "cancel" {
		r.refuse("grant", "cancelled", "permit", d.Focal, 0)
		return
	}
	q(next, "grant")
	if e.Post < 0 {
		r.refuse("start", "reversed", "suite", d.Focal, 0)
		return
	}
	now = r.interval("construction", now, e.Post)
	if !check("start") {
		return
	}
	if e.Action == "stop" {
		r.refuse("start", "cancelled", "permit", d.Focal, 0)
		return
	}
	pending = nil
	q(d.Focal, "start")
	child := func(id string, duration, limit int64, held bool) bool {
		cutoff := add(now, limit)
		begin := now
		now = r.interval(id, now, duration)
		late := now >= cutoff
		if late {
			r.refuse("primary", "watchdog", "command", id, now-cutoff)
		}
		end := add(min(now, cutoff), cleanup)
		r.launches = append(r.launches, seq{id, begin, cutoff, end})
		if id == d.Use {
			// The first-use predicate can pass before settlement. It does
			// not complete the enclosing unittest or release the intent.
			assertion = t.resultMatches && !late
		}
		now = r.interval(id+".drain", now, a["drain"])
		if held {
			r.events = append(r.events, seq{id + ".settlement", now, nil})
			return r.refuse("settlement", "unconfirmed", "permit", id, 0)
		}
		now = r.interval(id+".settlement", now, a["settlement"])
		insist(now < end, "retirement")
		return !late
	}
	if !child(d.Focal, e.Primary, primary, false) {
		return
	}
	now = r.interval("use_delay", now, e.Delay)
	if !check("use") {
		return
	}
	settled, continuation = j.closeProof(t.rights[d.Authority.Nonstart], 2, d.Authority.Source)
	if settled == "held" {
		q(d.Cheap, "enqueue")
		pending = []string{d.Cheap}
	}
	if !child(d.Use, a["first_use"], use, settled == "held") {
		return
	}
	q(d.Focal, "released")
	released = true
	for _, name := range []string{"assertions", "teardown"} {
		now = r.interval(name, now, a[name])
	}
	now = r.interval("publication", now, e.Publication)
	published := now
	now = r.interval("driver_cleanup", now, a["driver_cleanup"])
	insist(now < add(min(published, deadline), cleanup), "driver cleanup")
	if published >= deadline {
		r.refuse("publication", "watchdog", "suite", "dev/native_console#1584", published-deadline)
		return
	}
	other = r.interval(d.Companion, start, e.Companion)
	now = max(now, r.interval("companion_cleanup", other, a["driver_cleanup"]))
	cap := t.plan[d.Companion].window()
	insist(add(other, a["driver_cleanup"]) < add(start, min(cap, e.Companion), cleanup), "companion cleanup")
	if e.Companion >= cap {
		r.refuse("companion", "watchdog", "dev/guest_stack", d.Companion, e.Companion-cap)
		return
	}
	for _, name := range []string{"required_job_suffix", "transfer", "readback", "finalization"} {
		now = r.interval(name, now, a[name])
	}
	insist(now < jobEnd, "job close")
	now = r.interval("custody", now, a["custody"])
	insist(now < wall, "wall close")
	target := units(t.cfg.Targets["dev_console"][1], sec)
	if published-anchor > target {
		r.refuse("complete", "review", "suite", "dev/native_console#1584", published-anchor-target)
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
			data, summary := src.simulate(s)
			var raw struct{ Event json.RawMessage }
			must(json.Unmarshal(b, &raw))
			result := obj{"id": s.ID, "source": digest(raw.Event), "data": data, "summary": summary}
			result["seal"] = digest(canonical(result))
			send(result)
		})
	})
}
