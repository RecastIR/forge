package main

import (
	"bytes"
	"encoding/json"
	"os"
	"os/exec"
	"path/filepath"
	"reflect"
	"strings"
	"testing"
)

const configurationReviewedRevision = "b95fd0b1277b5ac79233b6fa5bedec29e55f7d84"

func configurationHistoricalFile(t *testing.T, name string) []byte {
	t.Helper()
	object := configurationReviewedRevision + ":docs/research/binary-modification/evidence/linux-x86_64-v1/" + name
	command := exec.Command("git", "show", object)
	command.Env = append(os.Environ(), "GIT_NO_LAZY_FETCH=1", "GIT_NO_REPLACE_OBJECTS=1", "GIT_TERMINAL_PROMPT=0")
	raw, err := command.Output()
	if err != nil {
		t.Fatalf("historical configuration test object unavailable: %s: %v", object, err)
	}
	return raw
}

func configurationTestFixture(t *testing.T) (Receipt, Contract, map[string][]byte) {
	t.Helper()
	var reviewed Receipt
	if err := decodeStrict(configurationHistoricalFile(t, "receipt.json"), &reviewed); err != nil {
		t.Fatal(err)
	}
	var contract Contract
	if err := decodeStrict(configurationHistoricalFile(t, "producer/contract.json"), &contract); err != nil {
		t.Fatal(err)
	}
	files := map[string][]byte{}
	for name := range reviewed.Artifacts {
		files[name] = configurationHistoricalFile(t, name)
	}
	return reviewed, contract, files
}

func copyConfigurationReceipt(t *testing.T, original Receipt) Receipt {
	t.Helper()
	raw, err := json.Marshal(original)
	if err != nil {
		t.Fatal(err)
	}
	var copied Receipt
	if err := decodeStrict(raw, &copied); err != nil {
		t.Fatal(err)
	}
	return copied
}

