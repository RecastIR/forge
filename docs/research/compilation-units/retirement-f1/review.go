// Independent BUILD.1-V.1a audit. Run from a trusted Forge checkout with a
// locally built verifier. The captured program is inspected strictly as data.
package main

import (
	"context"
	"crypto/sha256"
	"debug/buildinfo"
	"encoding/json"
	"flag"
	"fmt"
	"io/fs"
	"maps"
	"os"
	"os/exec"
	"path/filepath"
	"reflect"
	"slices"
	"strings"
	"time"
)

const (
	reviewed  = "d04c48292d173587a19da757d519af5b62e1b801"
	preceding = "afe5209af0896f266e1ddb78521cb753bddf045d"
	docs      = "docs/research/compilation-units"
	native    = "forge-build1-native-mechanism-v5"
	manifest  = "forge-build1-runner-build-v3"
)

// Keep all fields when altering individual observations. The independent
// verifier must see the same raw command and provenance constraints in each copy.
type object = map[string]any

func require(ok bool, format string, args ...any) {
	if !ok {
		panic(fmt.Sprintf(format, args...))
	}
}

func must[T any](v T, err error) T {
	if err != nil {
		panic(err)
	}
	return v
}

func decode(data []byte) object {
	var o object
	if err := json.Unmarshal(data, &o); err != nil {
		panic(err)
	}
	return o
}

func digest(data []byte) string { return fmt.Sprintf("%x", sha256.Sum256(data)) }

func git(args ...string) []byte {
	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()
	cmd := exec.CommandContext(ctx, "git", args...)
	cmd.Stderr = os.Stderr
	return must(cmd.Output())
}

func revision(ref string) string {
	return strings.TrimSpace(string(git("rev-parse", "--verify", ref)))
}

func sources(ref string) (object, string) {
	files := object{}
	listing := git("ls-tree", "-rz", "--name-only", ref, "--", "tools/go.mod", "tools/compilation-units", "tools/internal/research", docs)
	for name := range strings.SplitSeq(string(listing), "\x00") {
		dir := filepath.Dir(name)
		if name == "tools/go.mod" || dir == docs && strings.HasSuffix(name, ".ll") ||
			(dir == "tools/compilation-units" || dir == "tools/internal/research") && strings.HasSuffix(name, ".go") {
			files[name] = digest(git("show", ref+":"+name))
		}
	}
	var lines strings.Builder
	for _, name := range slices.Sorted(maps.Keys(files)) {
		fmt.Fprintf(&lines, "%s\x00%s\n", name, files[name])
	}
	return files, digest([]byte(lines.String()))
}

func inventory(root string) object {
	hashes := object{}
	err := fs.WalkDir(os.DirFS(root), ".", func(name string, d fs.DirEntry, err error) error {
		if err != nil {
			return err
		}
		if d.IsDir() {
			return nil
		}
		if !d.Type().IsRegular() {
			return fmt.Errorf("unexpected entry %q", name)
		}
		hashes[name] = digest(must(os.ReadFile(filepath.Join(root, name))))
		return nil
	})
	if err != nil {
		panic(err)
	}
	return hashes
}

func commands(r object) []any { return r["commands"].([]any) }
func owner(row any) object    { return row.(object)["ownership"].(object) }
func steps(row any) []any     { return owner(row)["steps"].([]any) }
func exit(code int) object    { return object{"code": float64(code), "signal": float64(0)} }

func checkClean(r object, labels ...string) {
	rows := commands(r)
	require(r["schema"] == native && len(labels) == len(rows), "unexpected receipt schema or command count")
	for i, label := range labels {
		row := rows[i].(object)
		o := owner(row)
		pid := o["pid"].(float64)
		elapsed := o["retirement_ns"].(float64)
		require(row["label"] == label && row["state"] == "passed" && row["passed"] == true &&
			row["streams"] == "retained" && row["timed_out"] == false && row["returncode"] == float64(0) &&
			o["primary"] == "exited" && o["cancelled"] == false && o["retired"] == true &&
			pid > 1 && elapsed > 0 && elapsed <= 1e9, "unexpected %s command verdict", label)
		want := []any{
			object{"operation": "acquire"}, object{"operation": "observe", "exit": exit(0)},
			object{"operation": "members", "members": []any{pid}},
			object{"operation": "settle", "exit": exit(0), "members": []any{pid}},
			object{"operation": "seal"}, object{"operation": "reap", "exit": exit(0)},
			object{"operation": "absent"}, object{"operation": "release"},
		}
		require(reflect.DeepEqual(steps(row), want), "unexpected %s retirement evidence", label)
	}
}

type capture struct{ outer, prep, build object }

