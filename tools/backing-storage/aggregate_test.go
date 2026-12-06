package main

import (
	"reflect"
	"testing"

	"github.com/RecastIR/forge/tools/internal/research"
)

func samples(candidate, phase string, cold float64, values ...any) research.Record {
	return research.Record{"type": "samples", "candidate": candidate, "phase": phase,
		"operations": 2.0, "pages": 8.0, "coldNanoseconds": cold, "nanoseconds": values}
}

func TestProcessOrderRotatesAndReverses(t *testing.T) {
	candidates := []string{"a", "b", "c", "d"}
	want := [][]string{
		{"a", "b", "c", "d"},
		{"a", "d", "c", "b"},
		{"c", "d", "a", "b"},
		{"c", "b", "a", "d"},
	}
	for process, expected := range want {
		if got := processOrder(candidates, process); !reflect.DeepEqual(got, expected) {
			t.Errorf("process %d: got %v, want %v", process, got, expected)
		}
	}
	first := map[string]bool{}
	for process := 0; process < 2*len(candidates); process++ {
		first[processOrder(candidates, process)[0]] = true
	}
	if len(first) < 2 {
		t.Errorf("the same candidate always runs first: %v", first)
	}
	if got := processOrder(nil, 3); len(got) != 0 {
		t.Errorf("empty candidate list: got %v", got)
	}
}

func TestAggregateCaseGroupsByCandidateAndPhase(t *testing.T) {
	definition := research.Record{"case": "example", "candidates": "first,second"}
	timed := []research.Record{
		// Process 0 ran second before first; the result keeps catalog order.
		samples("second", "commit", 50, 30.0, 40.0, 50.0),
		samples("first", "commit", 9, 1.0, 2.0, 3.0),
		samples("first", "release", 90, 10.0, 20.0, 30.0),
		samples("first", "commit", 8, 3.0, 4.0, 5.0),
		samples("first", "release", 80, 30.0, 40.0, 50.0),
		{"type": "case", "candidate": "first"},
		samples("unlisted", "commit", 1, 1.0),
	}
	observed := []research.Record{
		{"type": "observation", "candidate": "first", "checkpoint": "start"},
		{"type": "observation", "candidate": "first", "checkpoint": "released"},
		{"type": "spans", "candidate": "first", "spans": 4.0},
		{"type": "peaks", "candidate": "second", "peakBackedBytes": 4096.0},
		{"type": "build"},
	}

	result := aggregateCase(definition, timed, observed)

	if len(result.Candidates) != 2 || result.Candidates[0].Candidate != "first" ||
		result.Candidates[1].Candidate != "second" {
		t.Fatalf("candidates out of catalog order: %+v", result.Candidates)
	}
	first := result.Candidates[0]
	if len(first.Phases) != 2 || first.Phases[0].Phase != "commit" || first.Phases[1].Phase != "release" {
		t.Fatalf("phases: %+v", first.Phases)
	}
	commit := first.Phases[0]
	if !reflect.DeepEqual(commit.Nanoseconds, [][]float64{{1, 2, 3}, {3, 4, 5}}) {
		t.Errorf("commit samples: %v", commit.Nanoseconds)
	}
	if !reflect.DeepEqual(commit.ProcessMedians, []float64{2, 4}) || commit.Pooled.Median != 3 ||
		commit.Pooled.Count != 6 {
		t.Errorf("commit summary: medians %v pooled %+v", commit.ProcessMedians, commit.Pooled)
	}
	if commit.Operations != 2 || commit.Pages != 8 {
		t.Errorf("commit scale: %+v", commit)
	}
	if !reflect.DeepEqual(first.Total.Nanoseconds, [][]float64{{11, 22, 33}, {33, 44, 55}}) {
		t.Errorf("totals: %v", first.Total.Nanoseconds)
	}
	if !reflect.DeepEqual(first.Total.ColdNs, []float64{99, 88}) {
		t.Errorf("cold totals: %v", first.Total.ColdNs)
	}
	if first.Total.Cold.Count != 2 || first.Total.Cold.Median != 93.5 || commit.Cold.Median != 8.5 {
		t.Errorf("cold summaries: total %+v commit %+v", first.Total.Cold, commit.Cold)
	}
	if !reflect.DeepEqual(first.Total.ProcessMedians, []float64{22, 44}) {
		t.Errorf("total medians: %v", first.Total.ProcessMedians)
	}
	if len(first.Observations) != 2 || len(first.Spans) != 1 || first.Peaks != nil {
		t.Errorf("first resources: %+v", first)
	}
	second := result.Candidates[1]
	if second.Peaks.Num("peakBackedBytes") != 4096 || len(second.Phases) != 1 {
		t.Errorf("second: %+v", second)
	}
	if !reflect.DeepEqual(second.Total.Nanoseconds, [][]float64{{30, 40, 50}}) {
		t.Errorf("second totals: %v", second.Total.Nanoseconds)
	}
}

func TestSelectCases(t *testing.T) {
	definitions := []research.Record{{"case": "a"}, {"case": "b"}, {"case": "c"}}
	all, err := selectCases("", definitions)
	if err != nil || len(all) != 3 {
		t.Fatalf("default selection: %v %v", all, err)
	}
	subset, err := selectCases("c,a", definitions)
	if err != nil || len(subset) != 2 || subset[0].Str("case") != "c" || subset[1].Str("case") != "a" {
		t.Fatalf("subset: %v %v", subset, err)
	}
	if _, err := selectCases("a,missing", definitions); err == nil {
		t.Fatal("an unknown case was accepted")
	}
}
