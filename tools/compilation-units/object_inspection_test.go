//go:build darwin || linux

package main

import (
	"crypto/sha256"
	"debug/macho"
	"encoding/binary"
	"encoding/hex"
	"strings"
	"testing"
)

type syntheticImage struct {
	data          []byte
	textOffset    int
	sectionOffset int
	relocOffset   int
	symbolOffset  int
}

// Synthetic Mach-O bytes exercise the bounded parser and its rejection rules.
// They are never retained as native LLVM/toolchain or mechanism qualification.
func makeSyntheticImage(kind macho.Type, code []uint32, symbols []macho.Symbol, relocs []macho.Reloc) syntheticImage {
	const segmentSize = 72 + 80
	const commandBytes = segmentSize + 24
	const textOffset = 32 + commandBytes
	relocOffset := textOffset + len(code)*4
	symbolOffset := relocOffset + len(relocs)*8
	stringOffset := symbolOffset + len(symbols)*16
	stringsData := []byte{0}
	stringIndices := make([]uint32, len(symbols))
	for i, symbol := range symbols {
		stringIndices[i] = uint32(len(stringsData))
		stringsData = append(append(stringsData, symbol.Name...), 0)
	}
	data := make([]byte, stringOffset+len(stringsData))
	put32 := func(offset int, value uint32) { binary.LittleEndian.PutUint32(data[offset:offset+4], value) }
	put64 := func(offset int, value uint64) { binary.LittleEndian.PutUint64(data[offset:offset+8], value) }
	put32(0, macho.Magic64)
	put32(4, uint32(macho.CpuArm64))
	put32(12, uint32(kind))
	put32(16, 2)
	put32(20, commandBytes)
	put32(24, macho.FlagSubsectionsViaSymbols)
	put32(32, uint32(macho.LoadCmdSegment64))
	put32(36, segmentSize)
	put64(32+32, uint64(len(code)*4))
	put64(32+40, textOffset)
	put64(32+48, uint64(len(code)*4))
	put32(32+56, 7)
	put32(32+60, 5)
	put32(32+64, 1)
	sectionOffset := 32 + 72
	copy(data[sectionOffset:sectionOffset+16], "__text")
	copy(data[sectionOffset+16:sectionOffset+32], "__TEXT")
	put64(sectionOffset+40, uint64(len(code)*4))
	put32(sectionOffset+48, textOffset)
	put32(sectionOffset+52, 2)
	put32(sectionOffset+56, uint32(relocOffset))
	put32(sectionOffset+60, uint32(len(relocs)))
	put32(sectionOffset+64, pureInstructions|0x400)
	symtab := 32 + segmentSize
	put32(symtab, uint32(macho.LoadCmdSymtab))
	put32(symtab+4, 24)
	put32(symtab+8, uint32(symbolOffset))
	put32(symtab+12, uint32(len(symbols)))
	put32(symtab+16, uint32(stringOffset))
	put32(symtab+20, uint32(len(stringsData)))
	for i, instruction := range code {
		put32(textOffset+i*4, instruction)
	}
	for i, reloc := range relocs {
		put32(relocOffset+i*8, reloc.Addr)
		attributes := reloc.Value | uint32(reloc.Len)<<25 | uint32(reloc.Type)<<28
		if reloc.Pcrel {
			attributes |= 1 << 24
		}
		if reloc.Extern {
			attributes |= 1 << 27
		}
		put32(relocOffset+i*8+4, attributes)
	}
	for i, symbol := range symbols {
		offset := symbolOffset + i*16
		put32(offset, stringIndices[i])
		data[offset+4], data[offset+5] = symbol.Type, symbol.Sect
		binary.LittleEndian.PutUint16(data[offset+6:offset+8], symbol.Desc)
		put64(offset+8, symbol.Value)
	}
	copy(data[stringOffset:], stringsData)
	return syntheticImage{data: data, textOffset: textOffset, sectionOffset: sectionOffset,
		relocOffset: relocOffset, symbolOffset: symbolOffset}
}

