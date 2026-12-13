//go:build darwin || linux

package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"math"
	"reflect"
	"strings"
	"time"
)

// Go's struct decoder accepts case aliases and missing zero-valued fields.
// Require the exact v5/v3 representation, ignoring object order and spacing.
func decodeCurrent(data []byte, target any) error {
	if err := rejectDuplicateJSONKeys(data); err != nil {
		return err
	}
	d := json.NewDecoder(bytes.NewReader(data))
	d.DisallowUnknownFields()
	if err := d.Decode(target); err != nil {
		return err
	}
	canonical, err := json.Marshal(target)
	if err != nil {
		return err
	}
	var original, expected any
	for _, item := range []struct {
		raw  []byte
		dest *any
	}{{data, &original}, {canonical, &expected}} {
		decoder := json.NewDecoder(bytes.NewReader(item.raw))
		decoder.UseNumber()
		if err := decoder.Decode(item.dest); err != nil {
			return err
		}
	}
	if !reflect.DeepEqual(original, expected) {
		return fmt.Errorf("missing, aliased or unexpected receipt field")
	}
	return nil
}

// The reader derives the first status and each conflict from the ordered
// evidence. A consuming wait that contradicts an earlier failed poll may
// still agree with the first status. A syscall error is not a negative poll.
func replayTerminals(steps []observation) error {
	var first *termination
	for _, s := range steps {
		var expected terminalConflict
		switch s.Operation {
		case "observe", "authority", "settlement_poll", "settle", "reap":
			if s.Exit != nil {
				if first == nil {
					first = s.Exit
				} else if *first != *s.Exit {
					expected = "changed"
				}
			} else if first != nil && (s.Operation == "authority" || s.Operation == "settle") &&
				(s.Error == "" || s.Error == "terminal status disappeared") {
				expected = "disappeared"
			}
		}

		if s.Conflict != expected {
			return fmt.Errorf("terminal conflict inconsistent at %s", s.Operation)
		}
		if expected != "" {
			if s.Operation == "settlement_poll" || s.Lost || s.Members != nil || s.Error != "terminal status "+string(expected) {
				return fmt.Errorf("invalid terminal conflict at %s", s.Operation)
			}
		} else if s.Error == "terminal status changed" || s.Error == "terminal status disappeared" ||
			s.Exit != nil && (s.Lost || s.Error != "" && s.Operation != "settle") {
			return fmt.Errorf("unsubstantiated terminal conflict or exit at %s", s.Operation)
		}
	}
	return nil
}

