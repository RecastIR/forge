package main

import (
	"encoding/json"
	"os"
	"os/exec"
	"path/filepath"
	"reflect"
	"strings"
	"testing"
)

func TestOriginalV1HistoryRemainsValidWithoutProducerExecution(t *testing.T) {
	repository, err := filepath.Abs("../..")
	if err != nil {
		t.Fatal(err)
	}
	history := t.TempDir()
	if output, err := exec.Command("git", "init", "-q", history).CombinedOutput(); err != nil {
		t.Fatalf("initialize offline history: %v %s", err, output)
	}
	// The retained incremental bundle explicitly requires the original baseline.
	// Borrow existing local baseline objects rather than cloning a repository.
	objects, err := exec.Command("git", "-C", repository, "rev-parse", "--git-path", "objects").Output()
	if err != nil {
		t.Fatal(err)
	}
	objectPath := strings.TrimSpace(string(objects))
	if !filepath.IsAbs(objectPath) {
		objectPath = filepath.Join(repository, objectPath)
	}
	if err := os.WriteFile(filepath.Join(history, ".git/objects/info/alternates"), []byte(objectPath+"\n"), 0o644); err != nil {
		t.Fatal(err)
	}
	if output, err := exec.Command("git", "-C", history, "bundle", "unbundle", filepath.Join(repository, "docs/research/block-recovery/producer.bundle")).CombinedOutput(); err != nil {
		t.Fatalf("offline history import: %v %s", err, output)
	}
	evidence := filepath.Join(repository, "docs/research/block-recovery/evidence/linux-amd64")
	if err := verify(history, evidence, false); err != nil {
		t.Fatalf("original v1 evidence no longer validates: %v", err)
	}
	if err := verify(history, evidence, true); err == nil || !strings.Contains(err.Error(), "superseded historical capture") {
		t.Fatalf("v1 current reuse must explicitly reject: %v", err)
	}
	// No checkout, compilation, native probe or old producer execution occurs.
}

func TestV2PreservesOriginalFixtureObservations(t *testing.T) {
	current := loadControlled(t)
	raw, err := os.ReadFile(filepath.Join("../..", historicalManifestPath))
	if err != nil {
		t.Fatal(err)
	}
	old, err := parseManifest(raw)
	if err != nil {
		t.Fatal(err)
	}
	if !reflect.DeepEqual(old.Fixtures, current.Fixtures[:len(old.Fixtures)]) {
		t.Fatal("accepted original scenarios were changed instead of retained")
	}
}

