package main

import (
	"fmt"
	"sort"
	"strings"
	"unicode/utf8"
)

const (
	maximumIndirectInventories = 64
	maximumIndirectCandidates  = 256
	maximumEvidenceOrigins     = 1024
	maximumEvidenceTextBytes   = 1024
)

func canonicalOrigins(origins []EvidenceOrigin) []EvidenceOrigin {
	result := append([]EvidenceOrigin(nil), origins...)
	sort.Slice(result, func(i, j int) bool {
		if result[i].ID != result[j].ID {
			return result[i].ID < result[j].ID
		}
		if result[i].Kind != result[j].Kind {
			return result[i].Kind < result[j].Kind
		}
		return result[i].Source < result[j].Source
	})
	unique := result[:0]
	for _, origin := range result {
		if len(unique) == 0 || unique[len(unique)-1] != origin {
			unique = append(unique, origin)
		}
	}
	return unique
}

// Canonicalization preserves the source-to-target association while unioning
// repeated evidence for that one candidate. It never mutates caller storage.
func canonicalIndirectEvidence(evidence []IndirectEvidence) []IndirectEvidence {
	if len(evidence) == 0 {
		return nil
	}
	result := make([]IndirectEvidence, 0, len(evidence))
	for _, supplied := range evidence {
		byTarget := map[uint64][]EvidenceOrigin{}
		for _, candidate := range supplied.Candidates {
			byTarget[candidate.TargetRVA] = append(byTarget[candidate.TargetRVA], candidate.Provenance...)
		}
		group := IndirectEvidence{
			SourceRVA: supplied.SourceRVA, Candidates: []IndirectCandidate{},
			ClaimedExhaustive: supplied.ClaimedExhaustive,
			ClaimProvenance:   canonicalOrigins(supplied.ClaimProvenance),
		}
		for target, origins := range byTarget {
			group.Candidates = append(group.Candidates, IndirectCandidate{target, canonicalOrigins(origins)})
		}
		sort.Slice(group.Candidates, func(i, j int) bool {
			return group.Candidates[i].TargetRVA < group.Candidates[j].TargetRVA
		})
		result = append(result, group)
	}
	sort.Slice(result, func(i, j int) bool { return result[i].SourceRVA < result[j].SourceRVA })
	return result
}

func validateIndirectEvidence(input Input) error {
	if len(input.IndirectEvidence) > maximumIndirectInventories {
		return fmt.Errorf("indirect inventory count exceeds %d", maximumIndirectInventories)
	}
	type assertion struct {
		source uint64
		target uint64
		claim  bool
		origin EvidenceOrigin
	}
	assertions := map[string]assertion{}
	originCount := 0
	validateOrigins := func(source, target uint64, claim bool, origins []EvidenceOrigin) error {
		if len(origins) == 0 {
			return fmt.Errorf("indirect evidence from %#x to %#x lacks provenance", source, target)
		}
		if len(origins) > maximumEvidenceOrigins-originCount {
			return fmt.Errorf("indirect provenance count exceeds %d", maximumEvidenceOrigins)
		}
		originCount += len(origins)
		for _, origin := range origins {
			for _, field := range []string{origin.ID, origin.Kind, origin.Source} {
				if len(field) > maximumEvidenceTextBytes || !utf8.ValidString(field) || strings.TrimSpace(field) == "" {
					return fmt.Errorf("indirect evidence from %#x requires nonblank UTF-8 provenance fields of at most %d bytes", source, maximumEvidenceTextBytes)
				}
			}
			current := assertion{source, target, claim, origin}
			if previous, exists := assertions[origin.ID]; exists && previous != current {
				return fmt.Errorf("indirect evidence ID %q names contradictory assertions", origin.ID)
			}
			assertions[origin.ID] = current
		}
		return nil
	}

	end := input.BaseRVA + uint64(len(input.Bytes))
	sources := map[uint64]bool{}
	candidateCount := 0
	for _, group := range input.IndirectEvidence {
		if group.SourceRVA < input.BaseRVA || group.SourceRVA >= end {
			return fmt.Errorf("indirect evidence source %#x is outside admitted fragment", group.SourceRVA)
		}
		if sources[group.SourceRVA] {
			return fmt.Errorf("indirect evidence repeats source inventory %#x", group.SourceRVA)
		}
		sources[group.SourceRVA] = true
		if len(group.Candidates) > maximumIndirectCandidates-candidateCount {
			return fmt.Errorf("indirect candidate count exceeds %d", maximumIndirectCandidates)
		}
		candidateCount += len(group.Candidates)
		for _, candidate := range group.Candidates {
			if err := validateOrigins(group.SourceRVA, candidate.TargetRVA, false, candidate.Provenance); err != nil {
				return err
			}
		}
		if group.ClaimedExhaustive {
			if err := validateOrigins(group.SourceRVA, 0, true, group.ClaimProvenance); err != nil {
				return err
			}
		} else if len(group.ClaimProvenance) != 0 {
			return fmt.Errorf("indirect inventory %#x supplies claim provenance without an exhaustive claim", group.SourceRVA)
		}
	}
	return nil
}

func candidateEdges(group IndirectEvidence) []Edge {
	edges := make([]Edge, 0, len(group.Candidates))
	for _, candidate := range group.Candidates {
		target := candidate.TargetRVA
		edges = append(edges, Edge{
			SourceRVA: group.SourceRVA, Kind: "indirect-candidate", TargetRVA: &target,
			TargetStatus: "pending", CandidateProvenance: candidate.Provenance,
		})
	}
	return edges
}

func candidateDiscoveryOrigin(source uint64, origin EvidenceOrigin) Entry {
	return Entry{RVA: source, Kind: "indirect-candidate:" + origin.Kind, Source: origin.ID}
}
