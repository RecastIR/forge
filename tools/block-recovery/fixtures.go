package main

import (
	"bytes"
	"debug/pe"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"math"
	"path"
	"reflect"
	"regexp"
	"sort"
	"strings"
)

const fixtureSchema = "rec1-fixtures-v1"
const requiredGo = "go1.27.4"

type fixtureManifest struct {
	Schema       string    `json:"schema"`
	Baseline     string    `json:"baseline"`
	Architecture string    `json:"architecture"`
	Mode         string    `json:"mode"`
	BaseRVA      uint64    `json:"base_rva"`
	Fixtures     []fixture `json:"fixtures"`
}

type specimenSlice struct {
	Path       string `json:"path"`
	SHA256     string `json:"sha256"`
	Section    string `json:"section"`
	FileOffset uint32 `json:"file_offset"`
	Bytes      uint32 `json:"bytes"`
	ImageBase  uint64 `json:"image_base"`
}

type fixture struct {
	Specimen         *specimenSlice `json:"specimen,omitempty"`
	ImageID          string         `json:"image_id,omitempty"`
	ID               string         `json:"id"`
	Title            string         `json:"title"`
	ExpectationBasis string         `json:"expectation_basis"`
	Provenance       string         `json:"provenance"`
	Cases            []fixtureCase  `json:"cases"`
}

type fixtureCase struct {
	BaseRVA          uint64            `json:"base_rva,omitempty"`
	Name             string            `json:"name"`
	BytesHex         string            `json:"bytes_hex"`
	Entries          []fixtureEntry    `json:"entries"`
	AnnotationDigest string            `json:"annotation_digest"`
	Expected         expectedStructure `json:"expected"`
	IdentityRelation string            `json:"identity_relation_to_first"`
}

type fixtureEntry struct {
	Offset uint64 `json:"offset"`
	Kind   string `json:"kind"`
	Source string `json:"source"`
}

type expectedInstruction struct {
	Offset   uint64 `json:"offset"`
	Size     uint64 `json:"size"`
	Mnemonic string `json:"mnemonic"`
	Flow     string `json:"flow"`
}

type expectedEdge struct {
	Source uint64  `json:"source"`
	Kind   string  `json:"kind"`
	Target *uint64 `json:"target"`
	Status string  `json:"status"`
}

type expectedStructure struct {
	Instructions           []expectedInstruction `json:"instructions"`
	Blocks                 [][]uint64            `json:"blocks"`
	Edges                  []expectedEdge        `json:"edges"`
	LocalValidity          string                `json:"local_validity"`
	Coverage               string                `json:"coverage"`
	TranslationEligibility string                `json:"translation_eligibility"`
	MinimumConflicts       int                   `json:"minimum_conflicts"`
	DecodeFailures         int                   `json:"decode_failures"`
}

func strictJSON(data []byte, into any) error {
	decoder := json.NewDecoder(bytes.NewReader(data))
	decoder.DisallowUnknownFields()
	if err := decoder.Decode(into); err != nil {
		return err
	}
	if err := decoder.Decode(new(any)); err != io.EOF {
		return fmt.Errorf("trailing JSON value: %v", err)
	}
	return nil
}

