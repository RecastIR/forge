package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"reflect"
	"strings"
	"testing"
)

func indirectOrigin(id string) EvidenceOrigin {
	return EvidenceOrigin{ID: id, Kind: "fixture-annotation", Source: "hand-authored assertion " + id}
}

func indirectInput(t *testing.T, encoded string, targets ...uint64) Input {
	t.Helper()
	input := engineInput(t, encoded, 0)
	group := IndirectEvidence{SourceRVA: 0x1000}
	for index, target := range targets {
		group.Candidates = append(group.Candidates, IndirectCandidate{
			TargetRVA: 0x1000 + target, Provenance: []EvidenceOrigin{indirectOrigin(fmt.Sprint(index))},
		})
	}
	input.IndirectEvidence = []IndirectEvidence{group}
	return input
}

func candidateAt(t *testing.T, report Report, source, target uint64) Edge {
	t.Helper()
	var result Edge
	count := 0
	for _, edge := range report.Edges {
		if edge.SourceRVA == source && edge.Kind == "indirect-candidate" && edge.TargetRVA != nil && *edge.TargetRVA == target {
			result, count = edge, count+1
		}
	}
	if count != 1 {
		t.Fatalf("candidate %#x -> %#x appears %d times", source, target, count)
	}
	return result
}

func requireUnknownRemainder(t *testing.T, report Report, sources ...uint64) {
	t.Helper()
	if report.Coverage != "open" || report.CPUQualification != "not-established" || report.ExecutionEligibility != "not-established" {
		t.Fatal("candidate decoding became control-flow closure or semantic qualification")
	}
	for _, source := range sources {
		unknownEdges := 0
		for _, edge := range report.Edges {
			if edge.SourceRVA == source && (edge.Kind == "indirect-jump" || edge.Kind == "indirect-call") {
				if edge.TargetRVA != nil || edge.TargetStatus != "unresolved" || len(edge.CandidateProvenance) != 0 {
					t.Fatalf("unknown remainder became a candidate: %+v", edge)
				}
				unknownEdges++
			}
		}
		if unknownEdges != 1 {
			t.Fatalf("source %#x lost its independent unknown edge", source)
		}
		inventories := 0
		for _, inventory := range report.IndirectInventories {
			if inventory.SourceRVA == source {
				inventories++
				if inventory.Completeness != "unestablished" || !inventory.UnknownRemainder {
					t.Fatalf("inventory claimed completeness: %+v", inventory)
				}
			}
		}
		if inventories != 1 {
			t.Fatalf("source %#x lost its supplied inventory", source)
		}
	}
}

func TestIndirectExplicitEmptyInventoryPreservesUnknownAndLegacyReportShape(t *testing.T) {
	input := engineInput(t, "ffe0", 0)
	legacy := engineRecover(t, input)
	encoded, err := json.Marshal(legacy)
	if err != nil {
		t.Fatal(err)
	}
	if bytes.Contains(encoded, []byte("indirect_inventories")) || bytes.Contains(encoded, []byte("candidate_provenance")) {
		t.Fatal("absent candidate knowledge changed the historical report shape")
	}
	input.IndirectEvidence = []IndirectEvidence{{SourceRVA: 0x1000}}
	report := engineRecover(t, input)
	requireUnknownRemainder(t, report, 0x1000)
	if len(report.Instructions) != 1 || len(report.Edges) != 1 || report.DecodeAttempts != 1 || report.UnresolvedDestinations != 1 {
		t.Fatalf("an empty inventory invented targets or erased unknown work: %+v", report)
	}
	if legacy.SourceKey != report.SourceKey || legacy.Instructions[0].ID != report.Instructions[0].ID ||
		legacy.RecoveryKey == report.RecoveryKey || EvidenceApplicable(legacy, input) {
		t.Fatal("explicit inventory knowledge failed to invalidate recovery evidence independently of source identity")
	}
	if report.IndirectInventories[0].SourceInstructionID != report.Instructions[0].ID {
		t.Fatal("inventory is not associated with the recovered indirect instruction")
	}
}

