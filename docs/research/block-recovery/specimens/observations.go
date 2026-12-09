package main

import (
	"bytes"
	"crypto/sha256"
	"debug/pe"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"sort"
	"strings"
)

const specimenDirectory = "docs/research/block-recovery/specimens"
const observationContractPath = specimenDirectory + "/expected-observations.json"

var observationValidatorPaths = []string{
	specimenDirectory + "/reproduce.go",
	specimenDirectory + "/observations.go",
	specimenDirectory + "/verify_observations.go",
	observationContractPath,
}

type historicalSource struct {
	Path     string `json:"path"`
	Revision string `json:"revision"`
	SHA256   string `json:"sha256"`
}

type expectedInstruction struct {
	RVA    uint32 `json:"rva"`
	Opcode string `json:"opcode"`
	Bytes  string `json:"bytes"`
	Size   uint32 `json:"size"`
}

type productionCounts struct {
	Functions int64 `json:"functions"`
	Blocks    int64 `json:"blocks"`
	Steps     int64 `json:"instructions"`
	Edges     int64 `json:"intraprocedural_edges"`
}

type expectedRejection struct {
	Code             string              `json:"code"`
	Stage            string              `json:"stage"`
	Category         string              `json:"category"`
	CallerRVA        uint32              `json:"caller_rva"`
	Call             expectedInstruction `json:"call_instruction"`
	LeafRVA          uint32              `json:"target_leaf_rva"`
	Rejected         expectedInstruction `json:"rejected_instruction"`
	OwnerRVA         uint32              `json:"overlap_owner_rva"`
	OwnerCallSiteRVA uint32              `json:"owner_call_site_rva"`
}

type productionExpectation struct {
	Input           string             `json:"input"`
	SHA256          string             `json:"sha256"`
	Status          string             `json:"status"`
	EntryRVA        uint32             `json:"entry_rva"`
	ProbeRVA        uint32             `json:"probe_rva"`
	ProbeFileOffset uint32             `json:"probe_file_offset"`
	RegionHex       string             `json:"region_hex"`
	CallTargets     []uint32           `json:"call_targets"`
	SourceTest      string             `json:"source_test"`
	Counts          *productionCounts  `json:"counts,omitempty"`
	Rejection       *expectedRejection `json:"rejection,omitempty"`
}

type productionObservationContract struct {
	Schema           string                  `json:"schema"`
	BaselineRevision string                  `json:"baseline_revision"`
	ImageBase        uint64                  `json:"image_base"`
	EvidenceSources  []historicalSource      `json:"evidence_sources"`
	Specimens        []productionExpectation `json:"specimens"`
	Limitations      []string                `json:"limitations"`
}

// The result labels derived legacy observations instead of inventing raw fields.
type validatedProductionObservation struct {
	Input                  string             `json:"input"`
	Status                 string             `json:"status"`
	Counts                 *productionCounts  `json:"counts,omitempty"`
	Rejection              *expectedRejection `json:"validated_rejection,omitempty"`
	DerivedEvidence        []string           `json:"derived_evidence,omitempty"`
	AbsentStructuredFields []string           `json:"absent_structured_fields,omitempty"`
}

func digestBytes(raw []byte) string {
	digest := sha256.Sum256(raw)
	return hex.EncodeToString(digest[:])
}

// Reject duplicate keys before decoding: a last-writer-wins JSON object could
// otherwise conceal a contradictory count, status or diagnostic field.
func uniqueJSONValue(decoder *json.Decoder) error {
	token, err := decoder.Token()
	if err != nil {
		return err
	}
	delimiter, compound := token.(json.Delim)
	if !compound {
		return nil
	}
	if delimiter != '{' && delimiter != '[' {
		return fmt.Errorf("unexpected JSON delimiter %q", delimiter)
	}
	seen := map[string]bool{}
	for decoder.More() {
		if delimiter == '{' {
			key, err := decoder.Token()
			if err != nil {
				return err
			}
			name, ok := key.(string)
			// All keys in the frozen schemas are canonical lower-case names.
			// Reject case aliases that encoding/json would otherwise merge when
			// decoding a struct (for example status and Status in a receipt).
			if !ok || name != strings.ToLower(name) || seen[name] {
				return fmt.Errorf("duplicate or invalid JSON object key %v", key)
			}
			seen[name] = true
		}
		if err := uniqueJSONValue(decoder); err != nil {
			return err
		}
	}
	_, err = decoder.Token()
	return err
}

