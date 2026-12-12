package main

import (
	_ "embed"
	"encoding/json/v2"
	"fmt"
	"slices"
	"sync"
)

//go:embed selections.json
var embeddedSelections []byte

type selections struct {
	Native   []string `json:"native"`
	Release  []string `json:"release"`
	Behavior []string `json:"behavior"`
	Groups   []string `json:"lift_groups"`
}

var policySelections = sync.OnceValues(func() (selections, error) {
	return decodeSelections(embeddedSelections)
})

func decodeSelections(raw []byte) (selections, error) {
	var result selections
	if err := json.Unmarshal(raw, &result, json.RejectUnknownMembers(true)); err != nil {
		return selections{}, err
	}
	for _, field := range []struct {
		name   string
		values []string
	}{
		{"native", result.Native}, {"release", result.Release},
		{"behavior", result.Behavior}, {"lift_groups", result.Groups},
	} {
		if len(field.values) == 0 {
			return selections{}, fmt.Errorf("%s: expected a nonempty array", field.name)
		}
		seen := make(map[string]bool, len(field.values))
		for _, name := range field.values {
			if name == "" || seen[name] {
				return selections{}, fmt.Errorf("%s: empty or duplicate name %q", field.name, name)
			}
			seen[name] = true
		}
	}
	if len(result.Release) >= len(result.Native) {
		return selections{}, fmt.Errorf("Release must be a proper native subset")
	}
	for _, name := range result.Release {
		if !slices.Contains(result.Native, name) || slices.Contains(result.Groups, name) {
			return selections{}, fmt.Errorf("invalid Release selection %q", name)
		}
	}
	if !slices.Equal(result.Behavior, []string{"codegen", "native", "differential"}) {
		return selections{}, fmt.Errorf("invalid deterministic behavior selection")
	}
	for _, name := range result.Behavior {
		if !slices.Contains(result.Native, name) {
			return selections{}, fmt.Errorf("behavior name %q is missing from native", name)
		}
	}
	if !slices.Equal(result.Groups, []string{"lift_general", "lift_cyclic_state", "lift_writable_code"}) {
		return selections{}, fmt.Errorf("invalid ordered lift-group selection")
	}
	start := slices.Index(result.Native, result.Groups[0])
	if start < 0 || start+len(result.Groups) > len(result.Native) ||
		!slices.Equal(result.Native[start:start+len(result.Groups)], result.Groups) {
		return selections{}, fmt.Errorf("native selection must contain the ordered lift groups together")
	}
	return result, nil
}