func parseManifest(data []byte) (fixtureManifest, error) {
	var m fixtureManifest
	if err := strictJSON(data, &m); err != nil {
		return m, err
	}
	if m.Architecture != "x86_64" || m.Mode != "long64" {
		return m, fmt.Errorf("fixture profile requires x86_64/long64")
	}
	if matched, _ := regexp.MatchString(`^[0-9a-f]{40}$`, m.Baseline); !matched {
		return m, fmt.Errorf("missing fixture baseline revision")
	}
	if m.Schema != fixtureSchema || len(m.Fixtures) != 13 {
		return m, fmt.Errorf("expected %s with R01–R12 and S01", fixtureSchema)
	}
	seen := map[string]bool{}
	for _, f := range m.Fixtures {
		if seen[f.ID] || f.ExpectationBasis == "" || f.Provenance == "" || len(f.Cases) == 0 {
			return m, fmt.Errorf("invalid or duplicate fixture %s", f.ID)
		}
		seen[f.ID] = true
		if f.Specimen != nil && (path.Clean(f.Specimen.Path) != f.Specimen.Path || !strings.HasPrefix(f.Specimen.Path, "docs/research/block-recovery/specimens/inputs/") || f.Specimen.Bytes == 0) {
			return m, fmt.Errorf("invalid specimen input location/extent")
		}
		names := map[string]bool{}
		for _, c := range f.Cases {
			raw, err := hex.DecodeString(c.BytesHex)
			if err != nil || len(raw) == 0 || names[c.Name] || strings.ContainsAny(c.Name, "/\\") {
				return m, fmt.Errorf("invalid case %s/%s", f.ID, c.Name)
			}
			if matched, _ := regexp.MatchString(`^[a-z][a-z0-9-]*$`, c.Name); !matched {
				return m, fmt.Errorf("invalid fixture case name")
			}
			names[c.Name] = true
			if uint64(len(raw)) > math.MaxUint64-caseBase(m, c) {
				return m, fmt.Errorf("fixture extent overflows RVA")
			}
			for _, e := range c.Entries {
				if e.Offset >= uint64(len(raw)) || e.Kind == "" || e.Source == "" {
					return m, fmt.Errorf("fixture entry outside bytes or missing provenance")
				}
			}
			if len(c.Entries) == 0 || len(c.Expected.Instructions) == 0 || len(c.Expected.Edges) == 0 {
				return m, fmt.Errorf("missing independent expectation %s/%s", f.ID, c.Name)
			}
			for _, inst := range c.Expected.Instructions {
				if inst.Size == 0 || inst.Offset >= uint64(len(raw)) || inst.Size > uint64(len(raw))-inst.Offset {
					return m, fmt.Errorf("expected instruction outside bytes in %s/%s", f.ID, c.Name)
				}
			}
		}
	}
	for i := 1; i <= 12; i++ {
		if !seen[fmt.Sprintf("R%02d", i)] {
			return m, fmt.Errorf("missing R%02d", i)
		}
	}
	if !seen["S01"] {
		return m, fmt.Errorf("missing rejected specimen S01")
	}
	return m, nil
}

func caseBase(m fixtureManifest, c fixtureCase) uint64 {
	if c.BaseRVA != 0 {
		return c.BaseRVA
	}
	return m.BaseRVA
}

func fixtureInput(m fixtureManifest, f fixture, c fixtureCase) Input {
	base := caseBase(m, c)
	imageID := f.ImageID
	if imageID == "" {
		imageID = "rec1:" + f.ID
	}
	raw, _ := hex.DecodeString(c.BytesHex) // parseManifest has checked the immutable contract.
	entries := make([]Entry, 0, len(c.Entries))
	for _, e := range c.Entries {
		entries = append(entries, Entry{RVA: base + e.Offset, Kind: e.Kind, Source: e.Source})
	}
	return Input{ImageID: imageID, Architecture: m.Architecture, Mode: m.Mode, BaseRVA: base, Bytes: raw, Entries: entries, AnnotationDigest: c.AnnotationDigest}
}

func edgeKey(e expectedEdge) string {
	target := "dynamic"
	if e.Target != nil {
		target = fmt.Sprintf("%016x", *e.Target)
	}
	return fmt.Sprintf("%016x/%s/%s/%s", e.Source, e.Kind, target, e.Status)
}

