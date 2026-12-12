// Command qr-inventory joins the frozen qrencode disassembly and MC survey.
// It never supplies edges to Forge or gives a qualification verdict.
package main

import (
	"bytes"
	"crypto/sha256"
	"debug/pe"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"log"
	"os"
	"path/filepath"
	"strconv"
	"strings"
)

type site struct {
	rva, size                            int
	owner, op, class, effects, asm, edge string
	targets                              []int
	fall, seen                           bool
}

type survey struct {
	file  *pe.File
	base  int
	rows  []*site
	byRVA map[int]*site
}

func check(err error) {
	if err != nil {
		log.Fatal(err)
	}
}

func require(ok bool, msg string) {
	if !ok {
		log.Fatal(msg)
	}
}

func read(path string) []byte {
	data, err := os.ReadFile(path)
	check(err)
	return data
}

func number(s string, base int) int {
	n, err := strconv.ParseUint(s, base, 63)
	check(err)
	return int(n)
}

func lines(path string) []string {
	return strings.Split(strings.TrimSuffix(string(read(path)), "\n"), "\n")
}

func (s *survey) at(rva, size int) []byte {
	for _, sec := range s.file.Sections {
		offset := rva - int(sec.VirtualAddress)
		if offset >= 0 && size >= 0 && offset <= int(min(sec.VirtualSize, sec.Size))-size {
			data := make([]byte, size)
			_, err := sec.ReadAt(data, int64(offset))
			check(err)
			return data
		}
	}
	log.Fatalf("unmapped %#x + %d", rva, size)
	return nil
}

func (s *survey) decode(dir string) {
	var stop int
	for _, sym := range s.file.Symbols {
		if sym.Name == "__CTOR_LIST__" {
			require(sym.SectionNumber > 0 && int(sym.SectionNumber) <= len(s.file.Sections), "invalid constructor section")
			stop = int(s.file.Sections[sym.SectionNumber-1].VirtualAddress + sym.Value)
		}
	}
	text := s.file.Section(".text")
	require(text != nil && stop > int(text.VirtualAddress) && stop < int(text.VirtualAddress+text.VirtualSize), "constructor boundary")
	next := int(text.VirtualAddress)
	for _, line := range lines(filepath.Join(dir, "sites.out")) {
		f := strings.Split(line, "\t")
		require(len(f) == 5, "malformed survey")
		addr := number(f[0], 0)
		if addr >= stop {
			break
		}
		n := number(f[1], 10)
		require(addr == next && n > 0 && n <= 15 && f[2] != "unknown", "noncontiguous MC survey")
		row := &site{rva: addr, size: n, op: f[2], class: f[3], effects: f[4]}
		s.rows = append(s.rows, row)
		s.byRVA[addr] = row
		next += n
	}
	require(next == stop, "incomplete text prefix")
	owner := ""
	for _, line := range lines(filepath.Join(dir, "llvm-asm.txt")) {
		if strings.HasSuffix(line, ">:") {
			_, owner, _ = strings.Cut(line, "<")
			owner = strings.TrimSuffix(owner, ">:")
			continue
		}
		address, body, ok := strings.Cut(line, ": ")
		if !ok || !strings.HasPrefix(address, "1400") {
			continue
		}
		addr := number(address, 16) - s.base
		if addr >= stop {
			break
		}
		row := s.byRVA[addr]
		raw, asm, ok := strings.Cut(body, "\t")
		require(ok && row != nil && row.asm == "", line)
		data, err := hex.DecodeString(strings.Join(strings.Fields(raw), ""))
		check(err)
		require(bytes.Equal(data, s.at(addr, row.size)), line)
		row.asm = strings.Join(strings.Fields(asm), " ")
		row.owner = owner
	}
	for i, row := range s.rows {
		require(row.asm != "", fmt.Sprintf("missing assembly at %#x", row.rva))
		s.connect(i, row)
	}
}

// Indexed transfers have no inferred destination until the reviewed tables are joined.
// A preceding pointer load gives only an initial target, never an immutability proof.
func (s *survey) connect(i int, row *site) {
	f := strings.Fields(row.asm)
	row.fall = true
	if row.class != "transfer" {
		return
	}
	if strings.HasPrefix(f[0], "ret") {
		row.fall = false
		row.edge = "return"
		return
	}
	row.fall = f[0] != "jmp"
	if len(f) > 1 && strings.HasPrefix(f[1], "0x") {
		target := number(f[1], 0) - s.base
		require(s.byRVA[target] != nil, row.asm)
		row.targets = []int{target}
		row.edge = "direct"
		return
	}
	row.edge = "unknown"
	if strings.Contains(row.asm, "[rip") {
		s.pointer(row, row.asm, 0)
		return
	}
	if row.op != "CALL64r" || i == 0 {
		return
	}
	prev := s.rows[i-1]
	if strings.HasPrefix(prev.asm, "mov "+f[1]+", qword ptr [rip") {
		s.pointer(row, prev.asm, prev.rva)
	}
}

// Symbol spellings alone are ambiguous. MinGW's __imp___acrt_iob_func
// names a writable image pointer outside the loader's IAT in these PEs.
func (s *survey) inIAT(cell int) bool {
	table := s.file.OptionalHeader.(*pe.OptionalHeader64).DataDirectory[pe.IMAGE_DIRECTORY_ENTRY_IAT]
	delta := cell - int(table.VirtualAddress)
	return delta >= 0 && delta%8 == 0 && delta <= int(table.Size)-8
}

