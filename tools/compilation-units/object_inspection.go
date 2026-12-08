//go:build darwin || linux

package main

import (
	"bytes"
	"crypto/sha256"
	"debug/macho"
	"encoding/binary"
	"encoding/hex"
	"errors"
	"fmt"
	"os"
	"sort"
	"strconv"
	"strings"
)

// These are Mach-O nlist/ARM64 relocation constants, as defined by LLVM's
// BinaryFormat/MachO.h. Only the fixture's plain arm64 object profile is admitted.
const (
	nStab              = 0xe0
	nType              = 0x0e
	nSect              = 0x0e
	nExternal          = 0x01
	nAlternateEntry    = 0x0200
	arm64RelocBranch26 = 2
	arm64Branch        = 0x14000000
	arm64BranchLink    = 0x94000000
	arm64BranchMask    = 0xfc000000
	arm64ImmediateMask = 0x03ffffff
	maxInspectionBytes = 32 << 20
	pureInstructions   = 0x80000000
)

type tailRelocation struct {
	Address     uint32 `json:"address"`
	SymbolIndex uint32 `json:"symbol_index"`
	Symbol      string `json:"symbol"`
	Type        uint8  `json:"type"`
	Length      uint8  `json:"length"`
	PCRelative  bool   `json:"pc_relative"`
	External    bool   `json:"external"`
	Scattered   bool   `json:"scattered"`
}

type tailTransfer struct {
	Format         string         `json:"format"`
	Architecture   string         `json:"architecture"`
	Section        string         `json:"section"`
	SectionAddress uint64         `json:"section_address"`
	Function       string         `json:"function"`
	Target         string         `json:"target"`
	BoundaryBasis  string         `json:"boundary_basis"`
	FunctionStart  uint64         `json:"function_start"`
	FunctionEnd    uint64         `json:"function_end"`
	BranchOffset   uint64         `json:"branch_offset"`
	FileOffset     uint64         `json:"file_offset"`
	Instruction    uint32         `json:"instruction"`
	Relocation     tailRelocation `json:"relocation"`
}

type tailInspection struct {
	Optimization string        `json:"optimization"`
	Unit         string        `json:"unit"`
	Object       artifact      `json:"object"`
	Command      string        `json:"command"`
	Transfer     tailTransfer  `json:"transfer"`
	Symbols      objectSymbols `json:"symbols"`
	Passed       bool          `json:"passed"`
	Error        string        `json:"error,omitempty"`
}

// inspectionImage borrows data only during the caller's inspection. The size
// limit belongs to these tiny mechanism fixtures, not to Forge's object loader.
func inspectionImage(data []byte, kind macho.Type) (*macho.File, error) {
	if len(data) < 32 || len(data) > maxInspectionBytes {
		return nil, fmt.Errorf("object inspection requires 32..%d bytes", maxInspectionBytes)
	}
	if binary.LittleEndian.Uint32(data) != macho.Magic64 {
		return nil, fmt.Errorf("expected a little-endian 64-bit Mach-O image")
	}
	commandBytes := uint64(binary.LittleEndian.Uint32(data[20:24]))
	commandCount := uint64(binary.LittleEndian.Uint32(data[16:20]))
	if commandBytes > uint64(len(data))-32 || commandCount > commandBytes/8 {
		return nil, fmt.Errorf("Mach-O load commands exceed the retained image")
	}
	image, err := macho.NewFile(bytes.NewReader(data))
	if err != nil {
		return nil, fmt.Errorf("parse retained Mach-O: %w", err)
	}
	if image.Cpu != macho.CpuArm64 || image.SubCpu != 0 || image.Type != kind || image.ByteOrder != binary.LittleEndian {
		return nil, fmt.Errorf("expected plain arm64 Mach-O type %d, observed CPU %s subtype %d type %s", kind, image.Cpu, image.SubCpu, image.Type)
	}
	if image.Symtab == nil {
		return nil, fmt.Errorf("Mach-O symbol table is missing")
	}
	return image, nil
}

