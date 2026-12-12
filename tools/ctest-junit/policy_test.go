package main

import (
	"bytes"
	"encoding/json"
	"encoding/xml"
	"fmt"
	"github.com/RecastIR/forge/tools/internal/ctestadmission"
	"os"
	"path/filepath"
	"reflect"
	"slices"
	"strings"
	"testing"

	"github.com/RecastIR/forge/tools/internal/ctestreport"
)

const truncation = ctestadmission.Truncation

// Build the existing policy fixtures through the public report boundary.
func fixture(t *testing.T, rows ...testcase) *ctestreport.Report {
	t.Helper()
	var buf bytes.Buffer
	buf.WriteString("<r>")
	for _, c := range rows {
		buf.WriteString("<testcase")
		for k, v := range c.Attributes {
			fmt.Fprintf(&buf, " %s=\"", k)
			xml.EscapeText(&buf, []byte(v))
			buf.WriteString("\"")
		}
		buf.WriteString(">")
		if c.Failure {
			buf.WriteString("<failure/>")
		}
		if c.Skipped {
			buf.WriteString("<skipped/>")
		}
		if c.Error {
			buf.WriteString("<error/>")
		}
		for name, text := range map[string]*string{"system-out": c.SystemOut, "system-err": c.SystemErr} {
			if text != nil {
				buf.WriteString("<" + name + ">")
				xml.EscapeText(&buf, []byte(*text))
				buf.WriteString("</" + name + ">")
			}
		}
		buf.WriteString("</testcase>")
	}
	buf.WriteString("</r>")
	r, p := ctestreport.Parse(buf.Bytes())
	if p != nil {
		t.Fatal(p)
	}
	return r
}

func ran(name string) testcase {
	return testcase{Attributes: map[string]string{"name": name, "status": "run"}}
}

func TestMandatoryCases(t *testing.T) {
	selection := mustSelections(t)
	one := ran("cli")
	for _, tt := range []struct {
		label string
		c     testcase
		want  string
	}{
		{"pass", one, ""},
		{"absent status", testcase{Attributes: map[string]string{"name": "cli"}}, "missing_status"},
		{"empty status", testcase{Attributes: map[string]string{"name": "cli", "status": ""}}, "unexpected_status"},
		{"case sensitive", testcase{Attributes: map[string]string{"name": "cli", "status": "Run"}}, "unexpected_status"},
		{"failed", testcase{Attributes: one.Attributes, Failure: true}, "failure"},
		{"skipped", testcase{Attributes: one.Attributes, Skipped: true}, "skipped"},
		{"error", testcase{Attributes: one.Attributes, Error: true}, "error"},
	} {
		if got := ctestadmission.ExecutionProblem(fixture(t, tt.c).At(0)); got != tt.want {
			t.Errorf("%s: got %q", tt.label, got)
		}
		missing, p := selection.MissingOracles(fixture(t, tt.c), []string{"cli"}, "")
		if p != nil || (len(missing) == 0) != (tt.want == "") {
			t.Errorf("%s: missing %v, problem %v", tt.label, missing, p)
		}
	}
	cases := []testcase{one, ran("unknown"), one, ran("fixtures")}
	missing, p := selection.MissingOracles(fixture(t, cases...), []string{"absent", "fixtures", "cli", "another"}, "")
	if p != nil || !slices.Equal(missing, []string{"absent", "cli", "another"}) {
		t.Fatalf("missing order %v, problem %v", missing, p)
	}
}

func TestStableEvidence(t *testing.T) {
	selection := mustSelections(t)
	cases, p := ctestreport.Parse([]byte(`<r><testcase name="native"><system-out>old</system-out><system-err>keep</system-err></testcase>
    <testcase name="" status="run"/><testcase name="native" status=""><failure/><skipped/><error/><system-out/><system-out>ignore</system-out></testcase>
    <testcase name="native" status="run"/></r>`))
	if p != nil {
		t.Fatal(p)
	}
	result, problem := selection.ProjectEvidence(cases, "")
	if problem != nil {
		t.Fatal(problem)
	}
	rows, err := json.Marshal(result.Cases)
	if err != nil || string(rows) != `[["","run",false,false,false],["native",null,false,false,false],["native","",true,true,true],["native","run",false,false,false]]` ||
		!reflect.DeepEqual(result.Behavior, map[string]string{"native": ""}) || !reflect.DeepEqual(result.Stderr, map[string]string{"native": "keep"}) ||
		!slices.Equal(result.Missing, selection.Native) {
		t.Fatalf("evidence %s, %v %v %v (%v)", rows, result.Behavior, result.Stderr, result.Missing, err)
	}
}

