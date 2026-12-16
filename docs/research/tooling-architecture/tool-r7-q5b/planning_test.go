package q5b

import (
	"encoding/json"
	"slices"
	"sort"
	"strings"
	"testing"
)

// All timestamps below belong to one synthetic allocation. Nothing is
// submitted to CTest. A vertex owns exclusive costs, never its descendants.
type vertex struct {
	*row
	index                   int
	deps                    []*vertex
	spent, wait, begin, end int64
	active                  bool
	times                   seq
}

func (v *vertex) role() string {
	switch {
	case v.Acquisition == "refused" || v.Acquisition == "not-started":
		return "blocked"
	case v.Identity.Kind == "shared":
		return "shared"
	case v.Identity.Kind == "driver" || v.Identity.Kind == "command-complete":
		return "nested"
	case v.launched() && v.Deadline == nil:
		return "unresolved"
	case v.launched():
		return "physical"
	default:
		return "logical"
	}
}

func (v *vertex) charge(cfg limits, service int64) int64 {
	p := cfg.Synthetic.Planning
	switch v.Identity.Kind {
	case "driver":
		// Its children and in-driver publication come before the
		// driver's own drain. Keep that drain on the original slot.
		return service
	case "complete":
		return add(p.Logical, p.Drain)
	case "job":
		if v.Acquisition == "in-process" {
			return p.Prepare
		}
	case "job-result":
		if v.Acquisition == "in-process" {
			return add(p.Readback, p.Finish)
		}
	case "build-stage":
		if v.launched() {
			return add(p.Build, p.Drain)
		}
		return p.Build
	case "selection":
		return p.Gap
	case "upload":
		if v.Acquisition == "in-process" {
			return p.Transfer
		}
	}
	if !v.launched() {
		return p.Logical
	}
	if v.Expected == "timeout" {
		service = v.window()
	}
	return add(service, p.Drain)
}

func (v *vertex) finish() int64 {
	if v.end > 0 {
		return v.end
	}
	insist(!v.active, "dependency cycle")
	v.active = true
	var ready int64
	for _, u := range v.deps {
		ready = max(ready, u.finish())
	}
	v.begin = add(ready, v.wait)
	v.end = add(v.begin, v.spent)
	v.active = false
	return v.end
}

type run struct {
	members []*vertex
	cap     int64
}

func (r run) first() *vertex { return r.members[0] }
func (r run) last() *vertex  { return r.members[len(r.members)-1] }

type group []run

func placements(vertices []*vertex, cfg limits) []group {
	var waves map[string][][]int
	read("waves.json", &waves)
	ordered := map[string][]string{}
	byLane := map[string][]*vertex{}
	byID := map[string]*vertex{}
	for _, v := range vertices {
		lane := strings.TrimSuffix(v.Identity.Lane, "-calls")
		if v.Identity.Kind == "driver" {
			preset, _, _ := strings.Cut(lane, "/")
			ordered[preset] = append(ordered[preset], lane)
		}
		for _, k := range v.After {
			insist(byID[k] != nil, v.ID)
			v.deps = append(v.deps, byID[k])
		}
		byID[v.ID] = v
		byLane[lane] = append(byLane[lane], v)
	}
	var result []group
	for _, preset := range []string{"dev", "sanitize", "release", "xcode-debug", "xcode-release"} {
		var prior []*vertex
		seen := map[int]bool{}
		for _, positions := range waves[preset] {
			var batch group
			var tails []*vertex
			locks := map[string]bool{}
			left := cfg.Workers[preset]
			for _, pos := range positions {
				insist(!seen[pos], "duplicate driver")
				seen[pos] = true
				vs := byLane[ordered[preset][pos]]
				r := run{vs, vs[0].window()}
				var props struct {
					Cost   int64    `json:"PROCESSORS"`
					Serial string   `json:"RUN_SERIAL"`
					Locks  []string `json:"RESOURCE_LOCK"`
				}
				must(json.Unmarshal(r.first().Inputs.Properties, &props))
				cost := max(1, props.Cost)
				if props.Serial == "TRUE" {
					cost = cfg.Workers[preset]
				}
				left -= cost
				insist(left >= 0, "slots")
				for _, k := range props.Locks {
					insist(!locks[k], k)
					locks[k] = true
				}
				vs[0].deps = append(vs[0].deps, prior...)
				for i := 1; i < len(vs); i++ {
					vs[i].deps = append(vs[i].deps, vs[i-1])
				}
				insist(r.last().Identity.Kind == "complete", "driver close")
				batch = append(batch, r)
				tails = append(tails, r.last())
			}
			prior = tails
			result = append(result, batch)
		}
		insist(len(seen) == len(ordered[preset]), "placement membership")
	}
	return result
}