func uniqueSymbol(image *macho.File, name string) (macho.Symbol, uint32, error) {
	var result macho.Symbol
	var index uint32
	count := 0
	for i, symbol := range image.Symtab.Syms {
		if symbol.Name == name {
			result, index, count = symbol, uint32(i), count+1
		}
	}
	if count != 1 {
		return macho.Symbol{}, 0, fmt.Errorf("expected one symbol %s, observed %d", name, count)
	}
	return result, index, nil
}

func externalDefinition(symbol macho.Symbol) bool {
	return symbol.Type&nStab == 0 && symbol.Type&nType == nSect && symbol.Type&nExternal != 0 && symbol.Sect != 0
}

func externalUndefined(symbol macho.Symbol) bool {
	return symbol.Type&nStab == 0 && symbol.Type&nType == 0 && symbol.Type&nExternal != 0 && symbol.Sect == 0 && symbol.Value == 0
}

// Mach-O nlist has no function sizes. For these fixtures, __text is pure
// instructions and function atoms are bounded by the next section symbol or
// section end. Local symbols can only shorten this conservative interval.
// Alternate entry points are rejected instead of conflating function owners.
// Object captures additionally require MH_SUBSECTIONS_VIA_SYMBOLS.
func functionExtent(image *macho.File, name string) (*macho.Section, uint64, uint64, error) {
	symbol, _, err := uniqueSymbol(image, name)
	if err != nil {
		return nil, 0, 0, err
	}
	if !externalDefinition(symbol) || symbol.Desc&nAlternateEntry != 0 || int(symbol.Sect) > len(image.Sections) {
		return nil, 0, 0, fmt.Errorf("%s is not one ordinary external function definition", name)
	}
	section := image.Sections[symbol.Sect-1]
	if section.Seg != "__TEXT" || section.Name != "__text" || section.Flags&0xff != 0 || section.Flags&pureInstructions == 0 {
		return nil, 0, 0, fmt.Errorf("%s is not in the pure-instruction __TEXT,__text section", name)
	}
	if section.Size > maxInspectionBytes || section.Addr > ^uint64(0)-section.Size || symbol.Value < section.Addr || symbol.Value-section.Addr >= section.Size {
		return nil, 0, 0, fmt.Errorf("%s lies outside its bounded code section", name)
	}
	start, end := symbol.Value-section.Addr, section.Size
	for _, next := range image.Symtab.Syms {
		if next.Type&nStab != 0 || next.Type&nType != nSect || next.Sect != symbol.Sect {
			continue
		}
		// The native linker associates this header marker with __text even
		// though its value precedes that section. It is not a function atom.
		// LLVM's Mach-O disassembler makes the same narrowly named exclusion.
		if image.Type == macho.TypeExec && next.Name == "__mh_execute_header" && next.Value < section.Addr {
			continue
		}
		if next.Value < section.Addr || next.Value-section.Addr > section.Size {
			return nil, 0, 0, fmt.Errorf("symbol %s lies outside its code section", next.Name)
		}
		offset := next.Value - section.Addr
		if offset == start && next.Name != name && externalDefinition(next) {
			return nil, 0, 0, fmt.Errorf("function %s shares its entry with external symbol %s", name, next.Name)
		}
		if next.Desc&nAlternateEntry != 0 && offset >= start {
			return nil, 0, 0, fmt.Errorf("alternate entry %s makes function ownership ambiguous", next.Name)
		}
		if offset > start && offset < end {
			end = offset
		}
	}
	if start%4 != 0 || end%4 != 0 || end-start < 4 {
		return nil, 0, 0, fmt.Errorf("%s has an invalid ARM64 instruction interval", name)
	}
	return section, start, end, nil
}

