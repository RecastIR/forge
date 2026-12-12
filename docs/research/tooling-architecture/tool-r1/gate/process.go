package main

import (
	"encoding/json/jsontext"
	"encoding/json/v2"
	"fmt"
	"math"
	"regexp"
	"slices"
	"strconv"
	"strings"
)

var processNames = []string{"guest_process", "guest_process_managed"}
var groups = []string{"process", "managed"}
var watchdog = []float64{95, 65}
var digestPattern = regexp.MustCompile("^[a-f0-9]{64}$")

func selectedProcesses(preset string) []string {
	if preset == "release" {
		return processNames[:1]
	}
	return processNames
}

type terminal struct {
	Start    int64  `json:"start_ns"`
	End      int64  `json:"end_ns"`
	Run      string `json:"run"`
	Preset   string `json:"preset"`
	Command  string `json:"command"`
	Artifact string `json:"artifact"`
}
type observed struct {
	terminal
	seconds float64
}

// Observe once. Bind these same values to configured commands only after
// mandatory and stream policy succeed, preserving diagnostic precedence.
func observe(t testcase, i int, d definition) (observed, bool) {
	seconds, err := strconv.ParseFloat(t.Attributes["time"], 64)
	if err != nil || math.IsNaN(seconds) || seconds <= 0 || seconds > watchdog[i] ||
		len(t.Out) != 1 || len(t.Err) > 1 || !strings.HasSuffix(t.Out[0], "\n") {
		return observed{}, false
	}
	group := groups[i]
	methods := d.Order[group]
	rows := make([][]jsontext.Value, 0, len(methods)+2)
	for line := range strings.SplitSeq(t.Out[0], "\n") {
		if raw, ok := strings.CutPrefix(line, "process record "); ok {
			var row []jsontext.Value
			if json.Unmarshal([]byte(raw), &row) != nil {
				return observed{}, false
			}
			rows = append(rows, row)
		}
	}
	if len(rows) != len(methods)+2 || fingerprint(rows[0]) != fingerprint([]any{"selected", group, methods}) {
		return observed{}, false
	}
	for j, key := range methods {
		if fingerprint(rows[j+1]) != fingerprint([]any{"passed", key, d.Groups[group][key]}) {
			return observed{}, false
		}
	}
	last := rows[len(rows)-1]
	if len(last) != 4 || fingerprint(last[:3]) != fingerprint([]any{"complete", group, fingerprint(d.Groups[group])}) {
		return observed{}, false
	}
	var r terminal
	if json.Unmarshal(last[3], &r, json.RejectUnknownMembers(true)) != nil ||
		r.Start <= 0 || r.End <= r.Start || float64(r.End-r.Start)/1e9 > seconds+0.01 ||
		r.Run == "" || !slices.Contains([]string{"dev", "sanitize", "release"}, r.Preset) ||
		!digestPattern.MatchString(r.Command) || !digestPattern.MatchString(r.Artifact) {
		return observed{}, false
	}
	return observed{r, seconds}, true
}

func coherent(rows []observed, release bool) bool {
	a := rows[0]
	if (a.Preset == "release") != release {
		return false
	}
	if release {
		return true
	}
	b := rows[1]
	return a.Run == b.Run && a.Preset == b.Preset && a.seconds+b.seconds <= 160 && (a.End <= b.Start || b.End <= a.Start)
}

func summary(rows []observed, fixture string) string {
	start, end := rows[0].Start, rows[0].End
	var total, elapsed float64
	var parts []string
	add := func(name string, seconds float64, target int) {
		review := ""
		if seconds > float64(target) {
			review = ", review"
		}
		parts = append(parts, fmt.Sprintf("%s %.3fs (target %ds%s)", name, seconds, target, review))
	}
	for i, r := range rows {
		start = min(start, r.Start)
		end = max(end, r.End)
		elapsed += float64(r.End-r.Start) / 1e9
		total += r.seconds
		target := []int{75, 50}[i]
		if len(rows) == 1 {
			target = 45
		}
		add(groups[i], r.seconds, target)
	}
	if len(rows) == 2 {
		add("combined", total, 125)
	}
	span := float64(end-start) / 1e9
	if fixture == "" {
		fixture = "unreported"
	}
	return fmt.Sprintf("- guest_process %s, observed owner span %.3fs, inter-group gap %.3fs, fixture %ss. Forced cleanup excluded.", strings.Join(parts, ", "), span, span-elapsed, fixture)
}
