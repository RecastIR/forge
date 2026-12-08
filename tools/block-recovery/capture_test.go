package main

import (
	"encoding/hex"
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
)

// Synthetic test evidence exercises the verifier's rejection boundaries. These
// temporary receipts are never published as tool execution observations.
func syntheticIntegrityFixture(t *testing.T) (string, string, receipt) {
	t.Helper()
	sourceRoot, err := filepath.Abs("../..")
	if err != nil {
		t.Fatal(err)
	}
	root := t.TempDir()
	out := filepath.Join(root, "output")
	git := func(args ...string) string {
		t.Helper()
		cmd := exec.Command("git", append([]string{"-C", root}, args...)...)
		raw, err := cmd.CombinedOutput()
		if err != nil {
			t.Fatalf("git: %v %s", err, raw)
		}
		return strings.TrimSpace(string(raw))
	}
	git("init", "-q")
	git("config", "user.name", "REC1 verifier test")
	git("config", "user.email", "rec1-test@example.invalid")
	if err := os.WriteFile(filepath.Join(root, "baseline.txt"), []byte("synthetic verifier baseline\n"), 0o644); err != nil {
		t.Fatal(err)
	}
	git("add", "baseline.txt")
	git("commit", "-qm", "baseline")
	baseline := git("rev-parse", "HEAD")
	paths, err := sourcePaths(sourceRoot)
	if err != nil {
		t.Fatal(err)
	}
	for _, path := range paths {
		raw, err := os.ReadFile(filepath.Join(sourceRoot, path))
		if err != nil {
			t.Fatal(err)
		}
		if err := os.MkdirAll(filepath.Dir(filepath.Join(root, path)), 0o755); err != nil {
			t.Fatal(err)
		}
		if err := os.WriteFile(filepath.Join(root, path), raw, 0o644); err != nil {
			t.Fatal(err)
		}
	}
	m := loadControlled(t)
	m.Baseline = baseline
	if err := writeJSON(filepath.Join(root, manifestPath), m); err != nil {
		t.Fatal(err)
	}
	git("add", ".")
	git("commit", "-qm", "synthetic producer contract")
	revision := git("rev-parse", "HEAD")
	sources, err := currentSources(root)
	if err != nil {
		t.Fatal(err)
	}
	digest := sourceDigest(sources)
	flags := "-X main.producerDigest=" + digest + " -X main.producerRevision=" + revision
	b := buildRecord{Schema: "rec1-build-v1", Revision: revision, SourceDigest: digest, Sources: sources, GoVersion: requiredGo, GoToolSHA256: strings.Repeat("1", 64), ExecutableSHA256: strings.Repeat("2", 64), Command: []string{"/test/go", "build", "-buildvcs=false", "-mod=readonly", "-ldflags", flags, "-o", "/test/rec1-pilot", "."}}
	r := receipt{Schema: captureSchema, Baseline: baseline, Build: b, Host: "linux/amd64", BuildSettings: map[string]string{"-ldflags": flags, "GOOS": "linux", "GOARCH": "amd64"}, ReferenceToolPath: "/test/objdump", ReferenceToolVersion: "GNU objdump (GNU Binutils for Debian) 2.44\n", ReferenceToolSHA256: strings.Repeat("3", 64)}
	for _, f := range m.Fixtures {
		for _, c := range f.Cases {
			input := fixtureInput(m, f, c)
			report, err := Recover(input)
			if err != nil {
				t.Fatal(err)
			}
			directory := filepath.Join(f.ID, c.Name)
			record := caseRecord{Fixture: f.ID, Case: c.Name, RecoveryNanoseconds: 1}
			record.Input, err = retain(out, filepath.Join(directory, "input.bin"), input.Bytes)
			if err != nil {
				t.Fatal(err)
			}
			raw, err := json.Marshal(report)
			if err != nil {
				t.Fatal(err)
			}
			record.Report, err = retain(out, filepath.Join(directory, "recovery.json"), raw)
			if err != nil {
				t.Fatal(err)
			}
			for _, want := range c.Expected.Instructions {
				bytesHex := hex.EncodeToString(input.Bytes[want.Offset : want.Offset+want.Size])
				pairs := []string{}
				for i := 0; i < len(bytesHex); i += 2 {
					pairs = append(pairs, bytesHex[i:i+2])
				}
				operand := ""
				if want.Flow == "direct-jump" || want.Flow == "direct-call" || want.Flow == "conditional" {
					for _, e := range c.Expected.Edges {
						if e.Source == want.Offset && e.Target != nil && e.Kind != "conditional-fallthrough" {
							operand = fmt.Sprintf("0x%x", input.BaseRVA+*e.Target)
							break
						}
					}
				}
				raw := []byte(fmt.Sprintf("    %x:\t%s \t%s %s\n", input.BaseRVA+want.Offset, strings.Join(pairs, " "), want.Mnemonic, operand))
				file, err := retain(out, filepath.Join(directory, fmt.Sprintf("reference-%04x.txt", want.Offset)), raw)
				if err != nil {
					t.Fatal(err)
				}
				command := []string{r.ReferenceToolPath, "-D", "-b", "binary", "-m", "i386:x86-64", "-M", "intel", "--insn-width=16", "--disassemble-zeroes", fmt.Sprintf("--adjust-vma=%d", input.BaseRVA), fmt.Sprintf("--start-address=%d", input.BaseRVA+want.Offset), fmt.Sprintf("--stop-address=%d", input.BaseRVA+want.Offset+want.Size), record.Input.Path}
				record.References = append(record.References, referenceRecord{Offset: want.Offset, Command: command, Output: file})
			}
			r.Cases = append(r.Cases, record)
		}
	}
	for _, count := range []int{16, 128, 512} {
		s, err := measureScale(count)
		if err != nil {
			t.Fatal(err)
		}
		r.Scale = append(r.Scale, s)
	}
	if err := writeJSON(filepath.Join(out, "receipt.json"), r); err != nil {
		t.Fatal(err)
	}
	return root, out, r
}