// inspectTailObject derives the observation from the exact object bytes. Raw
// llvm-objdump output is retained as a second observation, never as an unscoped
// text-match substitute for the symbol, extent, instruction and relocation.
func inspectTailObject(data []byte, function, target string) (tailTransfer, error) {
	image, err := inspectionImage(data, macho.TypeObj)
	if err != nil {
		return tailTransfer{}, err
	}
	if image.Flags&macho.FlagSubsectionsViaSymbols == 0 {
		return tailTransfer{}, fmt.Errorf("object lacks MH_SUBSECTIONS_VIA_SYMBOLS function-atom boundaries")
	}
	targetSymbol, targetIndex, err := uniqueSymbol(image, target)
	if err != nil {
		return tailTransfer{}, err
	}
	if !externalUndefined(targetSymbol) {
		return tailTransfer{}, fmt.Errorf("tail target %s is not an undefined external entry", target)
	}
	section, start, end, err := functionExtent(image, function)
	if err != nil {
		return tailTransfer{}, err
	}
	code, err := section.Data()
	if err != nil {
		return tailTransfer{}, fmt.Errorf("read retained code section: %w", err)
	}
	var selected *macho.Reloc
	for i := range section.Relocs {
		reloc := &section.Relocs[i]
		if reloc.Len > 3 || uint64(reloc.Addr) > section.Size || uint64(1)<<reloc.Len > section.Size-uint64(reloc.Addr) {
			return tailTransfer{}, fmt.Errorf("relocation extends beyond its code section")
		}
		if reloc.Extern && reloc.Value >= uint32(len(image.Symtab.Syms)) {
			return tailTransfer{}, fmt.Errorf("relocation references an absent symbol")
		}
		if !reloc.Extern || reloc.Value != targetIndex || uint64(reloc.Addr) < start || uint64(reloc.Addr) >= end {
			continue
		}
		if selected != nil {
			return tailTransfer{}, fmt.Errorf("multiple relocations to %s in %s", target, function)
		}
		selected = reloc
	}
	if selected == nil {
		return tailTransfer{}, fmt.Errorf("no relocation to %s belongs to function %s", target, function)
	}
	reloc := *selected
	if reloc.Scattered || !reloc.Extern || !reloc.Pcrel || reloc.Type != arm64RelocBranch26 || reloc.Len != 2 || reloc.Addr%4 != 0 || uint64(reloc.Addr)+4 > end {
		return tailTransfer{}, fmt.Errorf("tail entry requires one external PC-relative ARM64_RELOC_BRANCH26 instruction relocation")
	}
	overlaps := 0
	for _, other := range section.Relocs {
		left, right := uint64(other.Addr), uint64(other.Addr)+(uint64(1)<<other.Len)
		if left < uint64(reloc.Addr)+4 && right > uint64(reloc.Addr) {
			overlaps++
		}
	}
	if overlaps != 1 {
		return tailTransfer{}, fmt.Errorf("tail instruction has overlapping or contradictory relocations")
	}
	instruction := binary.LittleEndian.Uint32(code[reloc.Addr : reloc.Addr+4])
	if instruction&arm64BranchMask != arm64Branch || instruction&arm64ImmediateMask != 0 {
		return tailTransfer{}, fmt.Errorf("tail instruction is not B to the exact external entry (instruction %#08x)", instruction)
	}
	return tailTransfer{
		Format: "Mach-O 64-bit object", Architecture: "arm64", Section: "__TEXT,__text", SectionAddress: section.Addr,
		Function: function, Target: target, BoundaryBasis: "section symbols and section end; MH_SUBSECTIONS_VIA_SYMBOLS",
		FunctionStart: start, FunctionEnd: end, BranchOffset: uint64(reloc.Addr),
		FileOffset: uint64(section.Offset) + uint64(reloc.Addr), Instruction: instruction,
		Relocation: tailRelocation{Address: reloc.Addr, SymbolIndex: reloc.Value, Symbol: target,
			Type: reloc.Type, Length: reloc.Len, PCRelative: reloc.Pcrel, External: reloc.Extern, Scattered: reloc.Scattered},
	}, nil
}

type objectSymbols struct {
	Definitions []string `json:"definitions"`
	Undefined   []string `json:"undefined"`
}

