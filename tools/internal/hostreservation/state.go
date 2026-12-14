// Package hostreservation models a cooperative reservation. All identities,
// storage operations and rights are synthetic. No host adapters are provided.
package hostreservation

import (
	"slices"
	"strings"
)

type binding struct {
	Anchor, Clock, Domain, Epoch, History, Incarnation, Lock, Profile string
	Version                                                           int64
}

type request struct {
	At                                                        int64
	Authorized                                                bool
	Budget                                                    int64
	Cancelled                                                 bool
	Clock                                                     string
	Deadline, Grant                                           int64
	Op, Owner, Plan, Producer, Proof, Purpose, Root, Task, Tx string
	Version                                                   int64
}

type waiting struct {
	Deadline int64
	Original request
	Task     string
}

// A single outstanding child is sufficient to exercise narrowing and close.
// The registration list and reservation have independent lifetimes.
type state struct {
	Borrow                  string
	BorrowDeadline          int64
	Closed                  bool
	Deadline, Grant         int64
	Holder, Intent          string
	Last, PermitDeadline    int64
	Plan, Producer, Purpose string
	Queue                   []waiting
	Root                    string
	Settled, Started        bool
	Tasks                   []string
}

func (r request) valid() bool {
	if r.Version != 1 || r.At < 0 || r.Budget < 0 || r.Deadline < 0 || r.Grant < 0 || r.Tx == "" {
		return false
	}
	for _, v := range []string{r.Clock, r.Op, r.Owner, r.Plan, r.Producer, r.Proof, r.Purpose, r.Root, r.Task, r.Tx} {
		for _, ch := range v {
			if ch < 32 || ch > 126 {
				return false
			}
		}
	}
	return true
}

func physical(name string) string {
	switch name {
	case "alias-a":
		return "root-a"
	case "alias-b":
		return "root-b"
	case "alias-old-1":
		return "old-1"
	case "alias-old-2":
		return "old-2"
	}
	return name
}

func excluded(root string) bool {
	for _, path := range []string{"old-1", "old-2", "scratch-1", "scratch-2"} {
		if root == path || strings.HasPrefix(root, path+"/") {
			return true
		}
	}
	return false
}

