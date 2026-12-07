// FS.1 executable candidate model. This program exercises logical transitions,
// not Forge, native syscalls, a scheduler, or a memory-safety implementation.
package main

import (
	"encoding/json"
	"fmt"
	"os"
	"runtime"
)

const (
	read = 1 << iota
	write
	remove
	all = read | write | remove
)

type object struct {
	Identity string
	Size     int64
}

type open struct {
	ID                             int
	Object                         *object
	Access, Share                  int
	Position                       int64
	Live, Pending, Ops, Pins       int
	Cleanup, NativeClosed          bool
	CleanupCount, NativeCloseCount int
}

type process struct {
	Active bool
}

type handle struct {
	Generation int
	Process    *process
	Open       *open
}

type acquisition struct {
	Open    *open
	Target  *process
	Settled bool
}

type state struct {
	Event            string `json:"event"`
	Open             int    `json:"open"`
	Object           string `json:"object"`
	Size             int64  `json:"size"`
	Position         int64  `json:"position"`
	Live             int    `json:"live"`
	Pending          int    `json:"pending"`
	Operations       int    `json:"operations"`
	StoragePins      int    `json:"storage_pins"`
	Cleanup          bool   `json:"cleanup"`
	NativeClosed     bool   `json:"native_closed"`
	CleanupCount     int    `json:"cleanup_count"`
	NativeCloseCount int    `json:"native_close_count"`
}

type machine struct {
	Opens           []*open
	Handles         map[int]handle
	Generations     map[int]int
	Next            int
	Trace           []state
	Publications    int
	Rejections      int
	Settlements     int
	GuestDeliveries int
}

func newMachine() *machine {
	return &machine{Handles: map[int]handle{}, Generations: map[int]int{}, Next: 1}
}

func (m *machine) record(event string, o *open) {
	m.Trace = append(m.Trace, state{event, o.ID, o.Object.Identity, o.Object.Size,
		o.Position, o.Live, o.Pending, o.Ops, o.Pins, o.Cleanup, o.NativeClosed,
		o.CleanupCount, o.NativeCloseCount})
	if o.Live < 0 || o.Pending < 0 || o.Ops < 0 || o.Pins < 0 {
		panic("negative ownership")
	}
	if o.Cleanup && (o.Live != 0 || o.Pending != 0) {
		panic("publication resurrected cleanup")
	}
	if o.NativeClosed && (!o.Cleanup || o.Ops != 0 || o.Pins != 0) {
		panic("native destruction while retained")
	}
	if o.CleanupCount > 1 || o.NativeCloseCount > 1 {
		panic("repeated cleanup")
	}
}

func compatible(a, s, oldA, oldS int) bool {
	return a & ^oldS == 0 && oldA & ^s == 0
}

func (m *machine) reserve(obj *object, target *process, access, share int) *acquisition {
	if !target.Active {
		m.Rejections++
		return nil
	}
	for _, o := range m.Opens {
		if o.Object == obj && !o.Cleanup && !compatible(access, share, o.Access, o.Share) {
			m.Rejections++
			return nil
		}
	}
	o := &open{ID: len(m.Opens) + 1, Object: obj, Access: access, Share: share, Pending: 1}
	m.Opens = append(m.Opens, o)
	m.record("reserve-open", o)
	return &acquisition{Open: o, Target: target}
}

func (m *machine) duplicate(number, generation int, target *process) *acquisition {
	h, ok := m.Handles[number]
	if !ok || h.Generation != generation || !h.Process.Active || !target.Active || h.Open.Cleanup {
		m.Rejections++
		return nil
	}
	h.Open.Pending++
	m.record("reserve-duplicate", h.Open)
	return &acquisition{Open: h.Open, Target: target}
}

func (m *machine) cleanup(o *open) {
	if o.Live == 0 && o.Pending == 0 && !o.Cleanup {
		o.Cleanup = true
		o.CleanupCount++
		m.record("semantic-cleanup", o)
	}
	if o.Cleanup && o.Ops == 0 && o.Pins == 0 && !o.NativeClosed {
		o.NativeClosed = true
		o.NativeCloseCount++
		m.record("native-close", o)
	}
}