func TestHistoricalVerificationAndCurrentApplicabilitySeparate(t *testing.T) {
	root, out, _ := syntheticIntegrityFixture(t)
	if err := verify(root, out, false); err != nil {
		t.Fatal(err)
	}
	path := filepath.Join(root, "tools/block-recovery/model.go")
	file, err := os.OpenFile(path, os.O_APPEND|os.O_WRONLY, 0)
	if err != nil {
		t.Fatal(err)
	}
	_, err = file.WriteString("\n// Later uncommitted current source.\n")
	file.Close()
	if err != nil {
		t.Fatal(err)
	}
	if err := verify(root, out, false); err != nil {
		t.Fatalf("historical validity depends on current working tree: %v", err)
	}
	if verify(root, out, true) == nil {
		t.Fatal("stale current applicability accepted")
	}
}

func TestHistoricalVerifierRejectsRehashedContractMutations(t *testing.T) {
	root, out, original := syntheticIntegrityFixture(t)
	raw, _ := json.Marshal(original)
	for _, name := range []string{"source-omission", "reference-command", "reference-version", "dropped-shared-origin", "corrupt-overlap", "missing-ambiguous-blocks", "unsupported-status", "dropped-edge", "unresolved-count"} {
		t.Run(name, func(t *testing.T) {
			var r receipt
			if err := json.Unmarshal(raw, &r); err != nil {
				t.Fatal(err)
			}
			switch name {
			case "source-omission":
				delete(r.Build.Sources, "tools/block-recovery/recover.go")
				r.Build.SourceDigest = sourceDigest(r.Build.Sources)
				flags := "-X main.producerDigest=" + r.Build.SourceDigest + " -X main.producerRevision=" + r.Build.Revision
				r.Build.Command[5] = flags
				r.BuildSettings["-ldflags"] = flags
			case "reference-command":
				r.Cases[0].References[0].Command[3] = "elf64-x86-64"
			case "reference-version":
				r.ReferenceToolVersion = "GNU objdump (GNU Binutils for Debian) 2.43\n"
			default:
				fixtureID := "R01"
				if name == "dropped-shared-origin" {
					fixtureID = "R03"
				}
				if name == "corrupt-overlap" || name == "missing-ambiguous-blocks" {
					fixtureID = "R08"
				}
				if name == "unsupported-status" {
					fixtureID = "R10"
				}
				if name == "unresolved-count" {
					fixtureID = "R06"
				}
				for i := range r.Cases {
					if r.Cases[i].Fixture != fixtureID {
						continue
					}
					file := r.Cases[i].Report
					originalBytes, err := os.ReadFile(filepath.Join(out, file.Path))
					if err != nil {
						t.Fatal(err)
					}
					defer os.WriteFile(filepath.Join(out, file.Path), originalBytes, 0o644)
					var report Report
					if err := json.Unmarshal(originalBytes, &report); err != nil {
						t.Fatal(err)
					}
					switch name {
					case "dropped-shared-origin":
						report.Instructions[2].Provenance = report.Instructions[2].Provenance[:1]
					case "corrupt-overlap":
						report.Conflicts[0].EndRVA++
					case "missing-ambiguous-blocks":
						report.Blocks = nil
					case "unsupported-status":
						report.Instructions[1].SemanticStatus = "not-established"
					case "dropped-edge":
						report.Edges = report.Edges[1:]
					case "unresolved-count":
						report.UnresolvedDestinations = 0
					}
					changed, err := json.Marshal(report)
					if err != nil {
						t.Fatal(err)
					}
					r.Cases[i].Report, err = retain(out, file.Path, changed)
					if err != nil {
						t.Fatal(err)
					}
					break
				}
			}
			if err := writeJSON(filepath.Join(out, "receipt.json"), r); err != nil {
				t.Fatal(err)
			}
			if verify(root, out, false) == nil {
				t.Fatal("mutated/rehashed historical contract passed")
			}
		})
	}
}