func TestPolicyPrecedence(t *testing.T) {
	selection := mustSelections(t)
	marker := "prefix" + truncation + "10"
	out, errCase, other := ran("native"), ran("cli"), ran("other")
	out.SystemOut = &marker
	errCase.SystemErr = &marker
	other.SystemOut = &marker
	other.Failure = true
	for _, tt := range []struct {
		cases           []testcase
		cli, projection string
	}{
		{[]testcase{errCase, {}, out}, "truncated", "missing_name"},
		{[]testcase{errCase, {}}, "missing_name", "missing_name"},
		{[]testcase{errCase, out, ran("native")}, "truncated", "truncated"},
		{[]testcase{other}, "missing_oracles", ""},
	} {
		got := selection.CheckPolicy(fixture(t, tt.cases...), selection.Release, "")
		_, p := selection.ProjectEvidence(fixture(t, tt.cases...), "")
		if got == nil || got.Code != tt.cli || (p == nil) != (tt.projection == "") || p != nil && p.Code != tt.projection {
			t.Errorf("got %v / %v, want %s / %s", got, p, tt.cli, tt.projection)
		}
	}
}

func TestPolicyCommand(t *testing.T) {
	selection := mustSelections(t)
	dir := t.TempDir()
	path := filepath.Join(dir, "report.xml")
	var xml strings.Builder
	for _, name := range selection.Release {
		fmt.Fprintf(&xml, `<testcase name="%s" status="run"/>`, name)
	}
	for _, tt := range []struct {
		label, extra string
		args         []string
		exit         int
		contains     string
	}{
		{"release", "", []string{"--policy", "--suite", "release", "--root", dir, "--", path}, 0, ""},
		{"unknown", `<testcase name="x"><failure/></testcase>`, []string{"--policy", "--suite", "release", path}, 0, ""},
		{"anonymous", `<testcase status="run"/>`, []string{"--policy", "--suite", "release", path}, 1, "testcase[7]"},
		{"inventory", `<testcase name="lift_general" status="run"/>`, []string{"--policy", "--root", dir, path}, 3, "lift_inventory"},
		{"invalid suite", "", []string{"--policy", "--suite", "wrong", path}, 2, "usage"},
		{"projection suite", "", []string{"--evidence", "--suite", "release", path}, 2, "usage"},
		{"unexpected input", "", []string{"--policy", "--ctest-regex", path}, 2, "usage"},
		{"missing input", "", []string{"--evidence"}, 2, "usage"},
	} {
		if err := os.WriteFile(path, []byte("<r>"+xml.String()+tt.extra+"</r>"), 0600); err != nil {
			t.Fatal(err)
		}
		var out, errOut bytes.Buffer
		got := run(tt.args, &out, &errOut)
		if got != tt.exit || out.Len() != 0 || !strings.Contains(errOut.String(), tt.contains) || got == 0 && errOut.Len() != 0 {
			t.Errorf("%s: exit %d stdout %q stderr %q", tt.label, got, out.String(), errOut.String())
		}
	}
	for _, args := range [][]string{{"--evidence", path}, {"--policy", "--ctest-regex"}} {
		if got := run(args, failedWriter{}, &bytes.Buffer{}); got != 5 {
			t.Errorf("write failure %v: exit %d", args, got)
		}
	}
	if got := run([]string{"--policy", path}, &bytes.Buffer{}, failedWriter{}); got != 5 {
		t.Errorf("diagnostic failure exit %d", got)
	}
}

