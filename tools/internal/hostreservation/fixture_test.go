package hostreservation

import (
	"bufio"
	"compress/gzip"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"slices"
	"strings"
	"testing"
)

type trial struct {
	Bind               binding
	Change             string
	Control            int64
	Cut                interruption
	External           facts
	Failure            string
	Follow             []request
	Genesis, Id        string
	Observation, Paper bool
	Probe              request
	Replay             bool
	Requests           []request
	Settlement         bool
	Target, Twin       string
	Version            int64
	Veto               bool
}

type trace struct {
	Attempts    []attempt
	Before      image
	End         view
	Follow, Gap []attempt
	Id, Input   string
	Probe       attempt
	Recovery    recovery
	Version     int64
}

type verdict struct {
	Borrows, Capabilities  int
	Class                  string
	Deliveries, Dispatches int
	Eligible               bool
	Exclusions             []string
	Generation             int64
	Head                   string
	Heavy                  int
	Id                     string
	Observation            bool
	Probe, Reason          string
	Settled                bool
	Tasks                  int
	Tx                     string
	Version                int64
}

func report(t trial, r recovery, probe string) verdict {
	v := r.Captured
	p, _ := replay(v)
	s := p.State
	out := verdict{Class: r.Class, Eligible: probe == "granted", Exclusions: v.External.Exclusions,
		Generation: r.Generation, Head: r.Head, Id: t.Id, Observation: t.Observation, Probe: probe, Reason: r.Reason,
		Settled: s.Settled, Tasks: len(s.Tasks), Tx: t.Target, Version: 1}
	if s.Holder != "" {
		out.Heavy = 1
	}
	if s.Borrow != "" {
		out.Borrows = 1
	}
	for _, receipt := range v.Receipts {
		if receipt.Delivered {
			out.Deliveries++
		}
		if receipt.Issued {
			out.Capabilities++
		}
	}
	for i := int64(1); i <= p.Generation; i++ {
		h, _ := decode[decision](v.Media.History[i])
		if h.Reason == "dispatched" {
			out.Dispatches++
		}
	}
	return out
}

