package main

import (
	"strings"

	"github.com/RecastIR/forge/tools/internal/research"
)

// PhaseResult holds one lifecycle phase of one candidate in one case.
type PhaseResult struct {
	Phase      string  `json:"phase"`
	Operations float64 `json:"operations"`
	Pages      float64 `json:"pages"`
	// Nanoseconds[p] holds process p's samples in sample order. Each sample is the time of
	// every operation of the phase in one run.
	Nanoseconds    [][]float64      `json:"nanoseconds"`
	ProcessMedians []float64        `json:"processMedians"`
	Pooled         research.Summary `json:"pooled"`
	ProcessSpread  float64          `json:"processSpread"`
	// ColdNs[p] is process p's first run, before any sample. Cold summarizes them.
	ColdNs []float64        `json:"coldNanoseconds"`
	Cold   research.Summary `json:"cold"`
}

// CandidateResult holds one candidate's timing and resource records for one case.
type CandidateResult struct {
	Candidate string        `json:"candidate"`
	Phases    []PhaseResult `json:"phases"`
	// Total sums every phase of one run: the whole lifecycle of the case.
	Total        PhaseResult       `json:"total"`
	Observations []research.Record `json:"observations"`
	Spans        []research.Record `json:"spans"`
	Peaks        research.Record   `json:"peaks,omitempty"`
}

type CaseResult struct {
	Case       string            `json:"case"`
	Definition research.Record   `json:"definition"`
	Candidates []CandidateResult `json:"candidates"`
}

// caseCandidates lists the candidates the harness runs for a case, in catalog order.
func caseCandidates(definition research.Record) []string {
	listed := definition.Str("candidates")
	if listed == "" {
		return nil
	}
	return strings.Split(listed, ",")
}

// processOrder rotates the candidates by the round number and reverses odd rounds, so that
// no candidate always runs first or always follows the same neighbor.
func processOrder(candidates []string, process int) []string {
	count := len(candidates)
	order := make([]string, 0, count)
	for index := 0; index < count; index++ {
		order = append(order, candidates[(index+process)%count])
	}
	if process%2 == 1 {
		for i, j := 0, count-1; i < j; i, j = i+1, j-1 {
			order[i], order[j] = order[j], order[i]
		}
	}
	return order
}

func (p *PhaseResult) summarize() {
	var pooled []float64
	p.ProcessMedians = p.ProcessMedians[:0]
	for _, samples := range p.Nanoseconds {
		pooled = append(pooled, samples...)
		p.ProcessMedians = append(p.ProcessMedians, research.Summarize(samples).Median)
	}
	p.Pooled = research.Summarize(pooled)
	p.ProcessSpread = research.RelativeSpread(p.ProcessMedians)
	p.Cold = research.Summarize(p.ColdNs)
}

// addTotals appends, for one process, the per-run sum over every phase.
func (c *CandidateResult) addTotals(process int) {
	var totals []float64
	cold := 0.0
	for _, phase := range c.Phases {
		if process >= len(phase.Nanoseconds) {
			continue
		}
		samples := phase.Nanoseconds[process]
		if totals == nil {
			totals = make([]float64, len(samples))
		}
		for index := 0; index < len(samples) && index < len(totals); index++ {
			totals[index] += samples[index]
		}
		cold += phase.ColdNs[process]
	}
	c.Total.Nanoseconds = append(c.Total.Nanoseconds, totals)
	c.Total.ColdNs = append(c.Total.ColdNs, cold)
}

// aggregateCase groups the harness records of one case by candidate and phase. Candidates
// appear in catalog order whatever order the processes ran in.
func aggregateCase(definition research.Record, timed, observed []research.Record) CaseResult {
	result := CaseResult{Case: definition.Str("case"), Definition: definition}
	byName := map[string]*CandidateResult{}
	for _, name := range caseCandidates(definition) {
		result.Candidates = append(result.Candidates, CandidateResult{Candidate: name})
	}
	for index := range result.Candidates {
		result.Candidates[index].Total.Phase = "total"
		byName[result.Candidates[index].Candidate] = &result.Candidates[index]
	}

	for _, record := range timed {
		candidate := byName[record.Str("candidate")]
		if candidate == nil || record.Str("type") != "samples" {
			continue
		}
		name := record.Str("phase")
		var phase *PhaseResult
		for index := range candidate.Phases {
			if candidate.Phases[index].Phase == name {
				phase = &candidate.Phases[index]
			}
		}
		if phase == nil {
			candidate.Phases = append(candidate.Phases, PhaseResult{
				Phase: name, Operations: record.Num("operations"), Pages: record.Num("pages")})
			phase = &candidate.Phases[len(candidate.Phases)-1]
		}
		phase.Nanoseconds = append(phase.Nanoseconds, record.Floats("nanoseconds"))
		phase.ColdNs = append(phase.ColdNs, record.Num("coldNanoseconds"))
	}

	for _, record := range observed {
		candidate := byName[record.Str("candidate")]
		if candidate == nil {
			continue
		}
		switch record.Str("type") {
		case "observation":
			candidate.Observations = append(candidate.Observations, record)
		case "spans":
			candidate.Spans = append(candidate.Spans, record)
		case "peaks":
			candidate.Peaks = record
		}
	}

	for index := range result.Candidates {
		candidate := &result.Candidates[index]
		processes := 0
		for phaseIndex := range candidate.Phases {
			candidate.Phases[phaseIndex].summarize()
			processes = max(processes, len(candidate.Phases[phaseIndex].Nanoseconds))
		}
		for process := 0; process < processes; process++ {
			candidate.addTotals(process)
		}
		candidate.Total.summarize()
	}
	return result
}
