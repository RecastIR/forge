package main

import (
	"fmt"
	"reflect"
	"sort"
)

// The observer canonicalizes evidence values independently of the recovery
// worklist. Its reference is the immutable fixture input, not the saved report.
func originsForComparison(origins []EvidenceOrigin) []EvidenceOrigin {
	if len(origins) == 0 {
		return nil
	}
	result := append([]EvidenceOrigin(nil), origins...)
	sort.Slice(result, func(i, j int) bool {
		a, b := result[i], result[j]
		if a.ID != b.ID {
			return a.ID < b.ID
		}
		if a.Kind != b.Kind {
			return a.Kind < b.Kind
		}
		return a.Source < b.Source
	})
	unique := result[:0]
	for _, origin := range result {
		if len(unique) == 0 || unique[len(unique)-1] != origin {
			unique = append(unique, origin)
		}
	}
	return unique
}

type candidateAssociation struct{ source, target uint64 }

func checkIndirectInventoryIntegrity(input Input, report Report, instructions map[uint64]Instruction) error {
	groups := map[uint64]IndirectEvidence{}
	candidates := map[candidateAssociation][]EvidenceOrigin{}
	evidenceIDs := map[string]string{}
	checkOrigins := func(origins []EvidenceOrigin, association string) error {
		for _, origin := range origins {
			if origin.ID == "" || origin.Kind == "" || origin.Source == "" {
				return fmt.Errorf("candidate or claim provenance is incomplete")
			}
			binding := identity(association, origin.Kind, origin.Source)
			if previous, exists := evidenceIDs[origin.ID]; exists && previous != binding {
				return fmt.Errorf("evidence ID contradicts its source/destination association")
			}
			evidenceIDs[origin.ID] = binding
		}
		return nil
	}
	for _, group := range input.IndirectEvidence {
		if _, exists := groups[group.SourceRVA]; exists {
			return fmt.Errorf("duplicate indirect origin inventory")
		}
		source, exists := instructions[group.SourceRVA]
		if !exists || (source.Flow != "indirect-jump" && source.Flow != "indirect-call") {
			return fmt.Errorf("candidate origin is not a recovered indirect transfer")
		}
		groups[group.SourceRVA] = group
		if group.ClaimedExhaustive && len(group.ClaimProvenance) == 0 {
			return fmt.Errorf("exhaustive claim lacks provenance")
		}
		if !group.ClaimedExhaustive && len(group.ClaimProvenance) > 0 {
			return fmt.Errorf("claim provenance without an assertion")
		}
		if err := checkOrigins(group.ClaimProvenance, fmt.Sprintf("claim:%d", group.SourceRVA)); err != nil {
			return err
		}
		for _, candidate := range group.Candidates {
			if len(candidate.Provenance) == 0 {
				return fmt.Errorf("candidate lacks provenance")
			}
			association := candidateAssociation{group.SourceRVA, candidate.TargetRVA}
			if err := checkOrigins(candidate.Provenance, fmt.Sprintf("candidate:%d:%d", association.source, association.target)); err != nil {
				return err
			}
			candidates[association] = originsForComparison(append(candidates[association], candidate.Provenance...))
		}
	}
	if len(report.IndirectInventories) != len(groups) {
		return fmt.Errorf("indirect origin inventory count differs from supplied evidence")
	}
	seenGroups := map[uint64]bool{}
	for _, inventory := range report.IndirectInventories {
		group, exists := groups[inventory.SourceRVA]
		if !exists || seenGroups[inventory.SourceRVA] {
			return fmt.Errorf("unexpected or duplicate indirect inventory")
		}
		seenGroups[inventory.SourceRVA] = true
		if inventory.SourceInstructionID != instructions[inventory.SourceRVA].ID || inventory.ClaimedExhaustive != group.ClaimedExhaustive || !reflect.DeepEqual(originsForComparison(inventory.ClaimProvenance), originsForComparison(group.ClaimProvenance)) || inventory.Completeness != "unestablished" || !inventory.UnknownRemainder {
			return fmt.Errorf("indirect source identity/completeness assertion differs from evidence")
		}
	}
	ambiguous := map[uint64]bool{}
	for _, conflict := range report.Conflicts {
		ambiguous[conflict.FirstRVA] = true
		ambiguous[conflict.SecondRVA] = true
	}
	failureAt := map[uint64]bool{}
	for _, failure := range report.Failures {
		failureAt[failure.RVA] = true
	}
	seenCandidates := map[candidateAssociation]bool{}
	unknowns := map[uint64]int{}
	for _, edge := range report.Edges {
		if edge.Kind != "indirect-candidate" {
			if len(edge.CandidateProvenance) > 0 {
				return fmt.Errorf("candidate provenance attached to an unrelated edge")
			}
			if _, exists := groups[edge.SourceRVA]; exists && edge.Kind == instructions[edge.SourceRVA].Flow && edge.TargetRVA == nil && edge.TargetStatus == "unresolved" {
				unknowns[edge.SourceRVA]++
			}
			continue
		}
		if edge.TargetRVA == nil {
			return fmt.Errorf("candidate destination was removed")
		}
		association := candidateAssociation{edge.SourceRVA, *edge.TargetRVA}
		expected, exists := candidates[association]
		if !exists || seenCandidates[association] {
			return fmt.Errorf("candidate association missing, duplicated or assigned to another origin")
		}
		seenCandidates[association] = true
		if !reflect.DeepEqual(edge.CandidateProvenance, expected) {
			return fmt.Errorf("candidate evidence origins differ from supplied assertions")
		}
		status := "recovered"
		switch {
		case association.target < input.BaseRVA || association.target >= input.BaseRVA+uint64(len(input.Bytes)):
			status = "outside-region"
		case ambiguous[association.target]:
			status = "ambiguous"
		case instructions[association.target].ID == "":
			if !failureAt[association.target] {
				return fmt.Errorf("candidate decode failure has no retained failure observation")
			}
			status = "decode-unavailable"
		}
		if edge.TargetStatus != status {
			return fmt.Errorf("candidate destination recovery classification differs")
		}
	}
	if len(seenCandidates) != len(candidates) {
		return fmt.Errorf("supplied candidate destination was omitted")
	}
	for source := range groups {
		if unknowns[source] != 1 {
			return fmt.Errorf("indirect origin lost its explicit unknown remainder")
		}
	}
	return nil
}

func expectedDiscoveryProvenance(report Report, target uint64, instructions map[uint64]Instruction) []Entry {
	expected := []Entry{}
	for _, entry := range report.Entries {
		if entry.RVA == target {
			expected = append(expected, entry)
		}
	}
	for _, edge := range report.Edges {
		if edge.TargetRVA == nil || *edge.TargetRVA != target {
			continue
		}
		source, exists := instructions[edge.SourceRVA]
		if !exists {
			continue
		}
		if edge.Kind == "indirect-candidate" {
			for _, origin := range edge.CandidateProvenance {
				expected = append(expected, Entry{RVA: source.RVA, Kind: "indirect-candidate:" + origin.Kind, Source: origin.ID})
			}
		} else {
			expected = append(expected, Entry{RVA: source.RVA, Kind: "decoded-" + edge.Kind, Source: source.ID})
		}
	}
	return canonicalEntries(expected)
}