// Only the fixture sees the discarded images. No case identifier, crash
// oracle or cut instructions cross the replay boundary.
func perturb(m *machine, t trial, history []view) {
	f := &m.external
	f.Veto = t.Veto
	if !t.Settlement {
		m.close = nil
	}
	img := &m.store.durable
	switch t.Change {
	case "":
		return
	case "torn":
		raw := img.History[3]
		img.History[3] = raw[:len(raw)/2]
	case "lost-owner", "disconnect":
		f.LostOwner = true
	case "replace-anchor":
		f.Bind.Anchor = "other"
	case "replace-history":
		f.Bind.History = "other"
	case "rewrite":
		f.Historical = "settled"
	case "clear":
		f.Exclusions = slices.Clone(f.Exclusions[1:])
	case "missing-clearance":
		f.Clearance = false
	case "missing-original":
		f.Originals = false
	case "history-g0":
		img.History = history[1].Media.History
	case "history-g1":
		img.History = history[2].Media.History
	case "anchor-g0":
		img.Anchor = history[1].Media.Anchor
	case "missing", "unreadable":
		f.Access = t.Change
	case "empty-anchor":
		img.Anchor = nil
	case "empty-history":
		img.History = nil
	case "boot":
		f.Bind.Incarnation = "next"
	case "seed-anchor", "seed-history":
		replacement := m.enrolled
		replacement.Epoch = "unreviewed"
		if t.Change == "seed-anchor" {
			img.Anchor = []string{encode(replacement)}
		} else {
			img.History = []string{encode(replacement)}
		}
	case "fork":
		h, _ := decode[decision](img.History[3])
		h.Request.Plan = "another-plan"
		prior, why := history[1].inspect()
		if why != "" {
			panic(why)
		}
		// Rebuild H including the grant's changed plan binding. Keep both
		// independent anchor entries and the delivery record untouched.
		_, raw, _, _, why := prior.records(h.Bind, img.Anchor[4], h.Request, h.Veto, h.Witness)
		if why != "granted" {
			panic("fork must remain grantable")
		}
		img.History[3] = raw
	case "omit-t1", "omit-t3", "omit-t4", "omit-t5", "omit-t6", "lost-t3", "lost-t4", "lost-t5", "misissued-t3", "repeat-t3":
		kind, tx, _ := strings.Cut(t.Change, "-")
		i := slices.IndexFunc(m.receipts, func(r receipt) bool { return r.Tx == tx })
		if i < 0 {
			panic("missing receipt for mutation")
		}
		m.receipts = slices.Clone(m.receipts)
		switch kind {
		case "omit":
			m.receipts = slices.Delete(m.receipts, i, i+1)
		case "lost":
			m.receipts[i] = receipt{Tx: tx}
		case "misissued":
			m.receipts[i].Issued = false
		case "repeat":
			m.receipts = append(m.receipts, m.receipts[i])
		}
	case "unanswered-release":
		// Rebind the release to a closed prefix without a grant receipt.
		// A stale witness must not explain this refusal.
		earlier := history[3]
		earlier.Receipts = slices.Delete(slices.Clone(earlier.Receipts), 2, 3)
		prior, why := earlier.inspect()
		if why != "" {
			panic(why)
		}
		proof := closeProof(prior, earlier.basis(decisions(earlier.Media, prior.Generation)))
		prepare, raw, commit, _, why := prior.records(t.Bind, img.Anchor[8], t.Requests[4], false, proof)
		if why != "released" {
			panic("invalid release fixture")
		}
		m.receipts = slices.Delete(slices.Clone(m.receipts), 2, 3)
		m.close = []string{proof}
		img.History[5], img.Anchor[9], img.Anchor[10] = raw, prepare, commit
	case "stale-witness":
		// Rebuild the G3 release around a recorded witness the reader never
		// derived for it. Every link stays consistent, so only the witness
		// binding can refuse the release.
		h, _ := decode[decision](img.History[5])
		prior, why := history[3].inspect()
		if why != "" {
			panic(why)
		}

		stale := digest("stale-witness")
		m.close = append(slices.Clone(m.close), stale)
		prepare, raw, commit, _, why := prior.records(h.Bind, img.Anchor[8], h.Request, h.Veto, stale)
		if why != "released" {
			panic("stale witness must remain releasable")
		}
		img.History[5], img.Anchor[9], img.Anchor[10] = raw, prepare, commit
	case "late-receipt":
		f.Receipt = "t3"
	case "duplicate-receipt":
		m.receipts = append(slices.Clone(m.receipts), m.receipts[len(m.receipts)-1])
	case "forged-issuance":
		m.receipts = slices.Clone(m.receipts)
		m.receipts[0].Issued = true
	case "closing", "receipt", "restore", "invisible", "intent":
		i := 1
		if t.Change == "closing" {
			i = 3
		}
		prior := history[i]
		if t.Control == 30 {
			img.Anchor = prior.Media.Anchor
		} else {
			*img = copyImage(prior.Media)
		}
		m.close = prior.Close
		m.receipts = slices.Clone(prior.Receipts)
		switch t.Change {
		case "receipt":
			f.Receipt = "t3"
		case "restore":
			f.Restore = true
		case "intent":
			f.Intent = "t3"
		}
	default:
		panic("unplanned mutation")
	}
	m.store.reopen()
}

func capture(m *machine) view {
	m.lock()
	defer m.unlock()
	return m.snapshot()
}

func exercise(t trial, reader func(string) verification) (trace, verdict) {
	if t.Version != 1 || t.Bind.Version != 1 || hash(t.Bind) != t.Genesis || t.Bind != t.External.Bind || t.Bind.Anchor == t.Bind.History {
		panic("enrollment")
	}
	m := machine{enrolled: t.Bind, external: t.External, verify: reader}
	m.store.durable = initial(t.Bind)
	m.store.reopen()
	tr := trace{Id: t.Id, Input: hash(t), Version: 1}
	var history []view
	for i, r := range t.Requests {
		var cut interruption
		if i+1 == len(t.Requests) {
			cut = t.Cut
		}
		a := m.decide(r, cut)
		tr.Attempts = append(tr.Attempts, a)
		history = append(history, capture(&m))
	}
	perturb(&m, t, history)
	tr.Before = copyImage(m.store.durable)
	var gap func()
	if t.Failure == "gap" || t.Failure == "gap-fault" {
		gap = func() {
			r := t.Probe
			r.Tx, r.Task, r.Owner, r.Op = "gap", "C", "owner-C", "register"
			var cut interruption
			if t.Failure == "gap-fault" {
				cut = interruption{Part: "P", Cut: "before", Fault: "create", Outcome: "prior"}
			}
			tr.Gap = append(tr.Gap, m.decide(r, cut))
		}
	}
	failure := t.Failure
	if !t.Replay && failure == "" {
		failure = "replay"
	}
	tr.Recovery = m.recover(t.Target, failure, gap)
	for _, r := range t.Follow {
		before, durable := capture(&m), hash(m.store.durable)
		a := m.decide(r, interruption{})
		if len(a.Actions) != 0 || a.Delivered || a.Issued || hash(capture(&m)) != hash(before) || hash(m.store.durable) != durable {
			panic("local follow-up advanced the reservation")
		}
		tr.Follow = append(tr.Follow, a)
	}
	tr.Probe = m.decide(t.Probe, interruption{})
	tr.End = capture(&m)
	return tr, report(t, tr.Recovery, tr.Probe.Reason)
}