func (m *machine) abort(a *acquisition) bool {
	if a == nil || a.Settled {
		return false
	}
	a.Settled = true
	a.Open.Pending--
	m.Settlements++
	m.record("abort", a.Open)
	m.cleanup(a.Open)
	return true
}

func (m *machine) publish(a *acquisition, slotAvailable bool) int {
	if a == nil || a.Settled {
		m.Rejections++
		return 0
	}
	if !a.Target.Active || a.Open.Cleanup || !slotAvailable {
		m.Rejections++
		m.abort(a)
		return 0
	}
	number := m.Next
	m.Next++
	m.Generations[number]++
	m.Handles[number] = handle{m.Generations[number], a.Target, a.Open}
	a.Open.Live++
	a.Open.Pending--
	a.Settled = true
	m.Publications++
	m.Settlements++
	m.record("publish", a.Open)
	return number
}

func (m *machine) close(number int) bool {
	h, ok := m.Handles[number]
	if !ok {
		return false
	}
	delete(m.Handles, number)
	h.Open.Live--
	m.record("close-binding", h.Open)
	m.cleanup(h.Open)
	return true
}

func (m *machine) retire(p *process) {
	p.Active = false
	// Stable iteration keeps traces reproducible, independent of Go map order.
	for n := 1; n < m.Next; n++ {
		if h, ok := m.Handles[n]; ok && h.Process == p {
			m.close(n)
		}
	}
}

func (m *machine) operation(number int) *open {
	h, ok := m.Handles[number]
	if !ok || !h.Process.Active || h.Open.Cleanup {
		return nil
	}
	h.Open.Ops++
	m.record("admit-operation", h.Open)
	return h.Open
}

func (m *machine) complete(o *open, target *process) {
	if o.Ops == 0 {
		panic("operation already settled")
	}
	o.Ops--
	if target.Active {
		m.GuestDeliveries++
	}
	m.record("complete-operation", o)
	m.cleanup(o)
}

type result struct {
	ID           string         `json:"id"`
	Name         string         `json:"name"`
	Schedule     []string       `json:"schedule"`
	Facts        map[string]any `json:"facts"`
	Trace        []state        `json:"trace"`
	Publications int            `json:"publications"`
	Rejections   int            `json:"rejections"`
	Settlements  int            `json:"settlements"`
}

func finish(m *machine, name string, schedule []string, facts map[string]any) result {
	for _, o := range m.Opens {
		if o.Live != 0 || o.Pending != 0 || o.Ops != 0 || o.Pins != 0 ||
			!o.Cleanup || !o.NativeClosed || o.CleanupCount != 1 || o.NativeCloseCount != 1 {
			panic("unsettled model ownership in " + name)
		}
	}
	return result{"FS-Q07", name, schedule, facts, m.Trace, m.Publications, m.Rejections, m.Settlements}
}

func permutations(values []string) [][]string {
	if len(values) == 0 {
		return [][]string{{}}
	}
	var result [][]string
	for i, value := range values {
		rest := append([]string{}, values[:i]...)
		rest = append(rest, values[i+1:]...)
		for _, suffix := range permutations(rest) {
			result = append(result, append([]string{value}, suffix...))
		}
	}
	return result
}

func duplicateSchedules() []result {
	var results []result
	for _, schedule := range permutations([]string{"close-source", "publish", "retire-target"}) {
		m := newMachine()
		source, target := &process{Active: true}, &process{Active: true}
		obj := &object{Identity: "volume-A/object-1/incarnation-1", Size: 7}
		a := m.reserve(obj, source, read, read)
		number := m.publish(a, true)
		dup := m.duplicate(number, m.Handles[number].Generation, target)
		published := 0
		for _, event := range schedule {
			switch event {
			case "close-source":
				m.close(number)
			case "publish":
				published = m.publish(dup, true)
			case "retire-target":
				m.retire(target)
			}
		}
		results = append(results, finish(m, "duplicate-source-close-target-retirement", schedule,
			map[string]any{"duplicate_published": published != 0, "target_active": target.Active,
				"second_settlement_rejected": !m.abort(dup)}))
	}
	return results
}