func checkExpected(m fixtureManifest, c fixtureCase, r Report) error {
	base := caseBase(m, c)
	want := c.Expected
	gotInstructions := make([]expectedInstruction, 0, len(r.Instructions))
	seenIDs := map[string]bool{}
	for _, i := range r.Instructions {
		if i.RVA < base || i.ID == "" || seenIDs[i.ID] || len(i.Provenance) == 0 {
			return fmt.Errorf("invalid instruction identity/provenance at %#x", i.RVA)
		}
		seenIDs[i.ID] = true
		gotInstructions = append(gotInstructions, expectedInstruction{Offset: i.RVA - base, Size: uint64(i.Size), Mnemonic: strings.ToLower(i.Mnemonic), Flow: i.Flow})
	}
	if !reflect.DeepEqual(gotInstructions, want.Instructions) {
		return fmt.Errorf("instruction projection differs: got %+v want %+v", gotInstructions, want.Instructions)
	}
	if want.Blocks != nil {
		gotBlocks := make([][]uint64, 0, len(r.Blocks))
		for _, b := range r.Blocks {
			offsets := make([]uint64, 0, len(b.InstructionRVAs))
			for _, rva := range b.InstructionRVAs {
				offsets = append(offsets, rva-base)
			}
			gotBlocks = append(gotBlocks, offsets)
		}
		if !reflect.DeepEqual(gotBlocks, want.Blocks) {
			return fmt.Errorf("block projection differs: got %v want %v", gotBlocks, want.Blocks)
		}
	}
	gotEdges := make([]string, 0, len(r.Edges))
	for _, e := range r.Edges {
		var target *uint64
		if e.TargetRVA != nil {
			value := *e.TargetRVA - base
			target = &value
		}
		gotEdges = append(gotEdges, edgeKey(expectedEdge{Source: e.SourceRVA - base, Kind: e.Kind, Target: target, Status: e.TargetStatus}))
	}
	wantEdges := make([]string, 0, len(want.Edges))
	for _, e := range want.Edges {
		wantEdges = append(wantEdges, edgeKey(e))
	}
	sort.Strings(gotEdges)
	sort.Strings(wantEdges)
	if !reflect.DeepEqual(gotEdges, wantEdges) {
		return fmt.Errorf("edge projection differs: got %v want %v", gotEdges, wantEdges)
	}
	if r.LocalValidity != want.LocalValidity || r.Coverage != want.Coverage || r.TranslationEligibility != want.TranslationEligibility {
		return fmt.Errorf("classification differs: validity=%s coverage=%s translation=%s", r.LocalValidity, r.Coverage, r.TranslationEligibility)
	}
	if len(r.Conflicts) < want.MinimumConflicts || len(r.Failures) != want.DecodeFailures {
		return fmt.Errorf("conflicts/failures differ: %d/%d", len(r.Conflicts), len(r.Failures))
	}
	if r.CPUQualification != "not-established" || r.ExecutionEligibility != "not-established" {
		return fmt.Errorf("recovery cannot certify CPU or execution")
	}
	if r.SourceKey == "" || r.RecoveryKey == "" {
		return fmt.Errorf("missing input identity")
	}
	return nil
}

func checkIdentityRelation(first, current Report, relation string) error {
	switch relation {
	case "":
		return nil
	case "same-instructions-new-recovery":
		if first.SourceKey != current.SourceKey || first.RecoveryKey == current.RecoveryKey || len(first.Instructions) != len(current.Instructions) {
			return fmt.Errorf("incremental discovery/annotation failed identity boundary")
		}
		for i := range first.Instructions {
			if first.Instructions[i].ID != current.Instructions[i].ID {
				return fmt.Errorf("unchanged instruction identity changed")
			}
		}
	case "changed-source-and-recovery":
		if first.SourceKey == current.SourceKey || first.RecoveryKey == current.RecoveryKey {
			return fmt.Errorf("content change reused input identity")
		}
		for i := range first.Instructions {
			if first.Instructions[i].ID == current.Instructions[i].ID {
				return fmt.Errorf("content change reused snapshot-bound instruction")
			}
		}
	default:
		return fmt.Errorf("unknown identity relation %q", relation)
	}
	return nil
}

