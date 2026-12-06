// Command backing-storage orchestrates the MEM.1b.2 backing-storage measurements.
//
// It builds the C++ research harness, refuses to measure a build whose conformance suite
// fails, records resources and host reclamation behavior, times every case in independent
// processes and writes one machine-readable result file. It is research tooling: it is not
// part of any default build or CI job.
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
	root       string
	buildDir   string
	out        string
	processes  int
	samples    int
	cases      string
	cooldown   time.Duration
	allowDirty bool
	skipBuild  bool
}

func parseOptions() options {
	var o options
	flag.StringVar(&o.root, "root", ".", "Forge repository root")
	flag.StringVar(&o.buildDir, "build-dir", "build/tmp/backing-storage-release", "disposable runtime-only Release build directory, relative to the root")
	flag.StringVar(&o.out, "out", "docs/research/backing-storage-measurements.json", "result file, relative to the root")
	flag.IntVar(&o.processes, "processes", 5, "independent timing processes per case and candidate")
	flag.IntVar(&o.samples, "samples", 9, "timed samples in each process, after one cold run")
	flag.StringVar(&o.cases, "cases", "", "comma-separated case subset (default: every case)")
	flag.DurationVar(&o.cooldown, "cooldown", time.Second, "pause between timing processes")
	flag.BoolVar(&o.allowDirty, "allow-dirty", false, "measure a tree with uncommitted changes")
	flag.BoolVar(&o.skipBuild, "skip-build", false, "reuse the existing build directory")
	flag.Parse()
	return o
}

// The harness has five negative controls, and each must be detected.
const negativeControls = 5

const target = "backing_storage_bench"

var reclaimModes = []string{"retain", "madv-free", "madv-free-reusable", "madv-dontneed"}

var reclaimScenarios = []string{"full", "interior"}

func run(name string, args ...string) error {
	command := exec.Command(name, args...)
	command.Stdout = os.Stderr
	command.Stderr = os.Stderr
	return command.Run()
}

// build configures the documented runtime-only Release path with LTO disabled, as the
// MEM.1b.1 measurements did, and builds the research target.
func build(root, buildDir string) error {
	if err := run("cmake", "-S", root, "-B", buildDir, "-DFORGE_RUNTIME_ONLY=ON",
		"-DCMAKE_BUILD_TYPE=Release", "-DCMAKE_INTERPROCEDURAL_OPTIMIZATION=OFF"); err != nil {
		return fmt.Errorf("configure: %w", err)
	}
	return run("cmake", "--build", buildDir, "--target", target)
}

type Result struct {
	Schema        string                       `json:"schema"`
	Generated     string                       `json:"generated"`
	Configuration map[string]any               `json:"configuration"`
	Identity      research.Identity            `json:"identity"`
	Harness       research.Record              `json:"harness"`
	Verification  research.VerificationSummary `json:"verification"`
	Candidates    []research.Record            `json:"candidates"`
	Cases         []CaseResult                 `json:"cases"`
	Reclamation   []research.Record            `json:"reclamation"`
	Limitations   []string                     `json:"limitations"`
}

func selectCases(subset string, definitions []research.Record) ([]research.Record, error) {
	if subset == "" {
		return definitions, nil
	}
	byName := map[string]research.Record{}
	for _, definition := range definitions {
		byName[definition.Str("case")] = definition
	}
	var selected []research.Record
	for _, name := range strings.Split(subset, ",") {
		definition, ok := byName[name]
		if !ok {
			return nil, fmt.Errorf("unknown case %q", name)
		}
		selected = append(selected, definition)
	}
	return selected, nil
}

// observeCases runs every case once per candidate, each in a fresh process, and returns the
// records keyed by case.
func observeCases(binary string, cases []research.Record) (map[string][]research.Record, error) {
	records := map[string][]research.Record{}
	for _, definition := range cases {
		name := definition.Str("case")
		for _, candidate := range caseCandidates(definition) {
			fmt.Fprintf(os.Stderr, "observing %s %s\n", name, candidate)
			lines, err := research.RunHarness(binary, "--observe", name, "--candidate", candidate)
			if err != nil {
				return nil, err
			}
			records[name] = append(records[name], lines...)
		}
	}
	return records, nil
}

func observeReclamation(binary string) ([]research.Record, error) {
	var records []research.Record
	for _, mode := range reclaimModes {
		for _, scenario := range reclaimScenarios {
			fmt.Fprintf(os.Stderr, "reclamation %s %s\n", mode, scenario)
			lines, err := research.RunHarness(binary, "--reclaim", mode, "--scenario", scenario)
			if err != nil {
				return nil, err
			}
			for _, line := range lines {
				if line.Str("type") == "reclaim" {
					records = append(records, line)
				}
			}
		}
	}
	return records, nil
}