func operationSchedules() []result {
	var results []result
	for _, schedule := range permutations([]string{"close-binding", "complete", "retire-process"}) {
		m := newMachine()
		p := &process{Active: true}
		obj := &object{Identity: "volume-A/object-1/incarnation-1", Size: 0}
		a := m.reserve(obj, p, write, all)
		number := m.publish(a, true)
		o := m.operation(number)
		obj.Size = 4
		m.record("commit-native-write", o)
		for _, event := range schedule {
			switch event {
			case "close-binding":
				m.close(number)
			case "complete":
				m.complete(o, p)
			case "retire-process":
				m.retire(p)
			}
		}
		results = append(results, finish(m, "operation-completion-retirement", schedule,
			map[string]any{"committed_size": obj.Size, "guest_deliveries": m.GuestDeliveries,
				"process_active": p.Active}))
	}
	return results
}

func failedEffects() []result {
	var results []result
	for _, kind := range []string{"create", "truncate"} {
		for _, failure := range []string{"no-slot", "retirement"} {
			m := newMachine()
			p := &process{Active: true}
			obj := &object{Identity: "volume-A/object-1/incarnation-1", Size: 8}
			names := map[string]*object{}
			if kind == "truncate" {
				names["file"] = obj
			}
			a := m.reserve(obj, p, write, all)
			// This is a committed external effect, distinct from handle publication.
			obj.Size = 0
			names["file"] = obj
			m.record("commit-"+kind, a.Open)
			if failure == "retirement" {
				m.retire(p)
			}
			published := m.publish(a, failure != "no-slot")
			results = append(results, finish(m, "failed-publication-effects", []string{kind, failure},
				map[string]any{"published": published != 0, "name_survives": names["file"] == obj,
					"size": obj.Size, "second_settlement_rejected": !m.abort(a)}))
		}
	}
	return results
}

func replacement() result {
	m := newMachine()
	p := &process{Active: true}
	old := &object{Identity: "volume-A/object-1/incarnation-1", Size: 7}
	replacement := &object{Identity: "volume-A/object-2/incarnation-1", Size: 9}
	name := old
	a := m.reserve(name, p, write, all)
	name = replacement
	// Cooperative namespace reservation validation loses to replacement.
	matched := a.Open.Object == name
	if !matched {
		m.abort(a)
	} else {
		a.Open.Object.Size = 0
		m.publish(a, true)
	}
	return finish(m, "namespace-replaced-before-destructive-commit", []string{"resolve", "replace", "validate"},
		map[string]any{"identity_matches": matched, "old_size": old.Size,
			"replacement_size": replacement.Size, "published": len(m.Handles) != 0})
}

func storageOnly() result {
	m := newMachine()
	p := &process{Active: true}
	obj := &object{Identity: "volume-A/object-1/incarnation-1", Size: 2}
	a := m.reserve(obj, p, read, all)
	number := m.publish(a, true)
	generation := m.Handles[number].Generation
	a.Open.Pins++
	m.record("retain-storage", a.Open)
	m.close(number)
	cleanupWithPin := a.Open.Cleanup && !a.Open.NativeClosed
	dup := m.duplicate(number, generation, p)
	a.Open.Pins--
	m.record("release-storage", a.Open)
	m.cleanup(a.Open)
	return finish(m, "storage-pin-cannot-publish", []string{"pin", "close", "duplicate", "unpin"},
		map[string]any{"cleanup_while_storage_retained": cleanupWithPin, "acquisition_rejected": dup == nil})
}