func syntheticTailObject() syntheticImage {
	return makeSyntheticImage(macho.TypeObj, []uint32{0xd503201f, 0xd503201f, arm64Branch, 0xd65f03c0}, []macho.Symbol{
		{Name: "_unrelated", Type: nSect | nExternal, Sect: 1, Value: 0},
		{Name: "_build1_tail_a", Type: nSect | nExternal, Sect: 1, Value: 4},
		{Name: "_after", Type: nSect | nExternal, Sect: 1, Value: 12},
		{Name: "_build1_tail_b", Type: nExternal},
	}, []macho.Reloc{{Addr: 8, Value: 3, Type: arm64RelocBranch26, Len: 2, Pcrel: true, Extern: true}})
}

func TestActualObjectTailInspection(t *testing.T) {
	fixture := syntheticTailObject()
	transfer, err := inspectTailObject(fixture.data, "_build1_tail_a", "_build1_tail_b")
	if err != nil {
		t.Fatal(err)
	}
	if transfer.FunctionStart != 4 || transfer.FunctionEnd != 12 || transfer.BranchOffset != 8 ||
		transfer.FileOffset != uint64(fixture.textOffset+8) || transfer.Instruction != arm64Branch ||
		transfer.Relocation.SymbolIndex != 3 || transfer.Relocation.Symbol != "_build1_tail_b" {
		t.Fatalf("wrong object instruction/extent/relocation binding: %+v", transfer)
	}
	if _, err := inspectTailObject(fixture.data, "_unrelated", "_build1_tail_b"); err == nil {
		t.Fatal("branch in a different function qualified an unrelated entry")
	}
}

func TestTailObjectRejectsContradictoryMechanisms(t *testing.T) {
	for _, item := range []struct {
		name   string
		mutate func(*syntheticImage)
	}{
		{"ordinary returning call", func(f *syntheticImage) { binary.LittleEndian.PutUint32(f.data[f.textOffset+8:], arm64BranchLink) }},
		{"nonzero entry addend", func(f *syntheticImage) { binary.LittleEndian.PutUint32(f.data[f.textOffset+8:], arm64Branch|1) }},
		{"branch outside function", func(f *syntheticImage) {
			binary.LittleEndian.PutUint32(f.data[f.textOffset:], arm64Branch)
			binary.LittleEndian.PutUint32(f.data[f.textOffset+8:], 0xd503201f)
			binary.LittleEndian.PutUint32(f.data[f.relocOffset:], 0)
		}},
		{"missing relocation", func(f *syntheticImage) { binary.LittleEndian.PutUint32(f.data[f.sectionOffset+60:], 0) }},
		{"non PC-relative relocation", func(f *syntheticImage) { f.data[f.relocOffset+7] &^= 1 }},
		{"nonexternal relocation", func(f *syntheticImage) { f.data[f.relocOffset+7] &^= 8 }},
		{"wrong relocation width", func(f *syntheticImage) { f.data[f.relocOffset+7] ^= 2 }},
		{"wrong relocation type", func(f *syntheticImage) { f.data[f.relocOffset+7] ^= 0x10 }},
		{"wrong target symbol", func(f *syntheticImage) { f.data[f.relocOffset+4] = 0 }},
		{"absent target symbol index", func(f *syntheticImage) { f.data[f.relocOffset+4] = 99 }},
		{"defined target instead of external", func(f *syntheticImage) {
			f.data[f.symbolOffset+3*16+4], f.data[f.symbolOffset+3*16+5] = nSect|nExternal, 1
		}},
		{"duplicate relocation", func(f *syntheticImage) {
			offset := len(f.data)
			reloc := append([]byte(nil), f.data[f.relocOffset:f.relocOffset+8]...)
			f.data = append(append(f.data, reloc...), reloc...)
			binary.LittleEndian.PutUint32(f.data[f.sectionOffset+56:], uint32(offset))
			binary.LittleEndian.PutUint32(f.data[f.sectionOffset+60:], 2)
		}},
		{"overlapping addend relocation", func(f *syntheticImage) {
			offset := len(f.data)
			reloc := append([]byte(nil), f.data[f.relocOffset:f.relocOffset+8]...)
			f.data = append(append(f.data, reloc...), reloc...)
			f.data[len(f.data)-4] = 0
			f.data[len(f.data)-1] = 0xa4
			binary.LittleEndian.PutUint32(f.data[f.sectionOffset+56:], uint32(offset))
			binary.LittleEndian.PutUint32(f.data[f.sectionOffset+60:], 2)
		}},
		{"relocation outside section", func(f *syntheticImage) { binary.LittleEndian.PutUint32(f.data[f.relocOffset:], 16) }},
		{"lost function boundaries", func(f *syntheticImage) { binary.LittleEndian.PutUint32(f.data[24:], 0) }},
		{"alternate entry", func(f *syntheticImage) { binary.LittleEndian.PutUint16(f.data[f.symbolOffset+16+6:], nAlternateEntry) }},
		{"function outside section", func(f *syntheticImage) { binary.LittleEndian.PutUint64(f.data[f.symbolOffset+16+8:], 99) }},
		{"unaligned function", func(f *syntheticImage) { binary.LittleEndian.PutUint64(f.data[f.symbolOffset+16+8:], 5) }},
		{"other architecture", func(f *syntheticImage) { binary.LittleEndian.PutUint32(f.data[4:], uint32(macho.CpuAmd64)) }},
		{"other object format", func(f *syntheticImage) { f.data[0] = 0 }},
		{"executable instead of object", func(f *syntheticImage) { binary.LittleEndian.PutUint32(f.data[12:], uint32(macho.TypeExec)) }},
		{"truncated image", func(f *syntheticImage) { f.data = f.data[:24] }},
	} {
		t.Run(item.name, func(t *testing.T) {
			fixture := syntheticTailObject()
			item.mutate(&fixture)
			// Recompute identity after mutation: the structural mechanism check,
			// not merely a stale outer digest, must reject these observations.
			hash := sha256.Sum256(fixture.data)
			identity := artifact{Path: "O0/unit-a.o", SHA256: hex.EncodeToString(hash[:]), Size: int64(len(fixture.data))}
			if !artifactBytesMatch(fixture.data, identity) {
				t.Fatal("negative control did not recompute its outer identity")
			}
			if _, err := inspectTailObject(fixture.data, "_build1_tail_a", "_build1_tail_b"); err == nil {
				t.Fatal("contradictory mechanism accepted")
			}
		})
	}
}

