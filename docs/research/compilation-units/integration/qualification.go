package main

import (
	"fmt"
	"maps"
	"regexp"
	"slices"
	"strings"
)

type validation struct {
	Evidence struct {
		Incomplete bool
		Target     string `json:"target_revision"`
		Pilot      struct{ Status string }
	}
	Forms   []struct{ Status string }
	Rows    []object `json:"observation_contracts"`
	Errors  []any    `json:"validation_failures"`
	Reviews []any    `json:"contract_changes_requiring_review"`
}

func regression() object {
	reference := parse[struct {
		Regression map[string]struct {
			Methods string  `json:"ordered_methods_sha256"`
			Cases   []files `json:"base_and_r7_failures"`
		}
	}](git("show", candidateRef+":"+r7+"evidence/qualification.json"))
	methods := regexp.MustCompile(`(?m)^test_\w+ \((__main__\.[^)]+)\)`)
	duration := regexp.MustCompile(`(?m)^(Ran \d+ tests in )[\d.]+s$`)
	root := regexp.MustCompile(`(?m)^  File "[^"\n]*/tests/differential/`)
	reports := object{}
	for _, suite := range []string{"test_coverage", "test_qualification_evidence", "test_qualification"} {
		results := object{}
		var order, expected string
		for _, label := range []string{"main", "candidate", "integrated", "later"} {
			raw := read(label + "." + suite + ".log")
			text := duration.ReplaceAllString(string(raw), "${1}TIME")
			text = root.ReplaceAllString(text, `  File "$ROOT/tests/differential/`)
			check(!strings.Contains(text, "\nERROR:") && !strings.Contains(text, " ... skipped "), "error or skip in %s", suite)
			var names []string
			for _, m := range methods.FindAllStringSubmatch(text, -1) {
				names = append(names, m[1])
			}
			if label == "main" {
				order = id(names)
			}
			check(order == id(names) && strings.Contains(text, fmt.Sprintf("Ran %d tests in TIME", len(names))), "method drift %s", suite)
			cases := []files{}
			for _, block := range strings.Split(text, "\nFAIL: ")[1:] {
				lines := strings.Split(block, "\n")
				n := slices.IndexFunc(lines, func(s string) bool { return strings.HasPrefix(s, "AssertionError:") })
				check(n > 1, "unclassified failure %s", lines[0])
				cases = append(cases, files{"case": lines[0], "expression": strings.TrimSpace(lines[n-1]), "result": lines[n]})
			}
			terminal, exit := "OK", 0
			if len(cases) > 0 {
				terminal, exit = fmt.Sprintf("FAILED (failures=%d)", len(cases)), 1
			}
			check(strings.HasSuffix(strings.TrimSpace(text), "\n"+terminal), "incomplete suite")
			if label == "main" || label == "later" || suite == "test_qualification" {
				check(exit == 0, "unexpected failure in %s %s", label, suite)
			}
			if seen, ok := reference.Regression[suite]; ok {
				check(order == seen.Methods, "unexpected suite inventory")
				if label == "candidate" {
					check(id(cases) == id(seen.Cases), "unattributed inherited assertions")
				}
			}
			if label == "candidate" {
				expected = text
			}
			if label == "integrated" {
				check(text == expected, "diagnostic change in %s, review both logs", suite)
			}
			results[label] = object{
				"tests": len(names), "ordered_methods_sha256": order, "terminal": terminal,
				"failures": cases, "raw_sha256": sha(raw), "normalized_sha256": sha([]byte(text)),
			}
		}
		reports[suite] = results
	}
	return reports
}

// Use the signed-off associations, independent of the outcome counts. Compare
// each changed source, its reviewed hash and current bytes with both validators.
func compareReports(label string, t tree, contracts map[string]object) object {
	result := object{}
	var previous []object
	for _, mode := range []string{"structural", "historical"} {
		raw := read(label + "." + mode + ".json")
		v := parse[validation](raw)
		check(!v.Evidence.Incomplete && len(v.Errors) == 0 && len(v.Reviews) == 0 && len(v.Rows) == len(contracts), "incomplete %s %s", label, mode)
		if mode == "historical" {
			check(v.Evidence.Target == t.ref && id(previous) == id(v.Rows), "validator mismatch %s", label)
		}
		previous = v.Rows
		forms := map[string]int{}
		for _, r := range v.Forms {
			forms[r.Status]++
		}
		changed := files{}
		seen := map[string]bool{}
		for _, row := range v.Rows {
			name := row["id"].(string)
			def := contracts[name]
			check(!seen[name] && def != nil && row["contract_sha256"] == id(def), "contract identity: %s", name)
			seen[name] = true
			sources := def["sources"].(object)
			diffs := []object{}
			for _, path := range slices.Sorted(maps.Keys(sources)) {
				got := blobs[t.entries[path]]
				if got != sources[path] {
					diffs = append(diffs, object{"identity": "source:" + path, "reviewed": sources[path], "current": got})
				}
			}
			check(id(diffs) == id(row["changed_identities"]), "identity change in %s", name)
			status := "unchanged"
			if len(diffs) > 0 {
				status = "changed"
				changed[name] = id(diffs)
			}
			check(row["status"] == status, "disposition mismatch %s", name)
		}
		result[mode] = object{
			"report_sha256": sha(raw), "forms": forms, "changed": changed, "changed_count": len(changed),
			"validation_failures": v.Errors, "requiring_review": v.Reviews, "pilot": v.Evidence.Pilot.Status,
		}
	}
	result["rows_sha256"] = id(previous)
	return result
}

