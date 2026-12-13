// Read-only assessment of the frozen integration. Run from the trusted Forge
// repository. Inputs are Git objects and the independent checks in $O/checks.
package main

import (
	"bufio"
	"bytes"
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"io"
	"maps"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"slices"
	"strings"
)

const (
	laterMain    = "827e96d753a96bbbc25a75735c802431c7b38947"
	mainRef      = "d162439b4e30b2feffe8c388c75e24e6527afcff"
	candidateRef = "555ef3de9486b372d7be9d2ac2e87e8d45042a28"
	accepted     = "18756d4e9f2d261aeaa7f3592bcf92881977cc7e"
	reviewed     = "516efc832c220bebbe49f684df12c36d5f1afda8"
	prior        = "9d714ca5143b59d6401995bb652bb3b427136dd6"
	f1           = "be3c2a73f3fc8895766e481a2ad04c04abb5ba20"
	tested       = "935fdc641b03f3afeccabfa1ceb7d7275a1bf589"
	tooling      = "docs/research/tooling-architecture/"
	r7           = tooling + "tool-r7/"
	units        = "docs/research/compilation-units/"
	catalog      = "tests/differential/qualification-associations.json"
)

type files = map[string]string
type object = map[string]any

var out = os.Getenv("O")

func must[T any](v T, err error) T {
	if err != nil {
		panic(err)
	}
	return v
}

func check(ok bool, msg string, args ...any) {
	if !ok {
		panic(fmt.Sprintf(msg, args...))
	}
}

func run(program string, args ...string) []byte {
	c := exec.Command(program, args...)
	c.Stderr = os.Stderr
	return must(c.Output())
}

func git(args ...string) []byte {
	return run("git", append([]string{"--no-replace-objects"}, args...)...)
}

func sha(b []byte) string { return fmt.Sprintf("%x", sha256.Sum256(b)) }

func id(v any) string {
	var b bytes.Buffer
	enc := json.NewEncoder(&b)
	enc.SetEscapeHTML(false)
	if err := enc.Encode(v); err != nil {
		panic(err)
	}
	return sha(bytes.TrimSuffix(b.Bytes(), []byte("\n")))
}

func sourceID(m files) string {
	var b bytes.Buffer
	for _, p := range slices.Sorted(maps.Keys(m)) {
		fmt.Fprintf(&b, "%s\x00%s\n", p, m[p])
	}
	return sha(b.Bytes())
}

func parse[T any](raw []byte) T {
	var v T
	if err := json.Unmarshal(raw, &v); err != nil {
		panic(err)
	}
	return v
}

func read(p string) []byte { return must(os.ReadFile(filepath.Join(out, "checks", p))) }

func save(name string, data []byte) {
	if err := os.WriteFile(filepath.Join(out, "package", name), data, 0600); err != nil {
		panic(err)
	}
}

func publish(name string, v any) { save(name, append(must(json.MarshalIndent(v, "", "  ")), '\n')) }

// Use the original blob and mode for every path, including deletions and both
// sides of renames. Compute SHA-256 directly from Git, once per distinct blob.
type tree struct {
	ref     string
	entries files
}

func load(ref string) tree {
	t := tree{ref, files{}}
	for _, row := range strings.Split(strings.TrimSuffix(string(git("ls-tree", "-rz", ref)), "\x00"), "\x00") {
		meta, name, _ := strings.Cut(row, "\t")
		check(strings.Contains(meta, " blob ") && !strings.ContainsAny(name, "\t\n"), "unexpected tree row %s", row)
		t.entries[name] = meta
	}
	return t
}

var blobs = files{}

func hydrate(trees ...tree) {
	hashes := map[string]bool{}
	for _, t := range trees {
		for _, meta := range t.entries {
			hashes[meta] = true
		}
	}
	keys := slices.Sorted(maps.Keys(hashes))
	var query strings.Builder
	for _, key := range keys {
		fmt.Fprintln(&query, strings.Fields(key)[2])
	}
	c := exec.Command("git", "--no-replace-objects", "cat-file", "--batch")
	c.Stdin = strings.NewReader(query.String())
	r := bufio.NewReader(must(c.StdoutPipe()))
	if err := c.Start(); err != nil {
		panic(err)
	}
	defer func() {
		if c.ProcessState == nil {
			_ = c.Process.Kill()
			_ = c.Wait()
		}
	}()
	for _, key := range keys {
		var oid, kind string
		var size int64
		must(fmt.Sscan(must(r.ReadString('\n')), &oid, &kind, &size))
		check(kind == "blob" && strings.HasSuffix(key, oid), "unexpected Git object %s", key)
		h := sha256.New()
		must(io.CopyN(h, r, size))
		check(must(r.ReadByte()) == '\n', "truncated Git object")
		blobs[key] = fmt.Sprintf("%x", h.Sum(nil))
	}
	if err := c.Wait(); err != nil {
		panic(err)
	}
}