const syntheticObjectDump = `probe.o:
(__TEXT,__text) section
_unrelated:
0000000000000000 d503201f nop
_build1_tail_a:
0000000000000004 d503201f nop
0000000000000008 14000000 b _build1_tail_b
_after:
000000000000000c d65f03c0 ret

SYMBOL TABLE:
0000000000000004 g F __TEXT,__text _build1_tail_a
0000000000000000         *UND* _build1_tail_b

Relocation information (__TEXT,__text) 1 entries
address pcrel length extern type scattered symbolnum/value
00000008 True long True BR26 False _build1_tail_b
`

func TestRawObjectObservationMatchesExactInstructionAndRelocation(t *testing.T) {
	transfer, err := inspectTailObject(syntheticTailObject().data, "_build1_tail_a", "_build1_tail_b")
	if err != nil {
		t.Fatal(err)
	}
	for _, raw := range []string{syntheticObjectDump, strings.Replace(syntheticObjectDump, "14000000 b", "00 00 00 14 b", 1)} {
		if err := validateObjectDump(raw, transfer); err != nil {
			t.Fatal(err)
		}
	}
	for _, item := range []struct{ name, old, new string }{
		{"ordinary call", "14000000 b ", "14000000 bl "},
		{"contradictory instruction bytes", "14000000 b ", "94000000 b "},
		{"other function", "_build1_tail_a:\n", "_another_function:\n"},
		{"other branch address", "0000000000000008 14000000", "0000000000000018 14000000"},
		{"other relocation address", "00000008 True", "0000000c True"},
		{"missing relocation", "00000008 True long True BR26 False _build1_tail_b", ""},
		{"wrong relocation", "BR26", "PAGE21"},
		{"wrong section", "Relocation information (__TEXT,__text)", "Relocation information (__TEXT,__other)"},
		{"wrong target", "BR26 False _build1_tail_b", "BR26 False _build1_other"},
		{"missing symbols", "SYMBOL TABLE:", ""},
		{"duplicate relocation", "00000008 True long True BR26 False _build1_tail_b", "00000008 True long True BR26 False _build1_tail_b\n00000008 True long True BR26 False _build1_tail_b"},
	} {
		t.Run(item.name, func(t *testing.T) {
			raw := strings.Replace(syntheticObjectDump, item.old, item.new, 1)
			if raw == syntheticObjectDump || validateObjectDump(raw, transfer) == nil {
				t.Fatal("missing or contradictory raw observation accepted")
			}
		})
	}
}