func (s state) apply(r request, generation int64, veto bool) (state, string) {
	if !r.valid() {
		return s, "invalid-request"
	}
	if r.At < s.Last || r.Clock != "ticks" {
		return s, "clock"
	}
	s.Last = r.At
	if r.Version != 1 || r.Tx == "" || r.Plan == "" || r.Producer == "" || r.Task == "" || r.Owner != "owner-"+r.Task || !r.Authorized {
		return s, "identity"
	}
	// Deadlines retire pending requests, never a reservation. Keep an
	// explicit dequeue of its own expired request observable as expired.
	s.Queue = slices.DeleteFunc(slices.Clone(s.Queue), func(w waiting) bool {
		return w.Deadline <= r.At && !(w.Task == r.Task && r.Op == "dequeue")
	})
	if r.Cancelled && r.Op != "withdraw" && r.Op != "stop" {
		s.Queue = slices.DeleteFunc(s.Queue, func(w waiting) bool { return w.Task == r.Task })
		return s, "cancelled"
	}
	if r.Op == "register" {
		if s.Holder == r.Task && !slices.Contains(s.Tasks, r.Task) {
			return s, "reserved-task"
		}
		if slices.Contains(s.Tasks, r.Task) {
			return s, "duplicate-task"
		}
		if len(s.Tasks) >= 2 {
			return s, "task-limit"
		}
		s.Tasks = append(slices.Clone(s.Tasks), r.Task)
		return s, "registered"
	}
	if !slices.Contains(s.Tasks, r.Task) {
		return s, "unregistered"
	}
	index := slices.IndexFunc(s.Queue, func(w waiting) bool { return w.Task == r.Task })
	switch r.Op {
	case "leave":
		if index >= 0 {
			return s, "queued-task"
		}
		i := slices.Index(s.Tasks, r.Task)
		s.Tasks = slices.Delete(slices.Clone(s.Tasks), i, i+1)
		return s, "left"
	case "withdraw":
		if index < 0 {
			return s, "no-request"
		}
		s.Queue = slices.Delete(slices.Clone(s.Queue), index, index+1)
		return s, "withdrawn"
	case "acquire", "wait":
		root := physical(r.Root)
		if excluded(root) {
			return s, "excluded-root"
		}
		if root != "root-a" && root != "root-b" || r.Purpose != "build" {
			return s, "root-or-purpose"
		}
		if veto {
			return s, "external-hold"
		}
		if r.At >= r.Deadline || r.Budget == 0 || r.Budget > r.Deadline-r.At {
			return s, "budget"
		}
		if s.Holder == r.Task {
			return s, "already-held"
		}
		if index >= 0 {
			return s, "duplicate-request"
		}
		if s.Holder != "" || len(s.Queue) > 0 {
			if r.Op == "acquire" {
				if s.Holder != "" {
					return s, "busy"
				}
				return s, "fifo"
			}
			s.Queue = append(slices.Clone(s.Queue), waiting{Deadline: r.At + r.Budget, Original: r, Task: r.Task})
			return s, "queued"
		}
		return s.reserve(r, generation, r.At+r.Budget)
	case "dequeue":
		if index != 0 {
			return s, "fifo"
		}
		// Deadline and Budget are structurally validated continuation fields.
		// Only the bound wait authorizes time, including after dequeue.
		w := s.Queue[0]
		if r.Proof != hash(w.Original) || r.Root != w.Original.Root || r.Purpose != w.Original.Purpose || r.Plan != w.Original.Plan || r.Producer != w.Original.Producer {
			return s, "queue-binding"
		}
		if r.At >= w.Deadline {
			s.Queue = slices.Clone(s.Queue[1:])
			return s, "expired"
		}
		if veto {
			return s, "external-hold"
		}
		if s.Holder != "" {
			return s, "busy"
		}
		s.Queue = slices.Clone(s.Queue[1:])
		return s.reserve(r, generation, w.Deadline)
	}
	if s.Holder != r.Task {
		return s, "foreign-owner"
	}
	if s.Grant != r.Grant {
		return s, "stale-grant"
	}
	if r.Plan != s.Plan || r.Producer != s.Producer {
		return s, "grant-binding"
	}
	switch r.Op {
	case "borrow", "permit", "start":
		if s.Closed {
			return s, "stopped"
		}
		if veto {
			return s, "external-hold"
		}
		if r.At >= s.Deadline || r.Deadline > s.Deadline || r.Budget == 0 || r.At >= r.Deadline || r.Budget > r.Deadline-r.At {
			return s, "budget"
		}
		if r.Root != s.Root+"/child" || r.Purpose != "compile" {
			return s, "scope"
		}
		if r.Op == "borrow" {
			if s.Borrow != "" {
				return s, "borrow-open"
			}
			s.Borrow = r.Tx
			s.BorrowDeadline = r.At + r.Budget
			return s, "borrowed"
		}
		if s.Borrow == "" {
			return s, "no-borrow"
		}
		if r.At+r.Budget > s.BorrowDeadline {
			return s, "borrow-budget"
		}
		if r.Op == "permit" {
			if s.Intent != "" || r.Proof != s.Borrow {
				return s, "permit-binding"
			}
			s.PermitDeadline = r.At + r.Budget
			s.Intent = r.Tx
			return s, "permitted"
		}
		if s.Intent == "" || s.Started || r.Proof != s.Intent {
			return s, "intent-binding"
		}
		if r.At+r.Budget > s.PermitDeadline {
			return s, "permit-budget"
		}
		s.Started = true
		return s, "dispatched"
	case "stop":
		if s.Closed {
			return s, "stopped"
		}
		s.Closed = true
		return s, "closed"
	case "resolve":
		if s.Intent == "" || (!s.Started && r.Proof != s.Intent+"/non-start") || (s.Started && r.Proof != s.Intent+"/terminal/drained/absent") {
			return s, "unsettled"
		}
		s.Intent = ""
		s.PermitDeadline = 0
		s.Started = false
		return s, "resolved"
	case "return":
		if s.Intent != "" {
			return s, "intent-open"
		}
		if s.Borrow == "" || r.Proof != s.Borrow {
			return s, "borrow-binding"
		}
		s.Borrow = ""
		s.BorrowDeadline = 0
		return s, "returned"
	case "release":
		if !s.Closed || s.Intent != "" || s.Borrow != "" || r.Proof != "isolated" {
			return s, "unsettled"
		}
		s.Holder, s.Root, s.Purpose, s.Plan, s.Producer = "", "", "", "", ""
		s.Grant, s.Deadline = 0, 0
		s.Closed = false
		s.Settled = true
		return s, "released"
	}
	return s, "operation"
}

func (s state) reserve(r request, generation, deadline int64) (state, string) {
	s.Grant, s.Deadline = generation, deadline
	s.Holder, s.Root, s.Purpose = r.Task, physical(r.Root), r.Purpose
	s.Plan, s.Producer = r.Plan, r.Producer
	s.Settled = false
	return s, "granted"
}
