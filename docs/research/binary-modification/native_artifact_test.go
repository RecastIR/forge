package main

import (
	"bytes"
	"debug/elf"
	"encoding/binary"
	"errors"
	"math"
	"os"
	"path/filepath"
	"reflect"
	"testing"
)

func reviewedNativeBytes(t *testing.T) []byte {
	t.Helper()
	raw, err := os.ReadFile("evidence/linux-x86_64-v1/native-probe")
	if err != nil {
		t.Fatal(err)
	}
	if identity(raw) != (Identity{Size: historicalNativeSizeV1, SHA256: historicalNativeSHA256V1}) {
		t.Fatal("test requires the original immutable reviewed native specimen")
	}
	return raw
}

func assertNativeFailure(t *testing.T, raw []byte, expectedCategory string) {
	t.Helper()
	_, err := inspectHistoricalNativeV1(raw)
	var failure *nativeArtifactError
	if !errors.As(err, &failure) {
		t.Fatalf("wanted structured native artifact rejection; got %v", err)
	}
	if failure.Category != expectedCategory {
		t.Fatalf("wanted %s rejection; got %s", expectedCategory, failure.Category)
	}
}

func TestHistoricalNativeSpecimenInspection(t *testing.T) {
	facts, err := inspectHistoricalNativeV1(reviewedNativeBytes(t))
	if err != nil {
		t.Fatal(err)
	}
	if facts.Format != "ELF" || facts.Class != "ELFCLASS64" || facts.Endianness != "ELFDATA2LSB" || facts.Type != "ET_DYN" || facts.Machine != "EM_X86_64" || facts.Version != "EV_CURRENT" {
		t.Fatalf("incorrect executable profile: %+v", facts)
	}
	if facts.Entry != 0x10c0 || facts.EntrySegmentIndex != 3 || facts.EntryFileOffset != 0x10c0 || facts.HeaderSize != 64 || facts.ProgramHeaderCount != 14 || facts.SectionHeaderCount != 31 || !reflect.DeepEqual(facts.LoadableSegmentIndices, []int{2, 3, 4, 5}) {
		t.Fatalf("incorrect header inventory or entry mapping: %+v", facts)
	}
	if facts.Interpreter != "/lib64/ld-linux-x86-64.so.2" || facts.TextAddress != 0x1050 || facts.TextSize != 0x24f {
		t.Fatalf("incorrect interpreter/text observations: %+v", facts)
	}
	executable := facts.ProgramHeaders[facts.EntrySegmentIndex]
	if executable.Flags != uint32(elf.PF_R|elf.PF_X) || executable.FileSize != 0x2a9 || executable.MemorySize != 0x2a9 {
		t.Fatal("entry segment does not expose the inspected RX file-backed extent")
	}
}

// Independently authored ELF container with a single RX load segment. It is
// accepted structurally by debug/elf, but is unrelated to the historical probe.
// Its bytes are never executed, and it has no role as an experimental reference.
func unrelatedNativeELF() []byte {
	raw := make([]byte, 256)
	copy(raw, []byte{0x7f, 'E', 'L', 'F', byte(elf.ELFCLASS64), byte(elf.ELFDATA2LSB), byte(elf.EV_CURRENT)})
	order := binary.LittleEndian
	order.PutUint16(raw[16:18], uint16(elf.ET_DYN))
	order.PutUint16(raw[18:20], uint16(elf.EM_X86_64))
	order.PutUint32(raw[20:24], uint32(elf.EV_CURRENT))
	order.PutUint64(raw[24:32], 0x1078)
	order.PutUint64(raw[32:40], 64)
	order.PutUint16(raw[52:54], 64)
	order.PutUint16(raw[54:56], 56)
	order.PutUint16(raw[56:58], 1)
	order.PutUint16(raw[58:60], 64)
	order.PutUint32(raw[64:68], uint32(elf.PT_LOAD))
	order.PutUint32(raw[68:72], uint32(elf.PF_R|elf.PF_X))
	order.PutUint64(raw[80:88], 0x1000)
	order.PutUint64(raw[88:96], 0x1000)
	order.PutUint64(raw[96:104], uint64(len(raw)))
	order.PutUint64(raw[104:112], uint64(len(raw)))
	order.PutUint64(raw[112:120], 0x1000)
	copy(raw[120:], []byte{0xb8, 60, 0, 0, 0, 0x31, 0xff, 0x0f, 0x05})
	return raw
}