func TestLinkedTailResolvesDirectEntryAndRejectsCallsOrStubs(t *testing.T) {
	fixture := makeSyntheticImage(macho.TypeExec, []uint32{arm64Branch | 2, 0xd65f03c0, arm64Branch | 0x3fffffe, 0xd65f03c0}, []macho.Symbol{
		{Name: "_build1_tail_a", Type: nSect | nExternal, Sect: 1, Value: 0},
		{Name: "_build1_tail_b", Type: nSect | nExternal, Sect: 1, Value: 8},
	}, nil)
	for _, pair := range [][2]string{{"_build1_tail_a", "_build1_tail_b"}, {"_build1_tail_b", "_build1_tail_a"}} {
		if _, err := inspectLinkedTail(fixture.data, pair[0], pair[1]); err != nil {
			t.Fatal(err)
		}
	}
	for _, instruction := range []uint32{arm64BranchLink | 2, arm64Branch | 1, 0xd65f03c0} {
		data := append([]byte(nil), fixture.data...)
		binary.LittleEndian.PutUint32(data[fixture.textOffset:], instruction)
		if _, err := inspectLinkedTail(data, "_build1_tail_a", "_build1_tail_b"); err == nil {
			t.Fatalf("non-tail or unresolved linked transfer %#08x qualified", instruction)
		}
	}
}

func TestChangedObjectBytesDoNotReuseAnInspectionIdentity(t *testing.T) {
	fixture := syntheticTailObject()
	hash := sha256.Sum256(fixture.data)
	identity := artifact{Path: "O0/unit-a.o", SHA256: hex.EncodeToString(hash[:]), Size: int64(len(fixture.data))}
	if !artifactBytesMatch(fixture.data, identity) {
		t.Fatal("unaltered object did not match")
	}
	fixture.data[fixture.textOffset] ^= 1
	if artifactBytesMatch(fixture.data, identity) {
		t.Fatal("same path authorized changed object bytes")
	}
}

func TestNativeHeaderMarkerDoesNotBecomeAFunctionBoundary(t *testing.T) {
	fixture := makeSyntheticImage(macho.TypeExec, []uint32{arm64Branch | 2, 0xd65f03c0, arm64Branch | 0x3fffffe, 0xd65f03c0}, []macho.Symbol{
		{Name: "__mh_execute_header", Type: nSect | nExternal, Sect: 1, Value: 0x100000000},
		{Name: "_build1_tail_a", Type: nSect | nExternal, Sect: 1, Value: 0x100001000},
		{Name: "_build1_tail_b", Type: nSect | nExternal, Sect: 1, Value: 0x100001008},
	}, nil)
	binary.LittleEndian.PutUint64(fixture.data[fixture.sectionOffset+32:], 0x100001000)
	if _, err := inspectLinkedTail(fixture.data, "_build1_tail_a", "_build1_tail_b"); err != nil {
		t.Fatal(err)
	}
	fixture.data = []byte(strings.Replace(string(fixture.data), "__mh_execute_header", "__unrelated_invalid", 1))
	if _, err := inspectLinkedTail(fixture.data, "_build1_tail_a", "_build1_tail_b"); err == nil {
		t.Fatal("arbitrary out-of-section symbol accepted as a linker header marker")
	}
}