func inspectFixtureSymbols(data []byte, unit string) (objectSymbols, error) {
	image, err := inspectionImage(data, macho.TypeObj)
	if err != nil {
		return objectSymbols{}, err
	}
	var definitions, undefined []string
	switch unit {
	case "unit-a":
		definitions = []string{"_build1_direct_a", "_build1_rec_a", "_build1_tail_a"}
		undefined = []string{"_build1_direct_b", "_build1_rec_b", "_build1_tail_b", "_build1_context", "_build1_image_cell"}
	case "unit-b":
		definitions = []string{"_build1_direct_b", "_build1_rec_b", "_build1_tail_b"}
		undefined = []string{"_build1_rec_a", "_build1_tail_a", "_build1_context", "_build1_image_cell"}
	case "support":
		definitions = []string{"_main", "_build1_context", "_build1_image_cell"}
		undefined = []string{"_build1_direct_a", "_build1_rec_a", "_build1_tail_a"}
	default:
		return objectSymbols{}, fmt.Errorf("unknown fixture unit %q", unit)
	}
	for _, name := range definitions {
		symbol, _, err := uniqueSymbol(image, name)
		if err != nil || !externalDefinition(symbol) {
			return objectSymbols{}, fmt.Errorf("unit %s lacks required definition %s: %v", unit, name, err)
		}
	}
	for _, name := range undefined {
		symbol, _, err := uniqueSymbol(image, name)
		if err != nil || !externalUndefined(symbol) {
			return objectSymbols{}, fmt.Errorf("unit %s lacks required undefined reference %s: %v", unit, name, err)
		}
	}
	result := objectSymbols{Definitions: []string{}, Undefined: []string{}}
	for _, symbol := range image.Symtab.Syms {
		if externalDefinition(symbol) {
			result.Definitions = append(result.Definitions, symbol.Name)
		} else if externalUndefined(symbol) {
			result.Undefined = append(result.Undefined, symbol.Name)
		}
	}
	sort.Strings(result.Definitions)
	sort.Strings(result.Undefined)
	return result, nil
}

func validateObjectDump(text string, transfer tailTransfer) error {
	// Relocation rows are scoped to the expected section and instruction offset.
	// Disassembly is scoped to the expected function and instruction address.
	// Neither a matching symbol elsewhere nor a branch in another function counts.
	for _, required := range []string{"SYMBOL TABLE:", transfer.Function + ":", transfer.Target} {
		if !strings.Contains(text, required) {
			return fmt.Errorf("raw object inspection lacks %q", required)
		}
	}
	inRelocations, matches := false, 0
	for _, line := range strings.Split(text, "\n") {
		line = strings.TrimSpace(line)
		if line == "" || strings.HasSuffix(line, ":") || strings.HasSuffix(line, " section") {
			inRelocations = false
		}
		if strings.HasPrefix(line, "Relocation information (") {
			inRelocations = strings.HasPrefix(line, "Relocation information (__TEXT,__text) ")
			continue
		}
		if !inRelocations {
			continue
		}
		fields := strings.Fields(line)
		if len(fields) != 7 {
			continue
		}
		offset, err := strconv.ParseUint(fields[0], 16, 32)
		if err != nil || offset != transfer.BranchOffset {
			continue
		}
		if fields[1] != "True" || fields[2] != "long" || fields[3] != "True" || fields[4] != "BR26" || fields[5] != "False" || fields[6] != transfer.Target {
			return fmt.Errorf("raw relocation contradicts the observed ARM64 tail transfer")
		}
		matches++
	}
	if matches != 1 {
		return fmt.Errorf("raw object inspection has %d matching branch relocation records", matches)
	}
	return validateDisassembledBranch(text, transfer.Function, transfer.SectionAddress+transfer.BranchOffset, transfer.Instruction)
}