func strictObservationJSON(raw []byte, target any) error {
	if len(raw) > 4<<20 {
		return fmt.Errorf("observation JSON exceeds the 4 MiB research bound")
	}
	decoder := json.NewDecoder(bytes.NewReader(raw))
	decoder.UseNumber()
	if err := uniqueJSONValue(decoder); err != nil {
		return err
	}
	if _, err := decoder.Token(); err != io.EOF {
		return fmt.Errorf("trailing observation JSON")
	}
	decoder = json.NewDecoder(bytes.NewReader(raw))
	decoder.DisallowUnknownFields()
	return decoder.Decode(target)
}

func loadProductionObservationContract(root string) (productionObservationContract, error) {
	var contract productionObservationContract
	raw, err := os.ReadFile(filepath.Join(root, observationContractPath))
	if err != nil {
		return contract, err
	}
	if err := strictObservationJSON(raw, &contract); err != nil {
		return contract, fmt.Errorf("expected observation contract: %w", err)
	}
	if contract.Schema != "rec1-production-observations-v1" || len(contract.Specimens) != 4 || contract.BaselineRevision != baseline {
		return contract, fmt.Errorf("unsupported or incomplete production observation contract")
	}
	return contract, nil
}

func sourceObject(root, revision, path string) ([]byte, error) {
	if !regexp.MustCompile(`^[0-9a-f]{40}$`).MatchString(revision) || path == "" || filepath.IsAbs(path) || filepath.ToSlash(filepath.Clean(path)) != path || strings.HasPrefix(path, "../") {
		return nil, fmt.Errorf("invalid historical source identity")
	}
	cmd := exec.Command("git", "show", revision+":"+path)
	cmd.Dir = root
	raw, err := cmd.Output()
	if err != nil {
		return nil, fmt.Errorf("historical source object unavailable: %s:%s", revision, path)
	}
	return raw, nil
}

// This checks the independent expectation inputs, not the captured observations.
// Instruction/count expectations come from the frozen recipe and source review.
func validateProductionExpectationInputs(root string, contract productionObservationContract) error {
	var codeMap []byte
	for _, source := range contract.EvidenceSources {
		raw, err := sourceObject(root, source.Revision, source.Path)
		if err != nil {
			return err
		}
		if digestBytes(raw) != source.SHA256 {
			return fmt.Errorf("expectation source identity mismatch: %s", source.Path)
		}
		if source.Path == "compiler/src/diagnostics.def" && source.Revision == contract.BaselineRevision {
			codeMap = raw
		}
	}
	mapping := regexp.MustCompile(`FORGE_FAILURE\(UnsupportedControlFlow, "([^"]+)", "([^"]+)", "([^"]+)"`).FindSubmatch(codeMap)
	if len(mapping) != 4 {
		return fmt.Errorf("pinned diagnostic category contract is unavailable")
	}
	seen := map[string]bool{}
	for _, expected := range contract.Specimens {
		if seen[expected.Input] || filepath.Base(expected.Input) != expected.Input {
			return fmt.Errorf("duplicate or invalid expected specimen identity")
		}
		seen[expected.Input] = true
		raw, err := os.ReadFile(filepath.Join(root, specimenDirectory, "inputs", expected.Input))
		if err != nil {
			return err
		}
		if err := validateExpectedSpecimen(raw, contract.ImageBase, expected); err != nil {
			return fmt.Errorf("%s: %w", expected.Input, err)
		}
		if rejected := expected.Rejection; rejected != nil {
			if rejected.Code != string(mapping[1]) || rejected.Stage != string(mapping[2]) || rejected.Category != string(mapping[3]) {
				return fmt.Errorf("%s: expected diagnostic disagrees with pinned code/category mapping", expected.Input)
			}
		}
	}
	return nil
}

