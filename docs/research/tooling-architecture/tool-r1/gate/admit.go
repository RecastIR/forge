// Offline experiment only. This entry point cannot admit a live producer.
package main

import (
	"encoding/json/v2"
	"fmt"
	"os"
	"path/filepath"
	"slices"
	"strconv"
	"strings"
)

type verdict struct {
	status       int
	note, detail string
}

func failed(cases []testcase, detail string) verdict {
	var times []string
	for _, t := range cases {
		name := t.Attributes["name"]
		if name == "fixtures" || slices.Contains(processNames, name) {
			value, ok := t.Attributes["time"]
			if !ok {
				value = "?"
			}
			times = append(times, name+" "+value+"s")
		}
	}
	return verdict{1, "- Native CTest incomplete. Recorded times may include forced cleanup. " + strings.Join(times, ", "), detail}
}

func evaluate(cases []testcase, root, preset, inventory, runID string, d definition, s selections) verdict {
	reject := func(message string) verdict {
		return failed(cases, "Could not validate mandatory CTest results: "+message)
	}
	required := s.Native
	if preset == "release" {
		required = s.Release
	}
	missing, problem := s.missingOracles(cases, required, root)
	if problem != nil {
		return verdict{3, "", problem.code + ": " + problem.message}
	}
	selected := selectedProcesses(preset)
	receipts := make([]observed, len(selected))
	complete := true
	processCount := 0
	seen := map[string]int{}
	var fixture string
	for _, t := range cases {
		name := t.Attributes["name"]
		seen[name]++
		if name == "fixtures" {
			fixture = t.Attributes["time"]
		}
		if strings.HasPrefix(name, "guest_process") {
			processCount++
		}
		if i := slices.Index(selected, name); i >= 0 && !slices.Contains(missing, name) {
			var ok bool
			receipts[i], ok = observe(t, i, d)
			if !ok {
				missing = append(missing, name)
			}
		}
		if t.executionProblem() != "" {
			complete = false
		}
	}
	slices.SortStableFunc(missing, func(a, b string) int { return slices.Index(required, a) - slices.Index(required, b) })
	if !slices.ContainsFunc(selected, func(n string) bool { return slices.Contains(missing, n) }) &&
		(processCount != len(selected) || !coherent(receipts, preset == "release")) {
		missing = append(missing, selected...)
	}
	for _, element := range []string{"system-out", "system-err"} {
		anonymousAt := -1
		for i, t := range cases {
			name, present := t.Attributes["name"]
			if !present && anonymousAt < 0 {
				anonymousAt = i
			}
			chunks := t.Out
			if element == "system-err" {
				chunks = t.Err
			}
			if slices.Contains(s.Native, name) && strings.Contains(strings.Join(chunks, ""), truncation) {
				return reject(name + ": truncated CTest " + element)
			}
		}
		if anonymousAt >= 0 {
			return reject(anonymous(anonymousAt).message)
		}
	}
	if len(missing) > 0 {
		return failed(cases, "Required CTest oracles did not pass exactly once: "+strings.Join(missing, ", ")+". Activate the documented build-tools environment before running the native gate.")
	}
	commands, err := configuration(inventory, preset, s, d)
	if err != nil {
		return reject(err.Error())
	}
	expected := required
	if preset != "release" {
		expected = slices.Concat(required, d.Extra)
	}
	for _, name := range expected {
		if seen[name] != 1 {
			complete = false
		}
	}
	if len(cases) != len(expected) || !complete {
		return reject("incomplete configured CTest suite")
	}
	for i, r := range receipts {
		name := selected[i]
		if r.Command != commands[name] || r.Preset != preset || r.Run != runID {
			return reject(name + ": wrong process producer, command or interval")
		}
	}
	return verdict{0, summary(receipts, fixture), ""}
}

func operation(root, preset, path string, d definition, s selections) verdict {
	data, err := os.ReadFile(path)
	if err != nil {
		return verdict{3, "", err.Error()}
	}
	cases, p := scanReport(data, true)
	if p != nil {
		return verdict{4, "", fmt.Sprintf("%s at %d: %s", p.code, p.offset, p.message)}
	}
	return evaluate(cases, root, preset, filepath.Join(filepath.Dir(path), "inventory.json"), os.Getenv("FORGE_TEST_RUN_ID"), d, s)
}

func main() {
	args := os.Args[1:]
	if len(args) == 0 || args[0] != "admit" {
		legacyMain()
		return
	}
	if len(args) != 5 || !slices.Contains([]string{"dev", "sanitize", "release"}, args[2]) {
		os.Exit(2)
	}
	n, err := strconv.Atoi(args[4])
	if err != nil || n < 1 || n > 1000 {
		os.Exit(2)
	}
	var d definition
	s, err := policySelections()
	if err != nil || json.Unmarshal(contractBytes, &d) != nil || len(d.Order["process"]) != 27 || len(d.Order["managed"]) != 1 || len(d.Extra) != 32 {
		os.Exit(5)
	}
	for range n {
		result := operation(args[1], args[2], args[3], d, s)
		if result.note != "" {
			if dest := os.Getenv("GITHUB_STEP_SUMMARY"); dest != "" {
				f, err := os.OpenFile(dest, os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0600)
				if err != nil {
					os.Exit(5)
				}
				_, err = fmt.Fprintln(f, result.note)
				if f.Close() != nil || err != nil {
					os.Exit(5)
				}
			}
			if _, err := fmt.Fprintln(os.Stderr, result.note); err != nil {
				os.Exit(5)
			}
		}
		if result.detail != "" {
			fmt.Fprintln(os.Stderr, result.detail)
		}
		if result.status != 0 {
			os.Exit(result.status)
		}
	}
}