func (t tree) pick(paths ...string) files {
	m := files{}
	for _, p := range paths {
		check(t.entries[p] != "", "missing %s at %s", p, t.ref)
		m[p] = blobs[t.entries[p]]
	}
	return m
}

func (t tree) under(roots ...string) files {
	m := files{}
	for p, key := range t.entries {
		for _, root := range roots {
			if p == root || strings.HasPrefix(p, root+"/") {
				m[p] = blobs[key]
				break
			}
		}
	}
	return m
}

func union(a, b files) files {
	m := maps.Clone(a)
	maps.Copy(m, b)
	return m
}

func delta(a, b files) map[string][2]string {
	m := map[string][2]string{}
	for p := range union(a, b) {
		x, old := a[p]
		y, newEntry := b[p]
		if old != newEntry || x != y {
			m[p] = [2]string{x, y}
		}
	}
	return m
}

func summarize(a, b files) object {
	return object{"candidate_count": len(a), "candidate_sha256": id(a), "combined_count": len(b), "combined_sha256": id(b), "delta": delta(a, b)}
}

func reconcile(m, c, s, j tree) {
	check(strings.TrimSpace(string(git("merge-base", c.ref, s.ref))) == m.ref, "unexpected merge base")
	check(strings.TrimSpace(string(git("show", "-s", "--format=%P", j.ref))) == c.ref+" "+s.ref, "parents")
	var table bytes.Buffer
	fmt.Fprintln(&table, "path\tmain_mode_blob\tstandalone_mode_blob\tcandidate_mode_blob\tintegrated_mode_blob\tresolution\tmain_sha256\tstandalone_sha256\tcandidate_sha256\tintegrated_sha256")
	for _, p := range slices.Sorted(maps.Keys(union(union(m.entries, j.entries), union(c.entries, s.entries)))) {
		base, stand, tool, got := m.entries[p], s.entries[p], c.entries[p], j.entries[p]
		check(base == tool || base == stand, "overlapping edits require review: %s", p)
		want, why := tool, "retain candidate"
		if base != stand {
			want, why = stand, "import accepted correction"
		}
		check(got == want, "unexpected integration change: %s", p)
		if base == stand && base == tool {
			continue
		}
		row := []string{p, base, stand, tool, got, why, blobs[base], blobs[stand], blobs[tool], blobs[got]}
		for i, field := range row {
			if field == "" {
				row[i] = "-"
			}
		}
		fmt.Fprintln(&table, strings.Join(row, "\t"))
	}
	save("reconciliation.tsv", table.Bytes())
	var ancestry bytes.Buffer
	ancestry.Write(git("log", "--format=%H%x09%T%x09%P%x09%s", candidateRef+".."+tested))
	for _, ref := range []string{mainRef, laterMain, candidateRef, f1, f1 + "^", candidateRef + "^2"} {
		ancestry.Write(git("show", "-s", "--format=%H%x09%T%x09%P%x09%s", ref))
	}
	save("ancestry.tsv", ancestry.Bytes())
	git("merge-base", "--is-ancestor", f1, candidateRef)
	git("merge-base", "--is-ancestor", prior, reviewed)
	git("merge-base", "--is-ancestor", reviewed, accepted)
}