func validateExpectedSpecimen(raw []byte, imageBase uint64, expected productionExpectation) error {
	if digestBytes(raw) != expected.SHA256 {
		return fmt.Errorf("frozen PE identity differs from independent expectation")
	}
	file, err := pe.NewFile(bytes.NewReader(raw))
	if err != nil {
		return err
	}
	defer file.Close()
	header, ok := file.OptionalHeader.(*pe.OptionalHeader64)
	if !ok || file.Machine != pe.IMAGE_FILE_MACHINE_AMD64 || header.ImageBase != imageBase {
		return fmt.Errorf("unexpected specimen image/mode")
	}
	probe := file.Section(".probe")
	if probe == nil || probe.VirtualAddress != expected.ProbeRVA || probe.Offset != expected.ProbeFileOffset || probe.Characteristics&0x20000000 == 0 {
		return fmt.Errorf("specimen .probe mapping differs from expectation")
	}
	region, err := hex.DecodeString(expected.RegionHex)
	if err != nil {
		return err
	}
	readRVA := func(rva uint32, length int) ([]byte, error) {
		for _, section := range file.Sections {
			if rva < section.VirtualAddress {
				continue
			}
			delta := uint64(rva) - uint64(section.VirtualAddress)
			if delta+uint64(length) > uint64(section.Size) || delta+uint64(length) > uint64(section.VirtualSize) {
				continue
			}
			offset := uint64(section.Offset) + delta
			if offset+uint64(length) <= uint64(len(raw)) {
				return raw[offset : offset+uint64(length)], nil
			}
		}
		return nil, fmt.Errorf("expected instruction outside file-backed specimen")
	}
	actual, err := readRVA(expected.ProbeRVA, len(region))
	if err != nil || !bytes.Equal(actual, region) {
		return fmt.Errorf("specimen region bytes differ from expectation")
	}
	if len(expected.CallTargets) != 2 {
		return fmt.Errorf("expected two independently specified CALL targets")
	}
	for index, target := range expected.CallTargets {
		rva := expected.EntryRVA + 6 + uint32(index)*5
		instruction, err := readRVA(rva, 5)
		if err != nil || instruction[0] != 0xe8 || int64(rva)+5+int64(int32(binary.LittleEndian.Uint32(instruction[1:]))) != int64(target) {
			return fmt.Errorf("fixture CALL displacement contradicts expected entry provenance")
		}
	}
	if expected.Status == "recovered" {
		if expected.Counts == nil || expected.Rejection != nil {
			return fmt.Errorf("contradictory expected success contract")
		}
		return nil
	}
	if expected.Status != "rejected" || expected.Counts != nil || expected.Rejection == nil {
		return fmt.Errorf("contradictory expected rejection contract")
	}
	for _, instruction := range []expectedInstruction{expected.Rejection.Call, expected.Rejection.Rejected} {
		encoded, err := hex.DecodeString(instruction.Bytes)
		if err != nil || uint32(len(encoded)) != instruction.Size {
			return fmt.Errorf("expected instruction has inconsistent byte extent")
		}
		actual, err := readRVA(instruction.RVA, len(encoded))
		if err != nil || !bytes.Equal(actual, encoded) {
			return fmt.Errorf("expected diagnostic instruction disagrees with PE bytes")
		}
	}
	return nil
}

func expectString(fields map[string]json.RawMessage, key, expected string) error {
	var value *string
	if raw, ok := fields[key]; !ok || json.Unmarshal(raw, &value) != nil || value == nil || *value != expected {
		return fmt.Errorf("field %q is missing or differs from independent expectation", key)
	}
	return nil
}

func expectInteger(fields map[string]json.RawMessage, key string, expected int64) error {
	var value *int64
	if raw, ok := fields[key]; !ok || json.Unmarshal(raw, &value) != nil || value == nil || *value != expected {
		return fmt.Errorf("field %q is missing or differs from independent expectation", key)
	}
	return nil
}

func expectedRejectionMessage(rejected expectedRejection) string {
	return fmt.Sprintf("0x%x: %s [%s]: cannot recover leaf at 0x%x: 0x%x: %s [%s]: candidate overlaps decoded function 0x%x called at 0x%x",
		rejected.Call.RVA, rejected.Call.Opcode, rejected.Call.Bytes, rejected.LeafRVA,
		rejected.Rejected.RVA, rejected.Rejected.Opcode, rejected.Rejected.Bytes, rejected.OwnerRVA, rejected.OwnerCallSiteRVA)
}