// Reconstruct the permissible trace independently of processOwner and clean.
// The second result distinguishes contradictory evidence from an honest failure.
func replayOwnership(row command) (bool, error) {
	r := row.Owner
	bad := func(reason string) (bool, error) { return false, fmt.Errorf("%s: %s", row.Label, reason) }
	if r.Steps == nil || r.RetirementNS < 0 {
		return bad("missing process observations")
	}
	if err := replayTerminals(r.Steps); err != nil {
		return bad(err.Error())
	}
	if r.PID == 0 {
		if r.Retired || r.RetirementNS != 0 || row.ReturnCode != nil || row.TimedOut || row.Passed {
			return bad("unstarted command claims an outcome")
		}
		if r.Primary == "launch_failure" {
			if len(r.Steps) != 1 || r.Steps[0].Lost || r.Steps[0].Operation != "launch" || r.Steps[0].Error == "" || row.Error != r.Steps[0].Error || r.Steps[0].Exit != nil || r.Steps[0].Members != nil {
				return bad("invalid failed launch")
			}
		} else if len(r.Steps) != 0 || row.Error != "" || !(r.Primary == "not_started" || r.Primary == "owner_failure" || r.Primary == "cancelled" && r.Cancelled) {
			return bad("unstarted command has process evidence")
		}
		return false, nil
	}
	if r.PID <= 1 || r.PID > math.MaxInt32 || r.RetirementNS == 0 {
		return bad("invalid acquisition or retirement duration")
	}
	steps := map[string]observation{}
	rank := map[string]int{
		"acquire": 1, "observe": 2, "members": 3, "authority": 4, "recheck": 5,
		"kill": 6, "stop_expired": 6, "settlement_poll": 7, "additional": 8,
		"settle": 9, "seal": 10, "reap": 11, "absent": 12, "release": 13,
	}
	lost := false
	last := 0
	failed := false
	for _, s := range r.Steps {
		if rank[s.Operation] <= last {
			return bad("unknown, duplicated or out-of-order operation " + s.Operation)
		}
		if lost && s.Operation != "seal" && s.Operation != "release" {
			return bad("use after loss of ownership")
		}
		if s.Lost {
			if s.Error == "" || s.Operation != "observe" && s.Operation != "authority" && s.Operation != "settle" && s.Operation != "reap" {
				return bad("unattributed ownership loss")
			}
			lost = true
		}
		last = rank[s.Operation]
		steps[s.Operation] = s
		failed = failed || s.Error != ""
		if x := s.Exit; x != nil {
			switch s.Operation {
			case "observe", "authority", "settlement_poll", "settle", "reap":
			default:
				return bad("misplaced exit")
			}
			if !(x.Code >= 0 && x.Code <= 255 && x.Signal == 0 || x.Code == -1 && x.Signal > 0 && x.Signal < 128) {
				return bad("invalid terminal result")
			}
		}
		if s.Members != nil {
			switch s.Operation {
			case "members", "recheck", "settle", "additional":
			default:
				return bad("misplaced group observation")
			}
			if len(s.Members) > 2 || len(s.Members) == 1 && s.Members[0] != r.PID {
				return bad("incomplete or oversized group sample")
			}
			seen := map[int]bool{}
			for _, pid := range s.Members {
				if pid <= 1 || pid > math.MaxInt32 || seen[pid] {
					return bad("invalid group observation")
				}
				seen[pid] = true
			}
		}
	}
	has := func(name string) bool { _, ok := steps[name]; return ok }
	sole := func(name string) bool { return reflect.DeepEqual(steps[name].Members, []int{r.PID}) }
	if !has("acquire") || !has("seal") || !has("release") || steps["seal"].Error != "" {
		return bad("incomplete ownership trace")
	}
	observed := steps["observe"]
	natural := observed.Exit
	switch {
	case steps["acquire"].Error != "":
		if has("observe") || r.Primary != "owner_failure" {
			return bad("invalid construction rollback")
		}
	case !has("observe"):
		return bad("missing non-consuming observation")
	case observed.Error != "":
		if r.Primary != "observation_failure" || natural != nil {
			return bad("invalid observation failure")
		}
	case natural != nil:
		if row.ReturnCode == nil || *row.ReturnCode != natural.Code {
			return bad("primary status replaced")
		}
		if natural.Signal != 0 {
			if r.Primary != "signaled" || !strings.HasPrefix(row.Error, "signal: ") {
				return bad("missing signal cause")
			}
		} else {
			want := ""
			if natural.Code != 0 {
				want = fmt.Sprintf("exit status %d", natural.Code)
			}
			if r.Primary != "exited" || row.Error != want {
				return bad("natural exit contradicts primary outcome")
			}
		}
	case !(r.Primary == "cancelled" && r.Cancelled || r.Primary == "timeout" && row.TimedOut):
		return bad("unexplained stop")
	}
	if natural == nil && (row.ReturnCode != nil || row.Error != "") {
		return bad("cleanup created a primary exit")
	}
	for _, name := range []string{"members", "recheck"} {
		if has(name) && steps[name].Error == "" && len(steps[name].Members) == 0 {
			return bad("empty membership observation")
		}
	}
	if has("stop_expired") && steps["stop_expired"].Error == "" {
		return bad("missing stop error")
	}
	poll := steps["settlement_poll"]
	if has("settlement_poll") != has("additional") || has("additional") && (poll.Exit == nil || poll.Error != "" || !has("settle")) {
		return bad("incomplete intermediate settlement poll")
	}
	if has("additional") && (len(steps["additional"].Members) != 2 || steps["additional"].Error != "") {
		return bad("unsubstantiated additional group member")
	}
	// Later failures cannot justify omissions in earlier phases. Only
	// explicit loss at or before a boundary can prevent its next operation.
	if has("members") == observed.Lost ||
		has("settle") == (observed.Lost || steps["authority"].Lost) ||
		has("reap") == (observed.Lost || steps["authority"].Lost || steps["settle"].Lost) {
		return bad("unexplained abandonment of ownership")
	}
	requireAuthority := has("members") && steps["members"].Error == "" && observed.Error == "" && (natural == nil || !sole("members"))
	if has("authority") != requireAuthority {
		return bad("missing or unexpected authority check")
	}
	allowed := has("authority") && steps["authority"].Error == ""
	if has("recheck") != (allowed && steps["authority"].Exit != nil) {
		return bad("missing or unexpected membership recheck")
	}
	stop := allowed && (!has("recheck") || steps["recheck"].Error == "" && !sole("recheck"))
	if (has("kill") || has("stop_expired")) != stop {
		return bad("missing or unexpected stop decision")
	}
	// A failed settlement can include a last successful group sample at
	// expiry. Such a sample still needs the exit and any earlier poll.
	settlement := steps["settle"]
	if len(settlement.Members) > 0 && settlement.Exit == nil ||
		len(settlement.Members) == 2 && !has("additional") {
		return bad("settlement lacks preceding terminal or group evidence")
	}
	if has("settle") && settlement.Error == "" && (settlement.Exit == nil || !sole("settle")) {
		return bad("settlement without reserved exited leader")
	}
	reaped := steps["reap"].Exit
	if has("reap") && reaped == nil && steps["reap"].Error == "" || has("absent") != (reaped != nil) {
		return bad("absence and reap evidence disagree")
	}
	retired := !failed && r.RetirementNS <= int64(time.Second)
	if r.Retired != retired {
		return bad("unsubstantiated retirement verdict")
	}
	return retired && natural != nil && natural.Signal == 0 && !r.Cancelled && !row.TimedOut && sole("members") && !has("authority") && !has("additional"), nil
}

func validateStreams(directory string, row command, files map[string]string) ([]byte, error) {
	if row.Stdout.Path != row.Label+".stdout" || row.Stderr.Path != row.Label+".stderr" {
		return nil, fmt.Errorf("%s: misattributed streams", row.Label)
	}
	if row.Streams != "retained" {
		if row.Streams != "partial" && !(row.Streams == "pending" && row.State == "running") || row.Passed || len(row.Outputs) != 0 {
			return nil, fmt.Errorf("%s: invalid partial evidence", row.Label)
		}
		for _, stream := range []artifact{row.Stdout, row.Stderr} {
			if _, ok := files[stream.Path]; ok || stream.SHA256 != "" || stream.Size != 0 {
				return nil, fmt.Errorf("%s: unstable output represented as final", row.Label)
			}
		}
		return nil, nil
	}
	if row.Owner.PID != 0 && !row.Owner.Retired || row.StreamError != "" {
		return nil, fmt.Errorf("%s: unconfirmed writers", row.Label)
	}
	if _, err := readRetained(directory, row.Stdout); err != nil {
		return nil, err
	}
	return readRetained(directory, row.Stderr)
}