// Expand the guard from its owning declaration, independent of the live job.
func (t tree) guard() (files, files, files) {
	code := string(git("show", t.ref+":tools/internal/ctestsession/source.go"))
	block := strings.Split(strings.Split(code, "var application = []string{")[1], "}")[0]
	var roots []string
	for _, match := range regexp.MustCompile(`"([^"]+)"`).FindAllStringSubmatch(block, -1) {
		roots = append(roots, match[1])
	}
	check(slices.Contains(roots, "tools"), "missing tools root")
	app := t.under(roots...)
	guarded := union(app, t.pick(tooling+"tool-r2/contract.json", tooling+"tool-r6/handoff.py"))
	all := maps.Clone(guarded)
	for p := range app {
		for d := filepath.Dir(p); d != "."; d = filepath.Dir(d) {
			for _, root := range roots {
				if d == root || strings.HasPrefix(d, root+"/") {
					all[d+"/"] = ""
				}
			}
		}
	}
	return app, guarded, all
}

func (t tree) producer() files {
	m := t.pick("tools/go.mod")
	for p, hash := range t.under("tools/compilation-units", "tools/internal/research", strings.TrimSuffix(units, "/")) {
		d := filepath.Dir(p)
		if (d == "tools/compilation-units" || d == "tools/internal/research") && strings.HasSuffix(p, ".go") || d+"/" == units && strings.HasSuffix(p, ".ll") {
			m[p] = hash
		}
	}
	return m
}

type sealed struct {
	Revision               string
	Sources                files
	Owner, Worker          struct{ SHA256 string }
	Bootstrap, Compilation struct {
		Packages    map[string][]string
		StandardSHA string
	}
	BootstrapModuleSHA string
}

func (t tree) selected(groups map[string][]string) files {
	m := files{}
	for _, paths := range groups {
		maps.Copy(m, t.pick(paths...))
	}
	return m
}

func (t tree) closures(label string, guard files) map[string]files {
	r := parse[sealed](read(label + ".sealed.json"))
	check(r.Revision == t.ref && maps.Equal(r.Sources, guard), "sealed mismatch at %s", t.ref)
	offline := parse[struct {
		Revision, Executable string
		Targets              map[string]struct{ Selected files }
	}](read(label + ".offline.json"))
	check(offline.Revision == t.ref && offline.Executable == r.Worker.SHA256 && len(offline.Targets) == 4, "worker evidence")
	launch := t.under("tools/ctest-session", "tools/internal/ctestsession", "tools/sealed-ctest.sh", "tools/ctest-junit-go-distributions.json")
	launch["tools/go.mod"] = r.BootstrapModuleSHA
	staged := files{}
	for line := range strings.Lines(string(read(label + ".launcher.txt"))) {
		hash, p, _ := strings.Cut(strings.TrimSpace(line), "  ")
		staged[p] = hash
	}
	check(maps.Equal(staged, launch), "launcher inventory")
	m := map[string]files{
		"launcher":  launch,
		"bootstrap": t.selected(r.Bootstrap.Packages),
		"worker":    t.selected(r.Compilation.Packages),
		"vendor":    t.under("tools/vendor"),
		"module":    t.pick("tools/go.mod", "tools/go.sum"),
	}
	for target, obs := range offline.Targets {
		check(maps.Equal(obs.Selected, t.pick(slices.Collect(maps.Keys(obs.Selected))...)), "worker selection %s", target)
		m["worker/"+target] = obs.Selected
	}
	check(maps.Equal(m["worker"], m["worker/darwin/arm64"]), "native compilation selection")
	for _, osName := range []string{"darwin", "linux"} {
		list := parse[[]struct {
			ImportPath                                                                 string
			Standard                                                                   bool
			GoFiles, EmbedFiles, CgoFiles, SFiles, SysoFiles, CFiles, CXXFiles, HFiles []string
		}](read(label + "." + osName + ".json"))
		inputs := files{}
		for _, p := range list {
			if p.Standard {
				continue
			}
			check(p.ImportPath == "github.com/RecastIR/forge/tools/compilation-units" || p.ImportPath == "github.com/RecastIR/forge/tools/internal/research", "external runner package")
			check(len(p.EmbedFiles)+len(p.CgoFiles)+len(p.SFiles)+len(p.SysoFiles)+len(p.CFiles)+len(p.CXXFiles)+len(p.HFiles) == 0, "unexpected runner source")
			for _, f := range p.GoFiles {
				maps.Copy(inputs, t.pick(strings.TrimPrefix(p.ImportPath, "github.com/RecastIR/forge/")+"/"+f))
			}
		}
		m["runner/"+osName] = inputs
	}
	return m
}

