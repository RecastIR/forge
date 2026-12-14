package hostreservation

import (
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