type span struct {
	producer, use             *vertex
	available, span, deadline int64
	grant, release            int64
}

func publication(r run, cfg limits) []*span {
	_, family, _ := strings.Cut(r.first().Identity.Lane, "/")
	n := cfg.Protected[family]
	if n == 0 {
		return nil
	}
	uses := []string{"program", "pipe", "merged", "isolation", "dispatch", "guest-return", "trap", "startup-failure"}
	offsets := times{}
	nodes := map[string]*vertex{}
	var work int64
	var result []*span
	for _, v := range r.members {
		offsets[v.ID] = work
		nodes[v.ID] = v
		work = add(work, v.spent)
		if !slices.Contains(uses, v.Identity.Kind) {
			continue
		}
		product, _ := v.Inputs.Executable.(string)
		if product == "" && len(v.Inputs.Products) == 1 {
			for _, x := range v.Inputs.Products {
				product, _ = x.(string)
			}
		}
		if product == "" {
			continue
		}
		start := nodes[product]
		insist(start != nil && start.index < v.index, "missing producer")
		if len(result) != 0 && start.index <= result[len(result)-1].use.index {
			continue
		}
		result = append(result, &span{producer: start, use: v, available: offsets[product], span: work - offsets[product], deadline: r.cap})
	}
	insist(int64(len(result)) == n, r.first().ID)
	return result
}

// With serial per-driver work, only the next request can enter the FIFO.
// Release shifts all later arrivals in that same driver.
func fifo(batch group, cfg limits) []*span {
	outstanding := make([][]*span, len(batch))
	delays := make([]int64, len(batch))
	for i, r := range batch {
		outstanding[i] = publication(r, cfg)
	}
	var result []*span
	var free int64
	for {
		pick := -1
		var head *span
		for i, requests := range outstanding {
			if len(requests) == 0 {
				continue
			}
			next := requests[0]
			a := add(next.available, delays[i])
			if head == nil || a < head.available || (a == head.available && next.producer.index < head.producer.index) {
				head = &span{producer: next.producer, use: next.use, available: a, span: next.span, deadline: next.deadline}
				pick = i
			}
		}
		if head == nil {
			return result
		}
		head.grant = max(head.available, free)
		head.release = add(head.grant, head.span)
		free = head.release
		head.producer.wait = head.grant - head.available
		delays[pick] = add(delays[pick], head.producer.wait)
		result = append(result, head)
		outstanding[pick] = outstanding[pick][1:]
	}
}

// Include residual running service once even if that holder is due later.
func due(holds []*span, at, deadline int64) (int64, int64, int64) {
	var work, carry int64
	for _, h := range holds {
		if h.release <= at {
			continue
		}
		if h.deadline <= deadline {
			work = add(work, h.release-max(at, h.grant))
		} else if h.grant <= at {
			carry = add(carry, h.release-at)
		}
	}
	return work, carry, deadline - add(at, work, carry)
}

func windows(holds []*span, service int64, send func(any)) {
	var times, deadlines []int64
	times = append(times, 0)
	for _, h := range holds {
		send(seq{"hold", service, h.producer.ID, h.use.ID, h.available, h.grant, h.release, h.deadline})
		times = append(times, h.available, h.release)
		if !slices.Contains(deadlines, h.deadline) {
			deadlines = append(deadlines, h.deadline)
		}
	}
	sort.Slice(times, func(i, j int) bool { return times[i] < times[j] })
	slices.Sort(deadlines)
	for _, t := range slices.Compact(times) {
		for _, d := range deadlines {
			work, carry, slack := due(holds, t, d)
			if work > 0 {
				send(seq{"due", service, holds[0].producer.ID, t, d, work, carry, slack})
			}
		}
	}
}