func readCapture(dir string) capture {
	read := func(path string) object { return decode(must(os.ReadFile(filepath.Join(dir, path)))) }
	return capture{read("receipt.json"), read("producer/receipt.json"), read("producer/build.json")}
}

func audit(dir, producer string) object {
	c := readCapture(dir)
	checkClean(c.outer, "repository-revision")
	checkClean(c.prep, "build-revision", "build-tree", "build-source-state", "tool-go", "build-runner")
	require(c.outer["status"] == "blocked" && len(c.outer["experiments"].([]any)) == 8 &&
		c.prep["status"] == "not_run" && c.build["schema"] == manifest &&
		reflect.DeepEqual(c.build["build_command"], commands(c.prep)[4]), "unexpected capture or preparation")
	configs := c.outer["configurations"].([]any)
	require(len(configs) == 2, "missing configuration")
	for _, cfg := range configs {
		require(cfg.(object)["status"] == "not_run", "unexpected configuration execution")
	}

	all := inventory(dir)
	for prefix, r := range map[string]object{"": c.outer, "producer/": c.prep} {
		observed := object{}
		for name, hash := range all {
			if local, ok := strings.CutPrefix(name, prefix); ok && local != "receipt.json" {
				observed[local] = hash
			}
		}
		require(reflect.DeepEqual(observed, r["retained_files"]), "%sretained files differ", prefix)
	}

	tree := revision(producer + "^{tree}")
	require(revision(producer+"^{commit}") == producer, "expected a full producer SHA")
	prior, oldDigest := sources(preceding)
	before, _ := sources(reviewed)
	require(reflect.DeepEqual(prior, before), "unexpected reviewed source delta")
	files, hash := sources(producer)
	for _, d := range []string{"evidence", "retirement"} {
		path := ":" + docs + "/" + d
		require(revision(producer+path) == revision(reviewed+path), "modified history %s", d)
	}
	union := maps.Clone(files)
	maps.Copy(union, prior)
	var changes []string
	for name := range union {
		if prior[name] != files[name] {
			require(strings.HasPrefix(name, "tools/compilation-units/"), "unrelated source delta %s", name)
			changes = append(changes, name)
		}
	}
	slices.Sort(changes)
	require(len(changes) > 0, "no correction present")
	contracts := decode(git("show", reviewed+":tests/differential/qualification-associations.json"))["observation_contracts"].([]any)
	for _, contract := range contracts {
		for _, name := range changes {
			_, bound := contract.(object)["sources"].(object)[name]
			require(!bound, "affected observer input %s", name)
		}
	}
	require(reflect.DeepEqual(c.outer["inputs"], files) && reflect.DeepEqual(c.prep["inputs"], files) &&
		reflect.DeepEqual(c.build["sources"], files), "source inventory mismatch")
	for name, want := range files {
		require(all["inputs/"+name] == want && all["producer/inputs/"+name] == want, "source snapshot mismatch %s", name)
	}
	p := c.outer["producer"].(object)
	for _, record := range []object{p, c.build} {
		require(record["revision"] == producer && record["tree"] == tree && record["source_digest"] == hash &&
			record["go_version"] == "go1.27.4", "incorrect producer identity")
	}
	for key, name := range map[string]string{"build_manifest": "producer/build.json", "executable": "producer/runner"} {
		a := p[key].(object)
		require(a["path"] == name && a["sha256"] == all[name] &&
			a["size"] == float64(must(os.Stat(filepath.Join(dir, name))).Size()), "producer artifact %s", name)
	}
	info := must(buildinfo.ReadFile(filepath.Join(dir, "producer/runner")))
	settings := object{}
	for _, s := range info.Settings {
		settings[s.Key] = s.Value
	}
	flags := "-X main.builtSourceDigest=" + hash + " -X main.builtRevision=" + producer + " -X main.builtTree=" + tree +
		" -X main.builtSchemas=" + native + "/" + manifest
	require(info.GoVersion == "go1.27.4" && settings["-ldflags"] == flags && settings["CGO_ENABLED"] == "0" &&
		reflect.DeepEqual(settings, p["build_settings"]), "embedded build information mismatch")
	return object{"reviewed": reviewed, "prior_producer": preceding, "prior_source_digest": oldDigest,
		"producer": producer, "tree": tree, "source_digest": hash, "sources": files, "changed_from_review": changes,
		"protected_trees":                  object{"retirement": revision(reviewed + ":" + docs + "/retirement"), "evidence": revision(reviewed + ":" + docs + "/evidence")},
		"unaffected_observation_contracts": len(contracts), "build_settings": settings,
		"runner_sha256": all["producer/runner"], "manifest_sha256": all["producer/build.json"],
		"preparation_sha256": all["producer/receipt.json"], "receipt_sha256": all["receipt.json"]}
}