func TestNativeArtifactSubstitutionRequiresIndependentIdentity(t *testing.T) {
	t.Run("arbitrary-non-executable", func(t *testing.T) {
		assertNativeFailure(t, []byte("not an executable; all mutable receipt hashes could agree"), "format")
	})
	t.Run("unrelated-valid-ELF", func(t *testing.T) {
		raw := unrelatedNativeELF()
		parsed, err := elf.NewFile(bytes.NewReader(raw))
		if err != nil {
			t.Fatalf("unrelated control must be a structurally readable ELF: %v", err)
		}
		defer parsed.Close()
		if parsed.Type != elf.ET_DYN || parsed.Machine != elf.EM_X86_64 || len(parsed.Progs) != 1 || parsed.Progs[0].Flags&elf.PF_X == 0 {
			t.Fatal("unrelated control lacks its declared executable structure")
		}
		assertNativeFailure(t, raw, "header")
	})
	t.Run("different-code-identical-structure", func(t *testing.T) {
		raw := reviewedNativeBytes(t)
		raw[0x10c0] ^= 1
		if _, err := inspectNativeStructureV1(raw); err != nil {
			t.Fatalf("code-only substitution must reach independent identity check: %v", err)
		}
		assertNativeFailure(t, raw, "identity")
	})
	t.Run("appended-data-size-and-digest", func(t *testing.T) {
		raw := append(reviewedNativeBytes(t), 0)
		if _, err := inspectNativeStructureV1(raw); err != nil {
			t.Fatalf("appended byte must reach independent identity check: %v", err)
		}
		assertNativeFailure(t, raw, "identity")
	})
}

func TestNativeEvidenceRejectsCoordinatedArtifactAndExecutionSubstitution(t *testing.T) {
	const retained = "evidence/linux-x86_64-v1"
	if err := verify(".", retained); err != nil {
		t.Fatalf("positive historical replay must pass before substitution controls: %v", err)
	}
	mutations := []struct {
		name string
		data func() []byte
	}{
		{"arbitrary-non-executable", func() []byte { return []byte("consistent receipt digests do not make executable evidence") }},
		{"unrelated-valid-ELF", unrelatedNativeELF},
		{"different-code-identical-structure", func() []byte {
			raw := reviewedNativeBytes(t)
			raw[0x10c0] ^= 1
			return raw
		}},
	}
	for _, mutation := range mutations {
		t.Run(mutation.name, func(t *testing.T) {
			out := t.TempDir()
			copyEvidence(t, retained, out)
			raw, err := os.ReadFile(filepath.Join(out, "receipt.json"))
			if err != nil {
				t.Fatal(err)
			}
			var receipt Receipt
			if err := decodeStrict(raw, &receipt); err != nil {
				t.Fatal(err)
			}
			replacement := mutation.data()
			if err := writeFile(filepath.Join(out, "native-probe"), replacement); err != nil {
				t.Fatal(err)
			}
			receipt.Artifacts["native-probe"] = identity(replacement)
			receipt.Commands[7].Tool = identity(replacement)
			if err := writeJSON(filepath.Join(out, "receipt.json"), receipt); err != nil {
				t.Fatal(err)
			}
			if err := verify(".", out); err == nil || evidenceExitCode(err) != 1 {
				t.Fatalf("coordinated artifact/execution substitution must be invalid, got %v", err)
			}
		})
	}
}