func TestRehashedIndirectEvidenceMutationsReject(t *testing.T) {
	root, out, original := syntheticIntegrityFixture(t)
	if err := verify(root, out, false); err != nil {
		t.Fatalf("independent control fixture failed: %v", err)
	}
	serialized, err := json.Marshal(original)
	if err != nil {
		t.Fatal(err)
	}
	controls := []struct{ name, id, phase string }{
		{"removed-candidate", "R06b", "partial-inventory"},
		{"removed-provenance", "R06c", "merged-provenance"},
		{"wrong-origin-association", "R06b", "partial-inventory"},
		{"removed-unknown-remainder", "R06a", "empty-inventory"},
		{"fabricated-completeness", "R06f", "unestablished-exhaustiveness"},
		{"wrong-destination-classification", "R06d", "outside-candidate"},
		{"stale-inventory", "R06g", "added-candidate"},
		{"wrong-origin-instruction-id", "R06b", "partial-inventory"},
		{"removed-claim-provenance", "R06f", "unestablished-exhaustiveness"},
		{"removed-failure-provenance", "R06e", "unavailable-candidate"},
	}
	for _, control := range controls {
		t.Run(control.name, func(t *testing.T) {
			var changed receipt
			if err := json.Unmarshal(serialized, &changed); err != nil {
				t.Fatal(err)
			}
			index := -1
			for i, record := range changed.Cases {
				if record.Fixture == control.id && record.Case == control.phase {
					index = i
					break
				}
			}
			if index < 0 {
				t.Fatal("negative control case missing")
			}
			artifact := changed.Cases[index].Report
			path := filepath.Join(out, artifact.Path)
			originalBytes, err := os.ReadFile(path)
			if err != nil {
				t.Fatal(err)
			}
			t.Cleanup(func() {
				if err := os.WriteFile(path, originalBytes, 0o644); err != nil {
					t.Error(err)
				}
			})
			var report Report
			if err := json.Unmarshal(originalBytes, &report); err != nil {
				t.Fatal(err)
			}
			switch control.name {
			case "removed-candidate":
				for i, edge := range report.Edges {
					if edge.Kind == "indirect-candidate" {
						report.Edges = append(report.Edges[:i], report.Edges[i+1:]...)
						break
					}
				}
			case "removed-provenance":
				for i := range report.Edges {
					if report.Edges[i].Kind == "indirect-candidate" {
						removed := report.Edges[i].CandidateProvenance[1].ID
						report.Edges[i].CandidateProvenance = report.Edges[i].CandidateProvenance[:1]
						for j := range report.Instructions {
							var retained []Entry
							for _, entry := range report.Instructions[j].Provenance {
								if entry.Source != removed {
									retained = append(retained, entry)
								}
							}
							report.Instructions[j].Provenance = retained
						}
						report.RepeatedRequests--
						break
					}
				}
			case "wrong-origin-association":
				for i := range report.Edges {
					if report.Edges[i].Kind == "indirect-candidate" {
						report.Edges[i].SourceRVA = 4098
						break
					}
				}
			case "removed-unknown-remainder", "fabricated-completeness":
				for i, edge := range report.Edges {
					if edge.Kind == "indirect-jump" && edge.TargetRVA == nil {
						report.Edges = append(report.Edges[:i], report.Edges[i+1:]...)
						break
					}
				}
				report.IndirectInventories[0].UnknownRemainder = false
				if control.name == "fabricated-completeness" {
					report.IndirectInventories[0].Completeness = "established"
				}
				report.Coverage = "closed-static"
				report.TranslationEligibility = "not-established"
				report.UnresolvedDestinations = 0
			case "wrong-destination-classification":
				for i := range report.Edges {
					if report.Edges[i].Kind == "indirect-candidate" {
						report.Edges[i].TargetStatus = "recovered"
						report.UnresolvedDestinations--
						break
					}
				}
			case "stale-inventory":
				for _, record := range changed.Cases {
					if record.Fixture == "R06g" && record.Case == "initial-inventory" {
						raw, err := os.ReadFile(filepath.Join(out, record.Report.Path))
						if err != nil {
							t.Fatal(err)
						}
						if err := json.Unmarshal(raw, &report); err != nil {
							t.Fatal(err)
						}
						break
					}
				}
			case "wrong-origin-instruction-id":
				report.IndirectInventories[0].SourceInstructionID = report.Instructions[1].ID
			case "removed-claim-provenance":
				report.IndirectInventories[0].ClaimProvenance = nil
			case "removed-failure-provenance":
				report.Failures[0].Provenance = nil
			}
			raw, err := json.Marshal(report)
			if err != nil {
				t.Fatal(err)
			}
			changed.Cases[index].Report, err = retain(out, artifact.Path, raw)
			if err != nil {
				t.Fatal(err)
			}
			if err := writeJSON(filepath.Join(out, "receipt.json"), changed); err != nil {
				t.Fatal(err)
			}
			if err := verify(root, out, false); err == nil {
				t.Fatal("contradictory rehashed recovery evidence accepted")
			}
		})
	}
}

func TestV2CandidateEvidenceRequiresExplicitAssociationAndProvenance(t *testing.T) {
	raw, err := os.ReadFile(filepath.Join("../..", manifestPath))
	if err != nil {
		t.Fatal(err)
	}
	if _, err := parseManifest(raw); err != nil {
		t.Fatalf("explicit source offset zero must remain valid: %v", err)
	}
	for _, name := range []string{"missing-source", "missing-target", "missing-provenance", "empty-provenance", "incomplete-provenance"} {
		t.Run(name, func(t *testing.T) {
			var document map[string]any
			if err := json.Unmarshal(raw, &document); err != nil {
				t.Fatal(err)
			}
			found := false
			for _, item := range document["fixtures"].([]any) {
				fixture := item.(map[string]any)
				if fixture["id"] != "R06b" {
					continue
				}
				found = true
				group := fixture["cases"].([]any)[0].(map[string]any)["indirect_evidence"].([]any)[0].(map[string]any)
				candidate := group["candidates"].([]any)[0].(map[string]any)
				switch name {
				case "missing-source":
					delete(group, "source")
				case "missing-target":
					delete(candidate, "target")
				case "missing-provenance":
					delete(candidate, "provenance")
				case "empty-provenance":
					candidate["provenance"] = []any{}
				case "incomplete-provenance":
					delete(candidate["provenance"].([]any)[0].(map[string]any), "id")
				}
			}
			if !found {
				t.Fatal("R06b fixture missing")
			}
			modified, err := json.Marshal(document)
			if err != nil {
				t.Fatal(err)
			}
			if _, err := parseManifest(modified); err == nil {
				t.Fatal("incomplete serialized candidate evidence accepted")
			}
		})
	}
}