// Later main is a separate comparison. Never use it to construct the producer.
func subsequentMain(m, j, later tree, contracts, active map[string]object) object {
	git("merge-base", "--is-ancestor", m.ref, later.ref)
	_, guard, _ := j.guard()
	imported := delta(m.entries, j.entries)
	changes := map[string][2]string{}
	for path, meta := range delta(m.entries, later.entries) {
		changes[path] = [2]string{blobs[meta[0]], blobs[meta[1]]}
	}
	var overlaps, edits, additions []string
	for _, path := range slices.Sorted(maps.Keys(changes)) {
		if _, ok := imported[path]; ok {
			overlaps = append(overlaps, path)
		}
		if _, ok := guard[path]; ok {
			edits = append(edits, path)
		} else if strings.HasPrefix(path, "tests/") || strings.HasPrefix(path, "compiler/") || strings.HasPrefix(path, "runtime/") {
			additions = append(additions, path)
		}
	}
	for name, record := range contracts {
		for path := range record["sources"].(object) {
			_, changed := changes[path]
			check(!changed, "later main changed a direct source: %s %s", name, path)
		}
	}
	check(len(overlaps) == 0, "later main overlaps integration: %v", overlaps)
	return object{
		"revision": later.ref, "from": m.ref, "changes": changes,
		"existing_guard_paths": edits, "new_under_compiler_runtime_tests": additions,
		"integration_overlap": []string{}, "direct_observation_changes": []string{},
		"qualification": compareReports("later", later, active),
	}
}