func TestIndirectCandidatesRemainIndependentOfAnEntirelyUnknownSecondSource(t *testing.T) {
	input := indirectInput(t, "ffe0ffe0c390c3", 4, 5)
	input.Entries = append(input.Entries, Entry{0x1002, "fixture-entry", "second indirect root"})
	input.IndirectEvidence = append(input.IndirectEvidence, IndirectEvidence{SourceRVA: 0x1002})
	report := engineRecover(t, input)
	requireUnknownRemainder(t, report, 0x1000, 0x1002)
	if len(report.Instructions) != 5 || len(report.Edges) != 7 || len(report.Blocks) != 4 || report.UnresolvedDestinations != 2 {
		t.Fatalf("known and unknown source inventories were conflated: %+v", report)
	}
	for index, target := range []uint64{0x1004, 0x1005} {
		edge := candidateAt(t, report, 0x1000, target)
		if edge.TargetStatus != "recovered" || !reflect.DeepEqual(edge.CandidateProvenance, []EvidenceOrigin{indirectOrigin(fmt.Sprint(index))}) {
			t.Fatalf("candidate lost independent status or evidence: %+v", edge)
		}
	}
	for _, edge := range report.Edges {
		if edge.SourceRVA == 0x1002 && edge.Kind == "indirect-candidate" {
			t.Fatal("candidate leaked into a different originating instruction")
		}
	}
}

func TestIndirectSameDestinationRetainsEachOriginatingInstruction(t *testing.T) {
	input := indirectInput(t, "ffe0ffe0c3", 4)
	input.Entries = append(input.Entries, Entry{0x1002, "fixture-entry", "second indirect root"})
	second := indirectOrigin("other-source")
	input.IndirectEvidence = append(input.IndirectEvidence, IndirectEvidence{
		SourceRVA: 0x1002, Candidates: []IndirectCandidate{{TargetRVA: 0x1004, Provenance: []EvidenceOrigin{second}}},
	})
	report := engineRecover(t, input)
	requireUnknownRemainder(t, report, 0x1000, 0x1002)
	if len(report.Instructions) != 3 || report.DecodeAttempts != 3 || report.RepeatedRequests != 1 || len(report.Edges) != 5 {
		t.Fatalf("shared indirect candidate was duplicated or dropped: %+v", report)
	}
	if !reflect.DeepEqual(candidateAt(t, report, 0x1000, 0x1004).CandidateProvenance, []EvidenceOrigin{indirectOrigin("0")}) ||
		!reflect.DeepEqual(candidateAt(t, report, 0x1002, 0x1004).CandidateProvenance, []EvidenceOrigin{second}) {
		t.Fatal("evidence union crossed source-to-target associations")
	}
	expected := []Entry{
		{0x1000, "indirect-candidate:fixture-annotation", "0"},
		{0x1002, "indirect-candidate:fixture-annotation", "other-source"},
	}
	if !reflect.DeepEqual(report.Instructions[2].Provenance, expected) {
		t.Fatalf("shared instruction lost its exact external discovery sources: %+v", report.Instructions[2])
	}
	input.IndirectEvidence[0], input.IndirectEvidence[1] = input.IndirectEvidence[1], input.IndirectEvidence[0]
	input.Entries[0], input.Entries[1] = input.Entries[1], input.Entries[0]
	reordered := engineRecover(t, input)
	before, _ := json.Marshal(report)
	after, _ := json.Marshal(reordered)
	if !bytes.Equal(before, after) || !EvidenceApplicable(report, input) {
		t.Fatal("source or entry ordering changed the recovered candidate associations")
	}
}

