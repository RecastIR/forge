// Package research holds the parts of Forge's measurement orchestration that every MEM.1b
// experiment shares: running a C++ harness and parsing its JSON lines, the correctness gate,
// run identity and host conditions, and sample statistics.
package research

import (
	"bufio"
	"bytes"
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"strings"
)

// Record is one JSON line emitted by the C++ harness.
type Record map[string]any

func (r Record) Str(key string) string {
	value, _ := r[key].(string)
	return value
}

func (r Record) Num(key string) float64 {
	value, _ := r[key].(float64)
	return value
}

func (r Record) Floats(key string) []float64 {
	raw, _ := r[key].([]any)
	values := make([]float64, 0, len(raw))
	for _, item := range raw {
		if value, ok := item.(float64); ok {
			values = append(values, value)
		}
	}
	return values
}

// RunHarness executes the binary and parses every stdout line. A nonzero exit is an error
// that carries the harness's stderr.
func RunHarness(binary string, args ...string) ([]Record, error) {
	command := exec.Command(binary, args...)
	var stdout, stderr bytes.Buffer
	command.Stdout = &stdout
	command.Stderr = &stderr
	runErr := command.Run()
	var records []Record
	scanner := bufio.NewScanner(&stdout)
	scanner.Buffer(make([]byte, 1<<20), 1<<24)
	for scanner.Scan() {
		line := strings.TrimSpace(scanner.Text())
		if line == "" {
			continue
		}
		var record Record
		if err := json.Unmarshal([]byte(line), &record); err != nil {
			return nil, fmt.Errorf("%s %v: malformed output line %q: %w", binary, args, line, err)
		}
		records = append(records, record)
	}
	if err := scanner.Err(); err != nil {
		return nil, err
	}
	if runErr != nil {
		return records, fmt.Errorf("%s %v failed: %w\n%s", binary, args, runErr, stderr.String())
	}
	if stderr.Len() > 0 {
		fmt.Fprintf(os.Stderr, "%s %v stderr:\n%s", binary, args, stderr.String())
	}
	return records, nil
}

// VerificationSummary counts results per record type for one binary's --verify run.
type VerificationSummary struct {
	Binary   string         `json:"binary"`
	Passed   bool           `json:"passed"`
	Results  map[string]int `json:"results"`
	Failures []Record       `json:"failures"`
	Records  []Record       `json:"records"`
}

// Verify runs the binary's --verify mode. It requires at least one comparison, no failed
// record and exactly the expected number of detected negative controls. A record whose result
// is "not run" or "not constructible" states a limit and is not a failure.
func Verify(name, binary string, negativeControls int) (VerificationSummary, error) {
	records, err := RunHarness(binary, "--verify")
	summary := VerificationSummary{Binary: name, Results: map[string]int{}, Records: records}
	if err != nil {
		return summary, err
	}
	for _, record := range records {
		kind := record.Str("type")
		if kind == "build" {
			continue
		}
		result := record.Str("result")
		summary.Results[kind+":"+result]++
		if result != "passed" && result != "detected" && result != "not run" &&
			result != "not constructible" {
			summary.Failures = append(summary.Failures, record)
		}
	}
	comparisons := summary.Results["verify:passed"]
	summary.Passed = len(summary.Failures) == 0 && comparisons > 0 &&
		summary.Results["negative-control:detected"] == negativeControls
	if !summary.Passed {
		return summary, fmt.Errorf("%s verification failed: %v", name, summary.Results)
	}
	return summary, nil
}
