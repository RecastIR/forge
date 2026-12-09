// Standalone research producer: go run reproduce.go observations.go verify_observations.go ...
// It compiles unchanged production compiler sources without altering supported CMake presets.
package main

import (
	"crypto/sha256"
	"debug/pe"
	"encoding/hex"
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"runtime"
	"sort"
	"strings"
	"time"
)

const baseline = "9860bc2bac5a7536ffa863abd8b00b4685ccf24b"

type command struct {
	Name      string   `json:"name"`
	Arguments []string `json:"arguments"`
	Directory string   `json:"directory"`
	Exit      int      `json:"exit"`
	Duration  int64    `json:"duration_nanoseconds"`
	Stdout    string   `json:"stdout"`
	Stderr    string   `json:"stderr"`
}

type fileIdentity struct {
	Path   string `json:"path"`
	SHA256 string `json:"sha256"`
	Bytes  int64  `json:"bytes"`
}

type receipt struct {
	Baseline              string                        `json:"baseline_revision"`
	Producer              string                        `json:"producer_revision"`
	Host                  string                        `json:"host"`
	Go                    string                        `json:"go_version"`
	Commands              []command                     `json:"commands"`
	Sources               []fileIdentity                `json:"sources"`
	Tools                 []fileIdentity                `json:"tools"`
	Outputs               []fileIdentity                `json:"outputs"`
	Status                string                        `json:"status"`
	ObservationValidation *observationValidationBinding `json:"observation_validation,omitempty"`
}

type observationValidationBinding struct {
	Schema         string `json:"schema"`
	ContractSHA256 string `json:"contract_sha256"`
	Specimens      int    `json:"specimens"`
}

func must(err error) {
	if err != nil {
		panic(err)
	}
}

func identity(path, label string) fileIdentity {
	data, err := os.ReadFile(path)
	must(err)
	digest := sha256.Sum256(data)
	return fileIdentity{label, hex.EncodeToString(digest[:]), int64(len(data))}
}

func writeJSON(path string, value any) {
	data, err := json.MarshalIndent(value, "", "  ")
	must(err)
	must(os.WriteFile(path, append(data, '\n'), 0644))
}