func TestIndirectCandidateUnionIsCanonicalAndDoesNotBorrowCallerSlices(t *testing.T) {
	input := indirectInput(t, "ffe0ccccc3", 4)
	first, second := indirectOrigin("0"), indirectOrigin("second")
	input.IndirectEvidence[0].Candidates[0].Provenance = []EvidenceOrigin{second, first, second}
	input.IndirectEvidence[0].Candidates = append(input.IndirectEvidence[0].Candidates,
		IndirectCandidate{TargetRVA: 0x1004, Provenance: []EvidenceOrigin{first}})
	before, _ := json.Marshal(input)
	report := engineRecover(t, input)
	after, _ := json.Marshal(input)
	if !bytes.Equal(before, after) {
		t.Fatal("recovery mutated caller-owned candidate evidence")
	}
	requireUnknownRemainder(t, report, 0x1000)
	if report.DecodeAttempts != 2 || report.RepeatedRequests != 1 || len(report.Edges) != 3 {
		t.Fatal("duplicate assertions changed graph work or decoded an instruction twice")
	}
	if !reflect.DeepEqual(candidateAt(t, report, 0x1000, 0x1004).CandidateProvenance, []EvidenceOrigin{first, second}) {
		t.Fatal("independent evidence was dropped or exact duplicates were retained")
	}
	input.IndirectEvidence[0].Candidates = []IndirectCandidate{{0x1004, []EvidenceOrigin{first, second}}}
	canonical := engineRecover(t, input)
	left, _ := json.Marshal(report)
	right, _ := json.Marshal(canonical)
	if !bytes.Equal(left, right) || !EvidenceApplicable(report, input) {
		t.Fatal("equivalent ordering or duplicate assertions changed evidence identity")
	}
	input.IndirectEvidence[0].Candidates[0].Provenance[0].Source = "caller mutation after return"
	if candidateAt(t, report, 0x1000, 0x1004).CandidateProvenance[0].Source != first.Source {
		t.Fatal("report retained a mutable borrow of input evidence")
	}
}

func TestIndirectCandidatesKeepOutsideAndUnavailableClassifications(t *testing.T) {
	input := indirectInput(t, "ffe0ccccc30f", 4, 5, 0x1000)
	report := engineRecover(t, input)
	requireUnknownRemainder(t, report, 0x1000)
	for _, expected := range []struct {
		target uint64
		status string
	}{{0x1004, "recovered"}, {0x1005, "decode-unavailable"}, {0x2000, "outside-region"}} {
		if edge := candidateAt(t, report, 0x1000, expected.target); edge.TargetStatus != expected.status {
			t.Fatalf("candidate classification erased another candidate's failure: %+v", edge)
		}
	}
	if report.DecodeAttempts != 3 || len(report.Instructions) != 2 || len(report.Failures) != 1 ||
		report.LocalValidity != "partial" || report.TranslationEligibility != "blocked-incomplete" || report.UnresolvedDestinations != 3 {
		t.Fatalf("partial inventory was admitted as recovered: %+v", report)
	}
	if !reflect.DeepEqual(report.Failures[0].Provenance, []Entry{{0x1000, "indirect-candidate:fixture-annotation", "1"}}) {
		t.Fatal("unavailable candidate lost its external evidence or invented a decoded origin")
	}
}

func TestIndirectOverlappingCandidatesRetainConflictsAndUnknownRemainder(t *testing.T) {
	report := engineRecover(t, indirectInput(t, "ffe0ccccb890909090c3", 4, 5))
	requireUnknownRemainder(t, report, 0x1000)
	if len(report.Instructions) != 7 || report.DecodeAttempts != 7 || len(report.Conflicts) != 4 ||
		report.LocalValidity != "ambiguous" || report.TranslationEligibility != "blocked-ambiguous" {
		t.Fatalf("candidate overlap was hidden or resolved by input order: %+v", report)
	}
	for _, target := range []uint64{0x1004, 0x1005} {
		if candidateAt(t, report, 0x1000, target).TargetStatus != "ambiguous" {
			t.Fatalf("candidate %#x was recovered without its overlap classification", target)
		}
	}
}

func TestIndirectExhaustiveClaimCannotDischargeUnknownRemainder(t *testing.T) {
	input := indirectInput(t, "ffe0ccccc3", 4)
	input.IndirectEvidence[0].ClaimedExhaustive = true
	claim := indirectOrigin("unsupported-completeness-claim")
	input.IndirectEvidence[0].ClaimProvenance = []EvidenceOrigin{claim}
	report := engineRecover(t, input)
	requireUnknownRemainder(t, report, 0x1000)
	if candidateAt(t, report, 0x1000, 0x1004).TargetStatus != "recovered" || report.UnresolvedDestinations != 1 ||
		report.TranslationEligibility != "blocked-unresolved-control-flow" || !report.IndirectInventories[0].ClaimedExhaustive ||
		!reflect.DeepEqual(report.IndirectInventories[0].ClaimProvenance, []EvidenceOrigin{claim}) {
		t.Fatal("unsupported completeness claim was lost or promoted into recovery proof")
	}
}

