package main

import (
	"bytes"
	"encoding/json"
	"strings"
	"testing"
)

func TestAtomicCoverageAcceptsCompleteBoundedEvidence(t *testing.T) {
	for _, iterations := range []int{1, 10, 2000, 100000} {
		n, err := validateObservations(encodeObservations(t, goodObservations(iterations)), iterations)
		if err != nil || n != 250 {
			t.Fatalf("iterations=%d, records=%d, error=%v", iterations, n, err)
		}
	}
}

func TestAtomicCoverageRejectsFalseSuccess(t *testing.T) {
	mutations := map[string]func(*observation){
		"missing-writer-participation": func(o *observation) { o.Coverage.WriterEntered = flagValue(false) },
		"missing-reader-participation": func(o *observation) { o.Coverage.ReaderEntered = flagValue(false) },
		"missing-active-phase":         func(o *observation) { o.Coverage.ActivePhase = flagValue(false) },
		"missing-coverage":             func(o *observation) { o.Coverage = nil },
		"no-completed-writes": func(o *observation) {
			o.Coverage.WriterBatches, o.Coverage.WriterOperations = counter(0), counter(0)
		},
		"writer-operation-count": func(o *observation) { *o.Coverage.WriterOperations-- },
		"reader-operation-count": func(o *observation) { *o.Coverage.ReaderOperations-- },
		"reader-batch-count":     func(o *observation) { *o.Coverage.ReaderBatches++ },
		"observation-count":      func(o *observation) { *o.Observations-- },
		"zero-observations":      func(o *observation) { o.Observations = counter(0) },
		"missing-batches":        func(o *observation) { o.Coverage.Batches = []atomicBatch{} },
		"initialization-counted": func(o *observation) { o.Coverage.Batches[0].WriterBefore = counter(0) },
		"impossible-progress": func(o *observation) {
			o.Coverage.Batches[0].WriterAfter = counter(*o.Coverage.WriterBatches + 1)
		},
		"backward-progress": func(o *observation) {
			o.Coverage.Batches[0].WriterBefore = counter(3)
			o.Coverage.Batches[0].WriterAfter = counter(2)
		},
		"overflowing-progress": func(o *observation) { o.Coverage.WriterBatches = counter(^uint64(0)) },
		"overflowing-batch":    func(o *observation) { o.Coverage.Batches[0].A = counter(^uint64(0)) },
		"wrong-batch-load-count": func(o *observation) {
			*o.Coverage.Batches[0].A--
		},
		"derived-batch-count":       func(o *observation) { *o.Coverage.QualifiedBatches++ },
		"derived-observation-count": func(o *observation) { *o.Coverage.QualifiedObservations++ },
		"derived-pattern-count":     func(o *observation) { *o.Coverage.QualifiedA++ },
		"timed-out-but-passed":      func(o *observation) { o.Coverage.TimedOut = flagValue(true) },
		"work-bound-but-passed":     func(o *observation) { o.Coverage.OperationBudgetExhausted = flagValue(true) },
		"partial-worker-construction": func(o *observation) {
			o.Coverage.ConstructionFailed = flagValue(true)
		},
		"incomplete-status": func(o *observation) { o.Status = "incomplete" },
		"forbidden-counter": func(o *observation) { o.Forbidden = counter(1) },
		"one-publication-only": func(o *observation) {
			o.Coverage.Batches[0].WriterAfter = counter(2)
			o.Coverage.QualifiedBatches = counter(0)
			o.Coverage.QualifiedObservations = counter(0)
			o.Coverage.QualifiedA, o.Coverage.QualifiedB = counter(0), counter(0)
		},
		"only-pattern-a": func(o *observation) { onlyAtomicPattern(o, true) },
		"only-pattern-b": func(o *observation) { onlyAtomicPattern(o, false) },
		"concealed-qualified-invalid": func(o *observation) {
			*o.Coverage.Batches[0].A--
			*o.Coverage.Batches[0].Invalid++
			*o.Coverage.QualifiedA--
			*o.Coverage.QualifiedInvalid++
			o.Outcomes["a"]--
			o.Outcomes["invalid"]++
		},
		"concealed-unqualified-invalid": func(o *observation) {
			prependUnqualifiedBatch(o, atomicReaderBurst-1, 0, 1)
		},
		"second-pattern-only-outside-qualifying-phase": func(o *observation) {
			onlyAtomicPattern(o, true)
			prependUnqualifiedBatch(o, 0, atomicReaderBurst, 0)
		},
	}
	for name, mutate := range mutations {
		t.Run(name, func(t *testing.T) {
			records := goodObservations(10)
			if records[0].Case != "atomicity" {
				t.Fatal("test fixture must begin with an atomicity case")
			}
			mutate(&records[0])
			if _, err := validateObservations(encodeObservations(t, records), 10); err == nil {
				t.Fatal("incomplete or contradictory atomicity evidence accepted")
			}
		})
	}
}