func TestHistoricalConfigurationBindsReviewedToolsAndObservations(t *testing.T) {
	reviewed, contract, originals := configurationTestFixture(t)
	if err := validateHistoricalConfiguration(reviewed, contract, originals, reviewed); err != nil {
		t.Fatalf("unaltered historical configuration rejected: %v", err)
	}
	// Every mutation starts from the independent Git-backed profile, including
	// changes that would satisfy the old receipt's self-consistency checks.
	mutations := map[string]func(*Receipt, map[string][]byte){
		"different-gcc-build": func(receipt *Receipt, files map[string][]byte) {
			receipt.Commands[6].Tool.SHA256 = strings.Repeat("a", 64)
		},
		"coordinated-gcc-substitution": func(receipt *Receipt, files map[string][]byte) {
			receipt.Commands[2].Tool.SHA256 = strings.Repeat("a", 64)
			receipt.Commands[6].Tool = receipt.Commands[2].Tool
		},
		"different-objdump-inspection": func(receipt *Receipt, files map[string][]byte) {
			receipt.Commands[5].Tool.SHA256 = strings.Repeat("b", 64)
		},
		"coordinated-objdump-substitution": func(receipt *Receipt, files map[string][]byte) {
			for _, index := range []int{3, 4, 5} {
				receipt.Commands[index].Tool.SHA256 = strings.Repeat("b", 64)
			}
		},
		"different-go-provenance": func(receipt *Receipt, files map[string][]byte) {
			receipt.Commands[1].Tool.SHA256 = strings.Repeat("c", 64)
		},
		"nonhex-tool-digest": func(receipt *Receipt, files map[string][]byte) {
			receipt.Commands[0].Tool.SHA256 = strings.Repeat("g", 64)
		},
		"noncanonical-tool-digest": func(receipt *Receipt, files map[string][]byte) {
			receipt.Commands[0].Tool.SHA256 = strings.ToUpper(receipt.Commands[0].Tool.SHA256)
		},
		"empty-tool-size": func(receipt *Receipt, files map[string][]byte) {
			receipt.Commands[6].Tool.Size = 0
		},
		"contradictory-host": func(receipt *Receipt, files map[string][]byte) {
			receipt.Host = "darwin/arm64"
		},
		"contradictory-uname": func(receipt *Receipt, files map[string][]byte) {
			files["platform.stdout"] = []byte("Linux aarch64\n")
		},
		"unrelated-platform-substring": func(receipt *Receipt, files map[string][]byte) {
			files["platform.stdout"] = []byte("Windows AMD64\nrequested Linux x86_64\n")
		},
		"unrelated-go-version-substring": func(receipt *Receipt, files map[string][]byte) {
			files["go-version.stdout"] = []byte("go version go1.26.0 linux/amd64\nexpected go1.27.4 linux/amd64\n")
		},
		"unrelated-gcc-version-substring": func(receipt *Receipt, files map[string][]byte) {
			files["gcc-version.stdout"] = []byte("gcc (Other build) 13.1.0\nrequested compiler 14.2.0\n")
		},
		"unrelated-objdump-version-substring": func(receipt *Receipt, files map[string][]byte) {
			files["objdump-version.stdout"] = []byte("GNU objdump (Other build) 2.43\nrequested binutils 2.44\n")
		},
		"incorrect-action": func(receipt *Receipt, files map[string][]byte) {
			receipt.Invocation[1] = "verify"
		},
		"incorrect-output": func(receipt *Receipt, files map[string][]byte) {
			receipt.Invocation[3] = "evidence/different-capture"
		},
		"incorrect-go-selection": func(receipt *Receipt, files map[string][]byte) {
			receipt.Invocation[5] = "/other/toolchain/go"
		},
		"incorrect-go-command-path": func(receipt *Receipt, files map[string][]byte) {
			receipt.Commands[1].Arguments[0] = "/other/toolchain/go"
		},
		"incorrect-source": func(receipt *Receipt, files map[string][]byte) {
			receipt.Invocation = append(receipt.Invocation, "-source", "/unrelated/producer")
		},
		"duplicate-invocation-option": func(receipt *Receipt, files map[string][]byte) {
			receipt.Invocation = append(receipt.Invocation, "-out", "evidence/linux-x86_64-v1")
		},
		"positional-invocation-tail": func(receipt *Receipt, files map[string][]byte) {
			receipt.Invocation = append(receipt.Invocation, "unobserved-input")
		},
		"incorrect-native-build-input": func(receipt *Receipt, files map[string][]byte) {
			receipt.Commands[6].Arguments[7] = "/unrelated/native-probe.c"
		},
		"contradictory-inspection-input": func(receipt *Receipt, files map[string][]byte) {
			receipt.Commands[4].Arguments[3] = receipt.Commands[5].Arguments[3]
		},
		"empty-command-arguments": func(receipt *Receipt, files map[string][]byte) {
			receipt.Commands[1].Arguments = nil
		},
		"failed-command": func(receipt *Receipt, files map[string][]byte) {
			receipt.Commands[6].Outcome, receipt.Commands[6].Exit = "failed", 1
		},
		"timeout-with-zero-exit": func(receipt *Receipt, files map[string][]byte) {
			receipt.Commands[7].Outcome = "timeout"
		},
		"launch-failure": func(receipt *Receipt, files map[string][]byte) {
			receipt.Commands[7].Outcome, receipt.Commands[7].Exit = "unavailable", -1
		},
		"success-with-nonzero-exit": func(receipt *Receipt, files map[string][]byte) {
			receipt.Commands[6].Exit = 1
		},
		"success-with-failure-stderr": func(receipt *Receipt, files map[string][]byte) {
			files["native-build.stderr"] = []byte("runner: compilation failed\n")
		},
		"incorrect-blocked-reason": func(receipt *Receipt, files map[string][]byte) {
			receipt.Blocked[0].Reason = "Forge execution passed."
		},
		"incorrect-blocked-classification": func(receipt *Receipt, files map[string][]byte) {
			receipt.Blocked[2].Classification = "intentional-profile-exclusion"
		},
		"promoted-unavailable-lane": func(receipt *Receipt, files map[string][]byte) {
			receipt.Blocked[3].Classification = "passed"
		},
		"duplicate-unavailable-lane": func(receipt *Receipt, files map[string][]byte) {
			receipt.Blocked[4] = receipt.Blocked[3]
		},
		"contradictory-prerequisite": func(receipt *Receipt, files map[string][]byte) {
			files["prerequisites.json"] = bytes.ReplaceAll(files["prerequisites.json"], []byte(`"forge": "not-found-in-PATH"`), []byte(`"forge": "/usr/bin/forge"`))
		},
		"duplicated-prerequisite-key": func(receipt *Receipt, files map[string][]byte) {
			files["prerequisites.json"] = bytes.ReplaceAll(files["prerequisites.json"], []byte(`"forge": "not-found-in-PATH"`), []byte(`"forge": "/usr/bin/forge", "forge": "not-found-in-PATH"`))
		},
		"fabricated-extra-command": func(receipt *Receipt, files map[string][]byte) {
			extra := receipt.Commands[7]
			extra.Name = "forge-original"
			receipt.Commands = append(receipt.Commands, extra)
		},
	}
	for name, mutate := range mutations {
		t.Run(name, func(t *testing.T) {
			receipt := copyConfigurationReceipt(t, reviewed)
			files := map[string][]byte{}
			for file, content := range originals {
				files[file] = bytes.Clone(content)
			}
			mutate(&receipt, files)
			if err := validateHistoricalConfiguration(receipt, contract, files, reviewed); err == nil || isIncomplete(err) {
				t.Fatalf("configuration contradiction was not invalid: %v", err)
			}
		})
	}
}

