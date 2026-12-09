package main

import (
	"encoding/json"
	"os"
	"path/filepath"
	"reflect"
	"strings"
	"testing"
)

func observationTestRoot(t *testing.T) string {
	t.Helper()
	root, err := os.Getwd()
	if err != nil {
		t.Fatal(err)
	}
	for {
		if _, err := os.Stat(filepath.Join(root, observationContractPath)); err == nil {
			return root
		}
		parent := filepath.Dir(root)
		if parent == root {
			t.Fatal("cannot find research source root")
		}
		root = parent
	}
}

func observationTestContract(t *testing.T) (string, productionObservationContract) {
	t.Helper()
	root := observationTestRoot(t)
	contract, err := loadProductionObservationContract(root)
	if err != nil {
		t.Fatal(err)
	}
	return root, contract
}

func originalObservationBytes(t *testing.T) []byte {
	t.Helper()
	raw, err := os.ReadFile(filepath.Join(observationTestRoot(t), specimenDirectory, "evidence-linux-qualified", "production-recovery.stdout"))
	if err != nil {
		t.Fatal(err)
	}
	return raw
}

func observationRows(t *testing.T) []map[string]any {
	t.Helper()
	var rows []map[string]any
	if err := json.Unmarshal(originalObservationBytes(t), &rows); err != nil {
		t.Fatal(err)
	}
	return rows
}

func rowBytes(t *testing.T, rows []map[string]any) []byte {
	t.Helper()
	raw, err := json.Marshal(rows)
	if err != nil {
		t.Fatal(err)
	}
	return raw
}

func TestIndependentProductionExpectations(t *testing.T) {
	root, contract := observationTestContract(t)
	if err := validateProductionExpectationInputs(root, contract); err != nil {
		t.Fatal(err)
	}
	// The contract is rooted in the old fixture/source/PE bytes, not observation JSON.
	for _, expected := range contract.Specimens {
		if expected.Counts != nil && *expected.Counts != (productionCounts{Functions: 3, Blocks: 4, Steps: 9, Edges: 1}) {
			t.Fatal("disjoint graph derivation changed")
		}
		if rejected := expected.Rejection; rejected != nil && (rejected.Rejected.RVA != 0x4008 || rejected.Rejected.Bytes != "c3" || rejected.Rejected.Size != 1 || rejected.OwnerRVA != 0x4000 || rejected.CallerRVA != 0x1001) {
			t.Fatal("shared-tail source derivation changed")
		}
	}
}

func TestLegacyProductionObservations(t *testing.T) {
	_, contract := observationTestContract(t)
	results, err := validateProductionObservations(originalObservationBytes(t), contract)
	if err != nil || len(results) != 4 {
		t.Fatalf("retained observations: %v", err)
	}
	for _, result := range results {
		if result.Status == "rejected" {
			if !reflect.DeepEqual(result.AbsentStructuredFields, []string{"call_site_rva", "caller_rva", "category", "stage"}) || len(result.DerivedEvidence) != 4 {
				t.Fatal("legacy absence was mistaken for newly observed structured fields")
			}
		}
	}
}

func TestProductionObservationMissingFields(t *testing.T) {
	_, contract := observationTestContract(t)
	for index, row := range observationRows(t) {
		for field := range row {
			t.Run(row["input"].(string)+"/"+field, func(t *testing.T) {
				rows := observationRows(t)
				delete(rows[index], field)
				if _, err := validateProductionObservations(rowBytes(t, rows), contract); err == nil {
					t.Fatal("missing required observation accepted")
				}
			})
		}
	}
}

func TestProductionObservationCounts(t *testing.T) {
	_, contract := observationTestContract(t)
	for _, index := range []int{0, 1} {
		for _, field := range []string{"functions", "blocks", "instructions", "intraprocedural_edges"} {
			for _, invalid := range []any{0, 999, nil, "3", 3.5} {
				rows := observationRows(t)
				rows[index][field] = invalid
				if _, err := validateProductionObservations(rowBytes(t, rows), contract); err == nil {
					t.Fatalf("accepted wrong %s in %s", field, rows[index]["input"])
				}
			}
		}
	}
}

func TestProductionObservationSharedStructuredContext(t *testing.T) {
	_, contract := observationTestContract(t)
	for _, index := range []int{2, 3} {
		for field, invalid := range map[string]any{
			"code": "LIFT_INVALID_CALL_TARGET", "opcode": "RET64", "bytes": "c3",
			"instruction_rva": 0x4008, "branch_target": 0x4000, "entry_rva": 0x2001,
			"category": "invalid_input", "stage": "pe", "caller_rva": 0x2001,
			"call_site_rva": 0x4008, "probe_rva": 0x5000, "probe_file_offset": 0xb00,
		} {
			t.Run(field+"/"+contract.Specimens[index].Input, func(t *testing.T) {
				rows := observationRows(t)
				rows[index][field] = invalid
				if _, err := validateProductionObservations(rowBytes(t, rows), contract); err == nil {
					t.Fatal("contradictory diagnostic field accepted")
				}
			})
		}
	}
}