func validateDisassembledBranch(text, function string, address uint64, instruction uint32) error {
	currentFunction, matches := "", 0
	for _, line := range strings.Split(text, "\n") {
		line = strings.TrimSpace(line)
		if strings.HasSuffix(line, ":") {
			currentFunction = strings.TrimSuffix(line, ":")
			continue
		}
		if strings.HasPrefix(line, "Relocation information") || line == "SYMBOL TABLE:" || strings.HasSuffix(line, " section") {
			currentFunction = ""
		}
		if currentFunction != function {
			continue
		}
		fields := strings.Fields(line)
		if len(fields) < 2 {
			continue
		}
		observed, err := strconv.ParseUint(strings.TrimSuffix(fields[0], ":"), 16, 64)
		if err != nil || observed != address {
			continue
		}
		mnemonic := 1
		var encoding uint32
		hasEncoding := false
		// LLVM Mach-O disassembly has used both a single encoded word and four
		// little-endian byte fields. These forms are admitted explicitly.
		if len(fields[mnemonic]) == 8 {
			if word, err := strconv.ParseUint(fields[mnemonic], 16, 32); err == nil {
				encoding, hasEncoding = uint32(word), true
				mnemonic++
			}
		} else if len(fields) >= 7 {
			bytes := true
			for i, part := range fields[1:5] {
				if len(part) != 2 {
					bytes = false
					break
				}
				value, err := strconv.ParseUint(part, 16, 8)
				if err != nil {
					bytes = false
					break
				}
				encoding |= uint32(value) << (8 * i)
			}
			if bytes {
				mnemonic = 5
				hasEncoding = true
			}
		}
		if !hasEncoding || encoding != instruction || len(fields) <= mnemonic+1 || fields[mnemonic] != "b" {
			return fmt.Errorf("raw disassembly does not identify B at %s+%#x", function, address)
		}
		matches++
	}
	if matches != 1 {
		return fmt.Errorf("raw disassembly has %d B observations at the intended function/address", matches)
	}
	return nil
}

func artifactBytesMatch(data []byte, identity artifact) bool {
	hash := sha256.Sum256(data)
	return int64(len(data)) == identity.Size && hex.EncodeToString(hash[:]) == identity.SHA256
}

func (c *capture) inspectObject(level, unit, path string) error {
	identity, err := c.identify(path)
	if err != nil {
		return err
	}
	function, target := "_build1_tail_a", "_build1_tail_b"
	if unit == "unit-b" {
		function, target = target, function
	} else if unit != "unit-a" {
		return fmt.Errorf("no tail-inspection contract for unit %q", unit)
	}
	row := tailInspection{Optimization: level, Unit: unit, Object: identity, Command: level + "-inspect-" + unit}
	dump, err := c.runBound(row.Command, []string{c.report.Tools["llvm-objdump"].Path,
		"--macho", "--disassemble", "--reloc", "--syms", path}, "", []string{path}, nil)
	if err == nil {
		var data []byte
		data, err = os.ReadFile(path)
		if err == nil && !artifactBytesMatch(data, identity) {
			err = fmt.Errorf("object bytes changed during native inspection")
		}
		if err == nil {
			row.Transfer, err = inspectTailObject(data, function, target)
		}
		if err == nil {
			row.Symbols, err = inspectFixtureSymbols(data, unit)
		}
		if err == nil {
			err = validateObjectDump(dump, row.Transfer)
		}
	}
	row.Passed = err == nil
	if err != nil {
		row.Error = err.Error()
	}
	c.report.ObjectInspections = append(c.report.ObjectInspections, row)
	return errors.Join(err, c.save())
}

type linkedTailTransfer struct {
	Function      string `json:"function"`
	Target        string `json:"target"`
	FunctionStart uint64 `json:"function_start"`
	FunctionEnd   uint64 `json:"function_end"`
	BranchAddress uint64 `json:"branch_address"`
	TargetAddress uint64 `json:"target_address"`
	Instruction   uint32 `json:"instruction"`
	Mechanism     string `json:"mechanism"`
}

type linkedTailInspection struct {
	Optimization string               `json:"optimization"`
	Executable   artifact             `json:"executable"`
	Command      string               `json:"command"`
	Transfers    []linkedTailTransfer `json:"transfers"`
	Passed       bool                 `json:"passed"`
	Error        string               `json:"error,omitempty"`
}

