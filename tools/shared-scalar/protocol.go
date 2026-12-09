package main

import (
	"bufio"
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"sort"
	"strconv"
	"strings"
)

const observationSchema = "forge.shared-scalar.observation.v2"

// These are experiment contract bounds, not statistical confidence thresholds.
// Keep them equal to the source-bound native fixture's burst and work limits.
const atomicWriterBurst = 64
const atomicReaderBurst = 1024
const atomicWriterBatchLimit = 1000000
const atomicReaderBatchLimit = 4096

// Pointer counters distinguish an absent field from an observed zero.
type observation struct {
	Schema       string            `json:"schema"`
	Case         string            `json:"case"`
	Width        *int              `json:"width"`
	Mode         string            `json:"mode"`
	Writer       string            `json:"writer"`
	Reader       string            `json:"reader"`
	Iterations   *uint64           `json:"iterations"`
	Observations *uint64           `json:"observations"`
	Forbidden    *uint64           `json:"forbidden"`
	Outcomes     map[string]uint64 `json:"outcomes"`
	Status       string            `json:"status"`
	Coverage     *atomicCoverage   `json:"coverage,omitempty"`
	Admission    *admissionResult  `json:"admission,omitempty"`
}

type admissionResult struct {
	Accepted         *bool `json:"accepted"`
	OutputUnchanged  *bool `json:"output_unchanged"`
	StorageUnchanged *bool `json:"storage_unchanged"`
}

type atomicCoverage struct {
	WriterEntered            *bool         `json:"writer_entered"`
	ReaderEntered            *bool         `json:"reader_entered"`
	ActivePhase              *bool         `json:"active_phase"`
	WriterBatches            *uint64       `json:"writer_batches"`
	WriterOperations         *uint64       `json:"writer_operations"`
	ReaderBatches            *uint64       `json:"reader_batches"`
	ReaderOperations         *uint64       `json:"reader_operations"`
	QualifiedBatches         *uint64       `json:"qualified_batches"`
	QualifiedObservations    *uint64       `json:"qualified_observations"`
	QualifiedA               *uint64       `json:"qualified_a"`
	QualifiedB               *uint64       `json:"qualified_b"`
	QualifiedInvalid         *uint64       `json:"qualified_invalid"`
	TimedOut                 *bool         `json:"timed_out"`
	OperationBudgetExhausted *bool         `json:"operation_budget_exhausted"`
	ConstructionFailed       *bool         `json:"construction_failed"`
	Batches                  []atomicBatch `json:"batches"`
}

type atomicBatch struct {
	WriterBefore *uint64 `json:"writer_before"`
	WriterAfter  *uint64 `json:"writer_after"`
	A            *uint64 `json:"a"`
	B            *uint64 `json:"b"`
	Invalid      *uint64 `json:"invalid"`
}

func observationKey(o observation) string {
	return strings.Join([]string{o.Case, strconv.Itoa(*o.Width), o.Mode, o.Writer, o.Reader}, "/")
}

func expectedObservations(iterations int) map[string]uint64 {
	expected := map[string]uint64{}
	for _, width := range []int{8, 16, 32, 64} {
		for _, mode := range []string{"relaxed", "acqrel", "seq_cst"} {
			for _, writer := range []string{"checked", "optimized"} {
				for _, reader := range []string{"checked", "optimized"} {
					cases := []string{"sequential", "atomicity"}
					if mode != "relaxed" {
						cases = append(cases, "publication", "polling")
					}
					if width == 64 {
						cases = append(cases, "mp", "sb", "lb")
					}
					for _, name := range cases {
						o := observation{Case: name, Width: &width, Mode: mode, Writer: writer, Reader: reader}
						expected[observationKey(o)] = uint64(iterations)
					}
				}
			}
		}
		for _, reason := range []string{"permission", "extent", "identity", "order", "null"} {
			addAdmissionCases(expected, width, reason)
		}
		if width != 8 {
			addAdmissionCases(expected, width, "misaligned")
		}
	}
	for _, width := range []int{0, 1, 24, 128} {
		addAdmissionCases(expected, width, "width")
	}
	return expected
}

func addAdmissionCases(expected map[string]uint64, width int, reason string) {
	for _, operation := range []string{"load", "store"} {
		o := observation{Case: "authority-" + operation + "-" + reason, Width: &width,
			Mode: "seq_cst", Writer: "checked", Reader: "checked"}
		expected[observationKey(o)] = 1
	}
}