func TestProductionObservationNestedRejection(t *testing.T) {
	_, contract := observationTestContract(t)
	for _, index := range []int{2, 3} {
		for _, mutation := range [][2]string{
			{"0x4008:", "0x4009:"}, {"RET64", "NOP"}, {"[c3]", "[cc]"},
			{"function 0x4000", "function 0x4004"}, {"leaf at 0x4004", "leaf at 0x4000"},
			{"called at 0x1007", "called at 0x100c"}, {"called at 0x100c", "called at 0x1007"},
		} {
			rows := observationRows(t)
			message := rows[index]["message"].(string)
			if !strings.Contains(message, mutation[0]) {
				continue
			}
			rows[index]["message"] = strings.Replace(message, mutation[0], mutation[1], 1)
			if _, err := validateProductionObservations(rowBytes(t, rows), contract); err == nil {
				t.Fatalf("accepted wrong nested diagnostic %v", mutation)
			}
		}
	}
}

func TestProductionObservationOptionalFields(t *testing.T) {
	_, contract := observationTestContract(t)
	rows := observationRows(t)
	for _, index := range []int{2, 3} {
		expected := contract.Specimens[index].Rejection
		rows[index]["caller_rva"] = expected.CallerRVA
		rows[index]["call_site_rva"] = expected.Call.RVA
		rows[index]["category"] = expected.Category
		rows[index]["stage"] = expected.Stage
	}
	if _, err := validateProductionObservations(rowBytes(t, rows), contract); err != nil {
		t.Fatal(err)
	}
	rows[2]["caller_rva"] = nil
	if _, err := validateProductionObservations(rowBytes(t, rows), contract); err == nil {
		t.Fatal("present-but-null caller identity accepted")
	}
}

func TestProductionObservationInventory(t *testing.T) {
	_, contract := observationTestContract(t)
	for _, kind := range []string{"missing", "duplicate", "unexpected", "null", "extra"} {
		t.Run(kind, func(t *testing.T) {
			rows := observationRows(t)
			switch kind {
			case "missing":
				rows = rows[:3]
			case "duplicate":
				rows[3] = rows[2]
			case "unexpected":
				rows[3]["input"] = "unreviewed.exe"
			case "null":
				rows[3] = nil
			case "extra":
				rows = append(rows, rows[0])
			}
			if _, err := validateProductionObservations(rowBytes(t, rows), contract); err == nil {
				t.Fatal("incomplete or contradictory specimen inventory accepted")
			}
		})
	}
}

func TestProductionObservationContradictoryPayload(t *testing.T) {
	_, contract := observationTestContract(t)
	for _, mutation := range []struct {
		index int
		field string
		value any
	}{{0, "code", "LIFT_UNSUPPORTED_CONTROL_FLOW"}, {0, "message", "rejected"}, {2, "functions", 3}, {2, "blocks", 4}, {2, "status", "recovered"}, {0, "status", "rejected"}, {1, "unexpected", true}, {0, "parse_analyze_recover_nanoseconds", -1}} {
		rows := observationRows(t)
		rows[mutation.index][mutation.field] = mutation.value
		if _, err := validateProductionObservations(rowBytes(t, rows), contract); err == nil {
			t.Fatalf("contradictory %s accepted", mutation.field)
		}
	}
}

func TestProductionObservationDuplicateJSONKeys(t *testing.T) {
	_, contract := observationTestContract(t)
	raw := string(originalObservationBytes(t))
	for _, mutation := range []string{
		strings.Replace(raw, `"functions": 3`, `"functions": 999, "functions": 3`, 1),
		strings.Replace(raw, `"status": "recovered"`, `"status": "rejected", "status": "recovered"`, 1),
		strings.Replace(raw, `"status": "recovered"`, `"Status": "rejected", "status": "recovered"`, 1),
		raw + " {}",
	} {
		if _, err := validateProductionObservations([]byte(mutation), contract); err == nil {
			t.Fatal("duplicate-key or trailing observation JSON accepted")
		}
	}
}

