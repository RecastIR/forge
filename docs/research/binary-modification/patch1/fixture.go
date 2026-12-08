package main

import (
	"bytes"
	"debug/pe"
	"encoding/binary"
	"fmt"
)

const ModelTextOffset = uint64(0x200)
const ModelDataOffset = uint64(0x600)

// SyntheticImage authors a small fixture, not a PE writer. Its only recovered
// body is B8 imm32 C3. Every byte outside that immediate and .data is fixed by
// this model. The .pdata directory and its pointed-to unwind record are both
// loader-owned; .data is ordinary data because this finite fixture says so.
func SyntheticImage() []byte {
	b := make([]byte, 2048)
	put16 := func(at int, value uint16) { binary.LittleEndian.PutUint16(b[at:], value) }
	put32 := func(at int, value uint32) { binary.LittleEndian.PutUint32(b[at:], value) }
	put64 := func(at int, value uint64) { binary.LittleEndian.PutUint64(b[at:], value) }
	b[0], b[1] = 'M', 'Z'
	put32(60, 128)
	copy(b[128:], []byte{'P', 'E', 0, 0})
	put16(132, 0x8664)
	put16(134, 3)
	put16(148, 240)
	put16(150, 0x23)
	const optional = 152
	put16(optional, 0x20b)
	put32(optional+4, 512)
	put32(optional+8, 1024)
	put32(optional+16, 0x1000)
	put32(optional+20, 0x1000)
	put64(optional+24, 0x140000000)
	put32(optional+32, 4096)
	put32(optional+36, 512)
	put16(optional+40, 6)
	put16(optional+48, 6)
	put32(optional+56, 0x4000)
	put32(optional+60, 512)
	put16(optional+68, 3)
	put64(optional+72, 0x100000)
	put64(optional+80, 0x1000)
	put64(optional+88, 0x100000)
	put64(optional+96, 0x1000)
	put32(optional+108, 16)
	put32(optional+112+3*8, 0x2000)
	put32(optional+116+3*8, 12)
	sections := []struct {
		name                        string
		rva, offset, virtual, flags uint32
	}{
		{".text", 0x1000, 0x200, 0x200, 0x60000020},
		{".pdata", 0x2000, 0x400, 0x200, 0x40000040},
		{".data", 0x3000, 0x600, 0x300, 0xc0000040},
	}
	for index, section := range sections {
		at := 392 + index*40
		copy(b[at:], section.name)
		put32(at+8, section.virtual)
		put32(at+12, section.rva)
		put32(at+16, 512)
		put32(at+20, section.offset)
		put32(at+36, section.flags)
	}
	copy(b[0x200:], []byte{0xb8, 40, 0, 0, 0, 0xc3})
	put32(0x400, 0x1000)
	put32(0x404, 0x1006)
	put32(0x408, 0x2020)
	b[0x420] = 1
	b[0x600], b[0x601], b[0x602] = 1, 2, 3
	return b
}

type modelSection struct {
	name                      string
	offset, rva, raw, virtual uint64
	flags                     uint32
}

func inspectFixture(image []byte) ([]modelSection, error) {
	return inspectFixtureWithWork(image, nil)
}

func inspectFixtureWithWork(image []byte, work *modelProcessing) ([]modelSection, error) {
	if work != nil {
		work.record.Work.StructuralInspections++
	}
	if len(image) != 2048 {
		return nil, failure("unsupported-image-structure")
	}
	// Bound the standard-library reader's work before it follows header fields.
	if string(image[:2]) != "MZ" || binary.LittleEndian.Uint32(image[60:64]) != 128 || !bytes.Equal(image[128:132], []byte{'P', 'E', 0, 0}) {
		return nil, failure("malformed-image")
	}
	if binary.LittleEndian.Uint16(image[134:136]) != 3 || binary.LittleEndian.Uint16(image[148:150]) != 240 {
		return nil, failure("unsupported-image-structure")
	}
	canonical := SyntheticImage()
	if !bytes.Equal(image[:392], canonical[:392]) {
		return nil, failure("unsupported-image-structure")
	}
	for index := 0; index < 3; index++ {
		at := 392 + index*40
		if !bytes.Equal(image[at:at+8], canonical[at:at+8]) || !bytes.Equal(image[at+24:at+40], canonical[at+24:at+40]) {
			return nil, failure("unsupported-image-structure")
		}
	}
	if work != nil {
		work.record.Work.PEParses++
	}
	parsed, err := pe.NewFile(bytes.NewReader(image))
	if err != nil {
		return nil, failure("malformed-image")
	}
	defer parsed.Close()
	header, ok := parsed.OptionalHeader.(*pe.OptionalHeader64)
	if !ok || parsed.Machine != pe.IMAGE_FILE_MACHINE_AMD64 || len(parsed.Sections) != 3 || header.AddressOfEntryPoint != 0x1000 {
		return nil, failure("unsupported-image-structure")
	}
	sections := make([]modelSection, 0, 3)
	for _, section := range parsed.Sections {
		sections = append(sections, modelSection{section.Name, uint64(section.Offset), uint64(section.VirtualAddress), uint64(section.Size), uint64(section.VirtualSize), section.Characteristics})
	}
	for i, first := range sections {
		if !bounded(first.offset, first.raw, uint64(len(image))) || !bounded(first.rva, first.virtual, 1<<32) {
			return nil, failure("out-of-range-image-section")
		}
		for _, second := range sections[i+1:] {
			if overlaps(first.offset, first.raw, second.offset, second.raw) || overlaps(first.rva, first.virtual, second.rva, second.virtual) {
				return nil, failure("ambiguous-section-mapping")
			}
		}
	}
	// The whole fixed metadata closure is checked, including indirect unwind
	// bytes. Merely excluding top-level directory ranges would be insufficient.
	if !bytes.Equal(image[:0x200], canonical[:0x200]) || !bytes.Equal(image[0x206:0x600], canonical[0x206:0x600]) {
		return nil, failure("unsupported-image-structure")
	}
	if image[0x200] != 0xb8 || image[0x205] != 0xc3 {
		return nil, failure("unsupported-instruction-encoding")
	}
	return sections, nil
}

func IdentifyImage(image []byte) (ImageIdentity, error) {
	if uint64(len(image)) > DefaultLimits().ImageBytes {
		return ImageIdentity{}, failure("resource-limit-image")
	}
	if _, err := inspectFixture(image); err != nil {
		return ImageIdentity{}, err
	}
	return imageIdentity(image), nil
}

func bounded(start, extent, limit uint64) bool {
	return start <= limit && extent <= limit-start
}

func overlaps(first, firstSize, second, secondSize uint64) bool {
	if first <= second {
		return second-first < firstSize
	}
	return first-second < secondSize
}

type modelFailure string

func (err modelFailure) Error() string { return string(err) }
func failure(code string) error        { return modelFailure(code) }

func FailureCode(err error) string {
	if err == nil {
		return "success"
	}
	if code, ok := err.(modelFailure); ok {
		return string(code)
	}
	return fmt.Sprintf("unexpected-error-type-%T", err)
}
