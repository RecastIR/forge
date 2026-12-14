//go:build darwin || linux

package main

import (
	"encoding/json"
	"os"
	"path/filepath"
	"testing"
	"time"

	"github.com/RecastIR/forge/tools/internal/reservedwait/testkit"
)

func TestQ3bBuild(t *testing.T) {
	testkit.Exercise(t, "BUILD", func(t *testing.T, x *testkit.Script) {
		row := command{Label: x.Case, Argv: []string{"inert"}, Executable: toolIdentity{Path: "/inert"}}
		o := processOwner{ops: x.Platform, row: &row}
		timeout := 20 * time.Second
		if x.Case == "BUILD-timeout" || x.Case == "BUILD-F1" {
			timeout = 0
		}
		err := o.run(x.Context, timeout, nil, nil)
		x.Trace = row.Owner
		x.Code = row.ReturnCode
		if o.owner.Terminal != nil && o.owner.Terminal.Signal != 0 {
			code := -o.owner.Terminal.Signal
			x.Code = &code
		}
		x.Timeout = row.TimedOut
		x.Budget = o.owner.Until.Sub(o.owner.Retiring).Nanoseconds()
		x.Elapsed = row.Owner.RetirementNS
		if row.Owner.PID != 0 && x.Budget != int64(time.Second) {
			t.Fatal("BUILD retirement window")
		}
		cleanTrace, e := replayOwnership(row)
		if e != nil {
			t.Fatal(e, row)
		}
		if cleanTrace != (clean(row.Owner) && !row.TimedOut) {
			t.Fatal("independent replay disagrees")
		}
		x.Eligible = cleanTrace && err == nil && *row.ReturnCode == 0
		calls := len(x.Operations)
		x.Cancel()
		for range 3 {
			if o.owner.Close() != err || len(x.Operations) != calls {
				t.Fatal("close renewed authority")
			}
		}
	})
}

func TestQ3bCapture(t *testing.T) {
	root, err := filepath.Abs("../..")
	if err != nil {
		t.Fatal(err)
	}
	for _, name := range []string{"normal", "nonzero", "C05-persistent", "C06-changed", "C07-lost", "BUILD-F1"} {
		t.Run(name, func(t *testing.T) {
			c, err := newCapture(root, t.TempDir(), "macosx")
			if err != nil {
				t.Fatal(err)
			}
			x := testkit.New(t, name, true)
			c.ops = x.Platform
			if name == "BUILD-F1" {
				c.timeout = 0
			}
			start := c.ops.Start
			c.ops.Start = func(path string, args []string, attr *os.ProcAttr) (int, func() error, error) {
				if _, err := attr.Files[1].WriteString("prefix\n"); err != nil {
					t.Fatal(err)
				}
				if _, err := attr.Files[2].WriteString("expected diagnostic\n"); err != nil {
					t.Fatal(err)
				}
				return start(path, args, attr)
			}
			// This existing pathname only supplies LookPath and file identity.
			// Start is fully injected and never invokes the executable.
			exe, err := os.Executable()
			if err != nil {
				t.Fatal(err)
			}
			rejection := ""
			if name == "nonzero" {
				rejection = "expected diagnostic"
			}
			_, err = c.run("synthetic", []string{exe}, rejection)
			row := c.report.Commands[0]
			ok := name == "normal" || name == "nonzero"
			if (err == nil) != ok || row.Passed != ok || (row.Streams == "retained") != ok || (row.Stdout.SHA256 != "") != ok {
				t.Fatal("unstable BUILD streams", row)
			}
			if !ok {
				if _, err = c.run("later", []string{exe}, ""); err == nil || len(c.report.Commands) != 1 {
					t.Fatal("admitted after uncertainty")
				}
			}
			retained := make(map[string]string)
			for path, item := range c.artifacts {
				retained[path] = item.SHA256
			}
			if _, err = validateStreams(c.output, row, retained); err != nil {
				t.Fatal(err)
			}
			if name == "normal" && os.Getenv("Q3B_OUT") != "" {
				data, err := json.Marshal(struct {
					Sources map[string]string
					Digest  string
				}{c.report.Inputs, sourceDigest(c.report.Inputs)})
				if err != nil {
					t.Fatal(err)
				}
				if err = os.WriteFile(filepath.Join(os.Getenv("Q3B_OUT"), "snapshot.json"), data, 0600); err != nil {
					t.Fatal(err)
				}
			}
		})
	}
}

func TestQ3bCommittedInventory(t *testing.T) {
	const prefix = "tools/internal/reservedwait/"
	const a, b = prefix + "observe_linux.go", prefix + "observe_darwin.go"
	const list = a + "\x00" + b + "\x00tools/unrelated.go\x00"
	if !committedInventory(list, map[string]string{a: "a", b: "b"}) ||
		committedInventory(list, map[string]string{a: "a"}) ||
		committedInventory(list, map[string]string{a: "a", b: "b", prefix + "extra.go": "x"}) {
		t.Fatal("committed membership mismatch")
	}
}
