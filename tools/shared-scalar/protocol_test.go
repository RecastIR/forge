package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func counter(n uint64) *uint64   { return &n }
func flagValue(value bool) *bool { return &value }

func goodAtomicCoverage(iterations uint64) *atomicCoverage {
	count := (iterations + atomicReaderBurst - 1) / atomicReaderBurst
	c := &atomicCoverage{
		WriterEntered: flagValue(true), ReaderEntered: flagValue(true), ActivePhase: flagValue(true),
		WriterBatches: counter(1 + 2*count), WriterOperations: counter((1 + 2*count) * atomicWriterBurst),
		ReaderBatches: counter(count), ReaderOperations: counter(count * atomicReaderBurst),
		QualifiedBatches: counter(count), QualifiedObservations: counter(count * atomicReaderBurst),
		QualifiedA: counter(count * atomicReaderBurst / 2), QualifiedB: counter(count * atomicReaderBurst / 2),
		QualifiedInvalid: counter(0), TimedOut: flagValue(false), OperationBudgetExhausted: flagValue(false),
		ConstructionFailed: flagValue(false),
	}
	for i := uint64(0); i < count; i++ {
		c.Batches = append(c.Batches, atomicBatch{WriterBefore: counter(1 + 2*i), WriterAfter: counter(3 + 2*i),
			A: counter(atomicReaderBurst / 2), B: counter(atomicReaderBurst / 2), Invalid: counter(0)})
	}
	return c
}

func goodObservations(iterations int) []observation {
	var records []observation
	for _, key := range sortedKeys(expectedObservations(iterations)) {
		parts := strings.Split(key, "/")
		var width int
		fmt.Sscan(parts[1], &width)
		n := expectedObservations(iterations)[key]
		o := observation{Schema: observationSchema, Case: parts[0], Width: &width, Mode: parts[2], Writer: parts[3], Reader: parts[4],
			Iterations: counter(n), Observations: counter(n), Forbidden: counter(0), Status: "passed"}
		switch o.Case {
		case "atomicity":
			o.Coverage = goodAtomicCoverage(n)
			o.Observations = counter(*o.Coverage.ReaderOperations)
			o.Outcomes = map[string]uint64{"a": *o.Coverage.QualifiedA, "b": *o.Coverage.QualifiedB, "invalid": 0}
		case "sequential":
			o.Outcomes = map[string]uint64{"okay": n, "mismatch": 0}
		case "publication":
			o.Outcomes = map[string]uint64{"okay": n, "stale": 0, "timeout": 0}
		case "polling":
			o.Outcomes = map[string]uint64{"observed": n, "timeout": 0}
		default:
			if strings.HasPrefix(o.Case, "authority-") {
				o.Outcomes = map[string]uint64{"rejected": n, "accepted": 0}
				o.Admission = &admissionResult{Accepted: flagValue(false), OutputUnchanged: flagValue(true), StorageUnchanged: flagValue(true)}
			} else {
				o.Outcomes = map[string]uint64{"00": 0, "01": n, "10": 0, "11": 0, "invalid": 0}
			}
		}
		records = append(records, o)
	}
	return records
}

func encodeObservations(t *testing.T, records []observation) []byte {
	t.Helper()
	var out bytes.Buffer
	for _, record := range records {
		if err := json.NewEncoder(&out).Encode(record); err != nil {
			t.Fatal(err)
		}
	}
	return out.Bytes()
}

func TestNativeObservationInventory(t *testing.T) {
	data := encodeObservations(t, goodObservations(10))
	n, err := validateObservations(data, 10)
	if err != nil || n != 250 {
		t.Fatalf("complete matrix: n=%d error=%v", n, err)
	}
	for _, key := range []string{"atomicity/8/relaxed/checked/optimized", "publication/16/acqrel/optimized/checked",
		"polling/32/seq_cst/optimized/optimized", "lb/64/relaxed/checked/checked",
		"authority-load-null/64/seq_cst/checked/checked", "authority-store-misaligned/16/seq_cst/checked/checked",
		"authority-load-width/0/seq_cst/checked/checked", "authority-store-width/128/seq_cst/checked/checked"} {
		if _, ok := expectedObservations(10)[key]; !ok {
			t.Fatalf("required coverage missing: %s", key)
		}
	}
}