func independentPosition() result {
	m := newMachine()
	p := &process{Active: true}
	obj := &object{Identity: "volume-A/object-1/incarnation-1", Size: 8}
	a, b := m.reserve(obj, p, read, all), m.reserve(obj, p, read, all)
	one, two := m.publish(a, true), m.publish(b, true)
	dup := m.duplicate(one, m.Handles[one].Generation, p)
	three := m.publish(dup, true)
	m.Handles[one].Open.Position++
	m.record("read-original", a.Open)
	m.Handles[three].Open.Position++
	m.record("read-duplicate", a.Open)
	shared, separate := a.Open.Position, b.Open.Position
	m.close(one)
	m.close(two)
	m.close(three)
	return finish(m, "independent-open-versus-duplicate-position", []string{"open", "open", "duplicate", "read", "read"},
		map[string]any{"shared_position": shared, "independent_position": separate,
			"same_object": a.Open.Object == b.Open.Object, "same_open": a.Open == b.Open})
}

func pendingSharing() result {
	m := newMachine()
	p := &process{Active: true}
	obj := &object{Identity: "volume-A/object-1/incarnation-1", Size: 8}
	a := m.reserve(obj, p, read, read)
	firstConflict := m.reserve(obj, p, write, all)
	m.abort(a)
	b := m.reserve(obj, p, write, all)
	m.abort(b)
	return finish(m, "pending-open-reserves-sharing", []string{"reserve-read", "try-write", "abort-read", "reserve-write", "abort-write"},
		map[string]any{"while_pending_rejected": firstConflict == nil, "after_abort_admitted": b != nil,
			"unchanged_size": obj.Size})
}

func incarnation() result {
	m := newMachine()
	p := &process{Active: true}
	old := &object{Identity: "volume-A/native-17/incarnation-1", Size: 3}
	a := m.reserve(old, p, read, all)
	one := m.publish(a, true)
	oldGeneration := m.Handles[one].Generation
	m.close(one)
	// Only after the old lifetime ends may the same native identifier be reused.
	newObject := &object{Identity: "volume-A/native-17/incarnation-2", Size: 6}
	b := m.reserve(newObject, p, read, all)
	m.Next = one
	two := m.publish(b, true)
	stale := m.duplicate(one, oldGeneration, p)
	boundNew := m.Handles[two].Open.Object == newObject
	m.close(two)
	return finish(m, "native-id-and-handle-slot-reuse", []string{"open-old", "close-old", "reuse-native-id", "reuse-slot", "lookup-stale"},
		map[string]any{"stale_rejected": stale == nil, "new_binding_correct": boundNew,
			"old_identity": old.Identity, "new_identity": newObject.Identity,
			"old_generation": oldGeneration, "new_generation": m.Generations[one]})
}

func sharingRows() []map[string]any {
	var rows []map[string]any
	for _, values := range [][4]int{
		{read, read, read, read}, {write, all, read, read}, {read, 0, write, all},
		{remove, all, read, read | write}, {read, 0, read, all}, {write, all, read, 0},
		{read | write, all, read, all}, {remove, all, remove, all},
	} {
		rows = append(rows, map[string]any{"new_access": values[0], "new_share": values[1],
			"old_access": values[2], "old_share": values[3],
			"compatible": compatible(values[0], values[1], values[2], values[3])})
	}
	return rows
}

func main() {
	results := duplicateSchedules()
	results = append(results, operationSchedules()...)
	results = append(results, failedEffects()...)
	results = append(results, replacement(), storageOnly(), independentPosition(), pendingSharing(), incarnation())
	document := map[string]any{
		"schema": "forge-fs-model-v1", "platform": "model",
		"environment": map[string]any{"os": runtime.GOOS, "architecture": runtime.GOARCH,
			"compiler": runtime.Version(), "filesystem": "abstract; no filesystem calls"},
		"scope":         "bounded logical schedules; no native or production qualification",
		"sharing_scope": "nonempty read/write/delete categories only; metadata-only opens are not modeled",
		"sharing_rows":  sharingRows(), "scenarios": results,
	}
	encoder := json.NewEncoder(os.Stdout)
	encoder.SetIndent("", "  ")
	if err := encoder.Encode(document); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
