package hostreservation

import (
	"reflect"
	"slices"
	"strings"
	"testing"
)

const genesis = `{"Anchor":"anchor","Clock":"ticks","Domain":"shared","Epoch":"first","History":"history","Incarnation":"boot","Lock":"lock","Profile":"two-domains","Version":1}`

func TestEncoding(t *testing.T) {
	b, ok := decode[binding](genesis)
	if !ok || hash(b) != "93583d487ba3131d064ee660e11283234c8352b3c47b15a21a960ab632ed3e75" {
		t.Fatalf("genesis encoding %v %s", ok, hash(b))
	}
	for _, raw := range []string{genesis + "\n", strings.Replace(genesis, "1}", "1.0}", 1),
		strings.Replace(genesis, "1}", "9223372036854775808}", 1),
		strings.Replace(genesis, "{", `{"Extra":1,`, 1), strings.Replace(genesis, "{", `{"Version":1,`, 1),
		strings.Replace(genesis, `"Lock":"lock",`, "", 1), strings.Replace(genesis, "ticks", "ó", 1)} {
		if _, ok := decode[binding](raw); ok {
			t.Errorf("accepted malformed binding %s", raw)
		}
	}
}

func TestColdReopen(t *testing.T) {
	b, _ := decode[binding](genesis)
	for _, phase := range []string{"visible", "directory", "durable"} {
		s := store{durable: initial(b)}
		s.reopen()
		var log []string
		if s.publish("P", "prepare", 1, interruption{Part: "P", Cut: phase, Outcome: "warm"}, &log) || len(s.visible.Anchor) != 2 {
			t.Fatal("visibility", phase)
		}
		if s.publish("P", "replace", 1, interruption{}, &log) {
			t.Fatal("replaced final name")
		}
		s.reopen()
		if (len(s.visible.Anchor) == 2) != (phase == "durable") {
			t.Fatal("visibility confused with durability", phase)
		}
	}
}

// Canonical bytes depend on declaration order, because json v2 sorts only
// map keys. Every encoded record must declare its fields in sorted order.
func TestCanonicalFieldOrder(t *testing.T) {
	for _, record := range []any{attempt{}, binding{}, closeBasis{}, commitment{}, decision{}, facts{}, image{},
		interruption{}, receipt{}, recovery{}, request{}, state{}, trace{}, trial{}, verdict{}, verification{},
		view{}, waiting{}} {
		kind := reflect.TypeOf(record)
		var names []string
		for i := range kind.NumField() {
			names = append(names, kind.Field(i).Name)
		}

		if !slices.IsSorted(names) {
			t.Errorf("%s fields are not in canonical order: %v", kind.Name(), names)
		}
	}
}

// The verifier stub reuses the writer's own inspection. It is test support
// for local guards only and provides no independent evidence.
func selfVerified(b binding) *machine {
	m := &machine{enrolled: b, external: facts{Access: "ok", Bind: b, Clearance: true,
		Exclusions: []string{"old-1", "old-2", "scratch-1", "scratch-2"}, Historical: "unconfirmed", Originals: true}}
	m.verify = func(raw string) verification {
		v, ok := decode[view](raw)
		if !ok {
			panic("snapshot encoding")
		}
		return verification{Digest: digest(raw), Reason: inspectReason(v)}
	}
	m.store.durable = initial(b)
	m.store.reopen()
	return m
}

func TestUnproven(t *testing.T) {
	b, _ := decode[binding](genesis)
	m := selfVerified(b)
	r := request{Version: 1, Tx: "t1", Clock: "ticks", Task: "A", Owner: "owner-A", Op: "register",
		Plan: "plan", Producer: "test", Authorized: true}
	if a := m.decide(r, interruption{}); a.Reason != "registered" {
		t.Fatal(a.Reason)
	}

	// The crash image silently lost the committed registration.
	m.store.durable = initial(b)
	visible, durable := hash(m.store.visible), hash(m.store.durable)
	r.At, r.Tx, r.Task, r.Owner = 1, "t2", "B", "owner-B"
	a := m.decide(r, interruption{})
	if a.Reason != "unproven" || len(a.Actions) != 0 || a.Delivered || a.Issued {
		t.Fatalf("unproven store advanced: %+v", a)
	}
	if hash(m.store.visible) != visible || hash(m.store.durable) != durable || len(m.receipts) != 1 {
		t.Fatal("local refusal changed the pair or receipts")
	}
}

func TestBarrierReadback(t *testing.T) {
	b, _ := decode[binding](genesis)
	s := store{durable: initial(b)}
	s.reopen()

	// A crash image can hold staging debris that the live view never showed.
	s.durable.Residue = []string{"P", "debris"}
	var log []string
	if why := s.barrier("", &log); why != "readback" || len(log) != 7 {
		t.Fatal("reopen hid durable debris", why, log)
	}
}

func TestLifetime(t *testing.T) {
	s := state{Tasks: []string{"A"}, Holder: "A", Plan: "x", Producer: "y", Deadline: 70, Grant: 3, Root: "root-a", Borrow: "child", BorrowDeadline: 10}
	r := request{Version: 1, Tx: "request", Clock: "ticks", Task: "A", Owner: "owner-A", Op: "permit", Grant: 3, Plan: "x", Producer: "y", Authorized: true, Proof: "child", Root: "root-a/child", Purpose: "compile", Budget: 4, Deadline: 25, At: 7}
	if _, why := s.apply(r, 4, false); why != "borrow-budget" {
		t.Fatal(why)
	}
	r.At = 6
	next, why := s.apply(r, 4, false)
	if why != "permitted" || next.Intent != "request" || s.Intent != "" {
		t.Fatal("permit registration or source mutation")
	}
	r.Op = "stop"
	stopped, why := next.apply(r, 5, false)
	if why != "closed" || stopped.Intent != "request" {
		t.Fatal("lost in-flight intent")
	}
	r.Op = "start"
	if _, why := stopped.apply(r, 6, false); why != "stopped" {
		t.Fatal(why)
	}
}
