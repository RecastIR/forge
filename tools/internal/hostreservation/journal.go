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

func (r receipt) validIssuance(grant bool) bool {
	return r.Issued == (r.Delivered && grant)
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

// A close witness binds the journal, the earlier witnesses and the delivery
// receipts of decisions already in that journal. External facts are
// excluded: the writer must find them clear before any witness exists, and
// a later change to them must not alter a verified release.
type closeBasis struct {
	Close      []string
	Enrollment binding
	Media      image
	Receipts   []receipt
}

type prefix struct {
	Generation int64
	Head       string
	State      state
}

// Canonical JSON order follows field declaration order, so composite
// literals of encoded records stay keyed.
func (p prefix) records(b binding, parent string, r request, veto bool, witness string) (string, string, string, state, string) {
	n := p.Generation + 1
	next, reason := p.State.apply(r, n, veto)
	h := decision{Bind: b, Generation: n, Obligations: hash(next), Previous: p.Head, Reason: reason,
		Request: r, Version: 1, Veto: veto, Witness: witness}
	a := commitment{Bind: b, Head: hash(h), Kind: "P", Next: n, Obligations: h.Obligations, Op: r.Op,
		Owner: r.Owner, Parent: digest(parent), Previous: p.Head, Prior: n - 1, Reason: reason,
		Request: hash(r), Tx: r.Tx, Version: 1, Witness: witness}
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
		if why := v.deliveryRefusal(p.State, h.Request.Op); why != "" {
			return p, why
		}
		prepare, raw, commit, next, reason := p.records(b, m.Anchor[2*i-2], h.Request, h.Veto, h.Witness)
		if raw != m.History[i] {
			return p, "decision"
		}
		if prepare != m.Anchor[2*i-1] || commit != m.Anchor[2*i] {
			return p, "anchor-link"
		}
		if reason == "released" && !v.witnessed(p, i, h) {
			return p, "close-witness"
		}
		if reason != "released" && h.Witness != "" {
			return p, "unexpected-witness"
		}
		p = prefix{Generation: int64(i), Head: digest(raw), State: next}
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

	// Each delivery receipt answers one journaled decision, and only a
	// delivered grant issues a capability.
	decided := decisions(v.Media, p.Generation)
	seen := map[string]bool{}
	for _, r := range v.Receipts {
		reason, ok := decided[r.Tx]
		if !ok || seen[r.Tx] {
			return p, "foreign-or-repeated-receipt"
		}
		if !r.validIssuance(reason == "granted") {
			return p, "issuance"
		}
		seen[r.Tx] = true
	}
	return p, ""
}

// Map each transaction of the validated journal prefix to its disposition.
func decisions(m image, generation int64) map[string]string {
	decided := map[string]string{}
	for _, raw := range m.History[1 : generation+1] {
		h, _ := decode[decision](raw)
		decided[h.Request.Tx] = h.Reason
	}
	return decided
}

// Restrict a view to the evidence its close witness binds.
func (v view) basis(decided map[string]string) closeBasis {
	receipts := slices.DeleteFunc(slices.Clone(v.Receipts), func(r receipt) bool {
		_, ok := decided[r.Tx]
		return !ok
	})
	return closeBasis{Close: v.Close, Enrollment: v.Enrollment, Media: v.Media, Receipts: receipts}
}

// Rebuild the view the writer held before release i and require the
// recorded witness to be the one derived from it, not just any member of
// the witness list.
func (v view) witnessed(p prefix, i int, h decision) bool {
	at := slices.Index(v.Close, h.Witness)
	if h.Witness == "" || at < 0 {
		return false
	}

	earlier := view{
		Close:      v.Close[:at],
		Enrollment: v.Enrollment,
		Media:      image{Anchor: v.Media.Anchor[:2*i-1], History: v.Media.History[:i]},
		Receipts:   v.Receipts,
	}
	return h.Witness == closeProof(p, earlier.basis(decisions(earlier.Media, p.Generation)))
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

// The writer checks these prerequisites before state.apply, even if the
// request would be denied. A history entry proves commitment only.
func (v view) deliveryRefusal(s state, op string) string {
	switch op {
	case "borrow", "permit", "start", "release":
	default:
		return ""
	}

	if s.Grant <= 0 || s.Grant >= int64(len(v.Media.History)) {
		return "no-delivery"
	}
	grant, ok := decode[decision](v.Media.History[s.Grant])
	if !ok || grant.Reason != "granted" {
		return "no-delivery"
	}
	if why := v.checkDelivery(grant.Request.Tx, true, "no-delivery"); why != "" {
		return why
	}

	if (op == "permit" || op == "start") && s.Borrow != "" {
		if why := v.checkDelivery(s.Borrow, false, "borrow-undelivered"); why != "" {
			return why
		}
	}
	if op == "start" && s.Intent != "" {
		return v.checkDelivery(s.Intent, false, "permit-undelivered")
	}
	return ""
}

func (v view) checkDelivery(tx string, grant bool, missing string) string {
	found := false
	delivered := false
	for _, r := range v.Receipts {
		if r.Tx != tx {
			continue
		}
		if found {
			return "foreign-or-repeated-receipt"
		}
		if !r.validIssuance(grant) {
			return "issuance"
		}
		found, delivered = true, r.Delivered
	}
	if !delivered {
		return missing
	}
	return ""
}

func closeProof(p prefix, basis closeBasis) string {
	return digest("close/" + p.Head + "/" + strconv.FormatInt(p.State.Grant, 10) + "/" + hash(basis))
}
