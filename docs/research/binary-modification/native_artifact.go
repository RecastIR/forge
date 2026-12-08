package main

import (
	"bytes"
	"debug/elf"
	"encoding/binary"
	"fmt"
	"math"
	"reflect"
)

// Independently selected from the reviewed b95fd0b1277b5ac79233b6fa5bedec29e55f7d84
// Git object f34f628637be8d7ba754588b1d5b8c5884e1316e, not from capture metadata.
// The original bytes and the historical Git object were compared before these
// constants were established. This identifies one specimen, not a reproducible
// build, a proof of C/machine-code equivalence or execution attestation.
const historicalNativeSizeV1 int64 = 16128
const historicalNativeSHA256V1 = "ab66e96ded1992d46392958cfaaf172b3132f7c4fc28a9d813a1060bcfe6c7e1"

type NativeProgramHeaderFacts struct {
	Index      int    `json:"index"`
	Type       string `json:"type"`
	TypeCode   uint32 `json:"type_code"`
	Flags      uint32 `json:"flags"`
	FileOffset uint64 `json:"file_offset"`
	Address    uint64 `json:"virtual_address"`
	Physical   uint64 `json:"physical_address"`
	FileSize   uint64 `json:"file_size"`
	MemorySize uint64 `json:"memory_size"`
	Alignment  uint64 `json:"alignment"`
}

// These are reconstructed inspection facts. They are subsequent replay
// observations, not observations emitted by the original capture producer.
type NativeArtifactFacts struct {
	Identity               Identity                   `json:"identity"`
	Format                 string                     `json:"format"`
	Class                  string                     `json:"class"`
	Endianness             string                     `json:"endianness"`
	Type                   string                     `json:"type"`
	Machine                string                     `json:"machine"`
	Version                string                     `json:"version"`
	OSABI                  string                     `json:"os_abi"`
	ABIVersion             uint8                      `json:"abi_version"`
	Entry                  uint64                     `json:"entry"`
	HeaderSize             uint16                     `json:"header_size"`
	ProgramHeaderOffset    uint64                     `json:"program_header_offset"`
	ProgramHeaderEntrySize uint16                     `json:"program_header_entry_size"`
	ProgramHeaderCount     uint16                     `json:"program_header_count"`
	SectionHeaderOffset    uint64                     `json:"section_header_offset"`
	SectionHeaderEntrySize uint16                     `json:"section_header_entry_size"`
	SectionHeaderCount     uint16                     `json:"section_header_count"`
	StringTableIndex       uint16                     `json:"section_string_table_index"`
	ProgramHeaders         []NativeProgramHeaderFacts `json:"program_headers"`
	LoadableSegmentIndices []int                      `json:"loadable_segment_indices"`
	EntrySegmentIndex      int                        `json:"entry_segment_index"`
	EntryFileOffset        uint64                     `json:"entry_file_offset"`
	Interpreter            string                     `json:"interpreter"`
	TextAddress            uint64                     `json:"text_address"`
	TextFileOffset         uint64                     `json:"text_file_offset"`
	TextSize               uint64                     `json:"text_size"`
}

// A category lets regression controls distinguish substantive structure checks
// from the final specimen-identity check without depending on diagnostic prose.
type nativeArtifactError struct {
	Category string
	Detail   string
}

func (failure *nativeArtifactError) Error() string {
	return "historical native artifact " + failure.Category + ": " + failure.Detail
}

func nativeArtifactFailure(category, detail string) error {
	return &nativeArtifactError{Category: category, Detail: detail}
}

func nativeFileRange(offset, size uint64, fileSize int) bool {
	return offset <= uint64(fileSize) && size <= uint64(fileSize)-offset
}

func nativeRangesOverlap(first, firstSize, second, secondSize uint64) bool {
	// Callers first validate that both ends are representable.
	return firstSize != 0 && secondSize != 0 && first < second+secondSize && second < first+firstSize
}

