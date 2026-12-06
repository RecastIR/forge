// Command region-cache orchestrates the MEM.1b.1 resolver and region-cache measurements.
//
// It builds the existing C++ research harness, refuses to time a build whose correctness
// suite fails, collects cache statistics from a separate instrumented build, times every case
// in independent processes and writes one machine-readable result file. It is research
// tooling: it is not part of any default build or CI job.
package main

import (
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"time"

	"github.com/RecastIR/forge/tools/internal/research"
)

type options struct {
	root        string
	buildDir    string
	out         string
	disassembly string
	processes   int
	samples     int
	cases       string
	cooldown    time.Duration
	allowDirty  bool
	skipBuild   bool
}

func parseOptions() options {
	var o options
	flag.StringVar(&o.root, "root", ".", "Forge repository root")
	flag.StringVar(&o.buildDir, "build-dir", "build/tmp/region-cache-release", "disposable runtime-only Release build directory")
	flag.StringVar(&o.out, "out", "docs/research/region-cache-measurements.json", "result file")
	flag.StringVar(&o.disassembly, "disassembly", "docs/research/region-cache-disassembly.txt", "inspected disassembly file")
	flag.IntVar(&o.processes, "processes", 5, "independent timing processes per case")
	flag.IntVar(&o.samples, "samples", 9, "timed samples per candidate in each process")
	flag.StringVar(&o.cases, "cases", "", "comma-separated case subset (default: every case)")
	flag.DurationVar(&o.cooldown, "cooldown", 2*time.Second, "pause between timing processes")
	flag.BoolVar(&o.allowDirty, "allow-dirty", false, "measure a tree with uncommitted changes")
	flag.BoolVar(&o.skipBuild, "skip-build", false, "reuse the existing build directory")
	flag.Parse()
	return o
}

// The harness has three last-run negative controls, and each must be detected.
const negativeControls = 3

func run(name string, args ...string) error {
	command := exec.Command(name, args...)
	command.Stdout = os.Stderr
	command.Stderr = os.Stderr
	return command.Run()
}

// build configures the documented runtime-only Release path with LTO disabled, as the
// existing runtime benchmark does, and builds both research targets.
func build(o options) error {
	if err := run("cmake", "-S", o.root, "-B", o.buildDir, "-DFORGE_RUNTIME_ONLY=ON",
		"-DCMAKE_BUILD_TYPE=Release", "-DCMAKE_INTERPROCEDURAL_OPTIMIZATION=OFF"); err != nil {
		return fmt.Errorf("configure: %w", err)
	}
	return run("cmake", "--build", o.buildDir, "--target", "region_cache_bench", "region_cache_stats")
}

type CaseResult struct {
	Case         string            `json:"case"`
	Definition   research.Record   `json:"definition"`
	SetupNs      []float64         `json:"setupNsPerProcess"`
	Candidates   []CandidateResult `json:"candidates"`
	MutationCost []MutationResult  `json:"mutationCost,omitempty"`
}

type CandidateResult struct {
	Candidate string `json:"candidate"`
	// NsPerAccess[p] holds process p's samples in sample order.
	NsPerAccess     [][]float64      `json:"nsPerAccess"`
	OrderPositions  [][]float64      `json:"orderPositions"`
	WarmupNs        []float64        `json:"warmupNsPerAccess"`
	ProcessMedians  []float64        `json:"processMedians"`
	Pooled          research.Summary `json:"pooled"`
	ProcessSpread   float64          `json:"processSpread"`
	RelativeToProd  *float64         `json:"medianRelativeToProduction,omitempty"`
	RelativeToCheck *float64         `json:"medianRelativeToSortedChecked,omitempty"`
}

type MutationResult struct {
	Candidate  string           `json:"candidate"`
	NsPerEvent [][]float64      `json:"nsPerMutationPerProcess"`
	Pooled     research.Summary `json:"pooled"`
}

type Result struct {
	Schema        string                         `json:"schema"`
	Generated     string                         `json:"generated"`
	Configuration map[string]any                 `json:"configuration"`
	Identity      research.Identity              `json:"identity"`
	Verification  []research.VerificationSummary `json:"verification"`
	Stats         []research.Record              `json:"stats"`
	Cases         []CaseResult                   `json:"cases"`
	CodeSize      []Function                     `json:"codeSize"`
	Assertions    []Assertion                    `json:"disassemblyAssertions"`
	Limitations   []string                       `json:"limitations"`
}