// timeCases runs one process per case, candidate and round, so that no allocator or VM state
// carries from one candidate into another. processOrder decides the order inside a round.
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
			for _, candidate := range processOrder(caseCandidates(definition), process) {
				fmt.Fprintf(os.Stderr, "timing %s %s process %d\n", name, candidate, process)
				lines, err := research.RunHarness(binary, "--time", name, "--candidate", candidate,
					"--process", fmt.Sprint(process), "--samples", fmt.Sprint(o.samples))
				if err != nil {
					return nil, err
				}
				records[name] = append(records[name], lines...)
				time.Sleep(o.cooldown)
			}
		}
	}
	return records, nil
}

func measure(o options) error {
	root, err := filepath.Abs(o.root)
	if err != nil {
		return err
	}
	buildDir := filepath.Join(root, o.buildDir)
	status := research.CommandOutput("git", "-C", root, "status", "--porcelain")
	if status != "" && !o.allowDirty {
		return errors.New("the working tree has uncommitted changes; commit them or pass -allow-dirty")
	}
	if !o.skipBuild {
		if err := build(root, buildDir); err != nil {
			return err
		}
	}
	binary := filepath.Join(buildDir, "tests", target)
	identity, err := research.CollectIdentity(root, buildDir, "", map[string]string{target: binary})
	if err != nil {
		return err
	}

	// Correctness first. Any failed comparison or missed negative control stops the run.
	verification, err := research.Verify(target, binary, negativeControls)
	if err != nil {
		return err
	}

	listed, err := research.RunHarness(binary, "--list-cases")
	if err != nil {
		return err
	}
	var harness research.Record
	var caseDefinitions, candidates []research.Record
	for _, record := range listed {
		switch record.Str("type") {
		case "build":
			harness = record
		case "case-definition":
			caseDefinitions = append(caseDefinitions, record)
		case "candidate-definition":
			candidates = append(candidates, record)
		}
	}
	cases, err := selectCases(o.cases, caseDefinitions)
	if err != nil {
		return err
	}

	observed, err := observeCases(binary, cases)
	if err != nil {
		return err
	}
	reclamation, err := observeReclamation(binary)
	if err != nil {
		return err
	}
	timed, err := timeCases(o, binary, cases)
	if err != nil {
		return err
	}
	after := research.HostConditions()
	identity.After = &after

	result := Result{
		Schema:    "forge.mem1b2.backing-storage/1",
		Generated: time.Now().UTC().Format(time.RFC3339),
		Configuration: map[string]any{
			"processes": o.processes, "samples": o.samples, "cooldown": o.cooldown.String(),
			"buildDirectory":  filepath.ToSlash(o.buildDir),
			"candidateOrder":  "one candidate per process; order rotated by round and reversed in odd rounds",
			"caseOrder":       "reversed in odd rounds",
			"coldRun":         "the first run of each process is reported separately and is not a sample",
			"qos":             "QOS_CLASS_USER_INTERACTIVE requested",
			"timedUnit":       "nanoseconds for all operations of one phase in one run",
			"observationRuns": "one fresh process per case and candidate",
		},
		Identity:     identity,
		Harness:      harness,
		Verification: verification,
		Candidates:   candidates,
		Reclamation:  reclamation,
		Limitations: []string{
			"Synthetic workloads: sizes and commit patterns do not establish what real applications reserve or commit.",
			"Research stores are single-threaded and omit locking, leases and concurrent retirement.",
			"Resident size and physical footprint are whole-task values that include the harness, its metadata and allocator caches.",
			"Host reclamation was observed without memory pressure on one macOS build; it is an observation, not a contract.",
			"The arena candidate has one configuration (1 MiB arenas, first fit).",
			"Native C++ compiled by the host compiler stands in for generated code.",
		},
	}
	for _, definition := range cases {
		name := definition.Str("case")
		result.Cases = append(result.Cases, aggregateCase(definition, timed[name], observed[name]))
	}
	encoded, err := json.MarshalIndent(result, "", " ")
	if err != nil {
		return err
	}
	return os.WriteFile(filepath.Join(root, o.out), append(encoded, '\n'), 0o644)
}

func main() {
	if err := measure(parseOptions()); err != nil {
		fmt.Fprintln(os.Stderr, "backing-storage:", err)
		os.Exit(1)
	}
}
