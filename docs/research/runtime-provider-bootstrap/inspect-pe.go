// Standalone research inventory. It does not execute or modify input images.
package main

import (
    "crypto/sha256"
    "debug/pe"
    "encoding/hex"
    "encoding/json"
    "fmt"
    "os"
    "strings"
)

func main() {
    var results []map[string]interface{}
    for _, name := range os.Args[1:] {
        b, err := os.ReadFile(name); if err != nil { panic(err) }
        f, err := pe.Open(name); if err != nil { panic(err) }
        o, ok := f.OptionalHeader.(*pe.OptionalHeader64); if !ok || f.Machine != pe.IMAGE_FILE_MACHINE_AMD64 { panic("expected AMD64 PE32+") }
        imps, err := f.ImportedSymbols(); if err != nil { panic(err) }
        hash := sha256.Sum256(b)
        dlls := make(map[string]int)
        for _, imp := range imps { dlls[imp[strings.LastIndexByte(imp, ':')+1:]]++ }
        var textSize, textRawSize uint32
        for _, s := range f.Sections { if s.Name == ".text" { textSize, textRawSize = s.VirtualSize, s.Size } }
        syms := make(map[string]string)
        wanted := map[string]bool{
            "mainCRTStartup": true, "__tmainCRTStartup": true, "main": true, "__main": true,
            "__dyn_tls_init": true, "__dyn_tls_dtor": true, "_pei386_runtime_relocator": true,
            "_GLOBAL__sub_I_bootstrap.cpp": true, "_rt0_amd64_windows": true, "_rt0_amd64": true,
            "runtime.rt0_go.abi0": true, "runtime.wintls.abi0": true, "runtime.osinit": true,
            "runtime.schedinit": true, "runtime.main": true, "runtime.morestack.abi0": true,
            "runtime.preemptM": true, "runtime.newosproc": true, "runtime.gcStart": true,
            "runtime.pclntab": true, "runtime.findfunctab": true, "local_value": true,
        }
        for _, s := range f.Symbols {
            if wanted[s.Name] && s.SectionNumber > 0 && int(s.SectionNumber) <= len(f.Sections) {
                syms[s.Name] = fmt.Sprintf("0x%x", uint64(f.Sections[s.SectionNumber-1].VirtualAddress)+uint64(s.Value))
            }
        }
        results = append(results, map[string]interface{}{
            "file": name, "bytes": len(b), "sha256": hex.EncodeToString(hash[:]),
            "machine": fmt.Sprintf("0x%x", f.Machine), "entry_rva": fmt.Sprintf("0x%x", o.AddressOfEntryPoint),
            "image_base": fmt.Sprintf("0x%x", o.ImageBase), "image_size": o.SizeOfImage,
            "text_virtual_bytes": textSize, "text_file_bytes": textRawSize,
            "import_count": len(imps), "import_dlls": dlls, "imports": imps,
            "exception_directory": o.DataDirectory[3], "tls_directory": o.DataDirectory[9],
            "selected_symbol_rvas": syms,
        })
        f.Close()
    }
    out, err := json.MarshalIndent(results,"","  "); if err != nil { panic(err) }
    fmt.Println(string(out))
}
