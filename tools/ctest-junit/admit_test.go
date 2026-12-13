package main

import (
	"bytes"
	"encoding/json"
	"github.com/RecastIR/forge/tools/internal/ctestadmission"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestAdmissionBoundary(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, "input")
	note := filepath.Join(dir, "summary")
	t.Setenv("GITHUB_STEP_SUMMARY", note)
	args := []string{"--admit", "--preset", "dev", "--run-id", "r", "--inventory", filepath.Join(dir, "missing"), "--", path}
	check := func(argv []string, want int, code string) {
		t.Helper()
		var out, errout bytes.Buffer
		if got := run(argv, &out, &errout); got != want || out.Len() != 0 {
			t.Fatalf("exit %d, stdout %q, stderr %q", got, out.String(), errout.String())
		}
		if code != "" {
			var diag diagnostic
			if err := json.Unmarshal(errout.Bytes(), &diag); err != nil || diag.Code != code {
				t.Fatalf("want %s: %s", code, errout.String())
			}
			if _, err := os.Stat(note); !os.IsNotExist(err) {
				t.Fatal("partial stage publication")
			}
		} else if !strings.Contains(errout.String(), "Required CTest oracles did not pass exactly once: workspace_observations, workspace_reference,") {
			t.Fatal(errout.String())
		}
	}
	for _, i := range []int{1, 2, 3, 4, 5, 6, 7, 8} {
		bad := append([]string{}, args...)
		bad[i] = ""
		check(bad, 2, "usage")
	}
	check(append(args, "--root", "/other"), 2, "usage")
	check(args, 3, "read_report")
	for _, tt := range []struct {
		xml  string
		exit int
		code string
	}{
		{"<r><testcase/></r><", 4, "malformed_xml"},
		{"<r><testcase/></r>", 1, "missing_name"},
		{"<r>" + strings.Repeat("<testcase/>", 4097) + "</r>", 3, "resource_limit"},
		{"<r/>", 1, ""},
	} {
		if err := os.WriteFile(path, []byte(tt.xml), 0600); err != nil {
			t.Fatal(err)
		}
		check(args, tt.exit, tt.code)
	}
	data, err := os.ReadFile(note)
	if err != nil || string(data) != "- Native CTest incomplete. Recorded times may include forced cleanup. \n" {
		t.Fatalf("%s %v", data, err)
	}
}

func TestSummaryPublication(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, "summary")
	t.Setenv("GITHUB_STEP_SUMMARY", path)
	var stderr bytes.Buffer
	for _, out := range []ctestadmission.Outcome{{Note: "first"}, {Status: 1, Note: "second", Detail: "failed"}} {
		if n := publish(out, &stderr); n != out.Status {
			t.Fatal(n)
		}
	}
	data, err := os.ReadFile(path)
	if err != nil || string(data) != "first\nsecond\n" || stderr.String() != "first\nsecond\nfailed\n" {
		t.Fatalf("%q %q %v", data, stderr.String(), err)
	}
	alias := filepath.Join(dir, "ordinary-alias")
	if err := os.Symlink(path, alias); err != nil {
		t.Fatal(err)
	}
	t.Setenv("GITHUB_STEP_SUMMARY", alias)
	if publish(ctestadmission.Outcome{Note: "third"}, &stderr) != 0 {
		t.Fatal(stderr.String())
	}
	if data, err := os.ReadFile(path); err != nil || string(data) != "first\nsecond\nthird\n" {
		t.Fatalf("%q %v", data, err)
	}
	t.Setenv("GITHUB_STEP_SUMMARY", dir)
	stderr.Reset()
	if publish(ctestadmission.Outcome{Note: "success"}, &stderr) != 1 || !strings.Contains(stderr.String(), "IsADirectoryError: [Errno") || strings.Contains(stderr.String(), "success") {
		t.Fatal(stderr.String())
	}
	t.Setenv("GITHUB_STEP_SUMMARY", "")
	if publish(ctestadmission.Outcome{Note: "success"}, failedWriter{}) != 5 {
		t.Fatal("accepted stderr failure")
	}
}

func TestProtectedSummary(t *testing.T) {
	root := t.TempDir()
	other := filepath.Join(root, "other job")
	if err := os.Mkdir(other, 0700); err != nil {
		t.Fatal(err)
	}
	note := filepath.Join(other, "summary")
	if err := os.WriteFile(note, []byte("original"), 0600); err != nil {
		t.Fatal(err)
	}
	if err := os.Symlink("missing", filepath.Join(other, ".ctest-unsettled")); err != nil {
		t.Fatal(err)
	}
	alias, link := filepath.Join(root, "alias"), filepath.Join(root, "link")
	if err := os.Symlink(other, alias); err != nil {
		t.Fatal(err)
	}
	leaf := filepath.Join(root, "leaf")
	if err := os.Symlink(note, leaf); err != nil {
		t.Fatal(err)
	}
	for _, dest := range []string{note, filepath.Join(alias, "new"), leaf, link} {
		if dest == link {
			if err := os.Link(note, link); err != nil {
				t.Fatal(err)
			}
		}
		t.Setenv("GITHUB_STEP_SUMMARY", dest)
		var stderr bytes.Buffer
		if status := publish(ctestadmission.Outcome{Note: "success", IncompleteNote: "failure"}, &stderr); status != 1 {
			t.Fatalf("%s returned %d", dest, status)
		}
		if data, err := os.ReadFile(note); err != nil || string(data) != "original" {
			t.Fatalf("modified summary via %s", dest)
		}
		if _, err := os.Lstat(filepath.Join(other, "new")); !os.IsNotExist(err) {
			t.Fatalf("published through alias: %v", err)
		}
	}
}
