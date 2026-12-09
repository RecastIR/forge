package main

import (
	"encoding/hex"
	"fmt"
	"math"
	"sort"
	"unicode/utf8"
)

const maximumFragmentBytes = 1 << 20

type discoveryRequest struct {
	rva        uint64
	provenance Entry
}

// Recover walks explicit entries, byte-derived successors and externally
// evidenced candidates of recovered indirect transfers. It does not discover
// indirect targets, sweep unclaimed bytes or deduplicate by function ownership.
// Calls expose an unproven candidate continuation; RET/exception edges retain
// their execution obligations even when static recovery is locally closed.
func Recover(input Input) (Report, error) {
	if err := validateInput(input); err != nil {
		return Report{}, err
	}
	sourceKey, recoveryKey, fragment := inputKeys(input)
	indirectEvidence := canonicalIndirectEvidence(input.IndirectEvidence)
	indirectBySource := map[uint64]IndirectEvidence{}
	usedIndirectSources := map[uint64]bool{}
	for _, group := range indirectEvidence {
		indirectBySource[group.SourceRVA] = group
	}
	report := Report{
		DecoderVersion: decoderVersion, SourceKey: sourceKey, RecoveryKey: recoveryKey,
		FragmentSHA256: fragment, Entries: canonicalEntries(input.Entries),
		Instructions: []Instruction{}, Blocks: []Block{}, Edges: []Edge{},
		Conflicts: []Conflict{}, Failures: []DecodeFailure{}, Unclaimed: []UnclaimedRange{},
		LocalValidity: "valid", Coverage: "closed-static", CPUQualification: "not-established",
		TranslationEligibility: "not-established", ExecutionEligibility: "not-established",
	}
	end := input.BaseRVA + uint64(len(input.Bytes))
	queue := make([]discoveryRequest, 0, len(input.Entries))
	for _, entry := range report.Entries {
		queue = append(queue, discoveryRequest{entry.RVA, entry})
	}
	instructions := map[uint64]*Instruction{}
	failures := map[uint64]int{}
	owners := map[uint64][]uint64{}
	for position := 0; position < len(queue); position++ {
		request := queue[position]
		if instruction, exists := instructions[request.rva]; exists {
			instruction.Provenance = canonicalEntries(append(instruction.Provenance, request.provenance))
			report.RepeatedRequests++
			continue
		}
		if index, failed := failures[request.rva]; failed {
			report.Failures[index].Provenance = canonicalEntries(append(report.Failures[index].Provenance, request.provenance))
			report.RepeatedRequests++
			continue
		}
		if request.rva < input.BaseRVA || request.rva >= end {
			failures[request.rva] = len(report.Failures)
			report.Failures = append(report.Failures, DecodeFailure{request.rva, "discovery target is outside admitted fragment", []Entry{request.provenance}})
			continue
		}
		report.DecodeAttempts++
		item, err := decode(input.Bytes[request.rva-input.BaseRVA:], request.rva)
		if err != nil {
			failures[request.rva] = len(report.Failures)
			report.Failures = append(report.Failures, DecodeFailure{request.rva, err.Error(), []Entry{request.provenance}})
			continue
		}
		encoded := hex.EncodeToString(input.Bytes[request.rva-input.BaseRVA : request.rva-input.BaseRVA+item.size])
		instruction := &Instruction{
			ID:  identity("rec1-instruction-v1", sourceKey, request.rva, item.size, encoded),
			RVA: request.rva, Size: item.size, BytesHex: encoded, Mnemonic: item.mnemonic,
			Flow: item.flow, Provenance: []Entry{request.provenance}, SemanticStatus: "not-established",
		}
		if item.unsupported {
			instruction.SemanticStatus = "unsupported-in-pilot"
		}
		instructions[request.rva] = instruction
		recordOverlaps(&report, owners, instruction)
		edges := instructionEdges(*instruction, item.target)
		if group, supplied := indirectBySource[instruction.RVA]; supplied {
			if instruction.Flow != "indirect-jump" && instruction.Flow != "indirect-call" {
				return Report{}, fmt.Errorf("indirect evidence source %#x recovered as %s, not an indirect transfer", instruction.RVA, instruction.Flow)
			}
			usedIndirectSources[instruction.RVA] = true
			report.IndirectInventories = append(report.IndirectInventories, IndirectInventory{
				SourceRVA: instruction.RVA, SourceInstructionID: instruction.ID,
				ClaimedExhaustive: group.ClaimedExhaustive, ClaimProvenance: group.ClaimProvenance,
				Completeness: "unestablished", UnknownRemainder: true,
			})
			edges = append(edges, candidateEdges(group)...)
		}
		for _, edge := range edges {
			report.Edges = append(report.Edges, edge)
			if edge.TargetRVA == nil {
				continue
			}
			// External destinations are retained as edges, not sent to another
			// image or guessed into this fragment's memory authority.
			if *edge.TargetRVA < input.BaseRVA || *edge.TargetRVA >= end {
				continue
			}
			if edge.Kind == "indirect-candidate" {
				for _, origin := range edge.CandidateProvenance {
					queue = append(queue, discoveryRequest{*edge.TargetRVA, candidateDiscoveryOrigin(instruction.RVA, origin)})
				}
				continue
			}
			queue = append(queue, discoveryRequest{*edge.TargetRVA,
				Entry{RVA: instruction.RVA, Kind: "decoded-" + edge.Kind, Source: instruction.ID}})
		}
	}
	for _, group := range indirectEvidence {
		if !usedIndirectSources[group.SourceRVA] {
			return Report{}, fmt.Errorf("indirect evidence source %#x was not recovered from the selected roots", group.SourceRVA)
		}
	}

	for _, instruction := range instructions {
		report.Instructions = append(report.Instructions, *instruction)
	}
	sort.Slice(report.Instructions, func(i, j int) bool { return report.Instructions[i].RVA < report.Instructions[j].RVA })
	sort.Slice(report.Failures, func(i, j int) bool { return report.Failures[i].RVA < report.Failures[j].RVA })
	sort.Slice(report.IndirectInventories, func(i, j int) bool {
		return report.IndirectInventories[i].SourceRVA < report.IndirectInventories[j].SourceRVA
	})
	sort.Slice(report.Conflicts, func(i, j int) bool {
		if report.Conflicts[i].FirstRVA != report.Conflicts[j].FirstRVA {
			return report.Conflicts[i].FirstRVA < report.Conflicts[j].FirstRVA
		}
		return report.Conflicts[i].SecondRVA < report.Conflicts[j].SecondRVA
	})
	resolveEdges(&report, instructions, input.BaseRVA, end)
	classify(&report)
	report.Blocks = deriveBlocks(report, instructions)
	report.Unclaimed = unclaimedRanges(owners, input.BaseRVA, end)
	return report, nil
}

