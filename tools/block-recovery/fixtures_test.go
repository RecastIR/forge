package main

import (
	"encoding/json"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func loadControlled(t *testing.T) fixtureManifest {
	t.Helper()
	raw, err := os.ReadFile(filepath.Join("..", "..", manifestPath))
	if err != nil {
		t.Fatal(err)
	}
	m, err := parseManifest(raw)
	if err != nil {
		t.Fatal(err)
	}
	return m
}

func TestControlledExpectations(t *testing.T) {
	m := loadControlled(t)
	for _, f := range m.Fixtures {
		t.Run(f.ID, func(t *testing.T) {
			var first Report
			for ci, c := range f.Cases {
				input := fixtureInput(m, f, c)
				report, err := Recover(input)
				if err != nil {
					t.Fatal(err)
				}
				if err := checkExpected(m, c, report); err != nil {
					t.Fatal(err)
				}
				if err := checkReportIntegrity(input, report); err != nil {
					t.Fatal(err)
				}
				if ci == 0 {
					first = report
				}
				if err := checkIdentityRelation(first, report, c.IdentityRelation); err != nil {
					t.Fatal(err)
				}
			}
		})
	}
}

func TestExpectationCheckerRejectsDroppedEdge(t *testing.T) {
	m := loadControlled(t)
	f := m.Fixtures[0]
	c := f.Cases[0]
	r, err := Recover(fixtureInput(m, f, c))
	if err != nil {
		t.Fatal(err)
	}
	r.Edges = r.Edges[1:]
	if checkExpected(m, c, r) == nil {
		t.Fatal("dropped edge accepted")
	}
}

func TestExpectationCheckerRejectsFalseQualification(t *testing.T) {
	m := loadControlled(t)
	f := m.Fixtures[0]
	c := f.Cases[0]
	r, err := Recover(fixtureInput(m, f, c))
	if err != nil {
		t.Fatal(err)
	}
	r.CPUQualification = "qualified"
	if checkExpected(m, c, r) == nil {
		t.Fatal("decoded instructions declared qualified")
	}
}

func TestIntegrityRejectsByteAndProvenanceMutation(t *testing.T) {
	m := loadControlled(t)
	f := m.Fixtures[0]
	c := f.Cases[0]
	input := fixtureInput(m, f, c)
	for _, mutate := range []func(*Report){
		func(r *Report) { r.Instructions[0].BytesHex = "90" },
		func(r *Report) { r.Instructions[0].ID = strings.Repeat("a", 64) },
		func(r *Report) { r.Instructions[0].Provenance[0].Source = "invented" },
		func(r *Report) { r.Unclaimed = append(r.Unclaimed, UnclaimedRange{StartRVA: 4096, EndRVA: 4097}) },
		func(r *Report) { r.Blocks[0].TranslationEligibility = "eligible" },
	} {
		r, err := Recover(input)
		if err != nil {
			t.Fatal(err)
		}
		mutate(&r)
		if checkReportIntegrity(input, r) == nil {
			t.Fatal("mutated historical payload accepted")
		}
	}
}

func TestManifestRejectsMissingScenarioAndUnknownField(t *testing.T) {
	m := loadControlled(t)
	m.Fixtures = m.Fixtures[:12]
	raw, _ := json.Marshal(m)
	if _, err := parseManifest(raw); err == nil {
		t.Fatal("missing specimen accepted")
	}
	raw = []byte(`{"schema":"rec1-fixtures-v1","unexpected":true}`)
	if _, err := parseManifest(raw); err == nil {
		t.Fatal("unknown contract field accepted")
	}
}

func TestIndependentReferenceChecksEncodingAndTarget(t *testing.T) {
	target := uint64(8)
	want := expectedInstruction{Offset: 0, Size: 2, Mnemonic: "jmp", Flow: "direct-jump"}
	edges := []expectedEdge{{Source: 0, Kind: "direct-jump", Target: &target, Status: "recovered"}}
	good := []byte("    1000:\teb 06                   \tjmp    0x1008\n")
	if err := checkReference(good, []byte{0xeb, 6}, 4096, want, edges); err != nil {
		t.Fatal(err)
	}
	for _, bad := range []string{strings.Replace(string(good), "0x1008", "0x1009", 1), strings.Replace(string(good), "eb 06", "eb 07", 1), string(good) + string(good)} {
		if checkReference([]byte(bad), []byte{0xeb, 6}, 4096, want, edges) == nil {
			t.Fatal("invalid independent reference accepted")
		}
	}
}

func TestRetainedBytesRejectMutationAndTraversal(t *testing.T) {
	dir := t.TempDir()
	file, err := retain(dir, "case/raw.txt", []byte("observed"))
	if err != nil {
		t.Fatal(err)
	}
	if _, err := retainedBytes(dir, file); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(dir, file.Path), []byte("changed"), 0o644); err != nil {
		t.Fatal(err)
	}
	if _, err := retainedBytes(dir, file); err == nil {
		t.Fatal("corrupt artifact accepted")
	}
	file.Path = "../outside"
	if _, err := retainedBytes(dir, file); err == nil {
		t.Fatal("path traversal accepted")
	}
}

func TestBoundedScaleAccounting(t *testing.T) {
	for _, count := range []int{16, 128} {
		r, err := measureScale(count)
		if err != nil {
			t.Fatal(err)
		}
		if r.DuplicateDecodeWork != 0 || r.Unresolved != 0 || r.Instructions != 2*count {
			t.Fatal(r)
		}
	}
}

func TestCurrentSourceInventoryBindsV2ContractAndObserver(t *testing.T) {
	root, err := filepath.Abs("../..")
	if err != nil {
		t.Fatal(err)
	}
	sources, err := currentSources(root)
	if err != nil {
		t.Fatal(err)
	}
	for _, path := range []string{manifestPath, "tools/block-recovery/indirect_expectations.go", "tools/block-recovery/indirect_verification_test.go"} {
		if sources[path] == "" {
			t.Fatalf("current producer omitted %s", path)
		}
	}
	if _, included := sources[historicalManifestPath]; included {
		t.Fatal("historical manifest replaced current consumed-input identity")
	}
}