func TestIndirectKnowledgeChangesInvalidateRecoveryWithoutRenamingInstructions(t *testing.T) {
	initial := indirectInput(t, "ffe0ccccc390c3", 4)
	before := engineRecover(t, initial)
	for _, change := range []struct {
		name  string
		apply func(*Input)
	}{
		{"new candidate", func(input *Input) {
			input.IndirectEvidence[0].Candidates = append(input.IndirectEvidence[0].Candidates,
				IndirectCandidate{0x1005, []EvidenceOrigin{indirectOrigin("new-candidate")}})
		}},
		{"new source assertion", func(input *Input) {
			input.IndirectEvidence[0].Candidates[0].Provenance = append(input.IndirectEvidence[0].Candidates[0].Provenance,
				indirectOrigin("second-observer"))
		}},
		{"changed provenance", func(input *Input) {
			input.IndirectEvidence[0].Candidates[0].Provenance[0].Source = "changed assertion content"
		}},
		{"removed knowledge", func(input *Input) { input.IndirectEvidence = nil }},
		{"unsupported exhaustive claim", func(input *Input) {
			input.IndirectEvidence[0].ClaimedExhaustive = true
			input.IndirectEvidence[0].ClaimProvenance = []EvidenceOrigin{indirectOrigin("claim")}
		}},
	} {
		t.Run(change.name, func(t *testing.T) {
			input := indirectInput(t, "ffe0ccccc390c3", 4)
			change.apply(&input)
			after := engineRecover(t, input)
			if before.SourceKey != after.SourceKey || before.RecoveryKey == after.RecoveryKey || EvidenceApplicable(before, input) {
				t.Fatal("candidate knowledge reused stale recovery evidence or changed source identity")
			}
			for _, previous := range before.Instructions {
				for _, current := range after.Instructions {
					if previous.RVA == current.RVA && previous.ID != current.ID {
						t.Fatal("candidate knowledge renamed an unchanged instruction")
					}
				}
			}
		})
	}
}

func TestIndirectCandidateCanReachAnotherEvidencedIndirectSource(t *testing.T) {
	input := indirectInput(t, "ffe0ffe0c3", 2)
	input.IndirectEvidence = append(input.IndirectEvidence, IndirectEvidence{
		SourceRVA: 0x1002, Candidates: []IndirectCandidate{{0x1004, []EvidenceOrigin{indirectOrigin("second-hop")}}},
	})
	report := engineRecover(t, input)
	requireUnknownRemainder(t, report, 0x1000, 0x1002)
	if len(report.Instructions) != 3 || len(report.Edges) != 5 || len(report.Entries) != 1 {
		t.Fatal("candidate traversal became a root inventory or stopped before the second source")
	}
}

func TestIndirectCallCandidatesRetainContinuationObligation(t *testing.T) {
	input := indirectInput(t, "ffd0c3ccc3", 4)
	report := engineRecover(t, input)
	requireUnknownRemainder(t, report, 0x1000)
	if len(report.Instructions) != 3 || len(report.Edges) != 5 || report.UnresolvedDestinations != 2 ||
		candidateAt(t, report, 0x1000, 0x1004).TargetStatus != "recovered" {
		t.Fatalf("indirect call candidate discharged a continuation obligation: %+v", report)
	}
	found := false
	for _, edge := range report.Edges {
		if edge.Kind == "return-continuation" && edge.TargetRVA != nil && *edge.TargetRVA == 0x1002 && edge.TargetStatus == "return-unproven" {
			found = true
		}
	}
	if !found {
		t.Fatal("indirect call lost its unproven return continuation")
	}
}