func nativeProgramFacts(index int, header elf.ProgHeader) NativeProgramHeaderFacts {
	return NativeProgramHeaderFacts{Index: index, Type: header.Type.String(), TypeCode: uint32(header.Type), Flags: uint32(header.Flags), FileOffset: header.Off, Address: header.Vaddr, Physical: header.Paddr, FileSize: header.Filesz, MemorySize: header.Memsz, Alignment: header.Align}
}

// inspectNativeStructureV1 has no receipt input and performs no execution. Its
// deliberately bounded profile is the historical Linux x86-64 PIE specimen.
// It is not a general ELF validator, dynamic linker or executable loader.
func inspectNativeStructureV1(raw []byte) (NativeArtifactFacts, error) {
	var facts NativeArtifactFacts
	if len(raw) < 64 || len(raw) > 64*1024 || !bytes.Equal(raw[:4], []byte{0x7f, 'E', 'L', 'F'}) {
		return facts, nativeArtifactFailure("format", "requires a bounded complete ELF header")
	}
	if raw[elf.EI_CLASS] != byte(elf.ELFCLASS64) {
		return facts, nativeArtifactFailure("class", "requires ELF64")
	}
	if raw[elf.EI_DATA] != byte(elf.ELFDATA2LSB) {
		return facts, nativeArtifactFailure("endianness", "requires little-endian encoding")
	}
	order := binary.LittleEndian
	if raw[elf.EI_VERSION] != byte(elf.EV_CURRENT) || order.Uint32(raw[20:24]) != uint32(elf.EV_CURRENT) {
		return facts, nativeArtifactFailure("version", "ELF identification and header versions must be current")
	}
	if elf.Type(order.Uint16(raw[16:18])) != elf.ET_DYN {
		return facts, nativeArtifactFailure("type", "requires the reviewed position-independent executable profile")
	}
	if elf.Machine(order.Uint16(raw[18:20])) != elf.EM_X86_64 {
		return facts, nativeArtifactFailure("architecture", "requires EM_X86_64")
	}
	if raw[elf.EI_OSABI] != byte(elf.ELFOSABI_NONE) || raw[elf.EI_ABIVERSION] != 0 || !bytes.Equal(raw[9:16], make([]byte, 7)) || order.Uint32(raw[48:52]) != 0 {
		return facts, nativeArtifactFailure("header", "unexpected ABI, flags or reserved identification bytes")
	}

	facts = NativeArtifactFacts{Identity: identity(raw), Format: "ELF", Entry: order.Uint64(raw[24:32]), HeaderSize: order.Uint16(raw[52:54]), ProgramHeaderOffset: order.Uint64(raw[32:40]), ProgramHeaderEntrySize: order.Uint16(raw[54:56]), ProgramHeaderCount: order.Uint16(raw[56:58]), SectionHeaderOffset: order.Uint64(raw[40:48]), SectionHeaderEntrySize: order.Uint16(raw[58:60]), SectionHeaderCount: order.Uint16(raw[60:62]), StringTableIndex: order.Uint16(raw[62:64]), EntrySegmentIndex: -1}
	if facts.HeaderSize != 64 || facts.ProgramHeaderEntrySize != 56 || facts.SectionHeaderEntrySize != 64 || facts.ProgramHeaderCount == 0 || facts.ProgramHeaderCount > 32 || facts.SectionHeaderCount == 0 || facts.SectionHeaderCount > 64 || facts.StringTableIndex >= facts.SectionHeaderCount {
		return facts, nativeArtifactFailure("header", "invalid or unsupported header inventory")
	}
	if facts.ProgramHeaderOffset < uint64(facts.HeaderSize) || facts.SectionHeaderOffset < uint64(facts.HeaderSize) || !nativeFileRange(facts.ProgramHeaderOffset, uint64(facts.ProgramHeaderCount)*uint64(facts.ProgramHeaderEntrySize), len(raw)) || !nativeFileRange(facts.SectionHeaderOffset, uint64(facts.SectionHeaderCount)*uint64(facts.SectionHeaderEntrySize), len(raw)) {
		return facts, nativeArtifactFailure("header-bounds", "header table extends outside the retained file")
	}
	if nativeRangesOverlap(facts.ProgramHeaderOffset, uint64(facts.ProgramHeaderCount)*56, facts.SectionHeaderOffset, uint64(facts.SectionHeaderCount)*64) {
		return facts, nativeArtifactFailure("header-bounds", "program and section header tables overlap")
	}
	for index := uint64(0); index < uint64(facts.ProgramHeaderCount); index++ {
		header := raw[facts.ProgramHeaderOffset+index*56 : facts.ProgramHeaderOffset+(index+1)*56]
		offset, address := order.Uint64(header[8:16]), order.Uint64(header[16:24])
		fileSize, memorySize := order.Uint64(header[32:40]), order.Uint64(header[40:48])
		if !nativeFileRange(offset, fileSize, len(raw)) || memorySize > math.MaxUint64-address {
			return facts, nativeArtifactFailure("segment-bounds", "program-header extent exceeds file or virtual-address bounds")
		}
	}
	// Bound section inputs before debug/elf reads section names or any optional
	// section metadata. This profile has no compressed or extended-count tables.
	for index := uint64(0); index < uint64(facts.SectionHeaderCount); index++ {
		header := raw[facts.SectionHeaderOffset+index*64 : facts.SectionHeaderOffset+(index+1)*64]
		sectionType := elf.SectionType(order.Uint32(header[4:8]))
		flags := elf.SectionFlag(order.Uint64(header[8:16]))
		address, offset, size := order.Uint64(header[16:24]), order.Uint64(header[24:32]), order.Uint64(header[32:40])
		if flags&elf.SHF_COMPRESSED != 0 || sectionType != elf.SHT_NOBITS && !nativeFileRange(offset, size, len(raw)) || size > math.MaxUint64-address {
			return facts, nativeArtifactFailure("section-bounds", "section exceeds the bounded uncompressed file profile")
		}
	}

	file, err := elf.NewFile(bytes.NewReader(raw))
	if err != nil {
		return facts, nativeArtifactFailure("structure", err.Error())
	}
	defer file.Close()
	facts.Class, facts.Endianness, facts.Type = file.Class.String(), file.Data.String(), file.Type.String()
	facts.Machine, facts.Version, facts.OSABI, facts.ABIVersion = file.Machine.String(), file.Version.String(), file.OSABI.String(), file.ABIVersion
	if len(file.Progs) != int(facts.ProgramHeaderCount) || len(file.Sections) != int(facts.SectionHeaderCount) {
		return facts, nativeArtifactFailure("header", "decoded inventory differs from bounded file headers")
	}

	var loads []elf.ProgHeader
	executableSegments, entryMappings, interpreters := 0, 0, 0
	for index, program := range file.Progs {
		header := program.ProgHeader
		if !nativeFileRange(header.Off, header.Filesz, len(raw)) || header.Memsz > math.MaxUint64-header.Vaddr {
			return facts, nativeArtifactFailure("segment-bounds", fmt.Sprintf("program header %d exceeds file or virtual-address bounds", index))
		}
		if header.Flags & ^(elf.PF_R|elf.PF_W|elf.PF_X) != 0 || header.Align > 1 && header.Align&(header.Align-1) != 0 {
			return facts, nativeArtifactFailure("segment", fmt.Sprintf("program header %d has unsupported flags or alignment", index))
		}
		facts.ProgramHeaders = append(facts.ProgramHeaders, nativeProgramFacts(index, header))
		if header.Type == elf.PT_GNU_STACK && header.Flags&elf.PF_X != 0 {
			return facts, nativeArtifactFailure("permissions", "reviewed specimen does not request executable stack storage")
		}
		if header.Type == elf.PT_INTERP {
			interpreters++
			if header.Filesz < 2 || header.Filesz > 128 {
				return facts, nativeArtifactFailure("interpreter", "invalid interpreter extent")
			}
			interpreter := raw[header.Off : header.Off+header.Filesz]
			if interpreter[len(interpreter)-1] != 0 || bytes.IndexByte(interpreter[:len(interpreter)-1], 0) >= 0 {
				return facts, nativeArtifactFailure("interpreter", "interpreter must have one terminal NUL")
			}
			facts.Interpreter = string(interpreter[:len(interpreter)-1])
		}
		if header.Type != elf.PT_LOAD {
			continue
		}
		if header.Filesz == 0 || header.Filesz > header.Memsz || header.Align != 0x1000 || header.Off%header.Align != header.Vaddr%header.Align {
			return facts, nativeArtifactFailure("segment-bounds", fmt.Sprintf("loadable segment %d has invalid file/memory extent or alignment", index))
		}
		if header.Flags&elf.PF_R == 0 || header.Flags&elf.PF_X != 0 && header.Flags&elf.PF_W != 0 {
			return facts, nativeArtifactFailure("permissions", "loadable segments require read access and may not combine write and execute")
		}
		for _, previous := range loads {
			if nativeRangesOverlap(header.Off, header.Filesz, previous.Off, previous.Filesz) || nativeRangesOverlap(header.Vaddr, header.Memsz, previous.Vaddr, previous.Memsz) {
				return facts, nativeArtifactFailure("segment-bounds", "loadable segment extents overlap")
			}
		}
		loads = append(loads, header)
		facts.LoadableSegmentIndices = append(facts.LoadableSegmentIndices, index)
		if header.Flags&elf.PF_X != 0 {
			executableSegments++
			if facts.Entry >= header.Vaddr && facts.Entry-header.Vaddr < header.Filesz {
				entryMappings++
				facts.EntrySegmentIndex = index
				facts.EntryFileOffset = header.Off + (facts.Entry - header.Vaddr)
			}
		}
	}
	if executableSegments != 1 {
		return facts, nativeArtifactFailure("permissions", "requires exactly one executable loadable segment")
	}
	if facts.Entry == 0 || entryMappings != 1 {
		return facts, nativeArtifactFailure("entry", "entry must map uniquely to file-backed executable storage")
	}
	if interpreters != 1 || facts.Interpreter != "/lib64/ld-linux-x86-64.so.2" {
		return facts, nativeArtifactFailure("interpreter", "interpreter differs from reviewed specimen")
	}
	for _, section := range file.Sections {
		if section.Type != elf.SHT_NOBITS && !nativeFileRange(section.Offset, section.Size, len(raw)) || section.Size > math.MaxUint64-section.Addr {
			return facts, nativeArtifactFailure("section-bounds", "section extent exceeds retained file or address range")
		}
	}
	text := file.Section(".text")
	if text == nil || text.Type != elf.SHT_PROGBITS || text.Flags != elf.SHF_ALLOC|elf.SHF_EXECINSTR || facts.Entry < text.Addr || facts.Entry-text.Addr >= text.Size || text.Offset+(facts.Entry-text.Addr) != facts.EntryFileOffset {
		return facts, nativeArtifactFailure("entry", "entry is not consistently mapped by the executable text section")
	}
	facts.TextAddress, facts.TextFileOffset, facts.TextSize = text.Addr, text.Offset, text.Size

	// Additional specimen facts keep this a narrow replay profile, rather than
	// silently broadening it to arbitrary ET_DYN files or native products.
	if facts.Entry != 0x10c0 || facts.ProgramHeaderOffset != 64 || facts.ProgramHeaderCount != 14 || facts.SectionHeaderOffset != 0x3740 || facts.SectionHeaderCount != 31 || facts.StringTableIndex != 30 || facts.TextAddress != 0x1050 || facts.TextFileOffset != 0x1050 || facts.TextSize != 0x24f {
		return facts, nativeArtifactFailure("specimen-structure", "header or text facts differ from the reviewed executable")
	}
	if !reflect.DeepEqual(facts.ProgramHeaders, reviewedNativeProgramHeadersV1()) {
		return facts, nativeArtifactFailure("specimen-structure", "program-header inventory differs from the reviewed executable")
	}
	return facts, nil
}

