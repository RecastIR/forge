package ctestadmission

import (
	"bytes"
	"encoding/json/v2"
	"fmt"
	"slices"
	"strings"
)

// ValidateGraph also checks the rows outside the Release filter. The expected
// membership comes from the same declarations as completed-report admission.
// Command and property equality bind the selected view to that full graph.
func (s Selection) ValidateGraph(full, selected []byte, preset, interpreter string) ([][]string, error) {
	names := slices.Concat(s.Native, extraNative)
	if preset == "release" {
		names = slices.DeleteFunc(names, func(name string) bool { return name == "guest_process_managed" })
	}
	if len(full) > MaxConfiguredBytes {
		return nil, errLimit
	}
	if err := checkJSON(full, 64, "registered inventory"); err != nil {
		return nil, err
	}
	// Pass the complete expected set without appending the native supplement twice.
	rows, err := configuredRows(full, "release", names, s.Groups)
	if err != nil {
		return nil, err
	}
	var commands [][]string
	for _, name := range names {
		row := rows[name]
		p, e := row.properties(true)
		if e != nil || p.disabled() || len(row.Command) == 0 {
			return nil, fmt.Errorf("%s: missing command or incompatible registration", name)
		}
		if strings.HasPrefix(name, "guest_process") && (interpreter == "" || row.Command[0] != interpreter) {
			return nil, fmt.Errorf("%s: different registered interpreter", name)
		}
		if required, ok := p["FIXTURES_REQUIRED"]; ok {
			var fixtures []string
			if json.Unmarshal(required, &fixtures) != nil || !slices.Equal(fixtures, []string{"pe_images"}) || !p.singleton("DEPENDS", "fixtures") {
				return nil, fmt.Errorf("%s: incompatible fixture relationship", name)
			}
		}
		commands = append(commands, row.Command)
	}
	if preset == "release" {
		filtered, e := configuredRows(selected, preset, s.Release, s.Groups)
		if e != nil {
			return nil, e
		}
		for _, name := range s.Release {
			a, b := rows[name], filtered[name]
			if !slices.Equal(a.Command, b.Command) || !bytes.Equal(a.Properties, b.Properties) {
				return nil, fmt.Errorf("%s: filtered registration changed", name)
			}
		}
	}
	return commands, nil
}