// Change a command at the appropriate layer. Rebind both inventories so an
// earlier stale-hash rejection cannot masquerade as semantic detection.
func (c capture) rewrite(dir string) {
	write := func(name string, o object) (string, int) {
		data := must(json.Marshal(o))
		if err := os.WriteFile(filepath.Join(dir, name), data, 0600); err != nil {
			panic(err)
		}
		return digest(data), len(data)
	}
	hash, size := write("producer/build.json", c.build)
	c.prep["retained_files"].(object)["build.json"] = hash
	inner, _ := write("producer/receipt.json", c.prep)
	identity := c.outer["producer"].(object)["build_manifest"].(object)
	identity["size"], identity["sha256"] = size, hash
	files := c.outer["retained_files"].(object)
	files["producer/build.json"], files["producer/receipt.json"] = hash, inner
	write("receipt.json", c.outer)
}

// Remove the primary terminal observation. The first terminal sample is
// either the authority check or an intermediate poll after a stop request.
func timeoutTrace(row object, poll bool) {
	o, s := owner(row), steps(row)
	delete(row, "returncode")
	row["timed_out"], o["primary"] = true, "timeout"
	delete(s[1].(object), "exit")
	s[3].(object)["exit"], s[5].(object)["exit"] = exit(7), exit(7)
	pid := o["pid"].(float64)
	if poll {
		o["steps"] = slices.Insert[[]any, any](s, 3, object{"operation": "authority"}, object{"operation": "kill"},
			object{"operation": "settlement_poll", "exit": exit(0)}, object{"operation": "additional", "members": []any{pid, pid + 1}})
	} else {
		o["steps"] = slices.Insert[[]any, any](s, 3, object{"operation": "authority", "exit": exit(0)},
			object{"operation": "recheck", "members": []any{pid}})
	}
}

func (c capture) mutate(name string) string {
	row := commands(c.outer)[0].(object)
	o, s := owner(row), steps(row)
	settle := s[3].(object)
	switch name {
	case "build-reap", "build-conflict":
		build := c.build["build_command"]
		if name == "build-reap" {
			owner(build)["steps"] = slices.Delete(steps(build), 5, 6)
		} else {
			steps(build)[3].(object)["exit"] = exit(7)
		}
		commands(c.prep)[4] = build
		return "invalid preparation command build-runner"
	case "git-settle", "git-conflict":
		tree := commands(c.prep)[1]
		if name == "git-settle" {
			owner(tree)["steps"] = slices.Delete(steps(tree), 3, 4)
		} else {
			steps(tree)[3].(object)["exit"] = exit(7)
		}
		return "invalid preparation command build-tree"
	case "manifest-only":
		build := owner(c.build["build_command"])
		build["retirement_ns"] = build["retirement_ns"].(float64) + 1
		return "inconsistent preparation receipt"
	case "preparation-inventory":
		delete(c.prep["retained_files"].(object), "tool-go.stdout")
		return "inconsistent preparation inventory"
	case "late-signal":
		o["steps"] = append(s, object{"operation": "kill"})
		return "out-of-order operation kill"
	case "duplicate-reap":
		o["steps"] = slices.Insert(s, 5, s[5])
		return "out-of-order operation reap"
	case "cancelled":
		o["cancelled"] = true
		return "success contradicts"
	case "unstable-stream":
		row["streams"] = "partial"
		return "unfinished output"
	case "missing-false":
		delete(o, "cancelled")
		return "missing, aliased"
	case "v3-relabel", "v4-native-v3-build":
		c.outer["schema"] = "forge-build1-native-mechanism-v4"
		if name == "v3-relabel" {
			c.outer["schema"] = "forge-build1-native-mechanism-v3"
		}
		return "unsupported or modified historical"
	case "relabel-old-producer":
		require(c.outer["schema"] == "forge-build1-native-mechanism-v4" && c.prep["schema"] == c.outer["schema"] && c.build["schema"] == "forge-build1-runner-build-v2", "expected the historical v4/v2 pair")
		c.outer["schema"], c.prep["schema"], c.build["schema"] = native, native, manifest
		return "retained binary does not carry"
	case "v4-preparation-v3-build":
		c.prep["schema"] = "forge-build1-native-mechanism-v4"
		return "inconsistent preparation receipt"
	case "v5-native-v2-build":
		c.build["schema"] = "forge-build1-runner-build-v2"
		return "producer revision/source/toolchain contract mismatch"
	case "authority-settle", "poll-settle":
		timeoutTrace(row, name == "poll-settle")
		return "terminal conflict inconsistent at settle"
	case "missing-poll":
		pid := o["pid"].(float64)
		o["steps"] = slices.Insert[[]any, any](s, 3, object{"operation": "additional", "members": []any{pid, pid + 1}})
		return "incomplete intermediate settlement poll"
	case "settle-disappears":
		delete(settle, "exit")
		return "terminal conflict inconsistent at settle"
	case "reap-signal":
		s[5].(object)["exit"] = object{"code": -1, "signal": 9}
		return "terminal conflict inconsistent at reap"
	case "forged-conflict":
		settle["terminal_conflict"], settle["error"] = "changed", "terminal status changed"
		return "terminal conflict inconsistent at settle"
	case "hidden-conflict", "conflict-confirmed", "conflict-final-streams":
		// Reap matches primary. It cannot rescue a contradictory settlement.
		delete(settle, "members")
		settle["exit"], settle["error"] = exit(7), "terminal status changed"
		if name == "hidden-conflict" {
			return "terminal conflict inconsistent at settle"
		}
		settle["terminal_conflict"] = "changed"
		if name == "conflict-confirmed" {
			return "unsubstantiated retirement verdict"
		}
		o["retired"] = false
		return "unconfirmed writers"
	default:
		panic("unknown control " + name)
	}
}

