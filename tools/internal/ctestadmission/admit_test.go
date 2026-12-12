package ctestadmission

import (
	"encoding/json/v2"
	"github.com/RecastIR/forge/tools/internal/ctestreport"
	"os"
	"strconv"
	"testing"
)

// The driver first requires exact comparison with the independent Python CLI.
func BenchmarkAdmission(b *testing.B) {
	path := os.Getenv("FORGE_JUNIT_BENCH_REPORT")
	if path == "" {
		b.Skip("requires an authenticated admission case")
	}
	b.Chdir("../../..")
	req := Request{Report: path, Inventory: os.Getenv("FORGE_INVENTORY"), RunID: os.Getenv("FORGE_TEST_RUN_ID"), Preset: os.Getenv("FORGE_PRESET")}
	expected, err := strconv.Atoi(os.Getenv("FORGE_EXPECTED_STATUS"))
	if err != nil {
		b.Fatal(err)
	}
	var selection Selection
	data, err := os.ReadFile("tools/ctest-junit/selections.json")
	if err != nil {
		b.Fatal(err)
	}
	if err = json.Unmarshal(data, &selection); err != nil {
		b.Fatal(err)
	}
	raw, err := os.ReadFile(path)
	if err != nil {
		b.Fatal(err)
	}
	parse := func() *ctestreport.Report {
		r, p := ctestreport.ParseAdmission(raw)
		if p != nil {
			b.Fatal(p)
		}
		return r
	}
	report := parse()
	for _, step := range []struct {
		name string
		run  func() int
	}{
		{"Parse", func() int { parse(); return expected }},
		{"Policy", func() int { return selection.evaluate(req, report, nil).Status }},
		{"Complete", func() int { return selection.Admit(req).Status }},
	} {
		b.Run(step.name, func(b *testing.B) {
			b.ReportAllocs()
			for b.Loop() {
				if got := step.run(); got != expected {
					b.Fatal(got)
				}
			}
		})
	}
}