func main() {
	rootArg := flag.String("root", ".", "Forge repository root")
	llvmArg := flag.String("llvm-bin", "", "LLVM 23.1.5 executable directory")
	xmlArg := flag.String("xml-library", "", "explicit libxml2 file if the host lacks the development linker name")
	outArg := flag.String("out", "", "fresh output directory; objects remain under build/tmp")
	verifyArg := flag.String("verify-observations", "", "revalidate retained production observations without native execution")
	verificationOut := flag.String("verification-out", "", "new verification-event JSON path; the original capture stays immutable")
	validatorBuild := flag.String("observation-build-record", "", "prepared source-bound Go validator record")
	flag.Parse()
	root, err := filepath.Abs(*rootArg)
	must(err)
	if *verifyArg != "" {
		if *llvmArg != "" || *xmlArg != "" || *outArg != "" {
			panic("observation revalidation cannot select native capture options")
		}
		capture, err := filepath.Abs(*verifyArg)
		must(err)
		if *verificationOut == "" {
			panic("-verification-out is required")
		}
		output, err := filepath.Abs(*verificationOut)
		must(err)
		if err := runProductionObservationVerification(root, capture, output, *validatorBuild); err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(1)
		}
		return
	}
	if *verificationOut != "" || *validatorBuild != "" {
		panic("verification options require -verify-observations")
	}
	out, err := filepath.Abs(*outArg)
	must(err)
	llvm, err := filepath.Abs(*llvmArg)
	must(err)
	if *outArg == "" || *llvmArg == "" {
		panic("-out and -llvm-bin are required")
	}
	if runtime.Version() != "go1.27.4" {
		panic("this retained experiment requires go1.27.4")
	}
	contract, err := loadProductionObservationContract(root)
	must(err)
	must(validateProductionExpectationInputs(root, contract))
	if _, err := os.Stat(out); err == nil || !os.IsNotExist(err) {
		panic("output directory must not exist")
	}
	must(os.MkdirAll(out, 0755))
	must(os.MkdirAll(filepath.Join(root, "build", "tmp"), 0755))
	work, err := os.MkdirTemp(filepath.Join(root, "build", "tmp"), "rec1-production-")
	must(err)
	record := receipt{Baseline: baseline, Host: runtime.GOOS + "/" + runtime.GOARCH, Go: runtime.Version(), Status: "running"}
	defer func() {
		if failure := recover(); failure != nil {
			record.Status = "failed"
			writeJSON(filepath.Join(out, "receipt.json"), record)
			fmt.Fprintln(os.Stderr, failure)
			os.Exit(1)
		}
	}()
	run := func(name string, args ...string) string {
		started := time.Now()
		cmd := exec.Command(args[0], args[1:]...)
		cmd.Dir = root
		var stderr strings.Builder
		cmd.Stderr = &stderr
		stdout, err := cmd.Output()
		code := 0
		if err != nil {
			code = -1
			if exit, ok := err.(*exec.ExitError); ok {
				code = exit.ExitCode()
			}
		}
		if name == "production-recovery" || name == "independent-disassembly" {
			must(os.WriteFile(filepath.Join(out, name+".stdout"), stdout, 0644))
			must(os.WriteFile(filepath.Join(out, name+".stderr"), []byte(stderr.String()), 0644))
		}
		record.Commands = append(record.Commands, command{name, args, root, code, time.Since(started).Nanoseconds(), string(stdout), stderr.String()})
		writeJSON(filepath.Join(out, "receipt.json"), record)
		if err != nil {
			panic(fmt.Sprintf("%s: %v; inspect receipt.json command stderr", name, err))
		}
		return string(stdout)
	}
	record.Producer = strings.TrimSpace(run("repository-head", "git", "rev-parse", "HEAD"))
	committedPaths := append([]string{specimenDirectory + "/recover.cpp", specimenDirectory + "/inputs"}, observationValidatorPaths...)
	run("producer-source-committed", append([]string{"git", "diff", "--exit-code", "HEAD", "--"}, committedPaths...)...)
	trackedPaths := append([]string{specimenDirectory + "/recover.cpp", specimenDirectory + "/inputs/shared-forward.exe"}, observationValidatorPaths...)
	run("producer-tracked", append([]string{"git", "ls-files", "--error-unmatch"}, trackedPaths...)...)
	run("production-source-unchanged", "git", "diff", "--exit-code", baseline, "--", "compiler", "runtime/include", "tests/fixtures/generate.py", "tests/differential/fixtures/functions/call_leaves.S", "tests/integration/test_functions.py")
	version := strings.TrimSpace(run("llvm-version", filepath.Join(llvm, "llvm-config"), "--version"))
	if version != "23.1.5" {
		panic("this retained experiment requires LLVM 23.1.5")
	}
	for _, name := range []string{"clang++", "llvm-config", "llvm-mc", "lld-link", "llvm-objdump"} {
		record.Tools = append(record.Tools, identity(filepath.Join(llvm, name), name))
	}
	run("compiler-version", filepath.Join(llvm, "clang++"), "--version")
	for _, directory := range []string{"compiler", "runtime/include"} {
		must(filepath.WalkDir(filepath.Join(root, directory), func(path string, entry os.DirEntry, err error) error {
			if err != nil {
				return err
			}
			if !entry.IsDir() && (strings.HasSuffix(path, ".h") || strings.HasSuffix(path, ".cpp") || strings.HasSuffix(path, ".def") || strings.HasSuffix(path, "CMakeLists.txt")) {
				relative, err := filepath.Rel(root, path)
				if err != nil {
					return err
				}
				record.Sources = append(record.Sources, identity(path, relative))
			}
			return nil
		}))
	}
	producer := "docs/research/block-recovery/specimens/"
	producerSources := append([]string{producer + "recover.cpp", "tests/fixtures/generate.py", "tests/integration/test_functions.py", "tests/differential/fixtures/functions/call_leaves.S"}, observationValidatorPaths...)
	for _, path := range producerSources {
		record.Sources = append(record.Sources, identity(filepath.Join(root, path), path))
	}
	sort.Slice(record.Sources, func(i, j int) bool { return record.Sources[i].Path < record.Sources[j].Path })
	cmake, err := os.ReadFile(filepath.Join(root, "compiler/CMakeLists.txt"))
	must(err)
	sources := regexp.MustCompile(`src/[A-Za-z0-9_./]+\.cpp`).FindAllString(string(cmake), -1)
	if len(sources) == 0 {
		panic("no production compiler source inventory")
	}
	flags := strings.Fields(run("compiler-flags", filepath.Join(llvm, "llvm-config"), "--cxxflags"))
	flags = append(flags, "-std=c++20", "-fexceptions", "-O0", "-g0", "-I"+filepath.Join(root, "compiler/src"), "-I"+filepath.Join(root, "runtime/include"))
	objects := []string{}
	for index, source := range sources {
		object := filepath.Join(work, fmt.Sprintf("%02d.o", index))
		args := append([]string{filepath.Join(llvm, "clang++")}, flags...)
		args = append(args, "-c", filepath.Join(root, "compiler", source), "-o", object)
		run(fmt.Sprintf("compile-%02d", index), args...)
		objects = append(objects, object)
	}
	linkFlags := strings.Fields(run("linker-flags", filepath.Join(llvm, "llvm-config"), "--ldflags", "--libs", "debugInfoDWARF", "object", "transformutils", "core", "x86disassembler", "x86desc", "x86info", "--system-libs"))
	if *xmlArg != "" {
		for index, value := range linkFlags {
			if value == "-lxml2" {
				linkFlags[index] = *xmlArg
			}
		}
		record.Tools = append(record.Tools, identity(*xmlArg, "libxml2"))
	}
	executable := filepath.Join(work, "recover")
	args := append([]string{filepath.Join(llvm, "clang++")}, flags...)
	args = append(args, filepath.Join(root, producer, "recover.cpp"))
	args = append(args, objects...)
	args = append(args, linkFlags...)
	args = append(args, "-o", executable)
	run("link-production-probe", args...)
	record.Outputs = append(record.Outputs, identity(executable, "rebuildable-production-probe"))
	leaves, err := os.ReadFile(filepath.Join(root, "tests/differential/fixtures/functions/call_leaves.S"))
	must(err)
	// Exact leaves.exe recipe from tests/fixtures/generate.py; no Windows reference wrapper applies.
	assembly := ".text\n.globl entry\nentry:\n  retq\n" + string(leaves) +
		".section .probe,\"xr\"\n.space 65568, 0xcc\n.quad entry\n.space 12, 0xcc\n.seh_proc leaf_fence\nleaf_fence:\n.seh_endprologue\nret\n.seh_endproc\n.byte 0x0f\n"
	sourcePath := filepath.Join(out, "leaves.s")
	must(os.WriteFile(sourcePath, []byte(assembly), 0644))
	object := filepath.Join(work, "leaves.obj")
	run("assemble-existing-fixture", filepath.Join(llvm, "llvm-mc"), "-triple=x86_64-pc-windows-msvc", "-filetype=obj", sourcePath, "-o", object)
	image := filepath.Join(out, "leaves.exe")
	run("link-existing-fixture", filepath.Join(llvm, "lld-link"), "/threads:1", "/nodefaultlib", "/timestamp:0", "/entry:entry", "/subsystem:console", "/out:"+image, object)
	observed := run("production-recovery", executable, image, out)
	validated, err := validateProductionObservations([]byte(observed), contract)
	must(err)
	contractIdentity := identity(filepath.Join(root, observationContractPath), observationContractPath)
	record.ObservationValidation = &observationValidationBinding{Schema: contract.Schema, ContractSHA256: contractIdentity.SHA256, Specimens: len(validated)}
	parsed, err := pe.Open(image)
	must(err)
	optional, ok := parsed.OptionalHeader.(*pe.OptionalHeader64)
	if !ok || parsed.Section(".probe") == nil {
		panic("expected PE32+ probe section")
	}
	probe := optional.ImageBase + uint64(parsed.Section(".probe").VirtualAddress)
	must(parsed.Close())
	run("independent-disassembly", filepath.Join(llvm, "llvm-objdump"), "--disassemble-all", "--section=.probe", fmt.Sprintf("--start-address=%#x", probe), fmt.Sprintf("--stop-address=%#x", probe+9), filepath.Join(out, "shared-forward.exe"))
	for _, name := range []string{"leaves.exe", "shared-forward.exe", "shared-reverse.exe", "disjoint-forward.exe", "disjoint-reverse.exe", "leaves.s"} {
		produced := identity(filepath.Join(out, name), name)
		frozen := identity(filepath.Join(root, producer, "inputs", name), producer+"inputs/"+name)
		if produced.SHA256 != frozen.SHA256 {
			panic("regenerated specimen differs from frozen input: " + name)
		}
		record.Sources = append(record.Sources, frozen)
		record.Outputs = append(record.Outputs, produced)
	}
	record.Status = "passed-production-rejection-and-disjoint-controls"
	writeJSON(filepath.Join(out, "receipt.json"), record)
	fmt.Println(filepath.Join(out, "receipt.json"))
}
