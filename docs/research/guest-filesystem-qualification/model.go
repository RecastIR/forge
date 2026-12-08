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
	ID     string
	Active bool
}

// A slot number never identifies a binding without its process occurrence and
// incarnation. Retired tokens remain usable as observation values, not authority.
type binding struct {
	Process    string `json:"process"`
	Slot       int    `json:"slot"`
	Generation int    `json:"generation"`
}

type handle struct {
	Binding binding
	Process *process
	Open    *open
}

type acquisition struct {
	ID      string
	Open    *open
	Target  *process
	Settled bool
}

type operation struct {
	ID        string
	Open      *open
	Target    *process
	Completed bool
}

type state struct {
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

type event map[string]any

type machine struct {
	Opens           []*open
	Processes       []*process
	Acquisitions    []*acquisition
	Operations      []*operation
	Handles         map[int]handle
	Generations     map[int]int
	Names           map[string]*object
	Pins            map[string]*open
	Next            int
	NextPin         int
	Trace           []event
	Publications    int
	Rejections      int
	Settlements     int
	GuestDeliveries int
}

func newMachine() *machine {
	return &machine{Handles: map[int]handle{}, Generations: map[int]int{}, Names: map[string]*object{},
		Pins: map[string]*open{}, Next: 1}
}

func (m *machine) emit(row event) {
	m.Trace = append(m.Trace, row)
}

func (m *machine) record(row event, o *open) {
	row["state"] = state{o.ID, o.Object.Identity, o.Object.Size, o.Position,
		o.Live, o.Pending, o.Ops, o.Pins, o.Cleanup, o.NativeClosed, o.CleanupCount, o.NativeCloseCount}
	m.emit(row)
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

// Action envelopes are emitted around execution, including unsuccessful calls.
// The trace is never reconstructed from Schedule or the final Facts map.
func (m *machine) step(phase, action string, run func()) {
	m.emit(event{"event": "action-begin", "phase": phase, "action": action})
	run()
	m.emit(event{"event": "action-end"})
}

func (m *machine) process() *process {
	p := &process{ID: fmt.Sprintf("process-%d", len(m.Processes)+1), Active: true}
	m.Processes = append(m.Processes, p)
	m.emit(event{"event": "process-create", "process": p.ID, "active": p.Active})
	return p
}

func (m *machine) object(identity string, size int64) *object {
	o := &object{Identity: identity, Size: size}
	m.emit(event{"event": "object-create", "object": identity, "size": size})
	return o
}

func (m *machine) bind(name string, obj *object) {
	previous := ""
	if old := m.Names[name]; old != nil {
		previous = old.Identity
	}
	m.Names[name] = obj
	m.emit(event{"event": "name-bind", "name": name, "object": obj.Identity, "previous": previous})
}

func compatible(a, s, oldA, oldS int) bool {
	return a & ^oldS == 0 && oldA & ^s == 0
}

func (m *machine) acquired(o *open, target *process) *acquisition {
	a := &acquisition{ID: fmt.Sprintf("acquisition-%d", len(m.Acquisitions)+1), Open: o, Target: target}
	m.Acquisitions = append(m.Acquisitions, a)
	return a
}

func (m *machine) reserve(obj *object, target *process, access, share int) *acquisition {
	if !target.Active {
		m.Rejections++
		m.emit(event{"event": "reserve-rejected", "process": target.ID, "object": obj.Identity,
			"access": access, "share": share, "reason": "target-retired", "conflict_open": 0})
		return nil
	}
	for _, o := range m.Opens {
		if o.Object == obj && !o.Cleanup && !compatible(access, share, o.Access, o.Share) {
			m.Rejections++
			m.emit(event{"event": "reserve-rejected", "process": target.ID, "object": obj.Identity,
				"access": access, "share": share, "reason": "sharing-conflict", "conflict_open": o.ID})
			return nil
		}
	}
	o := &open{ID: len(m.Opens) + 1, Object: obj, Access: access, Share: share, Pending: 1}
	m.Opens = append(m.Opens, o)
	a := m.acquired(o, target)
	m.record(event{"event": "reserve-open", "process": target.ID, "acquisition": a.ID,
		"access": access, "share": share}, o)
	return a
}

func (m *machine) duplicate(token binding, target *process) *acquisition {
	h, ok := m.Handles[token.Slot]
	reason := ""
	if !ok || h.Binding != token {
		reason = "stale-binding"
	} else if !h.Process.Active {
		reason = "source-retired"
	} else if !target.Active {
		reason = "target-retired"
	} else if h.Open.Cleanup {
		reason = "open-cleaned"
	}
	if reason != "" {
		m.Rejections++
		m.emit(event{"event": "duplicate-rejected", "handle": token, "process": target.ID, "reason": reason})
		return nil
	}
	h.Open.Pending++
	a := m.acquired(h.Open, target)
	m.record(event{"event": "reserve-duplicate", "handle": token, "process": target.ID, "acquisition": a.ID}, h.Open)
	return a
}

func (m *machine) cleanup(o *open) {
	if o.Live == 0 && o.Pending == 0 && !o.Cleanup {
		o.Cleanup = true
		o.CleanupCount++
		m.record(event{"event": "semantic-cleanup", "reason": "no-live-or-pending-ownership"}, o)
	}
	if o.Cleanup && o.Ops == 0 && o.Pins == 0 && !o.NativeClosed {
		o.NativeClosed = true
		o.NativeCloseCount++
		m.record(event{"event": "native-close", "reason": "cleanup-and-all-retention-settled"}, o)
	}
}

func (m *machine) abort(a *acquisition) bool {
	if a.Settled {
		m.emit(event{"event": "settlement-rejected", "acquisition": a.ID, "reason": "already-settled"})
		return false
	}
	a.Settled = true
	a.Open.Pending--
	m.Settlements++
	m.record(event{"event": "abort", "acquisition": a.ID, "process": a.Target.ID}, a.Open)
	m.cleanup(a.Open)
	return true
}

func (m *machine) publish(a *acquisition, slotAvailable bool) binding {
	if a == nil || a.Settled {
		panic("scenario attempted publication without pending acquisition")
	}
	reason := "admitted"
	if !a.Target.Active {
		reason = "target-retired"
	} else if a.Open.Cleanup {
		reason = "open-cleaned"
	} else if !slotAvailable {
		reason = "no-slot"
	}
	accepted := reason == "admitted"
	m.emit(event{"event": "publication-decision", "acquisition": a.ID, "process": a.Target.ID,
		"target_active": a.Target.Active, "pending": !a.Settled, "slot_available": slotAvailable,
		"accepted": accepted, "reason": reason})
	if !accepted {
		m.Rejections++
		m.abort(a)
		return binding{}
	}
	number := m.Next
	m.Next++
	m.Generations[number]++
	token := binding{a.Target.ID, number, m.Generations[number]}
	m.Handles[number] = handle{token, a.Target, a.Open}
	a.Open.Live++
	a.Open.Pending--
	a.Settled = true
	m.Publications++
	m.Settlements++
	m.record(event{"event": "publish", "acquisition": a.ID, "handle": token}, a.Open)
	return token
}

func (m *machine) close(token binding, reason string) bool {
	h, ok := m.Handles[token.Slot]
	if !ok || h.Binding != token {
		m.emit(event{"event": "close-noop", "handle": token, "reason": "absent-binding"})
		return false
	}
	delete(m.Handles, token.Slot)
	h.Open.Live--
	m.record(event{"event": "close-binding", "handle": token, "reason": reason}, h.Open)
	m.cleanup(h.Open)
	return true
}

func (m *machine) retire(p *process) {
	if !p.Active {
		panic("scenario retired process twice")
	}
	p.Active = false
	m.emit(event{"event": "process-retire", "process": p.ID, "from": "active", "to": "retired"})
	// Stable iteration keeps traces reproducible, independent of Go map order.
	for n := 1; n < m.Next; n++ {
		if h, ok := m.Handles[n]; ok && h.Process == p {
			m.close(h.Binding, "retirement")
		}
	}
}

func (m *machine) operation(token binding) *operation {
	h, ok := m.Handles[token.Slot]
	if !ok || h.Binding != token || !h.Process.Active || h.Open.Cleanup {
		panic("scenario operation lacks live authority")
	}
	h.Open.Ops++
	op := &operation{ID: fmt.Sprintf("operation-%d", len(m.Operations)+1), Open: h.Open, Target: h.Process}
	m.Operations = append(m.Operations, op)
	m.record(event{"event": "admit-operation", "operation": op.ID, "handle": token}, h.Open)
	return op
}

func (m *machine) commitWrite(op *operation) {
	if op.Completed {
		panic("write after completion")
	}
	op.Open.Object.Size = 4
	m.record(event{"event": "commit-native-write", "operation": op.ID}, op.Open)
}

func (m *machine) complete(op *operation) {
	if op.Completed {
		panic("operation already settled")
	}
	op.Completed = true
	op.Open.Ops--
	m.record(event{"event": "complete-operation", "operation": op.ID, "process": op.Target.ID}, op.Open)
	decision, reason := "suppressed", "execution-retired"
	if op.Target.Active {
		m.GuestDeliveries++
		decision, reason = "delivered", "execution-active"
	}
	m.emit(event{"event": "delivery-decision", "operation": op.ID, "process": op.Target.ID,
		"execution_active": op.Target.Active, "decision": decision, "reason": reason})
	m.cleanup(op.Open)
}

func (m *machine) effect(a *acquisition, kind string) {
	if a.Settled {
		panic("external effect without acquisition")
	}
	a.Open.Object.Size = 0
	m.Names["file"] = a.Open.Object
	m.record(event{"event": "commit-" + kind, "acquisition": a.ID, "name": "file"}, a.Open)
}

func (m *machine) pin(o *open) string {
	m.NextPin++
	id := fmt.Sprintf("storage-%d", m.NextPin)
	m.Pins[id] = o
	o.Pins++
	m.record(event{"event": "retain-storage", "pin": id}, o)
	return id
}

func (m *machine) unpin(id string) {
	o, ok := m.Pins[id]
	if !ok {
		panic("storage pin already released")
	}
	delete(m.Pins, id)
	o.Pins--
	m.record(event{"event": "release-storage", "pin": id}, o)
	m.cleanup(o)
}

func (m *machine) read(token binding) {
	h, ok := m.Handles[token.Slot]
	if !ok || h.Binding != token || !h.Process.Active || h.Open.Cleanup {
		panic("read lacks live authority")
	}
	h.Open.Position++
	m.record(event{"event": "read", "handle": token}, h.Open)
}

type result struct {
	ID           string         `json:"id"`
	Name         string         `json:"name"`
	Schedule     []string       `json:"schedule"`
	Facts        map[string]any `json:"facts"`
	Trace        []event        `json:"trace"`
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
		var source, target *process
		var original binding
		var dup *acquisition
		m.step("setup", "initialize", func() {
			source, target = m.process(), m.process()
			obj := m.object("volume-A/object-1/incarnation-1", 7)
			a := m.reserve(obj, source, read, read)
			original = m.publish(a, true)
			dup = m.duplicate(original, target)
		})
		published := binding{}
		for _, action := range schedule {
			m.step("schedule", action, func() {
				switch action {
				case "close-source":
					m.close(original, "explicit")
				case "publish":
					published = m.publish(dup, true)
				case "retire-target":
					m.retire(target)
				}
			})
		}
		secondRejected := false
		m.step("check", "second-settlement", func() { secondRejected = !m.abort(dup) })
		results = append(results, finish(m, "duplicate-source-close-target-retirement", schedule,
			map[string]any{"duplicate_published": published.Slot != 0, "target_active": target.Active,
				"second_settlement_rejected": secondRejected}))
	}
	return results
}

func operationSchedules() []result {
	var results []result
	for _, schedule := range permutations([]string{"close-binding", "complete", "retire-process"}) {
		m := newMachine()
		var p *process
		var obj *object
		var original binding
		var op *operation
		m.step("setup", "initialize", func() {
			p = m.process()
			obj = m.object("volume-A/object-1/incarnation-1", 0)
			a := m.reserve(obj, p, write, all)
			original = m.publish(a, true)
			op = m.operation(original)
			// The native write is already committed before every schedule. This
			// does not qualify sharing release before a pending native write.
			m.commitWrite(op)
		})
		for _, action := range schedule {
			m.step("schedule", action, func() {
				switch action {
				case "close-binding":
					m.close(original, "explicit")
				case "complete":
					m.complete(op)
				case "retire-process":
					m.retire(p)
				}
			})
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
			var p *process
			var obj *object
			var a *acquisition
			m.step("setup", "initialize", func() {
				p = m.process()
				obj = m.object("volume-A/object-1/incarnation-1", 8)
				if kind == "truncate" {
					m.bind("file", obj)
				}
				a = m.reserve(obj, p, write, all)
			})
			m.step("schedule", kind, func() { m.effect(a, kind) })
			published := binding{}
			m.step("schedule", failure, func() {
				if failure == "retirement" {
					m.retire(p)
				}
				published = m.publish(a, failure != "no-slot")
			})
			secondRejected := false
			m.step("check", "second-settlement", func() { secondRejected = !m.abort(a) })
			results = append(results, finish(m, "failed-publication-effects", []string{kind, failure},
				map[string]any{"published": published.Slot != 0, "name_survives": m.Names["file"] == obj,
					"size": obj.Size, "second_settlement_rejected": secondRejected}))
		}
	}
	return results
}

func replacement() result {
	m := newMachine()
	var p *process
	var old, replacement *object
	m.step("setup", "initialize", func() {
		p = m.process()
		old = m.object("volume-A/object-1/incarnation-1", 7)
		replacement = m.object("volume-A/object-2/incarnation-1", 9)
		m.bind("file", old)
	})
	var a *acquisition
	m.step("schedule", "resolve", func() { a = m.reserve(m.Names["file"], p, write, all) })
	m.step("schedule", "replace", func() { m.bind("file", replacement) })
	matched := false
	m.step("schedule", "validate", func() {
		matched = a.Open.Object == m.Names["file"]
		m.emit(event{"event": "name-validation", "name": "file", "acquisition": a.ID,
			"pinned": a.Open.Object.Identity, "current": m.Names["file"].Identity, "matched": matched})
		if !matched {
			m.abort(a)
		} else {
			m.effect(a, "truncate")
			m.publish(a, true)
		}
	})
	return finish(m, "namespace-replaced-before-destructive-commit", []string{"resolve", "replace", "validate"},
		map[string]any{"identity_matches": matched, "old_size": old.Size,
			"replacement_size": replacement.Size, "published": len(m.Handles) != 0})
}

func storageOnly() result {
	m := newMachine()
	var p *process
	var a *acquisition
	var original binding
	m.step("setup", "initialize", func() {
		p = m.process()
		obj := m.object("volume-A/object-1/incarnation-1", 2)
		a = m.reserve(obj, p, read, all)
		original = m.publish(a, true)
	})
	pin := ""
	m.step("schedule", "pin", func() { pin = m.pin(a.Open) })
	cleanupWithPin := false
	m.step("schedule", "close", func() {
		m.close(original, "explicit")
		cleanupWithPin = a.Open.Cleanup && !a.Open.NativeClosed
	})
	var dup *acquisition
	m.step("schedule", "duplicate", func() { dup = m.duplicate(original, p) })
	m.step("schedule", "unpin", func() { m.unpin(pin) })
	return finish(m, "storage-pin-cannot-publish", []string{"pin", "close", "duplicate", "unpin"},
		map[string]any{"cleanup_while_storage_retained": cleanupWithPin, "acquisition_rejected": dup == nil})
}

func independentPosition() result {
	m := newMachine()
	var p *process
	var obj *object
	m.step("setup", "initialize", func() {
		p = m.process()
		obj = m.object("volume-A/object-1/incarnation-1", 8)
	})
	var a, b *acquisition
	var one, two, three binding
	m.step("schedule", "open", func() {
		a = m.reserve(obj, p, read, all)
		one = m.publish(a, true)
	})
	m.step("schedule", "open", func() {
		b = m.reserve(obj, p, read, all)
		two = m.publish(b, true)
	})
	m.step("schedule", "duplicate", func() { three = m.publish(m.duplicate(one, p), true) })
	m.step("schedule", "read", func() { m.read(one) })
	m.step("schedule", "read", func() { m.read(three) })
	shared, separate := a.Open.Position, b.Open.Position
	m.step("teardown", "close-all", func() {
		m.close(one, "explicit")
		m.close(two, "explicit")
		m.close(three, "explicit")
	})
	return finish(m, "independent-open-versus-duplicate-position", []string{"open", "open", "duplicate", "read", "read"},
		map[string]any{"shared_position": shared, "independent_position": separate,
			"same_object": a.Open.Object == b.Open.Object, "same_open": a.Open == b.Open})
}

func pendingSharing() result {
	m := newMachine()
	var p *process
	var obj *object
	m.step("setup", "initialize", func() {
		p = m.process()
		obj = m.object("volume-A/object-1/incarnation-1", 8)
	})
	var a, b, firstConflict *acquisition
	m.step("schedule", "reserve-read", func() { a = m.reserve(obj, p, read, read) })
	m.step("schedule", "try-write", func() { firstConflict = m.reserve(obj, p, write, all) })
	m.step("schedule", "abort-read", func() { m.abort(a) })
	m.step("schedule", "reserve-write", func() { b = m.reserve(obj, p, write, all) })
	m.step("schedule", "abort-write", func() { m.abort(b) })
	return finish(m, "pending-open-reserves-sharing", []string{"reserve-read", "try-write", "abort-read", "reserve-write", "abort-write"},
		map[string]any{"while_pending_rejected": firstConflict == nil, "after_abort_admitted": b != nil,
			"unchanged_size": obj.Size})
}

func incarnation() result {
	m := newMachine()
	var p *process
	var old, newObject *object
	m.step("setup", "initialize", func() {
		p = m.process()
		old = m.object("volume-A/native-17/incarnation-1", 3)
	})
	var a, b *acquisition
	var one, two binding
	m.step("schedule", "open-old", func() {
		a = m.reserve(old, p, read, all)
		one = m.publish(a, true)
	})
	m.step("schedule", "close-old", func() { m.close(one, "explicit") })
	m.step("schedule", "reuse-native-id", func() {
		newObject = m.object("volume-A/native-17/incarnation-2", 6)
		b = m.reserve(newObject, p, read, all)
	})
	m.step("schedule", "reuse-slot", func() {
		m.Next = one.Slot
		m.emit(event{"event": "slot-select", "slot": one.Slot})
		two = m.publish(b, true)
	})
	var stale *acquisition
	boundNew := false
	m.step("schedule", "lookup-stale", func() {
		stale = m.duplicate(one, p)
		boundNew = m.Handles[two.Slot].Open.Object == newObject
	})
	m.step("teardown", "close-new", func() { m.close(two, "explicit") })
	return finish(m, "native-id-and-handle-slot-reuse", []string{"open-old", "close-old", "reuse-native-id", "reuse-slot", "lookup-stale"},
		map[string]any{"stale_rejected": stale == nil, "new_binding_correct": boundNew,
			"old_identity": old.Identity, "new_identity": newObject.Identity,
			"old_generation": one.Generation, "new_generation": two.Generation})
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
		"schema": "forge-fs-model-v2", "platform": "model",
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