func reviewedNativeProgramHeadersV1() []NativeProgramHeaderFacts {
	headers := []elf.ProgHeader{
		{Type: elf.PT_PHDR, Flags: elf.PF_R, Off: 0x40, Vaddr: 0x40, Paddr: 0x40, Filesz: 0x310, Memsz: 0x310, Align: 8},
		{Type: elf.PT_INTERP, Flags: elf.PF_R, Off: 0x394, Vaddr: 0x394, Paddr: 0x394, Filesz: 0x1c, Memsz: 0x1c, Align: 1},
		{Type: elf.PT_LOAD, Flags: elf.PF_R, Off: 0, Vaddr: 0, Paddr: 0, Filesz: 0x628, Memsz: 0x628, Align: 0x1000},
		{Type: elf.PT_LOAD, Flags: elf.PF_R | elf.PF_X, Off: 0x1000, Vaddr: 0x1000, Paddr: 0x1000, Filesz: 0x2a9, Memsz: 0x2a9, Align: 0x1000},
		{Type: elf.PT_LOAD, Flags: elf.PF_R, Off: 0x2000, Vaddr: 0x2000, Paddr: 0x2000, Filesz: 0x2c4, Memsz: 0x2c4, Align: 0x1000},
		{Type: elf.PT_LOAD, Flags: elf.PF_R | elf.PF_W, Off: 0x2dd0, Vaddr: 0x3dd0, Paddr: 0x3dd0, Filesz: 0x248, Memsz: 0x250, Align: 0x1000},
		{Type: elf.PT_DYNAMIC, Flags: elf.PF_R | elf.PF_W, Off: 0x2de0, Vaddr: 0x3de0, Paddr: 0x3de0, Filesz: 0x1e0, Memsz: 0x1e0, Align: 8},
		{Type: elf.PT_NOTE, Flags: elf.PF_R, Off: 0x350, Vaddr: 0x350, Paddr: 0x350, Filesz: 0x20, Memsz: 0x20, Align: 8},
		{Type: elf.PT_NOTE, Flags: elf.PF_R, Off: 0x370, Vaddr: 0x370, Paddr: 0x370, Filesz: 0x24, Memsz: 0x24, Align: 4},
		{Type: elf.PT_NOTE, Flags: elf.PF_R, Off: 0x22a4, Vaddr: 0x22a4, Paddr: 0x22a4, Filesz: 0x20, Memsz: 0x20, Align: 4},
		{Type: elf.PT_GNU_PROPERTY, Flags: elf.PF_R, Off: 0x350, Vaddr: 0x350, Paddr: 0x350, Filesz: 0x20, Memsz: 0x20, Align: 8},
		{Type: elf.PT_GNU_EH_FRAME, Flags: elf.PF_R, Off: 0x2130, Vaddr: 0x2130, Paddr: 0x2130, Filesz: 0x4c, Memsz: 0x4c, Align: 4},
		{Type: elf.PT_GNU_STACK, Flags: elf.PF_R | elf.PF_W, Off: 0, Vaddr: 0, Paddr: 0, Filesz: 0, Memsz: 0, Align: 0x10},
		{Type: elf.PT_GNU_RELRO, Flags: elf.PF_R, Off: 0x2dd0, Vaddr: 0x3dd0, Paddr: 0x3dd0, Filesz: 0x230, Memsz: 0x230, Align: 1},
	}
	facts := make([]NativeProgramHeaderFacts, len(headers))
	for index, header := range headers {
		facts[index] = nativeProgramFacts(index, header)
	}
	return facts
}

func inspectHistoricalNativeV1(raw []byte) (NativeArtifactFacts, error) {
	facts, err := inspectNativeStructureV1(raw)
	if err != nil {
		return facts, err
	}
	if facts.Identity != (Identity{Size: historicalNativeSizeV1, SHA256: historicalNativeSHA256V1}) {
		return facts, nativeArtifactFailure("identity", "bytes differ from the independently selected reviewed historical specimen")
	}
	return facts, nil
}