// Ask the incumbent owners for their declarations. Use distinct interpreters
// for the build scripts, whose imports include same-named modules.
func scopes(t tree) map[string]files {
	selectors := parse[map[string][]string](run("python3.12", "-B", "-c", `
import json,sys
sys.path.insert(0,"docs/research/tooling-architecture/tool-r7")
import assessment as r, qualification_evidence as q
managed = r.proposal.managed_owner()
owners = json.loads((r.HERE/"evidence/qualification.json").read_bytes())["owners"]
print(json.dumps({
 **{k: sorted(v) for k,v in r.research_scopes().items()},
 **{k: sorted(getattr(managed,k)) for k in owners if k.endswith("SOURCE_PATHS")},
 "native_differential": [r.relative(p) for p in r.native.shared_sources() if p.is_file()],
 "pilot": [*q.pilot.SOURCE_SCOPE,*q.pilot.PRODUCERS],
 "ordinary_applicability":[*q.pilot.SOURCE_SCOPE,*q.ADDITIONAL_APPLICABILITY_SCOPE]
}))`))
	for _, path := range []string{"tests/benchmarks/compilation/verify.py", "docs/research/compilation-backend-lifetimes/capture_contract.py", "docs/research/compilation-backend-lifetimes/followup-validation/native_capture.py"} {
		selectors[path] = parse[[]string](run("python3.12", "-B", "-c", `import json,runpy,sys;from pathlib import Path;sys.path.insert(0,str(Path(sys.argv[1]).parent));print(json.dumps(runpy.run_path(sys.argv[1])["SOURCE_SCOPE"]))`, path))
	}
	sets := map[string]files{}
	for name, paths := range selectors {
		sets[name] = t.under(paths...)
	}
	// The historical assessment discovers research names at WORKER_REV.
	// Select each side's actual membership instead of intersecting with that list.
	sets["compilation-units"] = t.producer()
	return sets
}

type ledger struct {
	Protected files
	Outside   files `json:"outside_guard"`
	Owners    map[string]struct {
		Revisions map[string]struct{ SHA256 string }
	}
	Guard struct{ SHA256 string }
}

// Keep controls that audit the producer distinct from the R7 policy.
func reviewControls(j tree, reviewed files) {
	extra := files{}
	for path, digest := range j.under(units+"retirement", units+"retirement-f1") {
		if strings.HasSuffix(path, ".go") || strings.HasSuffix(path, ".go.txt") || strings.HasSuffix(path, ".py") {
			extra[path] = digest
		}
	}
	for path, digest := range j.producer() {
		if reviewed[path] == "" {
			extra[path] = digest
		}
	}
	for _, pattern := range []string{"*.go", "*.go.txt", "*.sh"} {
		for _, name := range must(filepath.Glob(filepath.Join(out, "package", pattern))) {
			extra[units+"integration/"+filepath.Base(name)] = sha(must(os.ReadFile(name)))
		}
	}
	expanded := union(reviewed, extra)
	publish("review-controls.json", object{
		"supplement": extra, "supplement_sha256": id(extra),
		"expanded_count": len(expanded), "expanded_sha256": id(expanded),
	})
}

