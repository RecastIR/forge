package q5b

import (
	"encoding/json"
	"os"
	"slices"
	"strconv"
)

type request struct {
	At, Budget, Deadline, Grant                                      int64
	Authorized, Cancelled                                            bool
	Clock, Op, Owner, Plan, Producer, Proof, Purpose, Root, Task, Tx string
}
type attempt struct {
	Request                              request
	Delivered, Issued                    bool
	Reason, Read, Ack, Witness, Snapshot string
}
type journal struct {
	ID       string
	Attempts []attempt
	End      struct {
		Close    []string
		External struct {
			Historical      string
			Exclusions      []string
			Originals, Veto bool
		}
	}
	hash string
}

func traces(wanted map[string]*journal) {
	scan(os.Getenv("Q4_TRACES"), true, func(_ int, line []byte) {
		var h struct{ ID string }
		must(json.Unmarshal(line, &h))
		if j, ok := wanted[h.ID]; ok {
			insist(j == nil, "duplicate trace")
			j = new(journal)
			must(json.Unmarshal(line, j))
			j.hash = digest(line)
			wanted[h.ID] = j
		}
	})
}

func (j *journal) evidence() seq {
	var chain seq
	for i, a := range j.Attempts {
		r := a.Request
		insist(r.Tx == "t"+strconv.Itoa(i+1) && a.Read == "verified" && a.Ack == "sent", j.ID)
		if i >= 2 {
			insist(r.Authorized && !r.Cancelled && r.Clock == "ticks" && r.Task == "A" && r.Grant == 3 &&
				r.Producer == "test" && r.Plan == "plan" && r.Owner == "owner-A" && r.At > j.Attempts[i-1].Request.At, j.ID)
		}
		chain = append(chain, seq{r.Tx, a.Reason, a.Delivered, a.Issued})
	}
	x := j.End.External
	insist(x.Historical == "unconfirmed" && x.Originals && !x.Veto &&
		slices.Equal(x.Exclusions, []string{"old-1", "old-2", "scratch-1", "scratch-2"}), "external")
	return seq{j.ID, j.hash, chain, x.Exclusions}
}

// Only the current prefix can support an admission. Completion and recovery
// records cannot retroactively issue or deliver a missing right.
func (j *journal) remaining(generation int64, d scenario) (int64, string) {
	var end int64
	for i, op := range []string{"acquire", "borrow", "permit"} {
		a := j.Attempts[2+i]
		r := a.Request
		if a.Reason == "closed" {
			return 0, "stopped"
		}
		insist(r.Op == op && r.Proof == []string{"", "", "t4"}[i] &&
			r.Root == []string{"root-a", "root-a/child", "root-a/child"}[i] &&
			r.Purpose == []string{"build", "compile", "compile"}[i] && r.Clock == d.Authority.Clock, "scope")
		if !a.Delivered {
			return 0, []string{"no-delivery", "borrow-undelivered", "permit-undelivered"}[i]
		}
		if i == 0 && (!a.Issued || generation != r.Grant) {
			return 0, "stale-grant"
		}
		if a.Reason != []string{"granted", "borrowed", "permitted"}[i] {
			return 0, a.Reason
		}
		next := add(r.At, r.Budget)
		insist(next <= r.Deadline && (i == 0 || next <= end), "nested budget")
		end = next
		if i == 2 {
			return units(end-r.At, d.Authority.Scale), ""
		}
	}
	panic("prefix")
}

func (j *journal) closeProof(nonstart *journal, launches int, original string) (string, string) {
	a := j.Attempts
	if launches == 0 && j.ID == original {
		insist(slices.Equal(a[:5], nonstart.Attempts[:5]), "unrelated continuation")
		j = nonstart
		a = j.Attempts
	}
	last := a[len(a)-1]
	if launches > 0 {
		s := a[5]
		r := s.Request
		insist(s.Delivered && s.Reason == "dispatched" && r.Proof == "t5" && r.Op == "start" &&
			r.Root == a[4].Request.Root && add(r.At, r.Budget) <= add(a[4].Request.At, a[4].Request.Budget) &&
			a[6].Reason == "closed", "dispatch right")
	}
	if last.Reason != "released" {
		return "held", j.hash
	}
	insist(last.Delivered && last.Witness != "" && slices.Contains(j.End.Close, last.Witness) &&
		a[len(a)-2].Reason == "returned" && a[len(a)-2].Request.Proof == "t4", "release proof")
	if j == nonstart || launches != 0 {
		resolve := a[len(a)-3]
		proof := "t5/non-start"
		if launches != 0 {
			proof = "t5/terminal/drained/absent"
		}
		insist(resolve.Delivered && resolve.Reason == "resolved" && resolve.Request.Proof == proof, "child")
	}
	return "confirmed", j.hash
}
