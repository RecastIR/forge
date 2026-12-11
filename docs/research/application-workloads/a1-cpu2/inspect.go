// Inspect frozen workload ledgers and exact linked instruction bytes. This is
// an offline evidence producer, not an instruction or qualification authority.
package main

import (
	"bytes"
	"context"
	"crypto/sha256"
	"debug/pe"
	"encoding/binary"
	"encoding/csv"
	"encoding/hex"
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"strings"
	"time"
)

var forms = []string{"AND32mi", "CMP32mr", "CMP32mi", "CMP64mi32", "OR32rm"}
var frozenHashes = []string{"bf6fa937c65483cd2a78ecd7b4fd194438131a6d47ecf7dbb8f5f2a486337a4f", "cc9524715f5bab0ed80e934021e57b7124c99072dd88d7cdf620d9f4b431147f"}

func must(err error) {
	if err != nil {
		panic(err)
	}
}
func read(path string) []byte { data, err := os.ReadFile(path); must(err); return data }
func hash(data []byte) string { return fmt.Sprintf("%x", sha256.Sum256(data)) }
func number(s string) uint64  { value, err := strconv.ParseUint(s, 0, 64); must(err); return value }
func selected(name string) bool {
	for _, form := range forms {
		if form == name {
			return true
		}
	}
	return false
}
func save(path string, data []byte) { must(os.WriteFile(path, data, 0644)) }
func report(path string, value any) {
	data, err := json.MarshalIndent(value, "", "  ")
	must(err)
	save(path, append(data, '\n'))
}
func run(observer, image, root, output string) string {
	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()
	command := exec.CommandContext(ctx, observer, image, root)
	command.WaitDelay = 2 * time.Second
	var stderr bytes.Buffer
	command.Stderr = &stderr
	stdout, err := command.Output()
	save(output, stdout)
	save(output+".stderr", stderr.Bytes())
	must(err)
	return string(stdout)
}
func replacement(text, separator string) string {
	for _, form := range forms {
		text = strings.ReplaceAll(text, form+separator+"unrecognized", form+separator+"integer")
	}
	return text
}
func rvaBytes(image *pe.File, rva uint32, size uint32) []byte {
	for _, section := range image.Sections {
		if rva >= section.VirtualAddress && uint64(rva)+uint64(size) <= uint64(section.VirtualAddress)+uint64(section.Size) {
			data, err := section.Data()
			must(err)
			offset := rva - section.VirtualAddress
			return data[offset : offset+size]
		}
	}
	panic(fmt.Sprintf("unbacked RVA %x extent %d", rva, size))
}
func export(image *pe.File, name string) uint32 {
	header := image.OptionalHeader.(*pe.OptionalHeader64)
	table := rvaBytes(image, header.DataDirectory[0].VirtualAddress, 40)
	count := binary.LittleEndian.Uint32(table[24:])
	functions := binary.LittleEndian.Uint32(table[28:])
	names := binary.LittleEndian.Uint32(table[32:])
	ordinals := binary.LittleEndian.Uint32(table[36:])
	for i := uint32(0); i < count; i++ {
		at := binary.LittleEndian.Uint32(rvaBytes(image, names+4*i, 4))
		text := []byte{}
		for j := uint32(0); j < 1024; j++ {
			b := rvaBytes(image, at+j, 1)[0]
			if b == 0 {
				break
			}
			text = append(text, b)
		}
		if string(text) == name {
			index := binary.LittleEndian.Uint16(rvaBytes(image, ordinals+2*i, 2))
			return binary.LittleEndian.Uint32(rvaBytes(image, functions+4*uint32(index), 4))
		}
	}
	panic("missing export " + name)
}
func main() {
	frozen := flag.String("frozen", "", "original reproduced workload directory")
	fixtures := flag.String("fixtures", "", "ordinary Windows fixture directory")
	observer := flag.String("observer", "", "existing A1 static observer")
	output := flag.String("output", "", "new output directory")
	flag.Parse()
	if *frozen == "" || *fixtures == "" || *observer == "" || *output == "" {
		panic("all four flags are required")
	}
	must(os.MkdirAll(*output, 0755))
	old := "docs/research/application-workloads/a1-cpu1/evidence"
	workloads := map[string]any{}
	fixtureRecords := map[string]any{}
	total := 0
	for i, config := range []string{"Debug", "Release"} {
		path := filepath.Join(*frozen, config, "bin/a1_adler32.exe")
		data := read(path)
		if hash(data) != frozenHashes[i] {
			panic("frozen PE changed: " + config)
		}
		graph := run(*observer, path, "0x1530", filepath.Join(*output, config+"-recovery.txt"))
		prior := string(read(filepath.Join(old, config+"-recovery.txt")))
		if graph != replacement(prior, " ") {
			panic("recovery graph or non-target classification changed: " + config)
		}
		ledger := read(filepath.Join(old, config+"-instructions.tsv"))
		reader := csv.NewReader(bytes.NewReader(ledger))
		reader.Comma = '\t'
		rows, err := reader.ReadAll()
		must(err)
		image, err := pe.NewFile(bytes.NewReader(data))
		must(err)
		sites := []map[string]any{}
		for _, row := range rows[1:] {
			rva := uint32(number(row[1]))
			encoded, err := hex.DecodeString(row[3])
			must(err)
			if !bytes.Equal(rvaBytes(image, rva, uint32(len(encoded))), encoded) {
				panic("ledger bytes differ: " + row[1])
			}
			if selected(row[4]) {
				sites = append(sites, map[string]any{"rva": row[1], "bytes": row[3], "opcode": row[4], "operands": row[6], "edges": row[7]})
			}
		}
		must(image.Close())
		total += len(rows) - 1
		updated := []byte(replacement(string(ledger), "\t"))
		save(filepath.Join(*output, config+"-instructions.tsv"), updated)
		workloads[config] = map[string]any{"sha256": hash(data), "root_rva": "0x1530", "selected_sites": len(rows) - 1, "new_form_sites": sites, "unrecognized_before": strings.Count(prior, " unrecognized\n"), "unrecognized_after": strings.Count(graph, " unrecognized\n"), "graph_and_bytes": "all original sites, bytes, calls and edges identical; only five classifier dispositions changed", "ledger_sha256": hash(updated)}
	}
	if total != 724 {
		panic("original 724-site inventory changed")
	}
	var vectors struct {
		Forms map[string][]struct {
			ID    string `json:"id"`
			Route string `json:"route"`
			RHS   string `json:"rhs"`
		} `json:"forms"`
	}
	must(json.Unmarshal(read("tests/differential/fixtures/arithmetic/memory_vectors.json"), &vectors))
	for _, config := range []string{"debug", "release"} {
		for _, opcode := range forms {
			form := strings.ToLower(opcode)
			path := filepath.Join(*fixtures, config, "memory_"+form+".exe")
			data := read(path)
			image, err := pe.NewFile(bytes.NewReader(data))
			must(err)
			root := export(image, "memory_"+form)
			graph := run(*observer, path, fmt.Sprintf("0x%x", root), filepath.Join(*output, config+"-"+form+"-recovery.txt"))
			sites := []map[string]any{}
			for _, line := range strings.Split(graph, "\n") {
				parts := strings.Fields(line)
				if len(parts) != 4 || parts[0] != "step" || parts[2] != opcode {
					continue
				}
				if parts[3] != "integer" || len(sites) >= len(vectors.Forms[form]) {
					panic("fixture classifier/count differs")
				}
				v := vectors.Forms[form][len(sites)]
				rva64, err := strconv.ParseUint(parts[1], 16, 32)
				must(err)
				rva := uint32(rva64)
				prefix := []byte{}
				if opcode == "CMP64mi32" {
					prefix = append(prefix, 0x48)
				}
				op, reg := byte(0x81), byte(7)
				if opcode == "AND32mi" {
					reg = 4
				}
				if opcode == "CMP32mr" {
					op, reg = 0x39, 0
				}
				if opcode == "OR32rm" {
					op, reg = 0x0b, 0
				}
				prefix = append(prefix, op)
				if v.Route == "stack" {
					prefix = append(prefix, 0x84|reg<<3, 0x24, 208, 0, 0, 0)
				} else {
					prefix = append(prefix, 5|reg<<3)
				}
				size := len(prefix)
				if v.Route != "stack" {
					size += 4
				}
				if op == 0x81 {
					size += 4
				}
				actual := rvaBytes(image, rva, uint32(size))
				if !bytes.HasPrefix(actual, prefix) {
					panic("fixture encoding differs: " + v.ID)
				}
				if op == 0x81 {
					imm, err := strconv.ParseUint(v.RHS, 16, 64)
					must(err)
					if binary.LittleEndian.Uint32(actual[len(actual)-4:]) != uint32(imm) {
						panic("full immediate differs")
					}
				}
				sites = append(sites, map[string]any{"case": v.ID, "route": v.Route, "rva": fmt.Sprintf("0x%x", rva), "opcode": opcode, "bytes": hex.EncodeToString(actual)})
			}
			if len(sites) != len(vectors.Forms[form]) {
				panic("fixture exact-site inventory incomplete")
			}
			must(image.Close())
			fixtureRecords[config+"/"+form] = map[string]any{"sha256": hash(data), "root_rva": fmt.Sprintf("0x%x", root), "sites": sites}
		}
	}
	report(filepath.Join(*output, "inventory.json"), map[string]any{"schema": "forge.a1cpu2-inventory.v1", "observer_sha256": hash(read(*observer)), "source_sha256": hash(read("docs/research/application-workloads/a1-cpu2/inspect.go")), "workloads": workloads, "fixtures": fixtureRecords})
	fmt.Println("724 frozen sites reconciled; 260 exact fixture encodings verified")
}