func validateObservations(data []byte, iterations int) (int, error) {
	if iterations < 1 || iterations > 100000 {
		return 0, fmt.Errorf("iterations outside the observation contract")
	}
	expected := expectedObservations(iterations)
	seen := map[string]bool{}
	scanner := bufio.NewScanner(bytes.NewReader(data))
	scanner.Buffer(make([]byte, 4096), 1<<20)
	for scanner.Scan() {
		if len(bytes.TrimSpace(scanner.Bytes())) == 0 {
			return 0, fmt.Errorf("empty native output line")
		}
		var o observation
		if err := strictJSON(scanner.Bytes(), &o); err != nil {
			return 0, fmt.Errorf("malformed native observation: %w", err)
		}
		if o.Schema != observationSchema {
			return 0, fmt.Errorf("incompatible native observation schema %q; require %s", o.Schema, observationSchema)
		}
		if o.Width == nil {
			return 0, fmt.Errorf("missing native scalar width")
		}
		key := observationKey(o)
		trials, known := expected[key]
		if !known || seen[key] {
			return 0, fmt.Errorf("unexpected or duplicate native case %s", key)
		}
		seen[key] = true
		if o.Iterations == nil || o.Observations == nil || o.Forbidden == nil || o.Outcomes == nil ||
			*o.Iterations != trials || *o.Forbidden != 0 || o.Status != "passed" {
			return 0, fmt.Errorf("missing, failed or incomplete observations for %s", key)
		}
		if o.Case == "atomicity" {
			if err := validateAtomicCoverage(o); err != nil {
				return 0, fmt.Errorf("%s: %w", key, err)
			}
		} else if *o.Observations != trials || o.Coverage != nil {
			return 0, fmt.Errorf("incomplete observations or unexpected concurrent coverage for %s", key)
		}
		if strings.HasPrefix(o.Case, "authority-") {
			if err := validateAdmission(o); err != nil {
				return 0, fmt.Errorf("%s: %w", key, err)
			}
		} else if o.Admission != nil {
			return 0, fmt.Errorf("unexpected admission result for %s", key)
		}
		if err := validateOutcomes(o, *o.Observations); err != nil {
			return 0, fmt.Errorf("%s: %w", key, err)
		}
	}
	if err := scanner.Err(); err != nil {
		return 0, err
	}
	if len(seen) != len(expected) {
		return 0, fmt.Errorf("incomplete native matrix: got %d, require %d", len(seen), len(expected))
	}
	return len(seen), nil
}

func validateAdmission(o observation) error {
	a := o.Admission
	if a == nil || a.Accepted == nil || a.OutputUnchanged == nil || a.StorageUnchanged == nil {
		return fmt.Errorf("missing scalar admission result or unchanged-state evidence")
	}
	if *a.Accepted || !*a.OutputUnchanged || !*a.StorageUnchanged ||
		o.Outcomes["accepted"] != 0 || o.Outcomes["rejected"] != 1 {
		return fmt.Errorf("invalid scalar access accepted or rejected operation changed output/storage")
	}
	return nil
}

func validateAtomicCoverage(o observation) error {
	c := o.Coverage
	if c == nil {
		return fmt.Errorf("missing active-phase coverage")
	}
	for _, flag := range []*bool{c.WriterEntered, c.ReaderEntered, c.ActivePhase,
		c.TimedOut, c.OperationBudgetExhausted, c.ConstructionFailed} {
		if flag == nil {
			return fmt.Errorf("missing required participation or completion field")
		}
	}
	for _, count := range []*uint64{c.WriterBatches, c.WriterOperations, c.ReaderBatches,
		c.ReaderOperations, c.QualifiedBatches, c.QualifiedObservations, c.QualifiedA,
		c.QualifiedB, c.QualifiedInvalid} {
		if count == nil {
			return fmt.Errorf("missing required operation or coverage counter")
		}
	}
	if !*c.WriterEntered || !*c.ReaderEntered || !*c.ActivePhase {
		return fmt.Errorf("incomplete writer/reader participation in the active phase")
	}
	if *c.TimedOut || *c.OperationBudgetExhausted || *c.ConstructionFailed {
		return fmt.Errorf("incomplete atomicity experiment: deadline, work budget or worker construction failure")
	}
	if *c.WriterBatches == 0 || *c.WriterBatches > atomicWriterBatchLimit ||
		*c.WriterOperations != *c.WriterBatches*atomicWriterBurst ||
		len(c.Batches) == 0 || len(c.Batches) > atomicReaderBatchLimit ||
		*c.ReaderBatches != uint64(len(c.Batches)) ||
		*c.ReaderOperations != *c.ReaderBatches*atomicReaderBurst ||
		*c.ReaderOperations != *o.Observations {
		return fmt.Errorf("inconsistent or out-of-bound completed operation counts")
	}
	var a, b, invalid, qualifiedA, qualifiedB, qualifiedInvalid, qualifiedBatches, previousAfter uint64
	for i, batch := range c.Batches {
		if batch.WriterBefore == nil || batch.WriterAfter == nil || batch.A == nil || batch.B == nil || batch.Invalid == nil {
			return fmt.Errorf("batch %d omits required progress or observation counters", i)
		}
		before, after := *batch.WriterBefore, *batch.WriterAfter
		if before == 0 || before < previousAfter || before > after || after > *c.WriterBatches {
			return fmt.Errorf("batch %d has invalid or nonmonotone active writer progress", i)
		}
		// Check each addend before summing so hostile counters cannot wrap.
		if *batch.A > atomicReaderBurst || *batch.B > atomicReaderBurst || *batch.Invalid > atomicReaderBurst ||
			*batch.A+*batch.B+*batch.Invalid != atomicReaderBurst {
			return fmt.Errorf("batch %d observations do not match the completed reader burst", i)
		}
		a += *batch.A
		b += *batch.B
		invalid += *batch.Invalid
		if after-before >= 2 {
			// One publication could describe writes completed before the first
			// snapshot. Two advances establish an entire intervening write burst.
			qualifiedBatches++
			qualifiedA += *batch.A
			qualifiedB += *batch.B
			qualifiedInvalid += *batch.Invalid
		}
		previousAfter = after
	}
	qualified := qualifiedA + qualifiedB + qualifiedInvalid
	if o.Outcomes["a"] != a || o.Outcomes["b"] != b || o.Outcomes["invalid"] != invalid ||
		*c.QualifiedBatches != qualifiedBatches || *c.QualifiedObservations != qualified ||
		*c.QualifiedA != qualifiedA || *c.QualifiedB != qualifiedB || *c.QualifiedInvalid != qualifiedInvalid {
		return fmt.Errorf("coverage counters differ from the retained batch observations")
	}
	if invalid != 0 {
		return fmt.Errorf("forbidden scalar observation, including unqualified batches")
	}
	if qualifiedBatches == 0 || qualified < *o.Iterations || qualifiedA == 0 || qualifiedB == 0 {
		return fmt.Errorf("incomplete competing-write coverage or missing active-phase pattern")
	}
	return nil
}