func TestNativeStructureRejectsMalformedHeadersSegmentsAndEntry(t *testing.T) {
	order := binary.LittleEndian
	program := func(index int) int { return 64 + index*56 }
	tests := []struct {
		name     string
		category string
		mutate   func([]byte) []byte
	}{
		{"wrong-magic", "format", func(raw []byte) []byte { raw[0] = 0; return raw }},
		{"wrong-class", "class", func(raw []byte) []byte { raw[4] = byte(elf.ELFCLASS32); return raw }},
		{"wrong-endianness", "endianness", func(raw []byte) []byte { raw[5] = byte(elf.ELFDATA2MSB); return raw }},
		{"wrong-ident-version", "version", func(raw []byte) []byte { raw[6] = 0; return raw }},
		{"wrong-header-version", "version", func(raw []byte) []byte { order.PutUint32(raw[20:], 0); return raw }},
		{"wrong-machine", "architecture", func(raw []byte) []byte { order.PutUint16(raw[18:], uint16(elf.EM_AARCH64)); return raw }},
		{"relocatable-object", "type", func(raw []byte) []byte { order.PutUint16(raw[16:], uint16(elf.ET_REL)); return raw }},
		{"missing-program-headers", "header", func(raw []byte) []byte { order.PutUint16(raw[56:], 0); return raw }},
		{"program-header-file-overflow", "header-bounds", func(raw []byte) []byte { order.PutUint64(raw[32:], math.MaxUint64); return raw }},
		{"section-header-file-overflow", "header-bounds", func(raw []byte) []byte { order.PutUint64(raw[40:], math.MaxUint64); return raw }},
		{"truncated-header-table", "header-bounds", func(raw []byte) []byte { return raw[:len(raw)-1] }},
		{"section-file-overflow", "section-bounds", func(raw []byte) []byte { order.PutUint64(raw[0x3740+14*64+32:], math.MaxUint64); return raw }},
		{"load-file-overflow", "segment-bounds", func(raw []byte) []byte { order.PutUint64(raw[program(3)+32:], math.MaxUint64); return raw }},
		{"load-memory-smaller-than-file", "segment-bounds", func(raw []byte) []byte { order.PutUint64(raw[program(3)+40:], 0x2a8); return raw }},
		{"load-address-overflow", "segment-bounds", func(raw []byte) []byte { order.PutUint64(raw[program(3)+16:], math.MaxUint64); return raw }},
		{"misaligned-load", "segment-bounds", func(raw []byte) []byte { order.PutUint64(raw[program(3)+8:], 0x1001); return raw }},
		{"overlapping-load-storage", "segment-bounds", func(raw []byte) []byte { order.PutUint64(raw[program(5)+16:], 0x1dd0); return raw }},
		{"missing-executable-permission", "permissions", func(raw []byte) []byte { order.PutUint32(raw[program(3)+4:], uint32(elf.PF_R)); return raw }},
		{"writable-executable-segment", "permissions", func(raw []byte) []byte {
			order.PutUint32(raw[program(3)+4:], uint32(elf.PF_R|elf.PF_W|elf.PF_X))
			return raw
		}},
		{"executable-stack", "permissions", func(raw []byte) []byte {
			order.PutUint32(raw[program(12)+4:], uint32(elf.PF_R|elf.PF_W|elf.PF_X))
			return raw
		}},
		{"entry-in-data", "entry", func(raw []byte) []byte { order.PutUint64(raw[24:], 0x4008); return raw }},
		{"entry-at-zero", "entry", func(raw []byte) []byte { order.PutUint64(raw[24:], 0); return raw }},
		{"entry-outside-file-backed-text", "entry", func(raw []byte) []byte { order.PutUint64(raw[program(3)+32:], 0xc0); return raw }},
		{"entry-overflow-address", "entry", func(raw []byte) []byte { order.PutUint64(raw[24:], math.MaxUint64); return raw }},
		{"text-section-without-execution", "entry", func(raw []byte) []byte { order.PutUint64(raw[0x3740+14*64+8:], uint64(elf.SHF_ALLOC)); return raw }},
		{"changed-interpreter", "interpreter", func(raw []byte) []byte { raw[0x394+1] = 'x'; return raw }},
		{"different-mapped-entry", "specimen-structure", func(raw []byte) []byte { order.PutUint64(raw[24:], 0x1050); return raw }},
		{"different-header-inventory", "specimen-structure", func(raw []byte) []byte { order.PutUint16(raw[56:], 13); return raw }},
	}
	for _, test := range tests {
		t.Run(test.name, func(t *testing.T) {
			raw := test.mutate(reviewedNativeBytes(t))
			// All mutations have fresh, internally consistent content identities.
			// The assertion requires a structural rejection before the final
			// independently pinned identity check, not a stale receipt checksum.
			if identity(raw).SHA256 == historicalNativeSHA256V1 {
				t.Fatal("negative control did not change artifact content")
			}
			assertNativeFailure(t, raw, test.category)
		})
	}
}