func onlyAtomicPattern(o *observation, a bool) {
	c := o.Coverage
	if a {
		c.Batches[0].A, c.Batches[0].B = counter(atomicReaderBurst), counter(0)
		c.QualifiedA, c.QualifiedB = counter(atomicReaderBurst), counter(0)
		o.Outcomes["a"], o.Outcomes["b"] = atomicReaderBurst, 0
	} else {
		c.Batches[0].A, c.Batches[0].B = counter(0), counter(atomicReaderBurst)
		c.QualifiedA, c.QualifiedB = counter(0), counter(atomicReaderBurst)
		o.Outcomes["a"], o.Outcomes["b"] = 0, atomicReaderBurst
	}
}

func prependUnqualifiedBatch(o *observation, a, b, invalid uint64) {
	c := o.Coverage
	batch := atomicBatch{WriterBefore: counter(1), WriterAfter: counter(1),
		A: counter(a), B: counter(b), Invalid: counter(invalid)}
	c.Batches = append([]atomicBatch{batch}, c.Batches...)
	*c.ReaderBatches++
	*c.ReaderOperations += atomicReaderBurst
	*o.Observations += atomicReaderBurst
	o.Outcomes["a"] += a
	o.Outcomes["b"] += b
	o.Outcomes["invalid"] += invalid
}

func TestUnqualifiedSamplesRemainVisibleWithoutSupplyingCoverage(t *testing.T) {
	records := goodObservations(10)
	prependUnqualifiedBatch(&records[0], atomicReaderBurst, 0, 0)
	if _, err := validateObservations(encodeObservations(t, records), 10); err != nil {
		t.Fatalf("complete qualified evidence with retained unqualified samples rejected: %v", err)
	}
	// The summaries remain internally consistent, but now all raw observations
	// are outside a bracket with competing writer progress.
	c := records[0].Coverage
	c.Batches[1].WriterAfter = counter(1)
	c.QualifiedBatches, c.QualifiedObservations = counter(0), counter(0)
	c.QualifiedA, c.QualifiedB = counter(0), counter(0)
	if _, err := validateObservations(encodeObservations(t, records), 10); err == nil {
		t.Fatal("two observed patterns without qualifying active interval accepted")
	}
}

func TestAtomicCoverageRejectsNonmonotoneBatchTrace(t *testing.T) {
	records := goodObservations(2000)
	c := records[0].Coverage
	c.Batches[1].WriterBefore = counter(2)
	if _, err := validateObservations(encodeObservations(t, records), 2000); err == nil {
		t.Fatal("overlapping or reordered reader progress brackets accepted")
	}
}

func TestObservationRequiresEveryCoverageField(t *testing.T) {
	data := encodeObservations(t, goodObservations(10))
	for _, field := range []string{"writer_entered", "reader_entered", "active_phase", "writer_batches",
		"writer_operations", "reader_batches", "reader_operations", "qualified_batches", "qualified_observations",
		"qualified_a", "qualified_b", "qualified_invalid", "timed_out", "operation_budget_exhausted",
		"construction_failed", "batches"} {
		t.Run(field, func(t *testing.T) {
			changed := removeFirstRecordField(t, data, "coverage", field)
			if _, err := validateObservations(changed, 10); err == nil {
				t.Fatalf("missing coverage field %s accepted", field)
			}
		})
	}
	for _, field := range []string{"writer_before", "writer_after", "a", "b", "invalid"} {
		t.Run("batch-"+field, func(t *testing.T) {
			lines := bytes.Split(data, []byte{'\n'})
			var record map[string]json.RawMessage
			mustDecode(t, lines[0], &record)
			var coverage map[string]json.RawMessage
			mustDecode(t, record["coverage"], &coverage)
			var batches []map[string]json.RawMessage
			mustDecode(t, coverage["batches"], &batches)
			delete(batches[0], field)
			coverage["batches"] = mustEncode(t, batches)
			record["coverage"] = mustEncode(t, coverage)
			lines[0] = mustEncode(t, record)
			if _, err := validateObservations(bytes.Join(lines, []byte{'\n'}), 10); err == nil {
				t.Fatalf("missing batch field %s accepted", field)
			}
		})
	}
}

func removeFirstRecordField(t *testing.T, data []byte, object, field string) []byte {
	t.Helper()
	lines := bytes.Split(data, []byte{'\n'})
	var record map[string]json.RawMessage
	mustDecode(t, lines[0], &record)
	if object == "" {
		delete(record, field)
	} else {
		var nested map[string]json.RawMessage
		mustDecode(t, record[object], &nested)
		delete(nested, field)
		record[object] = mustEncode(t, nested)
	}
	lines[0] = mustEncode(t, record)
	return bytes.Join(lines, []byte{'\n'})
}

