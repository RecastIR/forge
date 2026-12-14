package hostreservation

import (
	"crypto/sha256"
	"encoding/json/v2"
	"fmt"
	"slices"
	"strconv"
)

func encode(v any) string {
	b, err := json.Marshal(v, json.Deterministic(true))
	if err != nil {
		panic(err)
	}
	return string(b)
}

func decode[T any](raw string) (T, bool) {
	var item T
	for i := 0; i < len(raw); i++ {
		if raw[i] < 32 || raw[i] > 126 {
			return item, false
		}
	}
	err := json.Unmarshal([]byte(raw), &item, json.RejectUnknownMembers(true))
	return item, err == nil && encode(item) == raw
}

func digest(raw string) string { return fmt.Sprintf("%x", sha256.Sum256([]byte(raw))) }
func hash(v any) string        { return digest(encode(v)) }

type decision struct {
	Bind                          binding
	Generation                    int64
	Obligations, Previous, Reason string
	Request                       request
	Version                       int64
	Veto                          bool
	Witness                       string
}

type commitment struct {
	Bind                                     binding
	Head, Kind                               string
	Next                                     int64
	Obligations, Op, Owner, Parent, Previous string
	Prior                                    int64
	Reason, Request, Tx                      string
	Version                                  int64
	Witness                                  string
}

type image struct {
	Anchor, History []string
	Residue         []string
}

type receipt struct {
	Delivered, Issued bool
	Tx                string
}

type facts struct {
	Access               string
	Bind                 binding
	Clearance            bool
	Exclusions           []string
	Historical, Intent   string
	LostOwner, Originals bool
	Receipt              string
	Restore, Veto        bool
}

type view struct {
	Close      []string
	Enrollment binding
	External   facts
	Media      image
	Receipts   []receipt
}

type prefix struct {
	Generation int64
	Head       string
	State      state
}

func (p prefix) records(b binding, parent string, r request, veto bool, witness string) (string, string, string, state, string) {
	n := p.Generation + 1
	next, reason := p.State.apply(r, n, veto)
	h := decision{b, n, hash(next), p.Head, reason, r, 1, veto, witness}
	a := commitment{b, hash(h), "P", n, h.Obligations, r.Op, r.Owner, digest(parent), p.Head, n - 1, reason, hash(r), r.Tx, 1, witness}
	prepare := encode(a)
	a.Kind, a.Parent = "C", digest(prepare)
	return prepare, encode(h), encode(a), next, reason
}

func initial(b binding) image {
	return image{Anchor: []string{encode(b)}, History: []string{encode(b)}}
}

// Keep the last common, validated prefix for diagnostics even on a refusal.
// No discrepancy can turn that prefix into a usable reservation.
func replay(v view) (prefix, string) {
	b, m := v.Enrollment, v.Media
	var p prefix
	if len(m.Anchor) == 0 || len(m.History) == 0 {
		return p, "empty-store"
	}
	if m.Anchor[0] != encode(b) || m.History[0] != encode(b) {
		return p, "genesis"
	}
	p.Head = hash(b)
	seen := map[string]bool{}
	for i := 1; i < len(m.History) && 2*i < len(m.Anchor); i++ {
		h, ok := decode[decision](m.History[i])
		if !ok || h.Version != 1 || !h.Request.valid() {
			return p, "history-record"
		}
		if h.Request.Tx == "" || seen[h.Request.Tx] {
			return p, "duplicate-transaction"
		}
		seen[h.Request.Tx] = true
		if h.Generation != int64(i) || h.Previous != p.Head || h.Bind != b {
			return p, "history-link"
		}
		prepare, raw, commit, next, reason := p.records(b, m.Anchor[2*i-2], h.Request, h.Veto, h.Witness)
		if (reason == "permitted" || reason == "dispatched") && !v.received(p.State.Borrow) {
			return p, "borrow-undelivered"
		}
		if reason == "dispatched" && !v.received(p.State.Intent) {
			return p, "permit-undelivered"
		}
		if raw != m.History[i] {
			return p, "decision"
		}
		if prepare != m.Anchor[2*i-1] || commit != m.Anchor[2*i] {
			return p, "anchor-link"
		}
		if reason == "released" && (h.Witness == "" || !slices.Contains(v.Close, h.Witness)) {
			return p, "close-witness"
		}
		if reason != "released" && h.Witness != "" {
			return p, "unexpected-witness"
		}
		p = prefix{int64(i), digest(raw), next}
	}
	if len(m.Residue) > 0 {
		return p, "debris"
	}
	if len(m.Anchor)%2 == 0 {
		return p, "pending"
	}
	if len(m.Anchor) > 2*len(m.History)-1 {
		return p, "anchor-ahead"
	}
	if len(m.Anchor) < 2*len(m.History)-1 {
		return p, "history-ahead"
	}
	return p, ""
}

func (v view) inspect() (prefix, string) {
	p, reason := replay(v)
	f, b := v.External, v.Enrollment
	switch {
	case f.Access != "ok":
		return p, "anchor-" + f.Access
	case f.Bind.Incarnation != b.Incarnation:
		return p, "incarnation"
	case f.Bind != b:
		return p, "binding"
	case !f.Clearance:
		return p, "clearance"
	case !slices.Equal(f.Exclusions, []string{"old-1", "old-2", "scratch-1", "scratch-2"}):
		return p, "exclusions"
	case f.Historical != "unconfirmed":
		return p, "historical-settlement"
	case !f.Originals:
		return p, "missing-original"
	case f.Restore:
		return p, "known-restore"
	case f.Intent != "":
		return p, "surviving-intent"
	case reason != "":
		return p, reason
	case f.LostOwner:
		return p, "owner-lost"
	}
	if f.Receipt != "" && !contains(v.Media, f.Receipt) {
		return p, "missing-decision"
	}
	return p, ""
}

func contains(m image, tx string) bool {
	if len(m.History) == 0 {
		return false
	}
	for _, raw := range m.History[1:] {
		h, ok := decode[decision](raw)
		if ok && h.Request.Tx == tx {
			return true
		}
	}
	return false
}

func (v view) received(tx string) bool {
	return slices.ContainsFunc(v.Receipts, func(r receipt) bool { return r.Tx == tx && r.Delivered })
}

func (v view) delivered(tx string) bool {
	return slices.ContainsFunc(v.Receipts, func(r receipt) bool { return r.Tx == tx && r.Delivered && r.Issued })
}

func (v view) liveGrant(s state) bool {
	if s.Grant <= 0 || s.Grant >= int64(len(v.Media.History)) {
		return false
	}
	h, ok := decode[decision](v.Media.History[s.Grant])
	return ok && v.delivered(h.Request.Tx)
}

func closeProof(p prefix, v view) string {
	return digest("close/" + p.Head + "/" + strconv.FormatInt(p.State.Grant, 10) + "/" + hash(v))
}