func evaluate(c, j tree) {
	ca, cg, cf := c.guard()
	ja, jg, jf := j.guard()
	old := parse[ledger](git("show", candidateRef+":"+r7+"evidence/qualification.json"))
	original := parse[struct{ Sources files }](git("show", candidateRef+":"+r7+"evidence/live-guard.json")).Sources
	check(id(original) == old.Guard.SHA256, "original guard")
	// Acceptance and publication must not change the assessed inputs.
	for _, ref := range []string{f1 + "^", f1, candidateRef + "^2"} {
		for p := range delta(load(ref).entries, c.entries) {
			_, reviewed := old.Outside[p]
			_, guarded := cg[p]
			check(!reviewed && !guarded, "F1 publication drift: %s", p)
		}
	}
	reconstruction := maps.Clone(original)
	expected := files{}
	for name, row := range old.Owners {
		expected[name] = row.Revisions["r7"].SHA256
	}
	rows := strings.Split(strings.TrimSpace(string(git("show", candidateRef+":"+r7+"f1-bindings.tsv"))), "\n")
	for _, line := range rows[1:] {
		f := strings.Split(line, "\t")
		target := reconstruction
		if f[0] == "scope" {
			target = expected
		}
		check(target[f[1]] == f[2], "pre-F1 hash %s", f[1])
		target[f[1]] = f[3]
	}
	check(maps.Equal(reconstruction, cf) && id(cf) == "2c13f47477711c4a2a50d48c8bc0d0e87689ed9d15d592ab6a153b0eb6767ac2", "F1 guard")
	check(sourceID(ca) == "9598e7a863e666e84db732bcb494512952605b4b9267d44d5ad12ac9c291a03c", "F1 application")
	for _, t := range []tree{c, j} {
		check(maps.Equal(t.pick(slices.Collect(maps.Keys(old.Outside))...), old.Outside), "outside guard mismatch")
	}
	cr, jr := union(cg, old.Outside), union(jg, old.Outside)
	check(len(cr) == 1919 && id(cr) == "da7e81155937f2c50b080b716543c1878cee94f986f5aed77d4a7a9877925d8f", "F1 reviewed")
	a, b := c.closures("candidate", cf), j.closures("integrated", jf)
	maps.Copy(a, scopes(c))
	maps.Copy(b, scopes(j))
	for name, h := range expected {
		check(id(a[name]) == h, "old owner mismatch %s got %s", name, id(a[name]))
	}
	a["guard"], b["guard"] = cf, jf
	a["application"], b["application"] = ca, ja
	a["reviewed"], b["reviewed"] = cr, jr
	result := object{}
	for name, x := range a {
		y := b[name]
		row := summarize(x, y)
		if name == "application" || name == "compilation-units" {
			row["candidate_source_digest"], row["combined_source_digest"] = sourceID(x), sourceID(y)
		}
		result[name] = row
	}
	audit := parse[struct{ Sources files }](read("audit.json"))
	check(maps.Equal(audit.Sources, j.producer()), "capture inputs")
	live := parse[struct {
		Sources          files
		Worker, Revision string
	}](must(os.ReadFile(filepath.Join(out, "tool/live-guard.json"))))
	both := object{}
	for _, label := range []string{"candidate", "integrated"} {
		r := parse[sealed](read(label + ".sealed.json"))
		both[label] = object{
			"launcher": r.Owner.SHA256, "worker": r.Worker.SHA256,
			"bootstrap_standard": r.Bootstrap.StandardSHA, "worker_standard": r.Compilation.StandardSHA,
		}
		check(live.Worker == r.Worker.SHA256, "inconsistent worker identity")
	}
	check(live.Worker == "9343dd030b35b89672c36c01c235e1afd2b1f4aae03461d13cc032f692ed0f0e", "F1 worker changed")
	check(live.Revision == j.ref && maps.Equal(live.Sources, jf), "live job")
	standalone := parse[struct {
		Assessment struct {
			Sources files
			Digest  string `json:"source_digest"`
		}
	}](read("standalone-audit.json")).Assessment
	check(sourceID(standalone.Sources) == standalone.Digest, "standalone digest")
	diff := delta(standalone.Sources, j.producer())
	check(len(diff) == 1 && diff["tools/go.mod"][1] == jr["tools/go.mod"], "standalone source delta")
	publish("bindings.json", object{
		"sets": result, "executables": both, "combined_reviewed": jr,
		"combined_directories": directories(jf), "protected": old.Protected,
		"standalone_to_combined": diff, "standalone_source_digest": standalone.Digest,
	})
	reviewControls(j, jr)
	publish("membership.json", b)
	fmt.Println("combined review", len(jr), id(jr), "guard", len(jg), len(jf)-len(jg), id(jf), "application", sourceID(ja))
}

func directories(m files) []string {
	var names []string
	for p, v := range m {
		if v == "" {
			names = append(names, p)
		}
	}
	slices.Sort(names)
	return names
}

func main() {
	check(out != "" && os.Getenv("WORKER_REV") == tested, "supply O and frozen WORKER_REV")
	check(strings.TrimSpace(string(git("rev-parse", "HEAD"))) == tested, "run from the producer checkout")
	check(len(git("status", "--porcelain")) == 0, "dirty checkout")
	m, c, s, j := load(mainRef), load(candidateRef), load(accepted), load(tested)
	later := load(laterMain)
	hydrate(m, c, s, j, later)
	reconcile(m, c, s, j)
	evaluate(c, j)
	qualification(m, c, s, j, later)
}
