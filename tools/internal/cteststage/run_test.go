package cteststage

import (
	"bytes"
	"context"
	"errors"
	"io"
	"os"
	"path/filepath"
	"regexp"
	"strings"
	"testing"
	"time"
)

const failed = `[{"preset":"dev","run_id":"a","build_root":"/original root/π","make_exit":42,"steps":[{"seconds":0.5,"exit":0},{"seconds":2.3,"exit":0},{"seconds":4.0,"exit":8}],"stdout":"log"}]`

func TestConfiguration(t *testing.T) {
	c := Config{Scope: "native", RunID: "a"}
	for _, input := range []string{
		"null", "[]", "[{}]", failed + "{}", strings.Repeat(" ", 1<<20) + failed,
		strings.Replace(failed, "42", "null", 1), strings.Replace(failed, "42", "true", 1),
		strings.Replace(failed, "42", `42,"make_exit":0`, 1), strings.Replace(failed, "42", `42,"shell":"no"`, 1),
		strings.Replace(failed, "42", "256", 1), strings.Replace(failed, "dev", "sanitize", 1),
		strings.Replace(failed, `"a"`, `"b"`, 1), strings.Replace(failed, `"exit":0`, `"exit":2`, 1),
		strings.Replace(failed, "/original", "relative", 1),
	} {
		if _, err := c.Decode(strings.NewReader(input)); err == nil {
			t.Errorf("accepted %.120s", input)
		}
	}
	argv := []string{"--replay-stage", "--scope", "dev", "--run-id", "a", "--evidence", "/replay"}
	for _, w := range []string{"00", "0", "-1", "1.5", "2147483648", "10 ", "+1", "１"} {
		_, err := Parse(argv, func(k string) string {
			if k == "CTEST_PARALLEL_LEVEL" {
				return w
			}
			return ""
		})
		if err == nil || !strings.Contains(err.Error(), "CTEST_PARALLEL_LEVEL") {
			t.Errorf("workers %q: %v", w, err)
		}
	}
	id, err := RunIdentity("")
	if err != nil || !regexp.MustCompile("^[a-f0-9]{8}-[a-f0-9]{4}-4...-[89ab]...-[a-f0-9]{12}$").MatchString(id) {
		t.Fatal(id, err)
	}
	if preserved, _ := RunIdentity("given"); preserved != "given" {
		t.Fatal(preserved)
	}
}

func TestTransport(t *testing.T) {
	c := Config{Workers: 3, Matched: true, Cache: "/pinned cache", CMakeArgs: "-DA=1", RunID: "a"}
	row := Completion{BuildRoot: "/π root", Preset: "dev"}
	call, err := c.Invocation(row)
	if err != nil || !call.LocalCapture || !call.Provision || call.MemoryConfig != "dev" || call.Workers != 3 ||
		call.Argv[4] != `CTEST_ARGS=--test-output-size-passed 1048576 --test-output-size-failed 1048576 --output-junit "/π root/dev/required-tests.xml" --timeout 900` {
		t.Fatal(call, err)
	}
	c.MemoryFile, c.MemoryConfig = "/saved", "sanitize"
	row.Preset = "sanitize"
	call, err = c.Invocation(row)
	if err != nil || call.LocalCapture || call.MemoryFile != "/saved" || call.MemoryConfig != "sanitize" {
		t.Fatal(call, err)
	}
	row.Preset, row.ReleaseFilter = "release", "^(cli)$"
	call, err = c.Invocation(row)
	if err != nil || call.CMakeArgs != `-DA=1 -DCMAKE_CXX_COMPILER_LAUNCHER="/pinned cache"` || call.Provision || call.MemoryFile != "" ||
		!strings.HasSuffix(call.Argv[4], ` -R "^(cli)$$"`) {
		t.Fatal(call, err)
	}
	row.MakeArgs = []string{"make", "unexpected"}
	if _, err := c.Invocation(row); err == nil {
		t.Fatal("accepted modified arguments")
	}
}

type failedWriter struct{}

func (failedWriter) Write([]byte) (int, error) { return 0, errors.New("closed") }