// The one acceptance function for fresh capture and retained revalidation.
// It validates this frozen observer format, never production admission policy.
func validateProductionObservations(raw []byte, contract productionObservationContract) ([]validatedProductionObservation, error) {
	var rows []map[string]json.RawMessage
	if err := strictObservationJSON(raw, &rows); err != nil {
		return nil, err
	}
	if len(rows) != len(contract.Specimens) || len(rows) != 4 {
		return nil, fmt.Errorf("production observation inventory must contain all four specimens")
	}
	expectedByName := map[string]productionExpectation{}
	for _, expected := range contract.Specimens {
		if _, exists := expectedByName[expected.Input]; exists {
			return nil, fmt.Errorf("duplicate expected specimen identity")
		}
		expectedByName[expected.Input] = expected
	}
	seen := map[string]bool{}
	validated := []validatedProductionObservation{}
	for _, row := range rows {
		var name string
		if err := json.Unmarshal(row["input"], &name); err != nil || seen[name] {
			return nil, fmt.Errorf("missing or duplicate specimen result")
		}
		expected, exists := expectedByName[name]
		if !exists {
			return nil, fmt.Errorf("unexpected specimen identity %q", name)
		}
		seen[name] = true
		result, err := validateProductionRow(row, expected)
		if err != nil {
			return nil, fmt.Errorf("%s: %w", name, err)
		}
		validated = append(validated, result)
	}
	sort.Slice(validated, func(i, j int) bool { return validated[i].Input < validated[j].Input })
	return validated, nil
}

func validateProductionRow(row map[string]json.RawMessage, expected productionExpectation) (validatedProductionObservation, error) {
	result := validatedProductionObservation{Input: expected.Input, Status: expected.Status}
	allowed := strings.Fields("input status entry_rva probe_rva probe_file_offset source_test parse_analyze_recover_nanoseconds")
	stringsExpected := map[string]string{"input": expected.Input, "status": expected.Status, "source_test": expected.SourceTest}
	integersExpected := map[string]int64{"entry_rva": int64(expected.EntryRVA), "probe_rva": int64(expected.ProbeRVA), "probe_file_offset": int64(expected.ProbeFileOffset)}
	if expected.Counts != nil {
		allowed = append(allowed, "functions", "blocks", "instructions", "intraprocedural_edges")
		integersExpected["functions"], integersExpected["blocks"] = expected.Counts.Functions, expected.Counts.Blocks
		integersExpected["instructions"], integersExpected["intraprocedural_edges"] = expected.Counts.Steps, expected.Counts.Edges
		result.Counts = expected.Counts
	} else if rejected := expected.Rejection; rejected != nil {
		allowed = append(allowed, "code", "message", "opcode", "bytes", "instruction_rva", "branch_target", "category", "stage", "caller_rva", "call_site_rva")
		stringsExpected["code"], stringsExpected["message"] = rejected.Code, expectedRejectionMessage(*rejected)
		stringsExpected["opcode"], stringsExpected["bytes"] = rejected.Call.Opcode, rejected.Call.Bytes
		integersExpected["instruction_rva"], integersExpected["branch_target"] = int64(rejected.Call.RVA), int64(rejected.LeafRVA)
		for key, value := range map[string]string{"category": rejected.Category, "stage": rejected.Stage} {
			if _, present := row[key]; present {
				stringsExpected[key] = value
			} else {
				result.AbsentStructuredFields = append(result.AbsentStructuredFields, key)
			}
		}
		for key, value := range map[string]uint32{"caller_rva": rejected.CallerRVA, "call_site_rva": rejected.Call.RVA} {
			if _, present := row[key]; present {
				integersExpected[key] = int64(value)
			} else {
				result.AbsentStructuredFields = append(result.AbsentStructuredFields, key)
			}
		}
		result.Rejection = rejected
		result.DerivedEvidence = []string{"category/stage: pinned diagnostic-code mapping", "caller: entry_rva plus frozen fixture CALL provenance", "call site: outer instruction_rva/opcode/bytes", "rejected RET and owner: exact legacy nested diagnostic plus frozen PE bytes"}
		sort.Strings(result.AbsentStructuredFields)
	} else {
		return result, fmt.Errorf("expected contract has no outcome payload")
	}
	for key := range row {
		found := false
		for _, permitted := range allowed {
			found = found || key == permitted
		}
		if !found {
			return result, fmt.Errorf("unexpected or contradictory field %q", key)
		}
	}
	for key, value := range stringsExpected {
		if err := expectString(row, key, value); err != nil {
			return result, err
		}
	}
	for key, value := range integersExpected {
		if err := expectInteger(row, key, value); err != nil {
			return result, err
		}
	}
	var duration *int64
	if json.Unmarshal(row["parse_analyze_recover_nanoseconds"], &duration) != nil || duration == nil || *duration < 0 {
		return result, fmt.Errorf("missing or invalid recovery duration")
	}
	return result, nil
}