func copyProductionCapture(t *testing.T) (string, string) {
	t.Helper()
	root := observationTestRoot(t)
	source := filepath.Join(root, specimenDirectory, "evidence-linux-qualified")
	destination := t.TempDir()
	entries, err := os.ReadDir(source)
	if err != nil {
		t.Fatal(err)
	}
	for _, entry := range entries {
		if entry.IsDir() {
			continue
		}
		raw, err := os.ReadFile(filepath.Join(source, entry.Name()))
		if err != nil {
			t.Fatal(err)
		}
		if err := os.WriteFile(filepath.Join(destination, entry.Name()), raw, 0644); err != nil {
			t.Fatal(err)
		}
	}
	return root, destination
}

func rewriteTestReceipt(t *testing.T, directory string, change func(*receipt)) {
	t.Helper()
	raw, err := os.ReadFile(filepath.Join(directory, "receipt.json"))
	if err != nil {
		t.Fatal(err)
	}
	var record receipt
	if err := json.Unmarshal(raw, &record); err != nil {
		t.Fatal(err)
	}
	change(&record)
	raw, err = json.MarshalIndent(record, "", "  ")
	if err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(directory, "receipt.json"), append(raw, '\n'), 0644); err != nil {
		t.Fatal(err)
	}
}

func TestRetainedProductionObservationRevalidation(t *testing.T) {
	root, contract := observationTestContract(t)
	event, err := validateRetainedProductionObservations(root, filepath.Join(root, specimenDirectory, "evidence-linux-qualified"), contract)
	if err != nil {
		t.Fatal(err)
	}
	if event.OriginalProducer != "d82e9b4ee58310348c8a45172f9d40174c8fc782" || event.OriginalBaseline != baseline || event.ProductionExecuted || event.NativeProbeRebuilt || event.HistoricalSources != 79 || len(event.Observations) != 4 {
		t.Fatal("revalidation lost original provenance or claimed new execution")
	}
}

func TestRetainedProductionContradictoryRewrittenOutput(t *testing.T) {
	_, contract := observationTestContract(t)
	for _, field := range []string{"functions", "blocks", "instructions", "intraprocedural_edges"} {
		t.Run(field, func(t *testing.T) {
			root, directory := copyProductionCapture(t)
			rows := observationRows(t)
			rows[0][field] = 999
			raw := append(rowBytes(t, rows), '\n')
			if err := os.WriteFile(filepath.Join(directory, "production-recovery.stdout"), raw, 0644); err != nil {
				t.Fatal(err)
			}
			// Rewrite both copies and the entire receipt. A new receipt digest must
			// not turn a self-consistent contradictory result into qualified evidence.
			rewriteTestReceipt(t, directory, func(record *receipt) {
				for index := range record.Commands {
					if record.Commands[index].Name == "production-recovery" {
						record.Commands[index].Stdout = string(raw)
					}
				}
			})
			if _, err := validateRetainedProductionObservations(root, directory, contract); err == nil || !strings.Contains(err.Error(), field) {
				t.Fatalf("rewritten contradictory %s accepted: %v", field, err)
			}
		})
	}
}

func TestRetainedProductionRehashedSpecimen(t *testing.T) {
	_, contract := observationTestContract(t)
	root, directory := copyProductionCapture(t)
	path := filepath.Join(directory, "shared-forward.exe")
	raw, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	raw[0xa08] = 0xcc
	if err := os.WriteFile(path, raw, 0644); err != nil {
		t.Fatal(err)
	}
	rewriteTestReceipt(t, directory, func(record *receipt) {
		for index := range record.Outputs {
			if record.Outputs[index].Path == "shared-forward.exe" {
				record.Outputs[index].SHA256 = digestBytes(raw)
			}
		}
	})
	if _, err := validateRetainedProductionObservations(root, directory, contract); err == nil || !strings.Contains(err.Error(), "independent expectation") {
		t.Fatalf("rehashed specimen escaped independent binding: %v", err)
	}
}

func TestRetainedProductionMissingSource(t *testing.T) {
	_, contract := observationTestContract(t)
	root, directory := copyProductionCapture(t)
	rewriteTestReceipt(t, directory, func(record *receipt) {
		for index, source := range record.Sources {
			if source.Path == "compiler/src/lift/leaf_recovery.cpp" {
				record.Sources = append(record.Sources[:index], record.Sources[index+1:]...)
				break
			}
		}
	})
	if _, err := validateRetainedProductionObservations(root, directory, contract); err == nil || !strings.Contains(err.Error(), "omitted") {
		t.Fatalf("missing source inventory accepted: %v", err)
	}
}