func TestHistoricalConfigurationMissingObservationIsIncomplete(t *testing.T) {
	reviewed, contract, files := configurationTestFixture(t)
	delete(files, "native-execute.stdout")
	if err := validateHistoricalConfiguration(reviewed, contract, files, reviewed); !isIncomplete(err) {
		t.Fatalf("missing observation was not incomplete: %v", err)
	}
}

func configurationInventoryFixture(t *testing.T) (string, []string, []string) {
	t.Helper()
	root := filepath.Join(t.TempDir(), "capture")
	producers := []string{"capture.go", "fixtures/native-probe.c"}
	artifacts := []string{"original.exe", "platform.stdout", "platform.stderr"}
	names := append([]string{"receipt.json"}, artifacts...)
	for _, name := range producers {
		names = append(names, "producer/"+name)
	}
	for _, name := range names {
		if err := writeFile(filepath.Join(root, filepath.FromSlash(name)), []byte(name)); err != nil {
			t.Fatal(err)
		}
	}
	return root, producers, artifacts
}

func TestHistoricalInventoryRejectsSubstitutionAndUndeclaredMembers(t *testing.T) {
	mutations := map[string]func(*testing.T, string){
		"unexpected-artifact": func(t *testing.T, root string) {
			if err := writeFile(filepath.Join(root, "extra.json"), nil); err != nil {
				t.Fatal(err)
			}
		},
		"unexpected-producer-source": func(t *testing.T, root string) {
			if err := writeFile(filepath.Join(root, "producer", "extra.go"), nil); err != nil {
				t.Fatal(err)
			}
		},
		"unexpected-empty-directory": func(t *testing.T, root string) {
			if err := os.Mkdir(filepath.Join(root, "extra"), 0o755); err != nil {
				t.Fatal(err)
			}
		},
		"directory-in-place-of-file": func(t *testing.T, root string) {
			filename := filepath.Join(root, "original.exe")
			if err := os.Remove(filename); err != nil {
				t.Fatal(err)
			}
			if err := os.Mkdir(filename, 0o755); err != nil {
				t.Fatal(err)
			}
		},
		"symlink-artifact": func(t *testing.T, root string) {
			filename := filepath.Join(root, "original.exe")
			if err := os.Remove(filename); err != nil {
				t.Fatal(err)
			}
			outside := filepath.Join(t.TempDir(), "substituted.exe")
			if err := writeFile(outside, []byte("original.exe")); err != nil {
				t.Fatal(err)
			}
			if err := os.Symlink(outside, filename); err != nil {
				t.Fatal(err)
			}
		},
		"symlink-producer-parent": func(t *testing.T, root string) {
			parent := filepath.Join(root, "producer", "fixtures")
			outside := filepath.Join(t.TempDir(), "outside")
			if err := os.Rename(parent, outside); err != nil {
				t.Fatal(err)
			}
			if err := os.Symlink(outside, parent); err != nil {
				t.Fatal(err)
			}
		},
	}
	for name, mutate := range mutations {
		t.Run(name, func(t *testing.T) {
			root, producers, artifacts := configurationInventoryFixture(t)
			if err := validateHistoricalInventory(root, producers, artifacts); err != nil {
				t.Fatalf("valid inventory rejected: %v", err)
			}
			mutate(t, root)
			if err := validateHistoricalInventory(root, producers, artifacts); err == nil || isIncomplete(err) {
				t.Fatalf("inventory substitution was not invalid: %v", err)
			}
		})
	}
}

