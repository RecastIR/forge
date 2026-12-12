package main

import (
	"fmt"
	"os"
	"path/filepath"
	"reflect"
	"strings"
	"testing"
)

func testSourceTree(t *testing.T) string {
	t.Helper()
	root := t.TempDir()
	for _, file := range []string{fixtureDir + "/optimization.ll", fixtureDir + "/atomic-access.ll", fixtureDir + "/native.cpp",
		fixtureDir + "/helpers.cpp", fixtureDir + "/helpers.h", "tools/shared-scalar/main.go", "tools/shared-scalar/capture.go",
		"tools/shared-scalar/process.go", "tools/shared-scalar/protocol.go", "tools/shared-scalar/validate.go", ".github/actions/llvm/action.yml",
		"cmake/ci_host.py", "tools/go.mod", "tools/internal/research/identity.go"} {
		writeTestFile(t, root, file, "source:"+file)
	}
	return root
}

func writeTestFile(t *testing.T, root, path, contents string) {
	t.Helper()
	full := filepath.Join(root, path)
	if err := os.MkdirAll(filepath.Dir(full), 0755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(full, []byte(contents), 0644); err != nil {
		t.Fatal(err)
	}
}

func testFileEvidence(t *testing.T) (string, string, evidence) {
	t.Helper()
	root, output := testSourceTree(t), t.TempDir()
	sources, err := sourceInventory(root)
	if err != nil {
		t.Fatal(err)
	}
	for _, source := range sources {
		data, err := os.ReadFile(filepath.Join(root, source.Path))
		if err != nil {
			t.Fatal(err)
		}
		writeTestFile(t, output, "sources/"+source.Path, string(data))
	}
	writeTestFile(t, output, "result.txt", "actual result")
	artifacts, err := inventory(output, func(string) bool { return true })
	if err != nil {
		t.Fatal(err)
	}
	return root, output, evidence{Sources: sources, Artifacts: artifacts}
}

func TestEvidenceFilesBindSourcesAndEveryArtifact(t *testing.T) {
	root, output, e := testFileEvidence(t)
	if err := validateFiles(root, output, e); err != nil {
		t.Fatal(err)
	}
	for _, mutation := range []string{"modified-source", "new-dependency-init", "missing-artifact", "changed-artifact", "extra-artifact", "duplicate-artifact", "missing-source", "symlink"} {
		t.Run(mutation, func(t *testing.T) {
			root, output, e := testFileEvidence(t)
			switch mutation {
			case "modified-source":
				writeTestFile(t, root, fixtureDir+"/native.cpp", "changed observer")
			case "new-dependency-init":
				writeTestFile(t, root, "tools/internal/research/new.go", "package research\nfunc init(){}\n")
			case "missing-artifact":
				if err := os.Remove(filepath.Join(output, "result.txt")); err != nil {
					t.Fatal(err)
				}
			case "changed-artifact":
				writeTestFile(t, output, "result.txt", "invented result")
			case "extra-artifact":
				writeTestFile(t, output, "unregistered.txt", "extra")
			case "duplicate-artifact":
				e.Artifacts = append(e.Artifacts, e.Artifacts[0])
			case "missing-source":
				e.Sources = e.Sources[1:]
			case "symlink":
				if err := os.Symlink(filepath.Join(root, fixtureDir, "native.cpp"), filepath.Join(output, "borrowed")); err != nil {
					t.Fatal(err)
				}
			}
			if err := validateFiles(root, output, e); err == nil {
				t.Fatal("invalid evidence accepted")
			}
		})
	}
}

func testCommandEvidence(t *testing.T) (string, evidence) {
	t.Helper()
	output := t.TempDir()
	e := evidence{Root: "/source/repository", Output: "/original/capture", GOOS: "linux", GOARCH: "amd64", NativeTarget: "x86_64-unknown-linux-gnu", Iterations: 10}
	for _, name := range []string{"optimization.ll", "atomic-access.ll", "native.cpp", "helpers.cpp", "helpers.h"} {
		writeTestFile(t, output, "sources/"+fixtureDir+"/"+name, "source fixture")
	}
	for _, name := range []string{"clang++", "opt", "llc", "llvm-objdump", "link-driver", "linker"} {
		e.Tools = append(e.Tools, toolRecord{Name: name, Path: "/tools/" + name, SHA256: strings.Repeat("a", 64), Version: "identity-" + name})
	}
	plan, err := experimentPlan(e, output)
	if err != nil {
		t.Fatal(err)
	}
	for _, item := range plan {
		code := 0
		e.Commands = append(e.Commands, commandRecord{ID: item.id, Argv: item.argv, Directory: e.Output, Status: "PASSED", ExitCode: &code, Stdout: "logs/" + item.id + ".stdout", Stderr: "logs/" + item.id + ".stderr"})
		for _, path := range item.outputs {
			writeTestFile(t, output, path, "captured output")
		}
		writeTestFile(t, output, "logs/"+item.id+".stdout", "output")
		writeTestFile(t, output, "logs/"+item.id+".stderr", "")
	}
	for _, id := range identityCommandIDs(e) {
		code := 0
		e.Commands = append(e.Commands, commandRecord{ID: id, Argv: []string{"identity"}, Directory: e.Root, Status: "PASSED", ExitCode: &code, Stdout: "logs/" + id + ".stdout", Stderr: "logs/" + id + ".stderr"})
		writeTestFile(t, output, "logs/"+id+".stdout", "identity")
		writeTestFile(t, output, "logs/"+id+".stderr", "")
	}
	byID := map[string]commandRecord{}
	for _, command := range e.Commands {
		byID[command.ID] = command
	}
	e.Commands = nil
	ids := identityPrefix(e)
	for _, item := range plan {
		ids = append(ids, item.id)
	}
	ids = append(ids, "revision-after")
	for _, id := range ids {
		e.Commands = append(e.Commands, byID[id])
	}
	return output, e
}

func TestExactCommandCoverageAndConfiguration(t *testing.T) {
	output, e := testCommandEvidence(t)
	if _, err := validateCommands(output, e); err != nil {
		t.Fatal(err)
	}
	for _, mutation := range []string{"missing", "failed", "timed-out", "duplicate", "flags", "cwd", "missing-exit", "empty-output", "reordered"} {
		t.Run(mutation, func(t *testing.T) {
			output, e := testCommandEvidence(t)
			switch mutation {
			case "missing":
				e.Commands = e.Commands[1:]
			case "failed":
				e.Commands[0].Status = "FAILED"
			case "timed-out":
				e.Commands[0].Status = "TIMED_OUT"
			case "duplicate":
				e.Commands = append(e.Commands, e.Commands[0])
			case "flags":
				for i := range e.Commands {
					if e.Commands[i].ID == "O0-native-optimization-opt" {
						e.Commands[i].Argv = append(e.Commands[i].Argv, "-disable-verify")
						break
					}
				}
			case "cwd":
				for i := range e.Commands {
					if strings.HasSuffix(e.Commands[i].ID, "-execute") {
						e.Commands[i].Directory = "/wrong/snapshot"
						break
					}
				}
			case "missing-exit":
				e.Commands[0].ExitCode = nil
			case "empty-output":
				writeTestFile(t, output, "O2/arm64/optimization.ll", "")
			case "reordered":
				e.Commands[0], e.Commands[1] = e.Commands[1], e.Commands[0]
			}
			if _, err := validateCommands(output, e); err == nil {
				t.Fatal("invalid command evidence accepted")
			}
		})
	}
}

func TestDarwinPlanUsesSelectedAppleHeaders(t *testing.T) {
	output, e := testCommandEvidence(t)
	e.GOOS, e.GOARCH, e.NativeTarget = "darwin", "arm64", armTarget
	sdk := "/selected/MacOSX26.5.sdk"
	header := sdk + "/usr/include/c++/v1"
	writeTestFile(t, output, "logs/sdk-path.stdout", sdk+"\n")
	if _, err := experimentPlan(e, output); err == nil {
		t.Fatal("Darwin plan accepted missing Apple include evidence")
	}
	searchPath := "logs/apple-cxx-header-search.stderr"
	for _, directory := range []string{"/unrelated/include/c++/v1", "/tools/include"} {
		writeTestFile(t, output, searchPath, "#include <...> search starts here:\n "+directory+"\nEnd of search list.\n")
		if _, err := experimentPlan(e, output); err == nil {
			t.Fatalf("Darwin plan accepted incompatible include evidence: %s", directory)
		}
	}
	writeTestFile(t, output, searchPath, "#include <...> search starts here:\n "+header+"\n "+sdk+"/usr/include\nEnd of search list.\n")
	plan, err := experimentPlan(e, output)
	if err != nil {
		t.Fatal(err)
	}
	commands := make(map[string][]string, len(plan))
	for _, item := range plan {
		commands[item.id] = item.argv
	}
	prefix := []string{"/tools/clang++", "-nostdinc++", "-isystem", header, "-std=c++20"}
	environment := append(append([]string{}, prefix...), "--target="+armTarget, "-isysroot", sdk,
		"-dM", "-E", "-x", "c++", "-include", "version", "/dev/null")
	if !reflect.DeepEqual(commands["cxx-environment"], environment) {
		t.Fatalf("unexpected C++ environment command: %v", commands["cxx-environment"])
	}
	for _, configuration := range []string{"O0", "O2"} {
		build := filepath.Join(e.Output, configuration, "native")
		for _, source := range []string{"native", "helpers"} {
			id := configuration + "-" + source
			input := filepath.Join(e.Output, "sources", fixtureDir, source+".cpp")
			flags := append(append([]string{}, prefix...), "-pthread", "-Wall", "-Wextra", "-Werror",
				"-"+configuration, "--target="+armTarget, "-isysroot", sdk)
			compile := append(append([]string{}, flags...), "-c", input, "-o", filepath.Join(build, source+".o"))
			ir := append(append([]string{}, flags...), "-S", "-emit-llvm", input, "-o", filepath.Join(build, source+".ll"))
			if !reflect.DeepEqual(commands[id+"-compile"], compile) || !reflect.DeepEqual(commands[id+"-ir"], ir) {
				t.Fatalf("unexpected C++ commands for %s: %v %v", id, commands[id+"-compile"], commands[id+"-ir"])
			}
		}
		link := []string{"/tools/link-driver", "--target=" + armTarget, "--ld-path=/tools/linker", "-pthread",
			"-isysroot", sdk, filepath.Join(build, "native.o"), filepath.Join(build, "helpers.o"),
			filepath.Join(build, "atomic-access.o"), "-o", filepath.Join(build, "experiment")}
		if !reflect.DeepEqual(commands[configuration+"-link"], link) ||
			!reflect.DeepEqual(commands[configuration+"-link-plan"], append(link, "-###")) {
			t.Fatalf("unexpected link commands in %s", configuration)
		}
	}
}

func TestToolVersionsRejectUnpinnedOrPartialIdentity(t *testing.T) {
	output, e := testCommandEvidence(t)
	for _, tool := range e.Tools {
		banner := "LLVM version 23.1.5"
		if tool.Name == "clang++" {
			banner = "clang version 23.1.5 (vendor revision)"
		}
		writeTestFile(t, output, "logs/"+tool.Version+".stdout", banner)
	}
	if err := validateToolVersions(e, output); err != nil {
		t.Fatal(err)
	}
	for _, banner := range []string{"", "LLVM version 23.1.50", "LLVM version 23.1.4", "Apple clang version 23.0.0",
		"LLVM version 23.1.5git", "LLVM version 23.1.5-rc1", "LLVM version 23.1.4\ncompatible with 23.1.5",
		"LLVM version 23.1.5\nLLVM version 24.0.0", "LLVM version 23.1.5\nLLVM version 23.1.5"} {
		writeTestFile(t, output, "logs/identity-opt.stdout", banner)
		if err := validateToolVersions(e, output); err == nil {
			t.Fatalf("unqualified optimizer accepted: %q", banner)
		}
	}
	writeTestFile(t, output, "logs/identity-opt.stdout", "LLVM version 23.1.5")
	e.Tools = append(e.Tools, e.Tools[0])
	if err := validateToolVersions(e, output); err == nil {
		t.Fatal("duplicate tool accepted")
	}
}

func TestRecordFileRejectsPathEscape(t *testing.T) {
	root := t.TempDir()
	for _, path := range []string{"", "../outside", "/absolute", "a/../../outside", "a/../same"} {
		if _, err := recordFile(root, path); err == nil {
			t.Fatalf("invalid path accepted: %s", path)
		}
	}
}

func TestSourceInventoryDeterministic(t *testing.T) {
	root := testSourceTree(t)
	one, err := sourceInventory(root)
	if err != nil {
		t.Fatal(err)
	}
	two, err := sourceInventory(root)
	if err != nil || !reflect.DeepEqual(one, two) {
		t.Fatal(fmt.Sprintf("unstable inventory: %v", err))
	}
}

func TestCaptureRejectsToolReplacement(t *testing.T) {
	root := t.TempDir()
	writeTestFile(t, root, "compiler", "original compiler bytes")
	file, err := recordFile(root, "compiler")
	if err != nil {
		t.Fatal(err)
	}
	tools := []toolRecord{{Name: "clang++", Path: filepath.Join(root, "compiler"), SHA256: file.SHA256}}
	if err := verifyToolFiles(tools); err != nil {
		t.Fatal(err)
	}
	writeTestFile(t, root, "compiler", "replacement compiler bytes")
	if err := verifyToolFiles(tools); err == nil {
		t.Fatal("tool replaced during capture was accepted")
	}
}

func TestDeletedRequiredSourceCannotBeRemovedFromReceipt(t *testing.T) {
	root, output, e := testFileEvidence(t)
	path := fixtureDir + "/atomic-access.ll"
	for _, deleted := range []string{filepath.Join(root, path), filepath.Join(output, "sources", path)} {
		if err := os.Remove(deleted); err != nil {
			t.Fatal(err)
		}
	}
	var remaining []fileRecord
	for _, source := range e.Sources {
		if source.Path != path {
			remaining = append(remaining, source)
		}
	}
	e.Sources = remaining
	var err error
	e.Artifacts, err = inventory(output, func(string) bool { return true })
	if err != nil {
		t.Fatal(err)
	}
	if err := validateFiles(root, output, e); err == nil {
		t.Fatal("old outputs accepted after required source and its inventory entries were removed")
	}
}