func fixture(t *testing.T) (Owner, *Operation, *bytes.Buffer) {
	t.Helper()
	root, err := filepath.EvalSymlinks(t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	c := Config{Evidence: root + "/evidence", Scope: "native", RunID: "a", Summary: root + "/summary", GitHubOutput: root + "/out"}
	if err := os.MkdirAll(c.Evidence+"/dev", 0700); err != nil {
		t.Fatal(err)
	}
	op, err := c.Decode(strings.NewReader(failed))
	if err != nil {
		t.Fatal(err)
	}
	var stderr bytes.Buffer
	var sec int64
	return Owner{Stdout: io.Discard, Stderr: &stderr, Now: func() time.Time { sec++; return time.Unix(sec, 0) }}, op, &stderr
}

func TestFailureOrdering(t *testing.T) {
	o, op, stderr := fixture(t)
	rows, status := o.Run(t.Context(), op)
	if status != 42 || len(rows) != 1 || rows[0].Oracle != nil || *rows[0].Inspection != 3 || !strings.Contains(stderr.String(), "unbound_report") {
		t.Fatal(rows, status, stderr)
	}
	timing, _ := os.ReadFile(op.config.Evidence + "/dev/stages.tsv")
	if string(timing) != "stage\tseconds\texit_code\ndev Debug CMake configure\t0.5\t0\ndev Debug build\t2.3\t0\ndev Debug CTest\t4.0\t8\ndebug\t1\t42\n" {
		t.Fatal(string(timing))
	}
	output, _ := os.ReadFile(op.config.GitHubOutput)
	if string(output) != "debug=failure\n" {
		t.Fatal(string(output))
	}
}

func TestCancellation(t *testing.T) {
	for _, before := range []bool{true, false} {
		o, op, _ := fixture(t)
		ctx, cancel := context.WithCancel(t.Context())
		if before {
			cancel()
		} else {
			*op.rows[0].MakeExit = 0
			*op.rows[0].Steps[2].Exit = 0
			o.Now = func() time.Time { cancel(); return time.Unix(1, 0) }
		}
		results, status := o.Run(ctx, op)
		cancel()
		if status != 130 || (before && len(results) != 0) || (!before && (len(results) != 1 || results[0].Oracle != nil)) {
			t.Fatal(results, status)
		}
	}
}

func TestFailedPublication(t *testing.T) {
	for _, target := range []string{"stdout", "stderr", "timing", "summary", "output"} {
		o, op, _ := fixture(t)
		path := op.config.Evidence + "/dev/stages.tsv"
		switch target {
		case "stdout":
			o.Stdout = failedWriter{}
		case "stderr":
			o.Stderr = failedWriter{}
		case "summary":
			op.config.Summary = op.config.Evidence
		case "output":
			op.config.GitHubOutput = op.config.Evidence
		case "timing":
			if err := os.WriteFile(path, []byte("retain"), 0600); err != nil {
				t.Fatal(err)
			}
		}
		rows, status := o.Run(t.Context(), op)
		if status != 42 || rows[0].Oracle != nil {
			t.Fatal(rows, status)
		}
		if target == "stderr" {
			if *rows[0].Inspection != 5 {
				t.Fatal(rows)
			}
		} else if rows[0].Publication == nil {
			t.Fatal(target)
		}
		if target == "timing" {
			b, _ := os.ReadFile(path)
			if string(b) != "retain" {
				t.Fatal("overwrote prior timing")
			}
		}
	}
}

func FuzzCompletion(f *testing.F) {
	f.Add(failed)
	f.Add("null")
	f.Fuzz(func(t *testing.T, raw string) {
		c := Config{Scope: "native", RunID: "a"}
		if op, err := c.Decode(strings.NewReader(raw)); err == nil && (len(op.rows) > 2 || op.rows[0].Preset != "dev") {
			t.Fatal("invalid order")
		}
	})
}

func TestReplayDestinations(t *testing.T) {
	o, op, _ := fixture(t)
	c := op.config
	other := filepath.Dir(c.Evidence) + "/other"
	if err := os.Mkdir(other, 0700); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(other+"/.forge-ctest-managed", nil, 0600); err != nil {
		t.Fatal(err)
	}
	for _, path := range []*string{&c.Summary, &c.GitHubOutput, &c.Timing} {
		old := *path
		*path = other + "/out"
		if err := c.CheckPaths(); err == nil || !strings.Contains(err.Error(), ".forge-ctest-managed") {
			t.Fatalf("expected protected publication rejection: %v", err)
		}
		*path = old
	}
	if err := c.CheckPaths(); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(c.Evidence+"/dev/.ctest-unsettled", nil, 0600); err != nil {
		t.Fatal(err)
	}
	if _, status := o.Run(t.Context(), op); status != 42 {
		t.Fatalf("lost the original failure: %d", status)
	}
	for _, path := range []string{c.Evidence + "/dev/stages.tsv", c.Summary, c.GitHubOutput} {
		if _, err := os.Lstat(path); !os.IsNotExist(err) {
			t.Fatalf("unexpected publication at %s", path)
		}
	}
}