func TestHistoricalInventoryMissingFileIsIncomplete(t *testing.T) {
	root, producers, artifacts := configurationInventoryFixture(t)
	if err := os.Remove(filepath.Join(root, "platform.stdout")); err != nil {
		t.Fatal(err)
	}
	if err := validateHistoricalInventory(root, producers, artifacts); !isIncomplete(err) {
		t.Fatalf("missing retained file was not incomplete: %v", err)
	}
	if err := validateHistoricalInventory(filepath.Join(t.TempDir(), "missing"), producers, artifacts); !isIncomplete(err) {
		t.Fatalf("missing capture directory was not incomplete: %v", err)
	}
}

func TestHistoricalInventoryRejectsRootAndAncestorSymlinks(t *testing.T) {
	root, producers, artifacts := configurationInventoryFixture(t)
	link := filepath.Join(t.TempDir(), "linked-capture")
	if err := os.Symlink(root, link); err != nil {
		t.Fatal(err)
	}
	if err := validateHistoricalInventory(link, producers, artifacts); err == nil || isIncomplete(err) {
		t.Fatalf("symlink capture root was not invalid: %v", err)
	}
	parentLink := filepath.Join(t.TempDir(), "linked-parent")
	if err := os.Symlink(filepath.Dir(root), parentLink); err != nil {
		t.Fatal(err)
	}
	if err := validateHistoricalInventory(filepath.Join(parentLink, filepath.Base(root)), producers, artifacts); err == nil || isIncomplete(err) {
		t.Fatalf("symlink capture ancestor was not invalid: %v", err)
	}
}

func TestHistoricalInventoryRejectsUnsafeOrAmbiguousExpectedPaths(t *testing.T) {
	root, producers, artifacts := configurationInventoryFixture(t)
	for _, name := range []string{"../escape", "/absolute", "nested/../../escape", "nested\\escape", "C:/escape", "./original.exe", "receipt.json", "producer/capture.go"} {
		t.Run(name, func(t *testing.T) {
			selected := append(append([]string{}, artifacts...), name)
			if err := validateHistoricalInventory(root, producers, selected); err == nil || isIncomplete(err) {
				t.Fatalf("unsafe/ambiguous expected path was not invalid: %v", err)
			}
		})
	}
	duplicate := append(append([]string{}, producers...), producers[0])
	if err := validateHistoricalInventory(root, duplicate, artifacts); err == nil || isIncomplete(err) {
		t.Fatalf("duplicate producer identity was not invalid: %v", err)
	}
}

