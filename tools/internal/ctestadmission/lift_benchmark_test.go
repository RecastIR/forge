package ctestadmission

import (
	"github.com/RecastIR/forge/tools/internal/ctestreport"
	"os"
	"testing"
)

func BenchmarkLift(b *testing.B) {
	path := os.Getenv("FORGE_JUNIT_BENCH_REPORT")
	if path == "" {
		b.Skip("set FORGE_JUNIT_BENCH_REPORT to an authenticated input")
	}
	data, err := os.ReadFile(path)
	if err != nil {
		b.Fatal(err)
	}
	cases, p := ctestreport.Parse(data)
	if p != nil {
		b.Fatal(p)
	}
	selection := Selection{Groups: []string{"lift_general", "lift_cyclic_state", "lift_writable_code"}}
	const root = "../../.."
	outputs := map[string]string{}
	for _, t := range cases.Cases() {
		if text, ok := t.First(ctestreport.Stdout); ok {
			name, _ := t.Attribute("name")
			outputs[name] = text
		}
	}
	if _, present := outputs[selection.Groups[0]]; !present {
		return
	}

	b.ReportAllocs()
	for b.Loop() {
		inventory, err := selection.loadInventory(root, false)
		if err != nil {
			b.Fatal(err)
		}
		for _, name := range selection.Groups {
			if err := validateLift(name, inventory[name], outputs[name]); err != nil {
				b.Fatal(err)
			}
		}
	}
}