func mustDecode(t *testing.T, data []byte, target any) {
	t.Helper()
	if err := json.Unmarshal(data, target); err != nil {
		t.Fatal(err)
	}
}

func mustEncode(t *testing.T, value any) []byte {
	t.Helper()
	data, err := json.Marshal(value)
	if err != nil {
		t.Fatal(err)
	}
	return data
}

func TestAdmissionInventoryRequiresEachNegativeCase(t *testing.T) {
	records := goodObservations(10)
	count := 0
	for i, record := range records {
		if !strings.HasPrefix(record.Case, "authority-") {
			continue
		}
		count++
		t.Run(observationKey(record), func(t *testing.T) {
			without := append([]observation{}, records[:i]...)
			without = append(without, records[i+1:]...)
			if _, err := validateObservations(encodeObservations(t, without), 10); err == nil {
				t.Fatal("missing scalar admission rejection case accepted")
			}
		})
	}
	if count != 54 {
		t.Fatalf("required admission inventory changed: got %d, want 54", count)
	}
}

func TestAdmissionRejectsUnexpectedAccessAndChangedState(t *testing.T) {
	for _, family := range []string{"authority-load-null", "authority-store-misaligned", "authority-load-width", "authority-store-width"} {
		for _, field := range []string{"accepted", "output", "storage", "missing-admission", "missing-zero", "outcome"} {
			t.Run(family+"/"+field, func(t *testing.T) {
				records := goodObservations(10)
				found := false
				for i := range records {
					o := &records[i]
					if o.Case != family {
						continue
					}
					found = true
					switch field {
					case "accepted":
						o.Admission.Accepted = flagValue(true)
					case "output":
						o.Admission.OutputUnchanged = flagValue(false)
					case "storage":
						o.Admission.StorageUnchanged = flagValue(false)
					case "missing-admission":
						o.Admission = nil
					case "missing-zero":
						o.Admission.Accepted = nil
					case "outcome":
						o.Outcomes["accepted"], o.Outcomes["rejected"] = 1, 0
					}
					break
				}
				if !found {
					t.Fatalf("test admission case %s missing", family)
				}
				if _, err := validateObservations(encodeObservations(t, records), 10); err == nil {
					t.Fatal("invalid scalar admission evidence accepted")
				}
			})
		}
	}
}

func TestHistoricalObservationSchemaCannotSatisfyCurrentContract(t *testing.T) {
	data := encodeObservations(t, goodObservations(10))
	for name, input := range map[string][]byte{
		"unversioned-v1": removeFirstRecordField(t, data, "", "schema"),
		"explicit-v1":    bytes.ReplaceAll(data, []byte(observationSchema), []byte("forge.shared-scalar.observation.v1")),
	} {
		t.Run(name, func(t *testing.T) {
			if _, err := validateObservations(input, 10); err == nil || !strings.Contains(err.Error(), "schema") {
				t.Fatalf("historical schema was not independently rejected: %v", err)
			}
		})
	}
	output := t.TempDir()
	e := evidence{Schema: "forge.shared-scalar.v1", Result: "CAPTURED", Revision: strings.Repeat("a", 40),
		Root: "/source", Output: "/capture", GoVersion: "go1.27.4", Iterations: 10, TimeoutSecs: 60,
		Sources: []fileRecord{}, Tools: []toolRecord{}, Commands: []commandRecord{}, Artifacts: []fileRecord{}}
	writeTestFile(t, output, "evidence.json", string(mustEncode(t, e)))
	if _, err := validate(t.TempDir(), output); err == nil || !strings.Contains(err.Error(), "incompatible capture metadata") {
		t.Fatalf("historical capture schema was not rejected before source applicability: %v", err)
	}
}

func TestUnsupportedZeroWidthCannotBeInferredFromOmittedField(t *testing.T) {
	records := goodObservations(10)
	for i := range records {
		if records[i].Case == "authority-load-width" && *records[i].Width == 0 {
			records[0], records[i] = records[i], records[0]
			break
		}
	}
	if records[0].Case != "authority-load-width" || *records[0].Width != 0 {
		t.Fatal("missing explicit zero-width admission case")
	}
	data := removeFirstRecordField(t, encodeObservations(t, records), "", "width")
	if _, err := validateObservations(data, 10); err == nil || !strings.Contains(err.Error(), "missing native scalar width") {
		t.Fatalf("omitted width was not rejected independently: %v", err)
	}
}
