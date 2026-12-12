package ctestadmission

import (
	"errors"
	"os"
	"strings"
	"testing"

	"github.com/RecastIR/forge/tools/internal/ctestreport"
)

// From process_evidence_fixtures.add_stream, using Python's producer digests.
const managedObservation = `<testcase name="guest_process_managed" time="1.2"><system-out>process record ["selected", "managed", ["test_memory_event_qualification"]]
process record ["passed", "test_memory_event_qualification", {"subtests": 88, "batches": 29, "calls": 281, "products": 58, "occurrences": 206, "sha256": "0251e37cf5b0aaede5f380d3920a732d9855669dcd98767953e6183ffb26f011"}]
process record ["complete", "managed", "9bb8b1d159b04a7448805626cae85788ad578e3bb188d14b53537a3c691f43ca", {"start_ns": 2000000001, "end_ns": 3000000001, "run": "synthetic", "preset": "dev", "command": "af85c1886c32424aad2cbdf4a5586d5fff24bb5ccdb2f442d6885461638e164a", "artifact": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}]
</system-out></testcase>`

func readProcessMethods(t *testing.T) processInventory {
	t.Helper()
	raw, err := os.ReadFile("../../../tests/integration/process-inventory.json")
	if err != nil {
		t.Fatal(err)
	}
	inventory, err := loadProcesses(raw)
	if err != nil {
		t.Fatal(err)
	}
	return inventory
}

func readManaged(t *testing.T, inventory processInventory, data string) (observed, error) {
	t.Helper()
	report, p := ctestreport.Parse([]byte("<testsuite>" + data + "</testsuite>"))
	if p != nil {
		t.Fatal(p)
	}
	return observe(report.At(0), "managed", inventory)
}

func TestProducerDigests(t *testing.T) {
	inventory := readProcessMethods(t)
	if inventory["process"].digest != "0048871b6861c5eb1b6e612d68d0b38ce985b1ca3c218a6421428d86ecf0f28f" ||
		inventory["managed"].digest != "9bb8b1d159b04a7448805626cae85788ad578e3bb188d14b53537a3c691f43ca" {
		t.Fatal("terminal digest differs from process_inventory.digest")
	}
	cmd := []string{"/usr/bin/🐋/ø/<>&\x7f\u2028", "\"foo\"\n\t\u0001", "e\u0301", "é", "%"}
	if got, err := producerDigest(cmd); err != nil || got != "f10eb54617af5a4b3791c6d3659b0a3317979e6f97bbf2c2849d3ef1f8e5c78c" {
		t.Fatalf("command digest %q: %v", got, err)
	}
}

func TestProcessObservations(t *testing.T) {
	inventory := readProcessMethods(t)
	for _, edit := range [][2]string{
		{"1.2", "1.2"}, {"1.2", "65"}, {"1.2", "０.９９"}, {"1.2", " 1_0.0 "},
		{"\nprocess", "\u2028process"}, {"</testcase>", "<system-err/></testcase>"},
		{"2000000001, \"end_ns\": 3000000001", "18446744073709551617, \"end_ns\": 18446744074709551617"},
	} {
		r, err := readManaged(t, inventory, strings.Replace(managedObservation, edit[0], edit[1], 1))
		if err != nil || r.End.since(&r.Start) != 1 || r.Run != "synthetic" {
			t.Errorf("valid edit %q: %v", edit, err)
		}
	}
	for _, edit := range [][2]string{
		{"1.2", "65.00001"}, {"1.2", "0.989999"}, {"1.2", "Infinity"}, {"1.2", "NaN"}, {"1.2", "0x1p0"},
		{"\n</system-out>", "</system-out>"}, {"</testcase>", "<system-err/><system-err/></testcase>"},
		{"</testcase>", "<system-out/></testcase>"}, {"selected", "select"}, {"test_memory_event_qualification", "unexpected"},
		{"passed", "skipped"}, {"88,", "88.0,"}, {"88,", "true,"}, {"88,", "null,"}, {"88,", "89,"},
		{"0251e", "0251E"}, {"9bb8b", "9bb8a"}, {"complete", "partial"},
		{"2000000001", "false"}, {"2000000001", "2000000001.0"}, {"2000000001", "2000000001e0"},
		{"2000000001", "0"}, {"2000000001", "3000000001"}, {"2000000001", "null"},
		{`"run"`, `"run":"same","\u0072un"`}, {`"run"`, `"extra": 1, "run"`},
		{`"synthetic"`, `""`}, {`"synthetic"`, `12`}, {`"dev"`, `"other"`}, {`"dev"`, `null`},
		{"af85c", "af85C"}, {"aaaaaaa", "aaaaaa"}, {"aaaaaaa", "zzzzzzz"},
		{"\n</system-out>", "\nprocess record []\n</system-out>"},
	} {
		changed := strings.Replace(managedObservation, edit[0], edit[1], 1)
		if _, err := readManaged(t, inventory, changed); err == nil {
			t.Errorf("accepted edit %q", edit)
		}
	}
}

func TestProcessRecordLimit(t *testing.T) {
	inventory := readProcessMethods(t)
	line, _, _ := strings.Cut(managedObservation, "\n")
	_, raw, _ := strings.Cut(line, "process record ")
	for _, delta := range []int{-1, 0, 1} {
		padded := raw + strings.Repeat(" ", maxRecordBytes+delta-len(raw))
		_, err := readManaged(t, inventory, strings.Replace(managedObservation, raw, padded, 1))
		if (delta <= 0 && err != nil) || (delta > 0 && !errors.Is(err, errLimit)) {
			t.Errorf("record size %d: %v", len(padded), err)
		}
	}
}

func TestProcessTiming(t *testing.T) {
	rows := []observed{{seconds: 95}, {seconds: 65}}
	for i := range rows {
		rows[i].Run, rows[i].Preset = "same", "dev"
	}
	rows[0].Start.value.SetInt64(1)
	rows[0].End.value.SetInt64(2_000_000_001)
	rows[1].Start.value.SetInt64(3_000_000_001)
	rows[1].End.value.SetInt64(4_000_000_001)
	want := "- guest_process process 95.000s (target 75s, review), managed 65.000s (target 50s, review), combined 160.000s (target 125s, review), observed owner span 4.000s, inter-group gap 1.000s, fixture unreporteds. Forced cleanup excluded."
	if !coherent(rows, false) || summary(rows, "") != want {
		t.Fatal(summary(rows, ""))
	}
	rows[1].Start.value.SetInt64(2_000_000_001)
	if !coherent(rows, false) {
		t.Error("adjacent intervals")
	}
	rows[1].Start.value.SetInt64(2_000_000_000)
	if coherent(rows, false) {
		t.Error("accepted overlapping intervals")
	}
	rows[1].Start.value.SetInt64(3_000_000_001)
	rows[1].Run = "wrong"
	if coherent(rows, false) || coherent(rows[:1], true) {
		t.Error("accepted mismatched run or preset")
	}
	rows[0].Preset = "release"
	if !coherent(rows[:1], true) || !strings.Contains(summary(rows[:1], "0.125"), "target 45s, review") {
		t.Error("incorrect Release applicability or target")
	}
}