// This validates the published v1 identity/byte contract independently of the
// graph walk. Historical verification does not run a different current engine
// and call that a historical producer replay.
func checkReportIntegrity(input Input, report Report) error {
	source, recovery, fragment := inputKeys(input)
	if report.DecoderVersion != decoderVersion || report.SourceKey != source || report.RecoveryKey != recovery || report.FragmentSHA256 != fragment || !reflect.DeepEqual(report.Entries, canonicalEntries(input.Entries)) {
		return fmt.Errorf("report input identity mismatch")
	}
	owners := make([]bool, len(input.Bytes))
	byRVA := map[uint64]Instruction{}
	for _, inst := range report.Instructions {
		if inst.RVA < input.BaseRVA || inst.RVA-input.BaseRVA >= uint64(len(input.Bytes)) || inst.Size == 0 || inst.Size > uint64(len(input.Bytes))-(inst.RVA-input.BaseRVA) {
			return fmt.Errorf("reported instruction extent outside input")
		}
		offset := inst.RVA - input.BaseRVA
		encoded := hex.EncodeToString(input.Bytes[offset : offset+inst.Size])
		if inst.BytesHex != encoded || inst.ID != identity("rec1-instruction-v1", source, inst.RVA, inst.Size, encoded) {
			return fmt.Errorf("reported instruction byte/identity mismatch")
		}
		if inst.SemanticStatus != "not-established" && inst.SemanticStatus != "unsupported-in-pilot" {
			return fmt.Errorf("unsupported semantic success assertion")
		}
		for i := offset; i < offset+inst.Size; i++ {
			owners[i] = true
		}
		byRVA[inst.RVA] = inst
	}

	ambiguous := map[uint64]bool{}
	conflicts := []Conflict{}
	for i, a := range report.Instructions {
		expectedProvenance := []Entry{}
		for _, e := range report.Entries {
			if e.RVA == a.RVA {
				expectedProvenance = append(expectedProvenance, e)
			}
		}
		for _, e := range report.Edges {
			if e.TargetRVA != nil && *e.TargetRVA == a.RVA {
				if source, ok := byRVA[e.SourceRVA]; ok {
					expectedProvenance = append(expectedProvenance, Entry{RVA: source.RVA, Kind: "decoded-" + e.Kind, Source: source.ID})
				}
			}
		}
		if !reflect.DeepEqual(canonicalEntries(a.Provenance), canonicalEntries(expectedProvenance)) {
			return fmt.Errorf("missing or unexplained recovery provenance")
		}
		semantic := "not-established"
		if a.Mnemonic == "cpuid" {
			semantic = "unsupported-in-pilot"
		}
		if a.SemanticStatus != semantic {
			return fmt.Errorf("semantic status differs from independent form expectation")
		}
		for _, b := range report.Instructions[i+1:] {
			start := max(a.RVA, b.RVA)
			end := min(a.RVA+a.Size, b.RVA+b.Size)
			if start < end {
				conflicts = append(conflicts, Conflict{FirstRVA: a.RVA, SecondRVA: b.RVA, StartRVA: start, EndRVA: end, Reason: "overlapping instruction interpretations"})
				ambiguous[a.RVA] = true
				ambiguous[b.RVA] = true
			}
		}
	}
	if !reflect.DeepEqual(report.Conflicts, conflicts) {
		return fmt.Errorf("overlap conflict inventory differs from instruction extents")
	}
	assigned := map[uint64]bool{}
	for _, block := range report.Blocks {
		if len(block.InstructionRVAs) == 0 {
			return fmt.Errorf("empty retained block")
		}
		ids := make([]string, 0, len(block.InstructionRVAs))
		validity, eligibility := "valid", "not-established"
		for index, rva := range block.InstructionRVAs {
			if index > 0 {
				prior := byRVA[block.InstructionRVAs[index-1]]
				if prior.Flow != "sequential" || prior.RVA+prior.Size != rva {
					return fmt.Errorf("block instructions are not consecutive straight-line code")
				}
			}
			if assigned[rva] {
				return fmt.Errorf("instruction assigned to multiple blocks")
			}
			assigned[rva] = true
			if ambiguous[rva] {
				validity, eligibility = "ambiguous", "blocked-ambiguous"
			} else if byRVA[rva].Mnemonic == "cpuid" && validity != "ambiguous" {
				eligibility = "blocked-unsupported-instruction"
			}
			inst, ok := byRVA[rva]
			if !ok {
				return fmt.Errorf("block names missing instruction")
			}
			ids = append(ids, inst.ID)
		}
		first := byRVA[block.InstructionRVAs[0]]
		last := byRVA[block.InstructionRVAs[len(block.InstructionRVAs)-1]]
		if block.StartRVA != first.RVA || block.EndRVA != last.RVA+last.Size || block.ID != identity("rec1-block-v1", source, block.StartRVA, block.EndRVA, ids) {
			return fmt.Errorf("retained block identity/extent mismatch")
		}
		if block.LocalValidity != validity || block.TranslationEligibility != eligibility {
			return fmt.Errorf("block recovery/eligibility status differs")
		}
	}
	if len(assigned) != len(report.Instructions) {
		return fmt.Errorf("recovered instructions omitted from blocks")
	}
	ranges := []UnclaimedRange{}
	for offset := 0; offset < len(owners); {
		if owners[offset] {
			offset++
			continue
		}
		start := offset
		for offset < len(owners) && !owners[offset] {
			offset++
		}
		ranges = append(ranges, UnclaimedRange{StartRVA: input.BaseRVA + uint64(start), EndRVA: input.BaseRVA + uint64(offset)})
	}
	if !reflect.DeepEqual(report.Unclaimed, ranges) {
		return fmt.Errorf("unclaimed executable bytes differ")
	}
	inRangeFailures := 0
	for _, failure := range report.Failures {
		if failure.RVA >= input.BaseRVA && failure.RVA < input.BaseRVA+uint64(len(input.Bytes)) {
			inRangeFailures++
		}
	}
	if report.DecodeAttempts != len(report.Instructions)+inRangeFailures {
		return fmt.Errorf("decode accounting differs")
	}
	unresolved := 0
	requests := len(report.Entries)
	for _, edge := range report.Edges {
		switch edge.TargetStatus {
		case "unresolved", "outside-region", "decode-unavailable", "ambiguous", "return-unproven":
			unresolved++
		}
		if edge.TargetRVA != nil && *edge.TargetRVA >= input.BaseRVA && *edge.TargetRVA < input.BaseRVA+uint64(len(input.Bytes)) {
			requests++
		}
	}
	if report.UnresolvedDestinations != unresolved || report.RepeatedRequests != requests-len(report.Instructions)-len(report.Failures) {
		return fmt.Errorf("destination/discovery request accounting differs")
	}
	return nil
}