func TestIndirectEvidenceRejectsInvalidAndContradictoryAssertions(t *testing.T) {
	for _, item := range []struct {
		name   string
		change func(*Input)
	}{
		{"outside source", func(input *Input) { input.IndirectEvidence[0].SourceRVA = 0x2000 }},
		{"duplicate source", func(input *Input) { input.IndirectEvidence = append(input.IndirectEvidence, input.IndirectEvidence[0]) }},
		{"missing candidate provenance", func(input *Input) { input.IndirectEvidence[0].Candidates[0].Provenance = nil }},
		{"blank provenance", func(input *Input) { input.IndirectEvidence[0].Candidates[0].Provenance[0].ID = " \t" }},
		{"invalid UTF-8", func(input *Input) {
			input.IndirectEvidence[0].Candidates[0].Provenance[0].Source = string([]byte{0xff})
		}},
		{"oversized field", func(input *Input) {
			input.IndirectEvidence[0].Candidates[0].Provenance[0].Kind = strings.Repeat("x", maximumEvidenceTextBytes+1)
		}},
		{"same ID different content", func(input *Input) {
			contradiction := input.IndirectEvidence[0].Candidates[0].Provenance[0]
			contradiction.Source = "different assertion"
			input.IndirectEvidence[0].Candidates[0].Provenance = append(input.IndirectEvidence[0].Candidates[0].Provenance, contradiction)
		}},
		{"same ID different target", func(input *Input) {
			input.IndirectEvidence[0].Candidates = append(input.IndirectEvidence[0].Candidates,
				IndirectCandidate{0x1005, input.IndirectEvidence[0].Candidates[0].Provenance})
		}},
		{"same ID different instruction", func(input *Input) {
			input.IndirectEvidence = append(input.IndirectEvidence, IndirectEvidence{
				SourceRVA: 0x1002, Candidates: input.IndirectEvidence[0].Candidates,
			})
		}},
		{"exhaustive claim without evidence", func(input *Input) { input.IndirectEvidence[0].ClaimedExhaustive = true }},
		{"claim evidence without claim", func(input *Input) {
			input.IndirectEvidence[0].ClaimProvenance = []EvidenceOrigin{indirectOrigin("claim")}
		}},
		{"claim reuses candidate assertion", func(input *Input) {
			input.IndirectEvidence[0].ClaimedExhaustive = true
			input.IndirectEvidence[0].ClaimProvenance = input.IndirectEvidence[0].Candidates[0].Provenance
		}},
	} {
		t.Run(item.name, func(t *testing.T) {
			input := indirectInput(t, "ffe0ffe0c3", 4)
			before := engineRecover(t, input)
			item.change(&input)
			if _, err := Recover(input); err == nil {
				t.Fatal("invalid indirect assertion was accepted")
			}
			if EvidenceApplicable(before, input) {
				t.Fatal("invalid indirect evidence reused a structural report")
			}
		})
	}
}

func TestIndirectInventoriesCannotCreateRootsOrNameNonIndirectInstructions(t *testing.T) {
	for _, item := range []struct {
		name, encoded string
		entries       []uint64
		source        uint64
	}{
		{"unreached indirect", "ffe0ffe0c3", []uint64{0}, 0x1002},
		{"decoded non-indirect", "c3", []uint64{0}, 0x1000},
		{"undecodable source", "0f", []uint64{0}, 0x1000},
	} {
		t.Run(item.name, func(t *testing.T) {
			input := engineInput(t, item.encoded, item.entries...)
			input.IndirectEvidence = []IndirectEvidence{{SourceRVA: item.source}}
			if _, err := Recover(input); err == nil {
				t.Fatal("an inventory supplied its own reachability or indirect instruction classification")
			}
		})
	}
}

func TestIndirectEvidenceBudgetsAreCheckedBeforeCanonicalDeduplication(t *testing.T) {
	for _, item := range []struct {
		name   string
		change func(*Input)
	}{
		{"inventories", func(input *Input) {
			for len(input.IndirectEvidence) <= maximumIndirectInventories {
				input.IndirectEvidence = append(input.IndirectEvidence, input.IndirectEvidence[0])
			}
		}},
		{"candidates", func(input *Input) {
			for len(input.IndirectEvidence[0].Candidates) <= maximumIndirectCandidates {
				input.IndirectEvidence[0].Candidates = append(input.IndirectEvidence[0].Candidates, input.IndirectEvidence[0].Candidates[0])
			}
		}},
		{"provenance", func(input *Input) {
			for len(input.IndirectEvidence[0].Candidates[0].Provenance) <= maximumEvidenceOrigins {
				input.IndirectEvidence[0].Candidates[0].Provenance = append(input.IndirectEvidence[0].Candidates[0].Provenance, indirectOrigin("0"))
			}
		}},
	} {
		t.Run(item.name, func(t *testing.T) {
			input := indirectInput(t, "ffe0c3", 2)
			item.change(&input)
			if _, err := Recover(input); err == nil || !strings.Contains(err.Error(), "count exceeds") {
				t.Fatalf("unbounded duplicate %s accepted or rejected for the wrong reason: %v", item.name, err)
			}
		})
	}
}
