package hostreservation

import "slices"

type verification struct {
	Digest, Reason, Witness string
}

type attempt struct {
	Ack               string
	Actions           []string
	Delivered, Issued bool
	Read, Reason      string
	Request           request
	Snapshot, Witness string
}

// All mutation belongs to one simulated lock domain. The sole handoff
// is a detached, immutable snapshot to the independent reader.
type machine struct {
	enrolled binding
	external facts
	store    store
	receipts []receipt
	close    []string
	fence    string
	locked   bool
	verify   func(string) verification
}

func (m *machine) lock() {
	if m.locked {
		panic("overlapping transition")
	}
	m.locked = true
}
func (m *machine) unlock() {
	if !m.locked {
		panic("unlock without transition")
	}
	m.locked = false
}

func (m *machine) snapshot() view {
	if !m.locked {
		panic("unlocked snapshot")
	}
	external := m.external
	external.Exclusions = slices.Clone(external.Exclusions)
	return view{Close: slices.Clone(m.close), Enrollment: m.enrolled, External: external,
		Media: copyImage(m.store.visible), Receipts: slices.Clone(m.receipts)}
}

// Return under the lock, including on refusal. The proof belongs to this
// snapshot alone. A concurrent decision can only invalidate it.
func (m *machine) review(v view, gap func(), interrupt bool) (prefix, verification) {
	fault, fence := m.store.fault, m.fence
	raw := encode(v)
	m.unlock()
	check := m.verify(raw)
	if gap != nil {
		gap()
	}
	m.lock()
	p, reason := v.inspect()
	if check.Digest != digest(raw) || check.Reason != reason {
		panic("independent replay disagreement: " + check.Reason + " / " + reason)
	}
	if interrupt {
		check.Reason = "replay-unavailable"
	}
	if hash(m.snapshot()) != check.Digest {
		check.Reason = "stale-snapshot"
	}
	// A failed exclusive create may have left no bytes in either store.
	// Only a newly raised fence or fault can replace the reason.
	if m.fence != fence && m.fence != "" {
		check.Reason = m.fence
	}
	if m.store.fault != fault && m.store.fault != "" {
		check.Reason = m.store.fault
	}
	return p, check
}

func (m *machine) decide(r request, f interruption) attempt {
	m.lock()
	defer m.unlock()
	if m.store.fault != "" {
		return attempt{Request: r, Reason: m.store.fault}
	}
	if m.fence != "" {
		return attempt{Request: r, Reason: m.fence}
	}
	if !r.valid() {
		return attempt{Request: r, Reason: "invalid-request"}
	}
	v := m.snapshot()
	p, check := m.review(v, nil, false)
	a := attempt{Request: r, Snapshot: check.Digest}
	if check.Reason != "" {
		a.Reason = check.Reason
		return a
	}
	if hash(m.store.visible) != hash(m.store.durable) {
		a.Reason = "unproven"
		return a
	}
	if contains(v.Media, r.Tx) {
		a.Reason = "duplicate-transaction"
		return a
	}
	if r.Op == "borrow" || r.Op == "permit" || r.Op == "start" || r.Op == "release" {
		if !v.liveGrant(p.State) {
			a.Reason = "no-delivery"
			return a
		}
	}
	if (r.Op == "permit" || r.Op == "start") && p.State.Borrow != "" && !v.received(p.State.Borrow) {
		a.Reason = "borrow-undelivered"
		return a
	}
	if r.Op == "start" && p.State.Intent != "" && !v.received(p.State.Intent) {
		a.Reason = "permit-undelivered"
		return a
	}
	_, reason := p.State.apply(r, p.Generation+1, v.External.Veto)
	if reason == "released" {
		if f.Part == "witness" {
			check.Witness = ""
		}
		if check.Witness == "" || check.Witness != closeProof(p, v.basis(decisions(v.Media, p.Generation))) {
			a.Reason = "close-witness"
			return a
		}
		a.Witness = check.Witness
		m.close = append(m.close, a.Witness)
	}
	prepare, h, c, _, reason := p.records(v.Enrollment, v.Media.Anchor[len(v.Media.Anchor)-1], r, v.External.Veto, a.Witness)
	a.Reason = reason
	if !m.store.publish("P", prepare, len(v.Media.Anchor), f, &a.Actions) ||
		!m.store.publish("H", h, len(v.Media.History), f, &a.Actions) ||
		!m.store.publish("C", c, len(v.Media.Anchor)+1, f, &a.Actions) {
		m.fence = "recovery-required"
		a.Reason = "interrupted"
		if m.store.fault != "" {
			a.Reason = m.store.fault
		}
		return a
	}
	if f.Part == "read" || f.Part == "ack" && f.Cut != "after" {
		m.fence = "recovery-required"
	}
	if f.Part == "read" && f.Cut == "interrupted" {
		a.Read = f.Cut
		return a
	}
	if f.Part == "read" {
		m.store.corrupt(f.Cut)
	}

	// Exact readback under the same lock is required even on the happy path.
	// A mismatch means neither store can be trusted to advance.
	expected := v.Media
	expected.Anchor = append(slices.Clone(expected.Anchor), prepare, c)
	expected.History = append(slices.Clone(expected.History), h)
	if hash(expected) != hash(m.store.visible) || hash(expected) != hash(m.store.durable) {
		m.fence = "recovery-required"
		a.Read, a.Reason = "failed", "readback"
		return a
	}
	a.Read = "verified"
	if f.Part == "ack" && f.Cut == "before" {
		return a
	}
	a.Ack = "sent"
	if f.Part == "ack" && f.Cut == "during" {
		a.Ack = "interrupted"
		return a
	}
	a.Delivered = f.Part != "ack" || f.Cut == "after"
	a.Issued = a.Delivered && reason == "granted"
	m.receipts = append(m.receipts, receipt{Delivered: a.Delivered, Issued: a.Issued, Tx: r.Tx})
	return a
}