func FuzzMandatory(f *testing.F) {
	selection := mustSelections(f)
	f.Add("run", uint8(0), "ok")
	f.Add("Run", uint8(7), truncation)
	f.Fuzz(func(t *testing.T, status string, markers uint8, text string) {
		c := ran("cli")
		c.Attributes["status"] = status
		c.Failure, c.Skipped, c.Error = markers&1 != 0, markers&2 != 0, markers&4 != 0
		c.SystemOut = &text
		required := []string{"cli"}
		single := fixture(t, c)
		before, _ := json.Marshal(projectV1(single))
		got := selection.CheckPolicy(single, required, "")
		ok := status == "run" && markers&7 == 0 && !strings.Contains(text, truncation)
		if (got == nil) != ok {
			t.Fatalf("single result %v, want pass=%v", got, ok)
		}
		duplicated := fixture(t, c, c)
		if selection.CheckPolicy(duplicated, required, "") == nil {
			t.Fatal("duplicate accepted")
		}
		a, x := selection.ProjectEvidence(duplicated, "")
		b, y := selection.ProjectEvidence(duplicated, "")
		after, _ := json.Marshal(projectV1(single))
		if !bytes.Equal(before, after) || !reflect.DeepEqual(a, b) || !reflect.DeepEqual(x, y) {
			t.Fatal("projection mutated facts or was nondeterministic")
		}
	})
}

func TestOrderedTruncation(t *testing.T) {
	selection := mustSelections(t)
	if strings.Count(truncation, "[") != 1 {
		t.Fatal("matcher requires unique opening byte")
	}
	for _, channel := range []string{"system-out", "system-err"} {
		wrap := func(s string) string { return "<" + channel + ">" + s + "</" + channel + ">" }
		for i := 0; i <= len(truncation); i++ {
			input := "<r><testcase name='native'>" + wrap("before[["+truncation[:i]) + wrap("") + wrap(truncation[i:]) + "</testcase></r>"
			r, p := ctestreport.Parse([]byte(input))
			if p != nil {
				t.Fatal(p)
			}
			e := selection.CheckPolicy(r, selection.Release, "")
			_, v := selection.ProjectEvidence(r, "")
			for _, problem := range []*ctestadmission.PolicyError{e, v} {
				if problem == nil || problem.Code != "truncated" || problem.Message != "native: truncated CTest "+channel {
					t.Fatalf("%s split %d: %v", channel, i, problem)
				}
			}
		}
	}
	a, b := truncation[:25], truncation[25:]
	for _, body := range []string{
		"<system-out>" + a + "</system-out><system-err>" + b + "</system-err>",
		"<system-out>" + a + "</system-out></testcase><testcase name='native'><system-out>" + b + "</system-out>",
		"<system-out><b/>" + truncation + "</system-out>",
		"<p:system-out>" + truncation + "</p:system-out>",
		"<system-out>" + a + "</system-out><system-out>!" + b + "</system-out>",
	} {
		r, p := ctestreport.Parse([]byte("<r xmlns:p='urn:n'><testcase name='native'>" + body + "</testcase></r>"))
		if p != nil {
			t.Fatal(p)
		}
		if _, e := selection.ProjectEvidence(r, ""); e != nil {
			t.Fatal(e)
		}
	}
}

func TestTruncationCommands(t *testing.T) {
	path := filepath.Join(t.TempDir(), "streams.xml")
	for _, channel := range []string{"system-out", "system-err"} {
		for _, cut := range []int{0, 26} {
			wrap := func(text string) string { return "<" + channel + ">" + text + "</" + channel + ">" }
			input := "<r><testcase name='cli'>" + wrap("first"+truncation[:cut]) + wrap(truncation[cut:]) + "</testcase></r>"
			if err := os.WriteFile(path, []byte(input), 0600); err != nil {
				t.Fatal(err)
			}
			for _, mode := range []string{"--policy", "--evidence"} {
				var out, stderr bytes.Buffer
				exit := run([]string{mode, path}, &out, &stderr)
				if exit != 1 || out.Len() != 0 || !strings.Contains(stderr.String(), "cli: truncated CTest "+channel) {
					t.Fatalf("%s %s %d: exit %d, diagnostic %q", mode, channel, cut, exit, stderr.String())
				}
			}
		}
	}
}