func configurationCaptureSnapshot(t *testing.T, root string) map[string]Identity {
	t.Helper()
	entries := map[string]Identity{}
	err := filepath.WalkDir(root, func(path string, entry os.DirEntry, err error) error {
		if err != nil {
			return err
		}
		name, err := filepath.Rel(root, path)
		if err != nil {
			return err
		}
		if entry.IsDir() {
			entries[filepath.ToSlash(name)+"/"] = Identity{}
			return nil
		}
		info, err := entry.Info()
		if err != nil {
			return err
		}
		if !info.Mode().IsRegular() {
			t.Fatalf("nonregular member in copied capture: %s", path)
		}
		raw, err := os.ReadFile(path)
		if err != nil {
			return err
		}
		entries[filepath.ToSlash(name)] = identity(raw)
		return nil
	})
	if err != nil {
		t.Fatal(err)
	}
	return entries
}

func TestHistoricalReportRejectsCaptureAndSymlinkDestinations(t *testing.T) {
	link := func(t *testing.T, target string) string {
		t.Helper()
		name := filepath.Join(t.TempDir(), "report-link")
		if err := os.Symlink(target, name); err != nil {
			t.Fatal(err)
		}
		return name
	}
	destinations := map[string]func(*testing.T, string) string{
		"inside-capture": func(t *testing.T, capture string) string {
			return filepath.Join(capture, "replay.json")
		},
		"report-symlink-to-receipt": func(t *testing.T, capture string) string {
			return link(t, filepath.Join(capture, "receipt.json"))
		},
		"report-symlink-to-new-file": func(t *testing.T, capture string) string {
			return link(t, filepath.Join(capture, "replay.json"))
		},
		"parent-symlink-to-capture": func(t *testing.T, capture string) string {
			return filepath.Join(link(t, capture), "replay.json")
		},
		"ancestor-symlink-with-new-directory": func(t *testing.T, capture string) string {
			return filepath.Join(link(t, capture), "new-directory", "replay.json")
		},
	}
	for name, destination := range destinations {
		t.Run(name, func(t *testing.T) {
			options := historicalTestEvidence(t, historicalTestOptions(t))
			before := configurationCaptureSnapshot(t, options.Output)
			filename := destination(t, options.Output)
			if err := writeHistoricalValidation(filename, options.Output, &HistoricalValidation{Integrity: "valid"}); err == nil {
				t.Fatal("unsafe replay report destination was accepted")
			}
			if after := configurationCaptureSnapshot(t, options.Output); !reflect.DeepEqual(after, before) {
				t.Fatal("rejected replay report changed the preserved capture")
			}
		})
	}
}

func TestHistoricalReportCreatesSeparateRecordWithoutOverwrite(t *testing.T) {
	options := historicalTestEvidence(t, historicalTestOptions(t))
	before := configurationCaptureSnapshot(t, options.Output)
	filename := filepath.Join(t.TempDir(), "reports", "replay.json")
	if err := writeHistoricalValidation(filename, options.Output, &HistoricalValidation{Integrity: "valid"}); err != nil {
		t.Fatalf("separate replay report failed: %v", err)
	}
	original, err := os.ReadFile(filename)
	if err != nil {
		t.Fatal(err)
	}
	if err := writeHistoricalValidation(filename, options.Output, &HistoricalValidation{Integrity: "changed"}); err == nil {
		t.Fatal("existing separate replay record was overwritten")
	}
	after, err := os.ReadFile(filename)
	if err != nil || !bytes.Equal(after, original) {
		t.Fatalf("existing separate replay record changed: %v", err)
	}
	if after := configurationCaptureSnapshot(t, options.Output); !reflect.DeepEqual(after, before) {
		t.Fatal("separate replay report changed the preserved capture")
	}
}