func (s *survey) pointer(row *site, asm string, load int) {
	_, addr, ok := strings.Cut(asm, "# ")
	require(ok && len(strings.Fields(addr)) > 0, asm)
	cell := number(strings.Fields(addr)[0], 0) - s.base
	if s.inIAT(cell) {
		row.edge = "IAT"
		if load != 0 {
			row.edge = fmt.Sprintf("IAT-load@%#x", load)
		}
	} else if strings.Contains(asm, "<__imp___acrt_iob_func>") {
		target := int(binary.LittleEndian.Uint64(s.at(cell, 8))) - s.base
		require(s.byRVA[target] != nil, asm)
		row.edge = "initial-iob"
		row.targets = []int{target}
	}
}

func (s *survey) tables(config, path string) {
	joined := 0
	for _, line := range lines(path) {
		f := strings.Fields(line)
		if len(f) == 0 || f[0] != config {
			continue
		}
		require(len(f) == 5, line)
		jump, base, count := number(f[1], 16), number(f[2], 16), number(f[3], 10)
		row := s.byRVA[jump]
		require(row != nil && row.edge == "unknown" && count > 0 && count <= 1024, line)
		require((f[4] == "rel32" && row.op == "JMP64r") || (f[4] == "va64" && strings.HasPrefix(row.op, "CALL64")), line)
		joined++
		row.edge = fmt.Sprintf("initial-%s@%#x", f[4], base)
		for i := range count {
			var target int
			switch f[4] {
			case "rel32":
				target = base + int(int32(binary.LittleEndian.Uint32(s.at(base+i*4, 4))))
			case "va64":
				target = int(binary.LittleEndian.Uint64(s.at(base+i*8, 8))) - s.base
			default:
				log.Fatal(line)
			}
			require(s.byRVA[target] != nil, fmt.Sprintf("%s index %d -> %#x", line, i, target))
			row.targets = append(row.targets, target)
		}
	}
	// Each approved image has eighteen switch sites and five pointer-table sites.
	require(joined == 23, "incomplete transfer-table inventory")
}

func (s *survey) walk(queue []int) error {
	for len(queue) > 0 {
		row := s.byRVA[queue[0]]
		if row == nil {
			return fmt.Errorf("missing static successor %#x", queue[0])
		}
		queue = queue[1:]
		if row.seen {
			continue
		}
		row.seen = true
		queue = append(queue, row.targets...)
		if row.fall {
			queue = append(queue, row.rva+row.size)
		}
	}
	return nil
}

func (s *survey) write(path string) {
	var out bytes.Buffer
	fmt.Fprintln(&out, "rva\tsize\tlabel\topcode\tclassifier\tmc_effects\tassembly\tedge\tordered_targets\tstatic_candidate")
	for _, r := range s.rows {
		var targets []string
		for _, t := range r.targets {
			targets = append(targets, fmt.Sprintf("%#x", t))
		}
		fmt.Fprintf(&out, "%#x\t%d\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%t\n", r.rva, r.size, r.owner, r.op, r.class, r.effects, r.asm, r.edge, strings.Join(targets, ","), r.seen)
	}
	check(os.WriteFile(path, out.Bytes(), 0644))
}

func main() {
	log.SetFlags(0)
	log.SetPrefix("qr-inventory: ")
	if len(os.Args) != 6 {
		fmt.Fprintln(os.Stderr, "usage: qr-inventory images.json tables.tsv Debug|Release build-dir output.tsv")
		os.Exit(2)
	}
	config, dir := os.Args[3], os.Args[4]
	var ids map[string]struct {
		SHA256 string
		Bytes  int
	}
	check(json.Unmarshal(read(os.Args[1]), &ids))
	data := read(filepath.Join(dir, "bin/qrencode.exe"))
	id := ids[config]
	require(id.Bytes == len(data) && id.SHA256 == fmt.Sprintf("%x", sha256.Sum256(data)), "wrong frozen PE")
	file, err := pe.NewFile(bytes.NewReader(data))
	check(err)
	defer file.Close()
	header, ok := file.OptionalHeader.(*pe.OptionalHeader64)
	require(ok, "expected PE32+")
	require(file.Machine == pe.IMAGE_FILE_MACHINE_AMD64 && header.ImageBase == 0x140000000 && header.AddressOfEntryPoint == 0x14d0, "unexpected PE profile")
	s := survey{file: file, base: int(header.ImageBase), byRVA: map[int]*site{}}
	s.decode(dir)
	s.tables(config, os.Args[2])
	// MainCRTStartup, C/C++ initializer tables, and both loader callbacks.
	roots := []int{int(header.AddressOfEntryPoint), 0x1010, 0x1130}
	tls := header.DataDirectory[pe.IMAGE_DIRECTORY_ENTRY_TLS]
	callbacks := int(binary.LittleEndian.Uint64(s.at(int(tls.VirtualAddress)+24, 8))) - s.base
	for i := range 3 {
		va := binary.LittleEndian.Uint64(s.at(callbacks+i*8, 8))
		require((i == 2) == (va == 0), "unexpected callback count")
		if va != 0 {
			roots = append(roots, int(va)-s.base)
		}
	}
	check(s.walk(roots))
	s.write(os.Args[5])
}
