package main

import (
	"debug/pe"
	"testing"
)

func TestTraversal(t *testing.T) {
	s := survey{byRVA: map[int]*site{
		1: {rva: 1, size: 1, fall: true, targets: []int{4}},
		2: {rva: 2, size: 1, targets: []int{1}},
		3: {rva: 3, size: 1},
		4: {rva: 4, size: 1, targets: []int{5, 6, 5}},
		5: {rva: 5, size: 1}, 6: {rva: 6, size: 1},
	}}
	if err := s.walk([]int{1}); err != nil {
		t.Fatal(err)
	}
	for rva, row := range s.byRVA {
		if row.seen != (rva != 3) {
			t.Errorf("incorrect visit at %d", rva)
		}
	}
}

func TestUnknownRegisterCall(t *testing.T) {
	s := survey{}
	row := site{op: "CALL64r", asm: "call rax", class: "transfer"}
	s.connect(0, &row)
	if row.edge != "unknown" || !row.fall || len(row.targets) != 0 {
		t.Fatal("guessed register call")
	}
}

func TestRejectMissingTarget(t *testing.T) {
	s := survey{byRVA: map[int]*site{}}
	if err := s.walk([]int{1}); err == nil {
		t.Error("accepted missing site")
	}
}

func TestImagePointerOutsideIAT(t *testing.T) {
	header := new(pe.OptionalHeader64)
	header.DataDirectory[pe.IMAGE_DIRECTORY_ENTRY_IAT] = pe.DataDirectory{VirtualAddress: 0x252a0, Size: 0x260}
	s := survey{file: &pe.File{OptionalHeader: header}}
	if s.inIAT(0x18170) || s.inIAT(0x25500) || s.inIAT(0x252a1) || !s.inIAT(0x253b0) {
		t.Error("incorrect Release IAT extent")
	}
}
