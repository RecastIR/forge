package main

import (
	"bytes"
	"debug/pe"
	"encoding/binary"
	"encoding/hex"
	"fmt"
)

const textOffset = 0x200
const dataOffset = 0x600
const imageBase = uint64(0x140000000)

// One exact fixture operation, not a general patch interface. Return no derived
// bytes on a failed precondition, and never borrow mutable result storage.
func transformConstant(input []byte, requiredIdentity string, expected byte) ([]byte, string) {
	if digest(input) != requiredIdentity {
		return nil, "rejected-image-identity"
	}
	if len(input) != 0x800 || input[textOffset] != 0xb8 || input[textOffset+5] != 0xc3 {
		return nil, "rejected-fixture-structure"
	}
	if input[textOffset+1] != expected {
		return nil, "rejected-original-bytes"
	}
	result := bytes.Clone(input)
	result[textOffset+1] = 42
	return result, "transformed"
}

// This is a fixture constructor, not a general PE writer. .rdata contains one
// RUNTIME_FUNCTION and its empty leaf UNWIND_INFO; no imports or relocations.
func fixture() []byte {
	b := make([]byte, 0x800)
	u16 := func(at int, value uint16) { binary.LittleEndian.PutUint16(b[at:], value) }
	u32 := func(at int, value uint32) { binary.LittleEndian.PutUint32(b[at:], value) }
	u64 := func(at int, value uint64) { binary.LittleEndian.PutUint64(b[at:], value) }
	copy(b, "MZ")
	u32(0x3c, 0x80)
	copy(b[0x80:], "PE\x00\x00")
	u16(0x84, 0x8664)
	u16(0x86, 3)
	u16(0x94, 240)
	u16(0x96, 0x23)
	o := 0x98
	u16(o, 0x20b)
	u32(o+4, 0x200)
	u32(o+8, 0x400)
	u32(o+16, 0x1000)
	u32(o+20, 0x1000)
	u64(o+24, imageBase)
	u32(o+32, 0x1000)
	u32(o+36, 0x200)
	u16(o+40, 6)
	u16(o+48, 6)
	u32(o+56, 0x4000)
	u32(o+60, 0x200)
	u16(o+68, 3)
	u16(o+70, 0x100)
	u64(o+72, 0x100000)
	u64(o+80, 0x1000)
	u64(o+88, 0x100000)
	u64(o+96, 0x1000)
	u32(o+108, 16)
	u32(o+112+3*8, 0x2000)
	u32(o+112+3*8+4, 12)

	section := func(index int, name string, size, rva, offset, flags uint32) {
		at := 0x188 + index*40
		copy(b[at:], name)
		u32(at+8, size)
		u32(at+12, rva)
		u32(at+16, 0x200)
		u32(at+20, offset)
		u32(at+36, flags)
	}
	section(0, ".text", 0x20, 0x1000, textOffset, 0x60000020)
	section(1, ".rdata", 0x14, 0x2000, 0x400, 0x40000040)
	section(2, ".data", 0x10, 0x3000, dataOffset, 0xc0000040)
	copy(b[textOffset:], []byte{0xb8, 40, 0, 0, 0, 0xc3}) // mov eax,40; ret
	copy(b[textOffset+0x10:], []byte{0xeb, 4, 0x90, 0x90, 0x90, 0x90, 0xc3})
	u32(0x400, 0x1000)
	u32(0x404, 0x1006)
	u32(0x408, 0x2010)
	b[0x410] = 1
	b[dataOffset] = 1
	return b
}

type ImageFacts struct {
	Machine      uint16   `json:"machine"`
	Base         uint64   `json:"base"`
	Entry        uint32   `json:"entry_rva"`
	Sections     []string `json:"sections"`
	TextOffset   uint32   `json:"text_file_offset"`
	TextFlags    uint32   `json:"text_flags"`
	Function     []uint32 `json:"runtime_function"`
	EntryBytes   string   `json:"entry_bytes"`
	Immediate    uint32   `json:"immediate"`
	Instructions []uint32 `json:"fixture_instruction_starts"`
}

func inspectImage(b []byte) (ImageFacts, error) {
	var facts ImageFacts
	p, err := pe.NewFile(bytes.NewReader(b))
	if err != nil {
		return facts, err
	}
	defer p.Close()
	o, ok := p.OptionalHeader.(*pe.OptionalHeader64)
	if !ok || p.Machine != pe.IMAGE_FILE_MACHINE_AMD64 || o.AddressOfEntryPoint != 0x1000 {
		return facts, fmt.Errorf("unexpected fixture PE profile")
	}
	if len(b) != 0x800 || len(p.Sections) != 3 || o.SizeOfHeaders != 0x200 || o.SizeOfImage != 0x4000 {
		return facts, fmt.Errorf("unexpected fixture image bounds")
	}
	facts = ImageFacts{Machine: p.Machine, Base: o.ImageBase, Entry: o.AddressOfEntryPoint}
	for _, section := range p.Sections {
		if uint64(section.Offset)+uint64(section.Size) > uint64(len(b)) {
			return facts, fmt.Errorf("section outside fixture")
		}
		facts.Sections = append(facts.Sections, section.Name)
	}
	if p.Section(".text") == nil || p.Section(".rdata") == nil || p.Section(".data") == nil {
		return facts, fmt.Errorf("fixture section missing")
	}
	t := p.Section(".text")
	facts.TextOffset, facts.TextFlags = t.Offset, t.Characteristics
	if t.Offset != textOffset || t.VirtualAddress != 0x1000 || t.Size != 0x200 || t.Characteristics != 0x60000020 {
		return facts, fmt.Errorf("unexpected text bounds or permissions")
	}
	if o.DataDirectory[3].VirtualAddress != 0x2000 || o.DataDirectory[3].Size != 12 || b[0x410] != 1 {
		return facts, fmt.Errorf("unexpected leaf unwind metadata")
	}
	for _, at := range []int{0x400, 0x404, 0x408} {
		facts.Function = append(facts.Function, binary.LittleEndian.Uint32(b[at:]))
	}
	if fmt.Sprint(facts.Function) != "[4096 4102 8208]" || b[textOffset] != 0xb8 || b[textOffset+5] != 0xc3 {
		return facts, fmt.Errorf("unexpected fixture function encoding")
	}
	facts.EntryBytes = hex.EncodeToString(b[textOffset : textOffset+6])
	facts.Immediate = binary.LittleEndian.Uint32(b[textOffset+1:])
	// Authored fixture annotations, independently checked against objdump in
	// the retained capture; not recovered boundaries or CPU qualification.
	facts.Instructions = []uint32{0x1000, 0x1005, 0x1010, 0x1012, 0x1013, 0x1014, 0x1015, 0x1016}
	return facts, nil
}