func TestObservationValidatorBuildProfile(t *testing.T) {
	const goTool, executable = "/test-only/go", "/test-only/validator"
	valid := observationValidatorBuild{Revision: strings.Repeat("1", 40), SourceDigest: strings.Repeat("2", 64), Environment: observationBuildEnvironment()}
	valid.Arguments = observationBuildArguments(goTool, executable, valid.Revision, valid.SourceDigest)
	if err := validateObservationBuildProfile(valid, goTool, executable); err != nil {
		t.Fatal(err)
	}
	for _, change := range []func(*observationValidatorBuild){
		func(build *observationValidatorBuild) { build.Arguments = build.Arguments[1:] },
		func(build *observationValidatorBuild) { build.Environment = build.Environment[1:] },
		func(build *observationValidatorBuild) { build.Revision = strings.Repeat("3", 40) },
		func(build *observationValidatorBuild) { build.SourceDigest = strings.Repeat("4", 64) },
		func(build *observationValidatorBuild) { build.Stdout = "unrecorded build output" },
		func(build *observationValidatorBuild) { build.Stderr = "unrecorded build diagnostic" },
	} {
		invalid := valid
		change(&invalid)
		if err := validateObservationBuildProfile(invalid, goTool, executable); err == nil {
			t.Fatal("contradictory validator build profile accepted")
		}
	}
}

func TestFreshObservationValidationBinding(t *testing.T) {
	root, contract := observationTestContract(t)
	raw, err := os.ReadFile(filepath.Join(root, observationContractPath))
	if err != nil {
		t.Fatal(err)
	}
	valid := observationValidationBinding{Schema: contract.Schema, ContractSHA256: digestBytes(raw), Specimens: 4}
	if err := validateObservationBinding(valid, raw, contract); err != nil {
		t.Fatal(err)
	}
	for _, change := range []func(*observationValidationBinding){
		func(binding *observationValidationBinding) { binding.Schema = "unchecked" },
		func(binding *observationValidationBinding) { binding.ContractSHA256 = strings.Repeat("0", 64) },
		func(binding *observationValidationBinding) { binding.Specimens = 3 },
	} {
		invalid := valid
		change(&invalid)
		if err := validateObservationBinding(invalid, raw, contract); err == nil {
			t.Fatal("contradictory fresh validation metadata accepted")
		}
	}
	var altered productionObservationContract
	if err := json.Unmarshal(raw, &altered); err != nil {
		t.Fatal(err)
	}
	altered.Specimens[0].Counts.Edges = 9
	changed, err := json.Marshal(altered)
	if err != nil {
		t.Fatal(err)
	}
	valid.ContractSHA256 = digestBytes(changed)
	if err := validateObservationBinding(valid, changed, contract); err == nil {
		t.Fatal("self-consistent fresh binding over contradictory expectation accepted")
	}
}

func TestRetainedProductionMissingCommandFields(t *testing.T) {
	_, contract := observationTestContract(t)
	for _, field := range []string{"name", "arguments", "directory", "exit", "duration_nanoseconds", "stdout", "stderr"} {
		t.Run(field, func(t *testing.T) {
			root, directory := copyProductionCapture(t)
			path := filepath.Join(directory, "receipt.json")
			raw, err := os.ReadFile(path)
			if err != nil {
				t.Fatal(err)
			}
			var record map[string]any
			if err := json.Unmarshal(raw, &record); err != nil {
				t.Fatal(err)
			}
			for _, item := range record["commands"].([]any) {
				step := item.(map[string]any)
				if step["name"] == "production-recovery" {
					delete(step, field)
				}
			}
			raw, err = json.Marshal(record)
			if err != nil {
				t.Fatal(err)
			}
			if err := os.WriteFile(path, raw, 0644); err != nil {
				t.Fatal(err)
			}
			if _, err := validateRetainedProductionObservations(root, directory, contract); err == nil || !strings.Contains(err.Error(), "missing a required field") {
				t.Fatalf("missing command %s accepted: %v", field, err)
			}
		})
	}
}

func TestRetainedProductionContradictoryRepositoryHead(t *testing.T) {
	_, contract := observationTestContract(t)
	for _, mutation := range []string{"absent", "arguments", "stdout", "stderr"} {
		t.Run(mutation, func(t *testing.T) {
			root, directory := copyProductionCapture(t)
			rewriteTestReceipt(t, directory, func(record *receipt) {
				for index := range record.Commands {
					step := &record.Commands[index]
					if step.Name != "repository-head" {
						continue
					}
					switch mutation {
					case "absent":
						record.Commands = append(record.Commands[:index], record.Commands[index+1:]...)
					case "arguments":
						step.Arguments = []string{"git", "rev-parse", "current-main"}
					case "stdout":
						step.Stdout = baseline + "\n"
					case "stderr":
						step.Stderr = "producer unavailable\n"
					}
					break
				}
			})
			if _, err := validateRetainedProductionObservations(root, directory, contract); err == nil || !strings.Contains(err.Error(), "repository-head") {
				t.Fatalf("contradictory producer observation accepted: %v", err)
			}
		})
	}
}
