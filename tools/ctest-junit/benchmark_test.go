package main

import (
	"os"
	"testing"
)

// The benchmark driver verifies complete CLI and projection outcomes against
// Python first. Keep allocation and warm in-process samples separate from I/O.
func BenchmarkPolicy(b *testing.B) {
	path := os.Getenv("FORGE_JUNIT_BENCH_REPORT")
	if path == "" {
		b.Skip("set FORGE_JUNIT_BENCH_REPORT to an authenticated input")
	}
	raw, err := os.ReadFile(path)
	if err != nil {
		b.Fatal(err)
	}
	required := nativeRequired
	if os.Getenv("FORGE_JUNIT_SUITE") == "release" {
		required = releaseRequired
	}
	scan := func() []testcase {
		cases, p := scanReport(raw, true)
		if p != nil {
			b.Fatal(p)
		}
		return cases
	}
	const root = "../.."
	cases := scan()
	expected := checkPolicy(cases, required, root)
	check := func(cases []testcase) {
		p := checkPolicy(cases, required, root)
		if (p == nil) != (expected == nil) || p != nil && *p != *expected {
			b.Fatal(p)
		}
	}
	phases := []struct {
		name      string
		operation func()
	}{
		{"Facts", func() { scan() }},
		{"Policy", func() { check(cases) }},
		{"Complete", func() { check(scan()) }},
		{"Evidence", func() {
			if _, p := projectEvidence(scan(), root); p != nil {
				b.Fatal(p)
			}
		}},
		{"Filter", func() { filter(required) }},
	}
	for _, phase := range phases {
		b.Run(phase.name, func(b *testing.B) {
			b.ReportAllocs()
			for b.Loop() {
				phase.operation()
			}
		})
	}
	outputs := map[string]string{}
	for _, t := range cases {
		if t.SystemOut != nil {
			outputs[t.Attributes["name"]] = *t.SystemOut
		}
	}
	if _, present := outputs[liftGroups[0]]; !present {
		return
	}
	b.Run("Lift", func(b *testing.B) {
		b.ReportAllocs()
		for b.Loop() {
			inventory, err := loadInventory(root)
			if err != nil {
				b.Fatal(err)
			}
			for _, name := range liftGroups {
				if err := validateLift(name, inventory[name], outputs[name]); err != nil {
					b.Fatal(err)
				}
			}
		}
	})
}
