package cteststage

import (
	"context"
	"encoding/binary"
	"encoding/json/v2"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"slices"
	"strings"
	"syscall"
	"testing"
	"time"

	"github.com/RecastIR/forge/tools/internal/ctestadmission"
)

func liveFixture(t *testing.T) (Live, plan) {
	t.Helper()
	base, err := filepath.EvalSymlinks(t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	root := base + "/build"
	for _, dir := range []string{"dev", "sanitize", "release"} {
		if err = os.MkdirAll(root+"/"+dir, 0700); err != nil {
			t.Fatal(err)
		}
	}
	l := Live{Config: Config{RunID: "id", Workers: 3, Matched: true, Evidence: base + "/out"}}
	l.Source = base
	l.BuildRoot = root
	l.Environment = map[string]string{"FORGE_TEST_RUN_ID": "id"}
	p, err := l.plan("dev")
	if err != nil {
		t.Fatal(err)
	}
	return l, p
}

func TestLivePlan(t *testing.T) {
	l, p := liveFixture(t)
	if !slices.Equal(p.registration, []string{"ctest", "--preset", "dev", "-C", "Debug", "--show-only=json-v1"}) ||
		!slices.Equal(p.execution[5:], []string{"--test-output-size-passed", "1048576", "--test-output-size-failed", "1048576", "--output-junit", p.dir + "/required-tests.xml", "--timeout", "900"}) {
		t.Fatal(p)
	}
	l.Source += "/source"
	l.ReleaseFilter = "^(cli|fixtures)$"
	q, err := l.plan("release")
	if err != nil || q.config != "Release" || q.env["FORGE_MEMORY_EVENT_EVIDENCE"] != "" ||
		!slices.Equal(q.registration, []string{"ctest", "--test-dir", q.dir, "--output-on-failure", "--no-tests=error", "-C", "Release", "-R", l.ReleaseFilter, "--show-only=json-v1"}) ||
		!slices.Equal(q.execution[len(q.execution)-2:], []string{"-R", l.ReleaseFilter}) || slices.Contains(q.execution, "--timeout") {
		t.Fatal(q, err)
	}
	if _, err = l.plan("sanitize"); err == nil {
		t.Fatal("native selection accepted Release filter")
	}
}

func TestTransferredLock(t *testing.T) {
	_, p := liveFixture(t)
	link, peer, err := socketPair()
	if err != nil {
		t.Fatal(err)
	}
	defer link.Close()
	defer peer.Close()
	file, err := os.Open(p.dir)
	if err != nil {
		t.Fatal(err)
	}
	defer file.Close()
	if err = syscall.Flock(int(file.Fd()), syscall.LOCK_EX|syscall.LOCK_NB); err != nil {
		t.Fatal(err)
	}
	if err = writeNew(p.dir+"/.ctest-unsettled", []byte(p.token)); err != nil {
		t.Fatal(err)
	}
	h := handoff{PID: os.Getpid(), Token: p.token, Directory: p.dir, Preset: p.Gate, Config: p.config, Argv: p.execution, Environment: p.env}
	delete(h.Environment, "FORGE_LIVE_HANDOFF")
	delete(h.Environment, "FORGE_NATIVE_GATE")
	delete(h.Environment, "FORGE_CI_TIMING_SUMMARY")
	delete(h.Environment, "FORGE_CI_TIMING_FILE")
	raw, err := json.Marshal(h)
	if err != nil {
		t.Fatal(err)
	}
	err = syscall.Sendmsg(int(peer.Fd()), []byte("D"), syscall.UnixRights(int(file.Fd())), nil, 0)
	if err != nil {
		t.Fatal(err)
	}
	if _, err = peer.Write(append(binary.BigEndian.AppendUint32(nil, uint32(len(raw))), raw...)); err != nil {
		t.Fatal(err)
	}
	held, state, err := receive(link)
	if err != nil {
		t.Fatal(err)
	}
	defer held.Close()
	if err = file.Close(); err != nil {
		t.Fatal(err)
	}
	if err = p.verifyHandoff(held, state); err != nil {
		t.Fatal(err)
	}
	other, err := os.Open(p.dir)
	if err != nil {
		t.Fatal(err)
	}
	defer other.Close()
	if err = syscall.Flock(int(other.Fd()), syscall.LOCK_EX|syscall.LOCK_NB); err != syscall.EWOULDBLOCK {
		t.Fatal(err)
	}
	for _, edit := range []func(*handoff){
		func(x *handoff) { x.Preset = "release" }, func(x *handoff) { x.Config = "Release" },
		func(x *handoff) { x.Directory += "/." }, func(x *handoff) { x.Token = "stale" },
		func(x *handoff) { x.PID = 0 }, func(x *handoff) { x.Argv = append(x.Argv, "--repeat", "until-pass:2") },
		func(x *handoff) { x.Argv = append(x.Argv, "--rerun-failed") },
		func(x *handoff) { x.Environment["FORGE_TEST_RUN_ID"] = "other" },
	} {
		changed := state
		edit(&changed)
		if p.verifyHandoff(held, changed) == nil {
			t.Fatal(changed)
		}
	}
	if err = writeNew(p.dir+"/guest-process.active", nil); err != nil || p.verifyLock(held) == nil {
		t.Fatal("unsettled marker", err)
	}
	held.Close()
	if err = syscall.Flock(int(other.Fd()), syscall.LOCK_EX|syscall.LOCK_NB); err != nil {
		t.Fatal(err)
	}
}

func TestLiveCapture(t *testing.T) {
	_, p := liveFixture(t)
	path := p.dir + "/report"
	if err := writeNew(path, []byte("old")); err != nil {
		t.Fatal(err)
	}
	file, err := bindFile(path, 3)
	if err != nil || file.verify() != nil {
		t.Fatal(err)
	}
	if _, err = bindFile(path, 2); err == nil {
		t.Fatal("oversize")
	}
	if err = prepare(path, filepath.Dir(p.dir)); err != nil {
		t.Fatal(err)
	}
	if err = writeNew(path, []byte("old")); err != nil || file.verify() == nil {
		t.Fatal("replaced", err)
	}
	for name, link := range map[string]func(string, string) error{"link": os.Link, "alias": os.Symlink} {
		target := p.dir + "/" + name
		if err = link(path, target); err != nil {
			t.Fatal(err)
		}
		if _, err = bindFile(target, 3); err == nil {
			t.Fatal(name)
		}
	}
	var raw inventoryBuffer
	if _, err = io.Copy(&raw, strings.NewReader(strings.Repeat(" ", ctestadmission.MaxConfiguredBytes))); err != nil {
		t.Fatal(err)
	}
	if _, err = raw.Write([]byte("x")); err == nil {
		t.Fatal("accepted oversize capture")
	}
}

func TestStatusChild(t *testing.T) {
	if v := os.Getenv("FORGE_TEST_EXIT"); v != "" {
		var code int
		fmt.Sscan(v, &code)
		os.Exit(code)
	}
}
func TestProcessStatus(t *testing.T) {
	for _, n := range []int{0, 8, 42} {
		var p process
		cmd := exec.CommandContext(context.Background(), os.Args[0], "-test.run=^TestStatusChild$")
		cmd.Env = append(os.Environ(), fmt.Sprintf("FORGE_TEST_EXIT=%d", n))
		if err := p.start(cmd); err != nil {
			t.Fatal(err)
		}
		p.wait(cmd)
		if p.status() != n || p.Completed.Before(p.Started) {
			t.Fatal(p)
		}
	}
}

func TestLivePreservesEarlierMakeFailure(t *testing.T) {
	l, p := liveFixture(t)
	ctx, cancel := context.WithCancel(context.Background())
	cancel()
	makeExit, ctestExit := 2, 0
	record := &observation{Make: process{Exit: &makeExit}, Execution: process{Exit: &ctestExit}}
	o := Owner{Stderr: io.Discard, Now: time.Now}
	result := o.liveOutcome(ctx, &operation{plan: p, live: l, record: record}, &publication{now: time.Now}, time.Now(), nil)
	if result.Status != 2 || result.Oracle != nil {
		t.Fatal(result)
	}
}

func TestGeneratedInputs(t *testing.T) {
	_, p := liveFixture(t)
	path := p.dir + "/CTestTestfile.cmake"
	if err := writeNew(path, []byte("first")); err != nil {
		t.Fatal(err)
	}
	before, err := generated(p.dir)
	if err != nil {
		t.Fatal(err)
	}
	if err = os.WriteFile(path, []byte("other"), 0600); err != nil {
		t.Fatal(err)
	}
	after, err := generated(p.dir)
	if err != nil || before == after {
		t.Fatal(after, err)
	}
}

func FuzzLive(f *testing.F) {
	f.Add([]byte("{}"))
	f.Add([]byte("{\"Source\":\"/invalid\",\"Environment\":{}}"))
	f.Fuzz(func(t *testing.T, b []byte) {
		_, _ = ParseLive([]string{"--live-stage", "--scope", "dev", "--run-id", "id", "--evidence", "/invalid", "--revision", strings.Repeat("a", 40)}, strings.NewReader(string(b)))
	})
}

func TestIndependentOutput(t *testing.T) {
	dir, err := filepath.EvalSymlinks(t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	dest := dir + "/status"
	if err := independentOutput(dest); err != nil {
		t.Fatal(err)
	}
	for _, name := range []string{".ctest-unsettled", "guest-process.active", ".forge-ctest-managed"} {
		marker := dir + "/" + name
		if err := os.Symlink("missing", marker); err != nil {
			t.Fatal(err)
		}
		if independentOutput(dest) == nil {
			t.Fatal("accepted reserved output", name)
		}
		if err := os.Remove(marker); err != nil {
			t.Fatal(err)
		}
	}
}
