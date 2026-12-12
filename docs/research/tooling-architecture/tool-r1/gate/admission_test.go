package main

import (
	"encoding/json/v2"
	"os"
	"path/filepath"
	"testing"
)

func TestBudgets(t *testing.T) {
	a := observed{terminal{Start: 1, End: 2, Run: "a", Preset: "dev"}, 95}
	b := observed{terminal{Start: 2, End: 3, Run: "a", Preset: "dev"}, 65}
	if !coherent([]observed{a, b}, false) {
		t.Fatal("touching intervals at budget rejected")
	}
	b.seconds += 0.001
	if coherent([]observed{a, b}, false) {
		t.Fatal("cumulative overflow")
	}
	b.seconds = 65
	b.Start = 1
	if coherent([]observed{a, b}, false) {
		t.Fatal("overlap")
	}
	b.Start = 2
	b.Run = "b"
	if coherent([]observed{a, b}, false) {
		t.Fatal("mixed producers")
	}
}

func BenchmarkAdmission(b *testing.B) {
	path := os.Getenv("R1_REPORT")
	if path == "" {
		b.Skip("authenticated report required")
	}
	data, err := os.ReadFile(path)
	if err != nil {
		b.Fatal(err)
	}
	var d definition
	s, err := policySelections()
	if err != nil || json.Unmarshal(contractBytes, &d) != nil {
		b.Fatal("contract")
	}
	preset := os.Getenv("R1_PRESET")
	root, run := os.Getenv("C"), os.Getenv("FORGE_TEST_RUN_ID")
	inventory := filepath.Join(filepath.Dir(path), "inventory.json")
	facts := func() []testcase {
		cases, p := scanReport(data, true)
		if p != nil {
			b.Fatal(p)
		}
		return cases
	}
	policy := func(rows []testcase) {
		v := evaluate(rows, root, preset, inventory, run, d, s)
		if v.status != 0 {
			b.Fatal(v)
		}
	}
	base := facts()
	policy(base)
	b.Run("policy", func(b *testing.B) {
		for b.Loop() {
			policy(base)
		}
	})
	b.Run("complete", func(b *testing.B) {
		for b.Loop() {
			policy(facts())
		}
	})
}
