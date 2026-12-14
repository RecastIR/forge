package hostreservation

// Recovery is observational. The caller must make a separate ordinary
// request even when it recovers an untouched or released pair.
type recovery struct {
	Barriers     []string
	Captured     view
	Class        string
	Generation   int64
	Head, Reason string
}

func (m *machine) recover(tx, failure string, gap func()) recovery {
	m.lock()
	defer m.unlock()
	var r recovery
	r.Captured = m.snapshot()
	p, reason := r.Captured.inspect()
	// Unavailable or damaged stores never receive a repair write.
	if m.store.fault != "" {
		reason = m.store.fault
	} else if reason == "" || reason == "close-witness" || reason == "owner-lost" {
		reason = m.store.barrier(failure, &r.Barriers)
		r.Captured = m.snapshot()
	}
	if reason == "" {
		// An intervening caller must independently review this proven image.
		m.fence = ""
		var checked verification
		p, checked = m.review(r.Captured, gap, failure == "replay")
		reason = checked.Reason
	} else if m.verifyOutside(r.Captured).Reason != inspectReason(r.Captured) {
		panic("independent refusal disagreement")
	}
	m.fence = reason
	r.Generation, r.Head = p.Generation, p.Head
	r.Class, r.Reason = "U", reason
	if reason != "" {
		return r
	}
	r.Class, r.Reason = "N", "untouched"
	for _, raw := range r.Captured.Media.History[1:] {
		h, _ := decode[decision](raw)
		if h.Request.Tx == tx {
			r.Class, r.Reason = "C", h.Reason
			break
		}
	}
	return r
}

func inspectReason(v view) string { _, why := v.inspect(); return why }

func (m *machine) verifyOutside(v view) verification {
	m.unlock()
	check := m.verify(encode(v))
	m.lock()
	return check
}