func TestNativeReceiptRejectsIncompleteAndFailedEvidence(t *testing.T) {
	mutations := map[string]func([]observation) []observation{
		"empty":                 func(r []observation) []observation { return nil },
		"missing-case":          func(r []observation) []observation { return r[1:] },
		"duplicate-case":        func(r []observation) []observation { return append(r, r[0]) },
		"wrong-mode":            func(r []observation) []observation { r[0].Mode = "unordered"; return r },
		"skipped":               func(r []observation) []observation { r[0].Status = "not run"; return r },
		"missing-zero":          func(r []observation) []observation { r[0].Forbidden = nil; return r },
		"wrong-iteration-count": func(r []observation) []observation { r[0].Iterations = counter(9); return r },
		"missing-observation":   func(r []observation) []observation { r[0].Observations = counter(9); return r },
		"negative-control-accepted": func(r []observation) []observation {
			for i := range r {
				if strings.HasPrefix(r[i].Case, "authority-") {
					r[i].Outcomes["accepted"] = 1
					r[i].Outcomes["rejected"]--
					break
				}
			}
			return r
		},
		"forbidden-counter":    func(r []observation) []observation { r[0].Forbidden = counter(1); return r },
		"unrecognized-outcome": func(r []observation) []observation { r[0].Outcomes["unknown"] = 0; return r },
		"overflowing-total":    func(r []observation) []observation { r[0].Outcomes["a"] = ^uint64(0); return r },
	}
	for name, mutate := range mutations {
		t.Run(name, func(t *testing.T) {
			if _, err := validateObservations(encodeObservations(t, mutate(goodObservations(10))), 10); err == nil {
				t.Fatal("invalid evidence accepted")
			}
		})
	}
}

func TestPermittedAndForbiddenLitmusOutcomes(t *testing.T) {
	cases := []struct {
		family, mode, outcome string
		permit                bool
	}{
		{"mp", "relaxed", "10", true}, {"mp", "acqrel", "10", false}, {"mp", "seq_cst", "10", false},
		{"sb", "relaxed", "00", true}, {"sb", "acqrel", "00", true}, {"sb", "seq_cst", "00", false},
		{"lb", "relaxed", "11", true}, {"lb", "acqrel", "11", false}, {"lb", "seq_cst", "11", false},
	}
	for _, item := range cases {
		t.Run(item.family+"/"+item.mode, func(t *testing.T) {
			o := observation{Case: item.family, Mode: item.mode, Outcomes: map[string]uint64{"00": 0, "01": 0, "10": 0, "11": 0, "invalid": 0}}
			o.Outcomes[item.outcome] = 10
			err := validateOutcomes(o, 10)
			if (err == nil) != item.permit {
				t.Fatalf("permitted=%v error=%v", item.permit, err)
			}
		})
	}
}

func TestStrictJSONRejectsAmbiguity(t *testing.T) {
	for _, input := range []string{`{"case":"a","case":"b"}`, `{"case":"a","extra":0}`, `{"forbidden":null}`,
		`{"outcomes":{"a":0,"a":1}}`, `{"outcomes":{"a":null}}`, `{} {}`, `{"iterations":1.5}`, `{"iterations":-1}`} {
		var result observation
		if err := strictJSON([]byte(input), &result); err == nil {
			t.Fatalf("malformed input accepted: %s", input)
		}
	}
}

func TestHelperIRRequiresActualVolatileAtomicWidthsOrdersAndAlignment(t *testing.T) {
	var good strings.Builder
	for _, width := range []int{8, 16, 32, 64} {
		for _, order := range []string{"monotonic", "acquire", "seq_cst"} {
			fmt.Fprintf(&good, "%%x = load atomic volatile i%d, ptr %%p %s, align %d\n", width, order, width/8)
		}
		for _, order := range []string{"monotonic", "release", "seq_cst"} {
			fmt.Fprintf(&good, "store atomic volatile i%d 1, ptr %%p %s, align %d\n", width, order, width/8)
		}
	}
	path := filepath.Join(t.TempDir(), "helpers.ll")
	if err := os.WriteFile(path, []byte(good.String()), 0644); err != nil {
		t.Fatal(err)
	}
	if err := validateHelperIR(path); err != nil {
		t.Fatal(err)
	}
	for name, bad := range map[string]string{
		"ordinary":    strings.ReplaceAll(good.String(), "atomic volatile", "volatile"),
		"nonvolatile": strings.ReplaceAll(good.String(), "atomic volatile", "atomic"),
		"weakened":    strings.ReplaceAll(good.String(), "seq_cst", "monotonic"),
		"alignment":   strings.ReplaceAll(good.String(), "align 8", "align 1"),
	} {
		t.Run(name, func(t *testing.T) {
			if err := os.WriteFile(path, []byte(bad), 0644); err != nil {
				t.Fatal(err)
			}
			if err := validateHelperIR(path); err == nil {
				t.Fatal("invalid helper IR accepted")
			}
		})
	}
}
