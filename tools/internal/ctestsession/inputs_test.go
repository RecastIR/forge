package ctestsession

import (
	"crypto/sha256"
	"encoding/base64"
	"fmt"
	"maps"
	"os"
	"path/filepath"
	"runtime"
	"slices"
	"strings"
	"testing"
)

// The Go module file-list checksum is independent of the vendor tree digest.
func fixtureSum(files map[string]string) string {
	h := sha256.New()
	for _, name := range slices.Sorted(maps.Keys(files)) {
		fmt.Fprintf(h, "%s  %s\n", sum([]byte(files[name])), name)
	}
	return "h1:" + base64.StdEncoding.EncodeToString(h.Sum(nil))
}

func TestReviewedDependency(t *testing.T) {
	const dep = "example.invalid/reviewed"
	const version = "v1.0.0"
	const body = "package reviewed\nconst N=42\n"
	const mod = "module " + dep + "\n\ngo 1.27\n"
	const rootMod = moduleText + "\nrequire " + dep + " " + version + "\n"
	const vendor = "tools/vendor/" + dep + "/dep.go"
	prefix := dep + "@" + version + "/"
	r := review{Module: dep, Version: version, Revision: strings.Repeat("a", 40), Target: target, ModuleSHA: sum([]byte(rootMod)), Packages: []string{dep},
		Sum: fixtureSum(map[string]string{prefix + "go.mod": mod, prefix + "dep.go": body}), ModSum: fixtureSum(map[string]string{"go.mod": mod}),
		Vendor: map[string]string{vendor: sum([]byte(body))}}
	const index = "# " + dep + " " + version + "\n## explicit; go 1.27\n" + dep + "\n"
	r.Vendor["tools/vendor/modules.txt"] = sum([]byte(index))
	job, err := filepath.EvalSymlinks(t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	t.Chdir(job)
	must := func(err error) {
		if err != nil {
			t.Fatal(err)
		}
	}
	must(os.Symlink(runtime.GOROOT(), job+"/go"))
	must(os.Mkdir("tmp", 0700))
	root, err := os.Getwd()
	must(err)
	tree := checkout{Root: root, Sources: map[string]string{}}
	write := func(path, content string) {
		must(os.MkdirAll(filepath.Dir(path), 0700))
		must(os.WriteFile(path, []byte(content), 0600))
		tree.Sources[path] = sum([]byte(content))
	}
	write("tools/go.mod", rootMod)
	write("tools/go.sum", dep+" "+version+" "+r.Sum+"\n"+dep+" "+version+"/go.mod "+r.ModSum+"\n")
	write("tools/vendor/modules.txt", index)
	write(vendor, body)
	write("tools/fixture/main.go", "package main\nimport \""+dep+"\"\nfunc main(){println(reviewed.N)}\n")
	discover := func(policy *review) error {
		_, err := (compiler{job}).discover(tree, module+"/fixture", policy)
		return err
	}
	must(discover(&r))
	// A reviewed source-set alone cannot authorize local assembly even if its
	// bytes and filename have been included in the independent snapshot.
	const asm = "tools/vendor/" + dep + "/active.s"
	write(asm, "//go:build ignore\n\n")
	r.Vendor[asm] = tree.Sources[asm]
	must(discover(&r))
	write(asm, "//go:build "+runtime.GOOS+"\n\n")
	r.Vendor[asm] = tree.Sources[asm]
	if err := discover(&r); err == nil || !strings.Contains(err.Error(), "local assembly") {
		t.Fatalf("active assembly: %v", err)
	}
	must(os.Remove(asm))
	delete(tree.Sources, asm)
	delete(r.Vendor, asm)
	must(discover(&r))
	if discover(nil) == nil {
		t.Fatal("production accepted dependency")
	}
	reject := func(label string) {
		t.Helper()
		if discover(&r) == nil {
			t.Fatalf("accepted %s", label)
		}
	}
	write(vendor, body+"// drift")
	reject("changed dependency")
	write(vendor, body)
	write("tools/vendor/"+dep+"/extra.go", "package reviewed")
	reject("new dependency file")
	must(os.Remove("tools/vendor/" + dep + "/extra.go"))
	delete(tree.Sources, "tools/vendor/"+dep+"/extra.go")
	r.Target = "other"
	reject("wrong target")
	r.Target = target
	r.Packages = []string{dep + "/other"}
	reject("unexpected package")
	r.Packages = []string{dep}
	must(discover(&r))
	write("tools/go.sum", "unexpected")
	reject("checksum drift")
}

func TestOccupiedAndFailedPublication(t *testing.T) {
	dir := t.TempDir()
	stage := dir + "/stage"
	if err := os.Mkdir(stage, 0700); err != nil {
		t.Fatal(err)
	}
	dest := dir + "/owned-by-user"
	if err := os.WriteFile(dest, []byte("keep"), 0600); err != nil {
		t.Fatal(err)
	}
	if publish(stage, dest) == nil || publish(stage, dir+"/absent/dest") == nil {
		t.Fatal("publication unexpectedly succeeded")
	}
	if got, err := os.ReadFile(dest); err != nil || string(got) != "keep" {
		t.Fatal("destination changed")
	}
}

func FuzzReceipt(f *testing.F) {
	for _, s := range []string{"{}", `{"Schema":1,"Schema":1}`, `{"Host":true}`} {
		f.Add([]byte(s))
	}
	f.Fuzz(func(t *testing.T, data []byte) {
		if r, err := decode(data); err == nil && (r.Target != target || r.Worker.Package != reader) {
			t.Fatal("unchecked receipt")
		}
	})
}

func TestStageCommand(t *testing.T) {
	base := []string{"--replay-stage", "--scope", "native", "--run-id", "x", "--evidence", "/private/evidence"}
	if !boundRoot(base, "/repo") {
		t.Fatal("rejected native operation")
	}
	for i, v := range []string{"--mode", "all", "--root", "", "--shell", "relative"} {
		bad := slices.Clone(base)
		bad[i+1] = v
		if boundRoot(bad, "/repo") {
			t.Fatal(bad)
		}
	}
	if boundRoot(append(base, "--root", "/tmp"), "/repo") {
		t.Fatal("accepted root override")
	}
}

func TestQ3bWorkerInputs(t *testing.T) {
	const dir = "tools/internal/reservedwait/"
	valid := []string{dir + "observe.go", dir + "observe_" + runtime.GOOS + ".go", dir + "owner.go"}
	if !reservedInputs(valid) || reservedInputs(valid[:2]) || reservedInputs(append(valid, dir+"extra.go")) ||
		reservedInputs([]string{valid[0], dir + "other.go", valid[2]}) {
		t.Fatal("worker accepted invalid selection")
	}
}