func selectCases(o options, definitions []research.Record) ([]research.Record, error) {
	if o.cases == "" {
		return definitions, nil
	}
	byName := map[string]research.Record{}
	for _, definition := range definitions {
		byName[definition.Str("case")] = definition
	}
	var selected []research.Record
	for _, name := range strings.Split(o.cases, ",") {
		definition, ok := byName[name]
		if !ok {
			return nil, fmt.Errorf("unknown case %q", name)
		}
		selected = append(selected, definition)
	}
	return selected, nil
}

// timeCases runs each case in o.processes independent processes. Case order reverses in
// odd rounds, and the harness rotates candidate order inside each process.
func timeCases(o options, binary string, cases []research.Record) (map[string][]research.Record, error) {
	records := map[string][]research.Record{}
	for process := 0; process < o.processes; process++ {
		order := append([]research.Record(nil), cases...)
		if process%2 == 1 {
			for i, j := 0, len(order)-1; i < j; i, j = i+1, j-1 {
				order[i], order[j] = order[j], order[i]
			}
		}
		for _, definition := range order {
			name := definition.Str("case")
			fmt.Fprintf(os.Stderr, "timing %s process %d\n", name, process)
			lines, err := research.RunHarness(binary, "--time", name, "--process", fmt.Sprint(process),
				"--samples", fmt.Sprint(o.samples))
			if err != nil {
				return nil, err
			}
			records[name] = append(records[name], lines...)
			time.Sleep(o.cooldown)
		}
	}
	return records, nil
}

func aggregateCase(definition research.Record, records []research.Record, processes int) CaseResult {
	result := CaseResult{Case: definition.Str("case"), Definition: definition}
	candidates := map[string]*CandidateResult{}
	mutations := map[string]*MutationResult{}
	var order, mutationOrder []string
	for _, record := range records {
		switch record.Str("type") {
		case "case":
			result.SetupNs = append(result.SetupNs, record.Num("setupNs"))
		case "samples":
			name := record.Str("candidate")
			if candidates[name] == nil {
				candidates[name] = &CandidateResult{Candidate: name}
				order = append(order, name)
			}
			c := candidates[name]
			samples := record.Floats("nsPerAccess")
			c.NsPerAccess = append(c.NsPerAccess, samples)
			c.OrderPositions = append(c.OrderPositions, record.Floats("orderPositions"))
			c.WarmupNs = append(c.WarmupNs, record.Num("warmupNsPerAccess"))
			c.ProcessMedians = append(c.ProcessMedians, research.Summarize(samples).Median)
		case "mutation-cost":
			name := record.Str("candidate")
			if mutations[name] == nil {
				mutations[name] = &MutationResult{Candidate: name}
				mutationOrder = append(mutationOrder, name)
			}
			mutations[name].NsPerEvent = append(mutations[name].NsPerEvent, record.Floats("samples"))
		}
	}
	for _, name := range order {
		c := candidates[name]
		var pooled []float64
		for _, samples := range c.NsPerAccess {
			pooled = append(pooled, samples...)
		}
		c.Pooled = research.Summarize(pooled)
		c.ProcessSpread = research.RelativeSpread(c.ProcessMedians)
		result.Candidates = append(result.Candidates, *c)
	}
	relativeTo := func(reference string) map[string]float64 {
		ratios := map[string]float64{}
		if base, ok := candidates[reference]; ok && base.Pooled.Median > 0 {
			for _, name := range order {
				ratios[name] = candidates[name].Pooled.Median / base.Pooled.Median
			}
		}
		return ratios
	}
	production, checked := relativeTo("production"), relativeTo("sorted-checked")
	for i := range result.Candidates {
		name := result.Candidates[i].Candidate
		if value, ok := production[name]; ok {
			result.Candidates[i].RelativeToProd = &value
		}
		if value, ok := checked[name]; ok {
			result.Candidates[i].RelativeToCheck = &value
		}
	}
	for _, name := range mutationOrder {
		m := mutations[name]
		var pooled []float64
		for _, samples := range m.NsPerEvent {
			pooled = append(pooled, samples...)
		}
		m.Pooled = research.Summarize(pooled)
		result.MutationCost = append(result.MutationCost, *m)
	}
	return result
}

func writeDisassembly(path string, functions []Function, revision string) error {
	var text strings.Builder
	fmt.Fprintf(&text, "# MEM.1b.1 inspected disassembly (region_cache_bench, timing build)\n")
	fmt.Fprintf(&text, "# Forge revision %s. Generated by tools/region-cache.\n\n", revision)
	for _, function := range functions {
		fmt.Fprintf(&text, "<%s>: %d instructions, %d bytes, calls %v\n%s\n",
			function.Name, function.Instructions, function.Bytes, function.Calls, function.text)
	}
	return os.WriteFile(path, []byte(text.String()), 0o644)
}