// The reader remains a separate program. One synchronous exchange at a
// time keeps the test fixture deterministic and the review lock-free.
func oracle(t *testing.T, dir string) func(string) verification {
	cmd := exec.Command(os.Getenv("Q4A_PYTHON"), "-I", "-B", "-S", "-u", filepath.Join(dir, "reader.py"), "serve")
	cmd.Stderr = os.Stderr
	in, err := cmd.StdinPipe()
	if err != nil {
		t.Fatal(err)
	}
	out, err := cmd.StdoutPipe()
	if err != nil {
		t.Fatal(err)
	}
	if err = cmd.Start(); err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() {
		if err := in.Close(); err != nil {
			t.Error(err)
		}
		if err := cmd.Wait(); err != nil {
			t.Error(err)
		}
	})
	answers := bufio.NewScanner(out)
	return func(raw string) verification {
		if _, err := io.WriteString(in, raw+"\n"); err != nil {
			t.Fatal(err)
		}
		if !answers.Scan() {
			t.Fatal("reader terminated", answers.Err())
		}
		reply, ok := decode[verification](answers.Text())
		if !ok {
			t.Fatal("invalid reader reply")
		}
		return reply
	}
}

func output(t *testing.T, path string) *gzip.Writer {
	file, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	if err != nil {
		t.Fatal(err)
	}
	z := gzip.NewWriter(file)
	t.Cleanup(func() {
		if err := z.Close(); err != nil {
			t.Error(err)
		}
		if err := file.Close(); err != nil {
			t.Error(err)
		}
	})
	return z
}

func TestFrozen(t *testing.T) {
	dir, out := os.Getenv("Q4A_PLAN"), os.Getenv("Q4A_OUT")
	if dir == "" && out == "" {
		t.Skip("export requires private Q4A_PLAN and Q4A_OUT")
	}
	if !filepath.IsAbs(dir) || !filepath.IsAbs(out) {
		t.Fatal("absolute fixture roots required")
	}
	file, err := os.Open(filepath.Join(dir, "inputs.gz"))
	if err != nil {
		t.Fatal(err)
	}
	defer file.Close()
	inputs, err := gzip.NewReader(file)
	if err != nil {
		t.Fatal(err)
	}
	defer inputs.Close()
	reader := oracle(t, dir)
	traces := output(t, filepath.Join(out, "traces.gz"))
	summaries := output(t, filepath.Join(out, "writer.gz"))
	rows := bufio.NewScanner(inputs)
	seen := map[string]bool{}
	for rows.Scan() {
		trial, ok := decode[trial](rows.Text())
		if !ok || seen[trial.Id] {
			t.Fatalf("invalid or duplicate plan row %d", len(seen)+1)
		}
		seen[trial.Id] = true
		tr, summary := exercise(trial, reader)
		if _, err := io.WriteString(traces, encode(tr)+"\n"); err != nil {
			t.Fatal(err)
		}
		if _, err := io.WriteString(summaries, encode(summary)+"\n"); err != nil {
			t.Fatal(err)
		}
	}
	if rows.Err() != nil || len(seen) == 0 {
		t.Fatal("incomplete plan", rows.Err())
	}
}

// Inspect the captured bytes in Go alone. The independent comparison runs
// after this test and receives both observations separately.
func TestCapturedSnapshots(t *testing.T) {
	dir := os.Getenv("Q4A_CAPTURED")
	if dir == "" {
		t.Skip("requires a private export")
	}
	file, err := os.Open(filepath.Join(dir, "traces.gz"))
	if err != nil {
		t.Fatal(err)
	}
	defer file.Close()
	stream, err := gzip.NewReader(file)
	if err != nil {
		t.Fatal(err)
	}
	defer stream.Close()
	out := output(t, filepath.Join(filepath.Dir(dir), "go-inspection.gz"))
	rows := bufio.NewScanner(stream)
	rows.Buffer(nil, 1024*1024)
	for rows.Scan() {
		tr, ok := decode[trace](rows.Text())
		if !ok {
			t.Fatal("invalid trace")
		}
		v := tr.Recovery.Captured
		p, reason := v.inspect()
		result := struct {
			Digest           string
			Generation       int64
			Head, Id, Reason string
		}{hash(v), p.Generation, p.Head, tr.Id, reason}
		if _, err := io.WriteString(out, encode(result)+"\n"); err != nil {
			t.Fatal(err)
		}
	}
	if err := rows.Err(); err != nil {
		t.Fatal(err)
	}
}
