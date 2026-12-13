// Overlay only. Exercise original production captures and independent edits in memory.
package ctestadmission

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"testing"
)

func TestApplicationCaptures(t *testing.T) {
	read := func(name string) []byte {
		raw, err := os.ReadFile(name)
		if err != nil {
			t.Fatal(err)
		}
		return raw
	}
	var s Selection
	if err := json.Unmarshal(read("../../ctest-junit/selections.json"), &s); err != nil {
		t.Fatal(err)
	}
	for _, role := range []string{"standard", "explicit"} {
		for _, preset := range []string{"dev", "sanitize", "release"} {
			t.Run(role+"-"+preset, func(t *testing.T) {
				folder := filepath.Join(os.Getenv("GRAPH_ROOT"), role)
				var r struct{ Directory, FullSHA, PreflightSHA string }
				if err := json.Unmarshal(read(filepath.Join(folder, preset, "events", preset, "outcome.json")), &r); err != nil {
					t.Fatal(err)
				}
				selected := read(r.Directory + "/inventory.json")
				full := selected
				if preset == "release" {
					full = read(r.Directory + "/registered.json")
				}
				if fmt.Sprintf("%x", sha256.Sum256(full)) != r.FullSHA || fmt.Sprintf("%x", sha256.Sum256(selected)) != r.PreflightSHA {
					t.Fatal("original changed")
				}
				interpreter := os.Getenv("VIRTUAL_ENV") + "/bin/python"
				if _, err := s.ValidateConfigured(selected, preset, r.Directory); err != nil {
					t.Fatal(err)
				}
				if _, err := s.ValidateGraph(full, selected, preset, interpreter); err != nil {
					t.Fatal(err)
				}
				if _, err := s.ValidateGraph(full, selected, preset, interpreter+"3"); err == nil {
					t.Error("different interpreter")
				}
				mutate := func(raw []byte, name, key string, value any) []byte {
					var graph struct {
						Tests []map[string]any `json:"tests"`
					}
					if err := json.Unmarshal(raw, &graph); err != nil {
						t.Fatal(err)
					}
					for _, row := range graph.Tests {
						if row["name"] == name {
							row[key] = value
							b, err := json.Marshal(graph)
							if err != nil {
								t.Fatal(err)
							}
							return b
						}
					}
					t.Fatal("missing control", name)
					return nil
				}
				for label, raw := range map[string][]byte{
					"unexpected":      mutate(full, "runtime_contract", "name", "different"),
					"missing-command": mutate(full, "runtime_contract", "command", []string{}),
					"missing-edge":    mutate(full, "recovery_contract", "properties", []any{}),
					"bad-config":      mutate(full, "target_contract", "config", "wrong"),
					"lift-budget":     mutate(full, "lift_cyclic_state", "properties", []any{}),
				} {
					if _, err := s.ValidateGraph(raw, selected, preset, interpreter); err == nil {
						t.Error(label)
					}
				}
				if preset == "release" {
					changed := mutate(selected, "cli", "command", []string{"/different"})
					if _, err := s.ValidateGraph(full, changed, preset, interpreter); err == nil {
						t.Error("changed filter view")
					}
				}
			})
		}
	}
}