// This is a research extraction from the retained production-rejected PE,
// checked through Go's independent PE reader. It does not create a runtime map.
func checkSpecimen(m fixtureManifest, f fixture, raw []byte) error {
	if f.Specimen == nil {
		return nil
	}
	spec := f.Specimen
	if shaBytes(raw) != spec.SHA256 || f.ImageID != "sha256:"+spec.SHA256 {
		return fmt.Errorf("specimen image hash differs")
	}
	file, err := pe.NewFile(bytes.NewReader(raw))
	if err != nil {
		return err
	}
	defer file.Close()
	header, ok := file.OptionalHeader.(*pe.OptionalHeader64)
	if !ok || header.ImageBase != spec.ImageBase || file.Machine != pe.IMAGE_FILE_MACHINE_AMD64 {
		return fmt.Errorf("specimen architecture/image base differs")
	}
	section := file.Section(spec.Section)
	if section == nil || section.Offset != spec.FileOffset || uint64(spec.FileOffset)+uint64(spec.Bytes) > uint64(len(raw)) || section.Characteristics&pe.IMAGE_SCN_MEM_EXECUTE == 0 {
		return fmt.Errorf("specimen executable section mapping differs")
	}
	for _, c := range f.Cases {
		expected, _ := hex.DecodeString(c.BytesHex)
		if caseBase(m, c) != uint64(section.VirtualAddress) || !bytes.Equal(expected, raw[uint64(spec.FileOffset):uint64(spec.FileOffset)+uint64(spec.Bytes)]) {
			return fmt.Errorf("pilot input is not retained rejected specimen slice")
		}
	}
	return nil
}