func profile(name string, cfg limits) {
	rows, jobs := records(name)
	vs := make([]*vertex, len(rows))
	for i, r := range rows {
		vs[i] = &vertex{row: r, index: i}
	}
	groups := placements(vs, cfg)
	emit(name+"-fifo.gz", func(send func(any)) {
		for _, level := range cfg.Synthetic.Planning.Service {
			for _, serial := range []bool{false, true} {
				for _, v := range vs {
					v.end = 0
					v.wait = 0
					v.spent = v.charge(cfg, level)
				}
				if serial {
					for _, batch := range groups {
						windows(fifo(batch, cfg), level, send)
					}
				}
				for _, v := range vs {
					v.finish()
					v.times = append(v.times, seq{v.begin, v.end, v.wait})
				}
				totals(cfg, groups, vs, jobs, level, serial, send)
			}
		}
	})
	emit(name+"-rows.gz", func(send func(any)) {
		for _, v := range vs {
			var stored, stream, drain int64
			for _, n := range v.Files {
				stored = add(stored, n)
			}
			for _, n := range v.Streams {
				if n != nil {
					stream = add(stream, *n)
				}
			}
			if v.launched() {
				drain = cfg.Cleanup
			}
			send(seq{v.ID, jobs[v.Identity.Lane], v.role(), v.Acquisition, v.window(), drain, stored, stream, v.times})
		}
	})
}

func TestProfiles(t *testing.T) {
	var cfg limits
	read("limits.json", &cfg)
	for _, name := range []string{"parent", "jump"} {
		profile(name, cfg)
	}
}

func TestReleaseWindow(t *testing.T) {
	holds := []*span{{grant: 0, release: 7, deadline: 20}, {grant: 7, release: 11, deadline: 10}}
	if work, carry, slack := due(holds, 4, 10); work != 4 || carry != 3 || slack != -1 {
		t.Fatal("lost active holder")
	}
	if work, carry, slack := due(holds, 4, 20); work != 7 || carry != 0 || slack != 9 {
		t.Fatal("double-counted holder")
	}
}

// Keep the cumulative body sums separate from elapsed job time. Zero in
// the source limit position means no assignment, never a successful fit.
func totals(cfg limits, groups []group, vs []*vertex, jobs map[string]string, level int64, serial bool, send func(any)) {
	measure := func(scope, name string, start, end, hard, target int64) {
		var slack, review any
		insist(start <= end, "negative elapsed")
		if hard > 0 {
			slack = hard - (end - start)
		}
		if target > 0 {
			review = target - (end - start)
		}
		send(seq{scope, level, serial, name, start, end, slack, review})
	}
	sums := times{}
	for _, batch := range groups {
		for _, r := range batch {
			name := r.first().Identity.Lane
			preset, driver, _ := strings.Cut(name, "/")
			var key, body string
			switch driver {
			case "native_console", "native_executable":
				key = preset + "_" + strings.TrimPrefix(driver, "native_")
			case "guest_process":
				if preset == "release" {
					key = "release_process"
				} else {
					key = "ordinary"
					body = "process"
				}
			case "guest_process_managed":
				key = "managed"
				body = "process"
			case "lift_general", "lift_cyclic_state", "lift_writable_code":
				body = "lift"
			}
			if key != "" {
				insist(units(cfg.Targets[key][0], sec) == r.cap, "watchdog")
			}
			start, end := r.first().begin, r.last().end
			measure("suite", name, start, end, r.cap, units(cfg.Targets[key][1], sec))
			if strings.HasPrefix(driver, "guest_process") {
				// Methods through process-publication. Exclude fixture,
				// external queue and outer launcher/cleanup.
				first, last := r.members[1], r.members[len(r.members)-2]
				insist(first.Identity.Kind == "process-method" && last.Identity.Kind == "process-publication", "body")
				measure("body", name+"/body", first.begin, last.end, r.cap, units(cfg.Targets[key][1], sec))
				if preset != "release" {
					k := preset + "/bodies"
					sums[k] = add(sums[k], last.end-first.begin)
				}
			}
			if body != "" {
				k := preset + "/" + body
				sums[k] = add(sums[k], end-start)
			}
		}
	}
	for _, preset := range []string{"dev", "sanitize"} {
		for _, name := range []string{"process", "bodies"} {
			k := preset + "/" + name
			measure("sum", k, 0, sums[k], units(cfg.Targets["combined"][0], sec), units(cfg.Targets["combined"][1], sec))
		}
		k := preset + "/lift"
		measure("sum", k, 0, sums[k], units(cfg.Lift, sec), 0)
	}
	starts := times{}
	var last int64
	for _, v := range vs {
		last = max(last, v.end)
		job := jobs[v.Identity.Lane]
		if v.Identity.Kind == "job" && v.Acquisition == "in-process" {
			starts[job] = v.begin
		}
		if v.Identity.Kind == "job-result" {
			if start, ok := starts[job]; ok {
				measure("job", job, start, v.end, units(cfg.Caps[job], sec), 0)
			}
		}
	}
	measure("allocation", "all", 0, last, units(cfg.Synthetic.Allocation, sec), 0)
}