func measure(o options) error {
	root, err := filepath.Abs(o.root)
	if err != nil {
		return err
	}
	o.root = root
	if !filepath.IsAbs(o.buildDir) {
		o.buildDir = filepath.Join(root, o.buildDir)
	}
	status := research.CommandOutput("git", "-C", root, "status", "--porcelain")
	if status != "" && !o.allowDirty {
		return errors.New("the working tree has uncommitted changes; commit them or pass -allow-dirty")
	}
	if !o.skipBuild {
		if err := build(o); err != nil {
			return err
		}
	}
	timing := filepath.Join(o.buildDir, "tests", "region_cache_bench")
	stats := filepath.Join(o.buildDir, "tests", "region_cache_stats")
	objdump := filepath.Join(root, "build", "tools", "llvm-23.1.5", "bin", "llvm-objdump")
	identity, err := research.CollectIdentity(root, o.buildDir, objdump, map[string]string{
		"region_cache_bench": timing, "region_cache_stats": stats})
	if err != nil {
		return err
	}

	// Correctness first. Any failed comparison or missed negative control stops the run.
	var verification []research.VerificationSummary
	for _, binary := range []struct{ name, path string }{{"timing", timing}, {"stats", stats}} {
		summary, err := research.Verify(binary.name, binary.path, negativeControls)
		verification = append(verification, summary)
		if err != nil {
			return err
		}
	}

	definitions, err := research.RunHarness(timing, "--list-cases")
	if err != nil {
		return err
	}
	var caseDefinitions []research.Record
	for _, record := range definitions {
		if record.Str("type") == "case-definition" {
			caseDefinitions = append(caseDefinitions, record)
		}
	}
	cases, err := selectCases(o, caseDefinitions)
	if err != nil {
		return err
	}

	var statistics []research.Record
	for _, definition := range cases {
		lines, err := research.RunHarness(stats, "--stats", definition.Str("case"))
		if err != nil {
			return err
		}
		for _, line := range lines {
			if line.Str("type") == "stats" {
				statistics = append(statistics, line)
			}
		}
	}

	timed, err := timeCases(o, timing, cases)
	if err != nil {
		return err
	}
	after := research.HostConditions()
	identity.After = &after

	functions, err := disassemble(objdump, timing)
	if err != nil {
		return err
	}
	assertions := assertSurvival(functions)
	for _, assertion := range assertions {
		if !assertion.Passed {
			return fmt.Errorf("disassembly assertion failed: %s: %s", assertion.Function, assertion.Check)
		}
	}
	if err := writeDisassembly(filepath.Join(root, o.disassembly), functions, identity.Revision); err != nil {
		return err
	}

	result := Result{
		Schema:    "forge.mem1b1.region-cache/1",
		Generated: time.Now().UTC().Format(time.RFC3339),
		Configuration: map[string]any{
			"processes": o.processes, "samples": o.samples, "cooldown": o.cooldown.String(),
			"buildDirectory": o.buildDir, "candidateOrder": "rotated per sample, reversed in odd processes",
			"caseOrder": "reversed in odd processes", "qos": "QOS_CLASS_USER_INTERACTIVE requested",
		},
		Identity:     identity,
		Verification: verification,
		Stats:        statistics,
		CodeSize:     functions,
		Assertions:   assertions,
		Limitations: []string{
			"Synthetic layouts: region counts do not establish how many allocations or page runs real applications create.",
			"Research candidates omit production's lock, thread and invocation validation and two-level lookup; the sorted ladder measures those components separately.",
			"The legacy generated image resolver (forge_image_address) is not measured.",
			"Native C++ compiled by the host compiler stands in for generated code; call shapes match, instruction selection may differ.",
		},
	}
	for _, definition := range cases {
		result.Cases = append(result.Cases, aggregateCase(definition, timed[definition.Str("case")], o.processes))
	}
	encoded, err := json.MarshalIndent(result, "", " ")
	if err != nil {
		return err
	}
	return os.WriteFile(filepath.Join(root, o.out), append(encoded, '\n'), 0o644)
}

func main() {
	if err := measure(parseOptions()); err != nil {
		fmt.Fprintln(os.Stderr, "region-cache:", err)
		os.Exit(1)
	}
}