// These tiny executables must resolve directly. A linker-created thunk or stub
// is retained as an unsupported mechanism rather than guessed from a name.
// No fixed byte offset from an input object is assumed to survive linking.
func inspectLinkedTail(data []byte, function, target string) (linkedTailTransfer, error) {
	image, err := inspectionImage(data, macho.TypeExec)
	if err != nil {
		return linkedTailTransfer{}, err
	}
	section, start, end, err := functionExtent(image, function)
	if err != nil {
		return linkedTailTransfer{}, err
	}
	targetSection, targetStart, _, err := functionExtent(image, target)
	if err != nil {
		return linkedTailTransfer{}, err
	}
	code, err := section.Data()
	if err != nil {
		return linkedTailTransfer{}, err
	}
	targetAddress := targetSection.Addr + targetStart
	var result linkedTailTransfer
	count := 0
	for offset := start; offset < end; offset += 4 {
		instruction := binary.LittleEndian.Uint32(code[offset : offset+4])
		opcode := instruction & arm64BranchMask
		if opcode != arm64Branch && opcode != arm64BranchLink {
			continue
		}
		// Sign-extend the 26-bit immediate, then scale it to a byte displacement.
		displacement := int64(int32(instruction<<6)>>6) * 4
		address := section.Addr + offset
		var resolved uint64
		if displacement < 0 {
			if address < uint64(-displacement) {
				return linkedTailTransfer{}, fmt.Errorf("linked branch address underflow")
			}
			resolved = address - uint64(-displacement)
		} else {
			resolved = address + uint64(displacement)
			if resolved < address {
				return linkedTailTransfer{}, fmt.Errorf("linked branch address overflow")
			}
		}
		if resolved != targetAddress {
			continue
		}
		if opcode != arm64Branch {
			return linkedTailTransfer{}, fmt.Errorf("linked tail transfer to %s is a returning BL call", target)
		}
		count++
		result = linkedTailTransfer{Function: function, Target: target, FunctionStart: section.Addr + start,
			FunctionEnd: section.Addr + end, BranchAddress: address, TargetAddress: targetAddress,
			Instruction: instruction, Mechanism: "direct resolved ARM64 B; no linker stub"}
	}
	if count != 1 {
		return linkedTailTransfer{}, fmt.Errorf("expected one resolved B from %s to %s, observed %d; unresolved stubs are not qualified", function, target, count)
	}
	return result, nil
}

func (c *capture) inspectExecutable(level, path string) error {
	identity, err := c.identify(path)
	if err != nil {
		return err
	}
	row := linkedTailInspection{Optimization: level, Executable: identity, Command: level + "-inspect-executable",
		Transfers: []linkedTailTransfer{}}
	dump, err := c.runBound(row.Command, []string{c.report.Tools["llvm-objdump"].Path,
		"--macho", "--disassemble", "--reloc", "--syms", path}, "", []string{path}, nil)
	if err == nil {
		var data []byte
		data, err = os.ReadFile(path)
		if err == nil && !artifactBytesMatch(data, identity) {
			err = fmt.Errorf("executable bytes changed during native inspection")
		}
		if err == nil {
			for _, pair := range [][2]string{{"_build1_tail_a", "_build1_tail_b"}, {"_build1_tail_b", "_build1_tail_a"}} {
				var transfer linkedTailTransfer
				transfer, err = inspectLinkedTail(data, pair[0], pair[1])
				if err != nil {
					break
				}
				row.Transfers = append(row.Transfers, transfer)
				if err = validateDisassembledBranch(dump, transfer.Function, transfer.BranchAddress, transfer.Instruction); err != nil {
					break
				}
			}
		}
	}
	row.Passed = err == nil
	if err != nil {
		row.Error = err.Error()
	}
	c.report.ExecutableInspections = append(c.report.ExecutableInspections, row)
	return errors.Join(err, c.save())
}