func validateInput(input Input) error {
	if input.ImageID == "" || !utf8.ValidString(input.ImageID) || !utf8.ValidString(input.AnnotationDigest) {
		return fmt.Errorf("image identity is required")
	}
	if input.Architecture != "x86_64" || input.Mode != "long64" {
		return fmt.Errorf("bounded decoder requires architecture=x86_64 and mode=long64")
	}
	if len(input.Bytes) == 0 || len(input.Bytes) > maximumFragmentBytes {
		return fmt.Errorf("fragment must contain 1..%d bytes", maximumFragmentBytes)
	}
	if uint64(len(input.Bytes)) > math.MaxUint64-input.BaseRVA {
		return fmt.Errorf("fragment extent overflows the RVA domain")
	}
	if len(input.Entries) == 0 {
		return fmt.Errorf("at least one evidenced entry is required")
	}
	for _, entry := range input.Entries {
		if entry.Kind == "" || entry.Source == "" || !utf8.ValidString(entry.Kind) || !utf8.ValidString(entry.Source) {
			return fmt.Errorf("entry at %#x lacks provenance", entry.RVA)
		}
	}
	return validateIndirectEvidence(input)
}

func instructionEdges(instruction Instruction, target *uint64) []Edge {
	next := instruction.RVA + instruction.Size
	edge := func(kind string, target *uint64, status string) Edge {
		return Edge{SourceRVA: instruction.RVA, Kind: kind, TargetRVA: target, TargetStatus: status}
	}
	switch instruction.Flow {
	case "conditional":
		return []Edge{edge("conditional-taken", target, "pending"), edge("conditional-fallthrough", &next, "pending")}
	case "direct-jump":
		return []Edge{edge("direct-jump", target, "pending")}
	case "direct-call":
		return []Edge{edge("direct-call", target, "pending"), edge("return-continuation", &next, "return-unproven")}
	case "indirect-jump":
		return []Edge{edge("indirect-jump", nil, "unresolved")}
	case "indirect-call":
		return []Edge{edge("indirect-call", nil, "unresolved"), edge("return-continuation", &next, "return-unproven")}
	case "return":
		return []Edge{edge("return", nil, "continuation-required")}
	case "terminal":
		return []Edge{edge("exception", nil, "exception-mechanism-required")}
	default:
		return []Edge{edge("sequential", &next, "pending")}
	}
}

func recordOverlaps(report *Report, owners map[uint64][]uint64, instruction *Instruction) {
	intersections := map[uint64]bool{}
	for position := instruction.RVA; position < instruction.RVA+instruction.Size; position++ {
		for _, previous := range owners[position] {
			intersections[previous] = true
		}
		owners[position] = append(owners[position], instruction.RVA)
	}
	for previous := range intersections {
		first, second := previous, instruction.RVA
		if first > second {
			first, second = second, first
		}
		start, end := instruction.RVA, instruction.RVA+instruction.Size
		for position := instruction.RVA; position < instruction.RVA+instruction.Size; position++ {
			found := false
			for _, owner := range owners[position] {
				found = found || owner == previous
			}
			if found {
				start = position
				break
			}
		}
		for position := start; position < end; position++ {
			found := false
			for _, owner := range owners[position] {
				found = found || owner == previous
			}
			if !found {
				end = position
				break
			}
		}
		report.Conflicts = append(report.Conflicts, Conflict{first, second, start, end, "overlapping instruction interpretations"})
	}
}