type TargetRequest struct {
	Case       string `json:"case"`
	Image      string `json:"image"`
	Identity   string `json:"required_image_sha256"`
	Mode       string `json:"mode"`
	Address    uint64 `json:"address"`
	Expected   string `json:"expected_bytes"`
	Boundaries []int  `json:"fixture_boundaries"`
}

type TargetResult struct {
	Request TargetRequest `json:"request"`
	Matches []int         `json:"matches"`
	Outcome string        `json:"outcome"`
	Offset  int           `json:"offset"`
}

// The only search space is this 32-byte authored text section. Inputs and work
// are bounded; this is deliberately not a production scanner or PE RVA mapper.
func resolveTarget(request TargetRequest, image []byte) TargetResult {
	result := TargetResult{Request: request, Matches: []int{}, Offset: -1}
	if digest(image) != request.Identity {
		result.Outcome = "rejected-image-identity"
		return result
	}
	pattern, err := hex.DecodeString(request.Expected)
	if err != nil || len(pattern) == 0 || len(pattern) > 32 || len(image) != 0x800 {
		result.Outcome = "rejected-input"
		return result
	}
	if request.Mode == "signature" {
		for offset := textOffset; offset+len(pattern) <= textOffset+32; offset++ {
			if bytes.Equal(image[offset:offset+len(pattern)], pattern) {
				result.Matches = append(result.Matches, offset)
			}
		}
	} else {
		address := request.Address
		if request.Mode == "va" {
			base := binary.LittleEndian.Uint64(image[0xb0:])
			if address < base {
				result.Outcome = "rejected-missing-target"
				return result
			}
			address -= base
		} else if request.Mode != "rva" {
			result.Outcome = "rejected-input"
			return result
		}
		if address < 0x1000 || address >= 0x1020 || address-0x1000+uint64(len(pattern)) > 32 {
			result.Outcome = "rejected-missing-target"
			return result
		}
		result.Matches = append(result.Matches, textOffset+int(address-0x1000))
	}
	if len(result.Matches) == 0 {
		result.Outcome = "rejected-missing-target"
		return result
	}
	if len(result.Matches) != 1 {
		result.Outcome = "rejected-ambiguous-target"
		return result
	}
	result.Offset = result.Matches[0]
	boundary := false
	for _, at := range request.Boundaries {
		boundary = boundary || at == result.Offset
	}
	if !boundary {
		result.Outcome = "rejected-instruction-boundary"
		return result
	}
	if !bytes.Equal(image[result.Offset:result.Offset+len(pattern)], pattern) {
		result.Outcome = "rejected-original-bytes"
		return result
	}
	result.Outcome = "resolved"
	return result
}

func targetExperiments(original []byte) (map[string][]byte, []TargetResult) {
	ambiguous := bytes.Clone(original)
	copy(ambiguous[textOffset+0x10:], original[textOffset:textOffset+6])
	rebased := bytes.Clone(original)
	binary.LittleEndian.PutUint64(rebased[0xb0:], imageBase+0x100000)
	version := bytes.Clone(original)
	version[dataOffset] = 99
	images := map[string][]byte{"original.exe": original, "ambiguous.exe": ambiguous, "rebased.exe": rebased, "wrong-version.exe": version}
	base := TargetRequest{Image: "original.exe", Identity: digest(original), Mode: "rva", Address: 0x1000, Expected: "b828000000c3", Boundaries: []int{textOffset, textOffset + 5, textOffset + 0x10}}
	requests := make([]TargetRequest, 8)
	for i := range requests {
		requests[i] = base
	}
	requests[0].Case = "exact-rva"
	requests[1].Case, requests[1].Mode, requests[1].Expected = "missing-signature", "signature", "ba01020304"
	requests[2].Case, requests[2].Image, requests[2].Identity, requests[2].Mode = "ambiguous-signature", "ambiguous.exe", digest(ambiguous), "signature"
	requests[3].Case, requests[3].Address, requests[3].Expected = "interior-instruction", 0x1001, "28"
	requests[4].Case, requests[4].Expected = "unexpected-bytes", "b82a000000c3"
	requests[5].Case, requests[5].Image = "wrong-version", "wrong-version.exe"
	requests[6].Case, requests[6].Image, requests[6].Identity = "rebased-rva", "rebased.exe", digest(rebased)
	requests[7].Case, requests[7].Image, requests[7].Identity, requests[7].Mode, requests[7].Address = "rebased-old-va", "rebased.exe", digest(rebased), "va", imageBase+0x1000
	var results []TargetResult
	for _, request := range requests {
		results = append(results, resolveTarget(request, images[request.Image]))
	}
	return images, results
}