func qualification(m, c, s, j, later tree) {
	base := parse[ledger](git("show", candidateRef+":"+r7+"evidence/qualification.json"))
	for _, t := range []tree{m, c, s, j, later} {
		check(len(base.Protected) == 17 && maps.Equal(t.pick(slices.Collect(maps.Keys(base.Protected))...), base.Protected), "protected input changed at %s", t.ref)
	}
	// Re-evaluate the incumbent form and observation projections on the input
	// catalogue whose bytes were just cross-checked on all four trees.
	previous := parse[struct {
		Projection struct {
			Digests   []object `json:"form_digests"`
			Contracts []object
			Controls  []string
			Paths     files
		}
	}](git("show", candidateRef+":"+tooling+"tool-r6/evidence/qualification.json")).Projection
	projected := parse[struct{ Forms, Observations []object }](run("python3.12", "-B", "-c", `
import json,sys
sys.path.insert(0,'tests/differential')
import qualification as q
data=json.load(open('tests/differential/qualification-associations.json'))
print(json.dumps(dict(forms=q.contract_projection(data),observations=q.observation_projection(data))))`))
	check(id(projected.Forms) == id(previous.Digests) && len(projected.Forms) == 32 && len(projected.Observations) == 459, "historical contract drift")
	original := parse[struct {
		Rows  []object `json:"observation_contracts"`
		Forms []struct {
			ID           string
			Associations []struct {
				Contract string `json:"observation_contract"`
			}
		}
	}](git("show", mainRef+":"+catalog))
	formLinks := map[string][]string{}
	for _, form := range original.Forms {
		for _, association := range form.Associations {
			if name := association.Contract; name != "" {
				formLinks[name] = append(formLinks[name], form.ID)
			}
		}
	}
	records := map[string]object{}
	for _, v := range original.Rows {
		records[v["id"].(string)] = v
	}
	changes := delta(c.entries, j.entries)
	active := map[string]object{}
	var affected []string
	for _, v := range projected.Observations {
		name := v["id"].(string)
		def := records[name]
		check(id(def) == v["contract_sha256"], "historical observation %s", name)
		for p := range def["sources"].(object) {
			if _, ok := changes[p]; ok {
				affected = append(affected, name)
				break
			}
		}
		if v["active"] == true {
			active[name] = def
		}
	}
	// Reconstruct the narrower R6.1 prospective scopes before projecting
	// the same selectors onto each current tools tree. The wider R7 guard
	// and review inventory remain mandatory and are recorded separately.
	common := "5dd4d5718283af9f5621ff8b6ad5a69cc523ca77"
	declared := parse[struct {
		Stages map[string]struct{ Bind []string }
	}](git("show", common+":"+tooling+"junit-integration/transitions.json"))
	r61 := parse[struct {
		Delta     map[string][2]*string
		Projected map[string]struct{ SHA256 string }
	}](git("show", candidateRef+":"+tooling+"tool-r6-1/evidence/qualification.json"))
	controls := slices.Clone(previous.Controls)
	for _, p := range declared.Stages["tool2d2"].Bind {
		if previous.Paths[p] != "" {
			controls = append(controls, p)
		}
	}
	controls = append(controls, ".github/actions/native-qualification-round/action.yml", ".github/actions/native-setup/action.yml")
	historical := files{}
	for _, p := range controls {
		historical[p] = previous.Paths[p]
	}
	for p, h := range previous.Paths {
		if strings.HasPrefix(p, "tools/") {
			historical[p] = h
		}
	}
	for p, d := range r61.Delta {
		if d[0] == nil {
			controls = append(controls, p)
			historical[p] = *d[1]
		}
	}
	before := union(c.under("tools"), c.pick(controls...))
	after := union(j.under("tools"), j.pick(controls...))
	publish("prospective.json", object{"combined_shared": after, "shared": summarize(before, after)})
	links := 0
	bindings := object{}
	activeSources := files{}
	for _, v := range previous.Contracts {
		name := v["id"].(string)
		check(id(active[name]) == v["contract_sha256"], "active identity changed")
		slices.Sort(formLinks[name])
		check(id(formLinks[name]) == id(v["forms"]), "form association mismatch: %s", name)
		links += len(formLinks[name])
		reviewed, old, now := files{}, files{}, files{}
		for path, hash := range active[name]["sources"].(object) {
			reviewed[path] = hash.(string)
			old[path] = blobs[c.entries[path]]
			now[path] = blobs[j.entries[path]]
			check(blobs[m.entries[path]] == reviewed[path], "main source mismatch")
		}
		maps.Copy(activeSources, reviewed)
		historic := maps.Clone(historical)
		for path := range reviewed {
			historic[path] = previous.Paths[path]
		}
		for p, d := range r61.Delta {
			if _, ok := historic[p]; ok {
				historic[p] = *d[1]
			}
		}
		check(id(historic) == r61.Projected[name].SHA256, "R6.1 projection drift: %s", name)
		oldSet, newSet := union(before, old), union(after, now)
		check(id(delta(oldSet, newSet)) == id(delta(before, after)), "additional prospective delta: %s", name)
		bindings[name] = object{
			"forms": v["forms"], "reviewed_contract": v["contract_sha256"],
			"direct_sources": summarize(old, now), "reviewed_to_candidate": delta(reviewed, old),
			"reviewed_to_combined": delta(reviewed, now),
			"prospective": object{"r61_sha256": id(historic), "candidate_count": len(oldSet), "candidate_sha256": id(oldSet),
				"combined_count": len(newSet), "combined_sha256": id(newSet), "delta": "prospective.json#shared"},
		}
	}
	check(links == 36 && len(bindings) == len(active) && len(formLinks) == len(active), "association drift")
	a := compareReports("main", m, active)
	b := compareReports("candidate", c, active)
	d := compareReports("integrated", j, active)
	check(b["rows_sha256"] == d["rows_sha256"], "contract rows differ")
	slices.Sort(affected)
	check(len(affected) == 0, "direct edits require explicit reassessment: %v", affected)
	publish("later-main.json", subsequentMain(m, j, later, records, active))
	publish("qualification.json", object{
		"revisions":       files{"main": m.ref, "candidate": c.ref, "integrated": j.ref},
		"protected_count": len(base.Protected), "retained": len(records), "observations_sha256": id(projected.Observations),
		"forms_sha256": id(projected.Forms), "form_links": links, "direct_edits": append([]string{}, affected...),
		"active_sources": len(activeSources), "contracts": bindings, "main": a, "candidate": b, "integrated": d,
		"regression": regression(), "successors": []string{},
	})
}