func resolveEdges(report *Report, instructions map[uint64]*Instruction, begin, end uint64) {
	ambiguous := map[uint64]bool{}
	for _, conflict := range report.Conflicts {
		ambiguous[conflict.FirstRVA], ambiguous[conflict.SecondRVA] = true, true
	}
	for index := range report.Edges {
		edge := &report.Edges[index]
		if edge.TargetRVA == nil {
			continue
		}
		target := *edge.TargetRVA
		switch {
		case target < begin || target >= end:
			edge.TargetStatus = "outside-region"
		case ambiguous[target]:
			edge.TargetStatus = "ambiguous"
		case instructions[target] == nil:
			edge.TargetStatus = "decode-unavailable"
		case edge.Kind == "return-continuation":
			edge.TargetStatus = "return-unproven"
		default:
			edge.TargetStatus = "recovered"
		}
	}
	sort.Slice(report.Edges, func(i, j int) bool {
		if report.Edges[i].SourceRVA != report.Edges[j].SourceRVA {
			return report.Edges[i].SourceRVA < report.Edges[j].SourceRVA
		}
		if report.Edges[i].Kind != report.Edges[j].Kind {
			return report.Edges[i].Kind < report.Edges[j].Kind
		}
		if report.Edges[i].TargetRVA == nil || report.Edges[j].TargetRVA == nil {
			return report.Edges[i].TargetRVA == nil && report.Edges[j].TargetRVA != nil
		}
		return *report.Edges[i].TargetRVA < *report.Edges[j].TargetRVA
	})
}

func classify(report *Report) {
	for _, edge := range report.Edges {
		switch edge.TargetStatus {
		case "unresolved", "outside-region", "decode-unavailable", "ambiguous", "return-unproven":
			report.Coverage = "open"
			report.UnresolvedDestinations++
		}
	}
	if report.Coverage == "open" {
		report.TranslationEligibility = "blocked-unresolved-control-flow"
	}
	for _, instruction := range report.Instructions {
		if instruction.SemanticStatus == "unsupported-in-pilot" {
			report.TranslationEligibility = "blocked-unsupported-instruction"
		}
	}
	if len(report.Failures) > 0 {
		report.LocalValidity, report.Coverage = "partial", "open"
		report.TranslationEligibility = "blocked-incomplete"
	}
	if len(report.Conflicts) > 0 {
		report.LocalValidity, report.Coverage = "ambiguous", "open"
		report.TranslationEligibility = "blocked-ambiguous"
	}
}

func deriveBlocks(report Report, instructions map[uint64]*Instruction) []Block {
	leaders := map[uint64]bool{}
	ambiguous := map[uint64]bool{}
	incoming := map[uint64]int{}
	for _, entry := range report.Entries {
		leaders[entry.RVA] = true
	}
	for _, conflict := range report.Conflicts {
		ambiguous[conflict.FirstRVA], ambiguous[conflict.SecondRVA] = true, true
	}
	for _, edge := range report.Edges {
		if edge.TargetRVA != nil {
			incoming[*edge.TargetRVA]++
			if edge.Kind != "sequential" {
				leaders[*edge.TargetRVA] = true
			}
		}
	}
	for target, count := range incoming {
		if count > 1 {
			leaders[target] = true
		}
	}
	blocks := []Block{}
	assigned := map[uint64]bool{}
	for _, seed := range report.Instructions {
		if assigned[seed.RVA] {
			continue
		}
		block := Block{StartRVA: seed.RVA, InstructionRVAs: []uint64{}, LocalValidity: "valid", TranslationEligibility: "not-established"}
		identities := []string{}
		for current := &seed; current != nil; {
			if assigned[current.RVA] {
				break
			}
			assigned[current.RVA] = true
			block.InstructionRVAs = append(block.InstructionRVAs, current.RVA)
			identities = append(identities, current.ID)
			block.EndRVA = current.RVA + current.Size
			if ambiguous[current.RVA] {
				block.LocalValidity = "ambiguous"
				block.TranslationEligibility = "blocked-ambiguous"
			} else if current.SemanticStatus == "unsupported-in-pilot" && block.LocalValidity != "ambiguous" {
				block.TranslationEligibility = "blocked-unsupported-instruction"
			}
			if current.Flow != "sequential" || leaders[block.EndRVA] {
				break
			}
			current = instructions[block.EndRVA]
		}
		block.ID = identity("rec1-block-v1", report.SourceKey, block.StartRVA, block.EndRVA, identities)
		blocks = append(blocks, block)
	}
	return blocks
}

func unclaimedRanges(owners map[uint64][]uint64, begin, end uint64) []UnclaimedRange {
	ranges := []UnclaimedRange{}
	for position := begin; position < end; {
		if len(owners[position]) > 0 {
			position++
			continue
		}
		start := position
		for position < end && len(owners[position]) == 0 {
			position++
		}
		ranges = append(ranges, UnclaimedRange{start, position})
	}
	return ranges
}