func validateOutcomes(o observation, trials uint64) error {
	var keys, forbidden []string
	switch o.Case {
	case "sequential":
		keys, forbidden = []string{"okay", "mismatch"}, []string{"mismatch"}
	case "atomicity":
		keys, forbidden = []string{"a", "b", "invalid"}, []string{"invalid"}
	case "publication":
		keys, forbidden = []string{"okay", "stale", "timeout"}, []string{"stale", "timeout"}
	case "polling":
		keys, forbidden = []string{"observed", "timeout"}, []string{"timeout"}
	case "mp", "sb", "lb":
		keys, forbidden = []string{"00", "01", "10", "11", "invalid"}, []string{"invalid"}
		if o.Case == "mp" && o.Mode != "relaxed" {
			forbidden = append(forbidden, "10")
		}
		if o.Case == "sb" && o.Mode == "seq_cst" {
			forbidden = append(forbidden, "00")
		}
		if o.Case == "lb" && o.Mode != "relaxed" {
			forbidden = append(forbidden, "11")
		}
	default:
		if strings.HasPrefix(o.Case, "authority-") {
			keys, forbidden = []string{"rejected", "accepted"}, []string{"accepted"}
		} else {
			return fmt.Errorf("unknown experiment family")
		}
	}
	if len(o.Outcomes) != len(keys) {
		return fmt.Errorf("wrong outcome inventory")
	}
	var total uint64
	for _, key := range keys {
		count, ok := o.Outcomes[key]
		if !ok || count > trials || total > trials-count {
			return fmt.Errorf("missing outcome or invalid count for %s", key)
		}
		total += count
	}
	if total != trials {
		return fmt.Errorf("outcomes total %d does not match trials %d", total, trials)
	}
	for _, key := range forbidden {
		if o.Outcomes[key] != 0 {
			return fmt.Errorf("forbidden or incomplete outcome %s observed %d times", key, o.Outcomes[key])
		}
	}
	return nil
}

func strictJSON(data []byte, target any) error {
	// encoding/json otherwise accepts duplicate keys, concealing contradictory
	// claims such as two different status fields in the same receipt.
	keys := json.NewDecoder(bytes.NewReader(data))
	if err := checkKeys(keys); err != nil {
		return err
	}
	if _, err := keys.Token(); err != io.EOF {
		return fmt.Errorf("trailing JSON content")
	}
	decoder := json.NewDecoder(bytes.NewReader(data))
	decoder.DisallowUnknownFields()
	return decoder.Decode(target)
}

func checkKeys(decoder *json.Decoder) error {
	token, err := decoder.Token()
	if err != nil {
		return err
	}
	if token == nil {
		return fmt.Errorf("null is not a valid evidence value")
	}
	delim, isDelim := token.(json.Delim)
	if !isDelim {
		return nil
	}
	switch delim {
	case '{':
		seen := map[string]bool{}
		for decoder.More() {
			key, err := decoder.Token()
			if err != nil {
				return err
			}
			name, ok := key.(string)
			if !ok || seen[name] {
				return fmt.Errorf("duplicate or invalid JSON key %v", key)
			}
			seen[name] = true
			if err := checkKeys(decoder); err != nil {
				return err
			}
		}
	case '[':
		for decoder.More() {
			if err := checkKeys(decoder); err != nil {
				return err
			}
		}
	default:
		return fmt.Errorf("unexpected JSON delimiter")
	}
	_, err = decoder.Token()
	return err
}

func sortedKeys[T any](items map[string]T) []string {
	keys := make([]string, 0, len(items))
	for key := range items {
		keys = append(keys, key)
	}
	sort.Strings(keys)
	return keys
}