func replay(verifier, src, name, root string) object {
	dir := must(os.MkdirTemp("", "forge-retirement-"))
	defer func() {
		if err := os.RemoveAll(dir); err != nil {
			panic(err)
		}
	}()
	if err := os.CopyFS(dir, os.DirFS(src)); err != nil {
		panic(err)
	}
	expected, reason := 2, ""
	if name != "intact" {
		c := readCapture(dir)
		expected, reason = 1, c.mutate(name)
		c.rewrite(dir)
	}

	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()
	cmd := exec.CommandContext(ctx, verifier, "-root", root, "-verify", dir)
	out, err := cmd.Output()
	failure, ok := err.(*exec.ExitError)
	require(ok && ctx.Err() == nil, "%s: unexpected verifier outcome %v", name, err)
	diagnostic := strings.TrimSpace(string(failure.Stderr))
	require(failure.ExitCode() == expected && strings.Contains(diagnostic, reason), "%s: expected %d %q, got %d %q", name, expected, reason, failure.ExitCode(), diagnostic)
	if name == "intact" {
		verdict := decode(out)
		require(verdict["status"] == "blocked" && verdict["native_qualified"] == false, "intact capture promoted")
	}
	return object{"expected_exit": expected, "exit": failure.ExitCode(), "expected_diagnostic": reason,
		"diagnostic": diagnostic, "receipt_sha256": digest(must(os.ReadFile(filepath.Join(dir, "receipt.json"))))}
}

func main() {
	tool := flag.String("verifier", "", "trusted, locally built verifier")
	src := flag.String("capture", "", "extracted capture directory")
	producer := flag.String("producer", "", "full producer commit SHA")
	old := flag.String("historical", "", "original extracted v4/v2 capture")
	oldRoot := flag.String("historical-root", "", "trusted original source directory")
	flag.Parse()
	require(filepath.IsAbs(*old) && filepath.IsAbs(*oldRoot), "require absolute -historical and -historical-root paths")
	require(flag.NArg() == 0 && filepath.IsAbs(*tool) && filepath.IsAbs(*src) && len(*producer) == 40, "require -verifier ABS -capture ABS -producer SHA")
	verifier, dir := must(filepath.EvalSymlinks(*tool)), must(filepath.EvalSymlinks(*src))
	require(!filepath.IsLocal(must(filepath.Rel(dir, verifier))) &&
		!os.SameFile(must(os.Stat(verifier)), must(os.Stat(filepath.Join(dir, "producer/runner")))), "supply a separate verifier outside the capture")
	assessment := audit(dir, *producer)
	results := object{}
	for _, name := range []string{
		"intact", "build-reap", "git-settle", "manifest-only", "preparation-inventory", "late-signal",
		"duplicate-reap", "cancelled", "unstable-stream", "missing-false", "v3-relabel",
		"authority-settle", "poll-settle", "missing-poll", "settle-disappears", "reap-signal",
		"hidden-conflict", "forged-conflict", "conflict-confirmed", "conflict-final-streams",
		"git-conflict", "build-conflict", "v4-native-v3-build", "v4-preparation-v3-build", "v5-native-v2-build",
	} {
		results[name] = replay(verifier, dir, name, ".")
	}
	// Use matching historical sources to isolate the binary-generation check.
	results["relabel-old-producer"] = replay(verifier, *old, "relabel-old-producer", *oldRoot)
	report := object{"assessment": assessment, "sensitivity": results, "verifier_sha256": digest(must(os.ReadFile(verifier))),
		"command": []string{"$VERIFIER", "-root", "$TRUSTED_ROOT", "-verify", "$PRIVATE_COPY"}}
	encoder := json.NewEncoder(os.Stdout)
	encoder.SetIndent("", "  ")
	if err := encoder.Encode(report); err != nil {
		panic(err)
	}
}
