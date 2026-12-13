package ctestadmission

import (
	"bytes"
	"fmt"
	"slices"
	"strings"
)

// Consumers declared in tests/CMakeLists.txt. Requiring the edge also
// detects loss of both FIXTURES_REQUIRED and CTest's generated DEPENDS.
var imageConsumers = strings.Fields(`
  native_abi_contract build_config reference_process_exit provider_pair_shape
  input_lifetime memory_operand_contract imul_contract recovery_contract
  lift_contract lift_command target_contract backend_lifetime executable_contract
  executable_object executable_readiness metadata dependencies malformed cli
  discovery guest_imports lift_general lift_cyclic_state lift_writable_code
  provider_pair_boundary codegen native differential native_executable native_console
  guest_stack guest_image guest_jump guest_indirect guest_checked_memory guest_service_abi
  guest_lstrlen guest_process guest_process_managed`)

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
	config := "Debug"
	if preset == "release" {
		config = "Release"
	}
	rows, err := configuredRows(full, preset, names, s.Groups)
	if err != nil {
		return nil, err
	}
	if err := checkLiftConfiguration(rows, s.Groups); err != nil {
		return nil, err
	}
	var commands [][]string
	for _, name := range names {
		row := rows[name]
		p, e := row.properties(true)
		if e != nil || p.disabled() || len(row.Command) == 0 {
			return nil, fmt.Errorf("%s: missing command or incompatible registration", name)
		}
		if !matchesString(row.Config, config) {
			return nil, fmt.Errorf("%s: wrong configuration", name)
		}
		if (strings.HasPrefix(name, "guest_process") || len(row.Command) > 1 && row.Command[1] == "-B") && (interpreter == "" || row.Command[0] != interpreter) {
			return nil, fmt.Errorf("%s: different registered interpreter", name)
		}
		if name == "fixtures" && !p.singleton("FIXTURES_SETUP", "pe_images") ||
			name != "fixtures" && p["FIXTURES_SETUP"] != nil || p["FIXTURES_CLEANUP"] != nil {
			return nil, fmt.Errorf("%s: changed fixture setup", name)
		}
		if slices.Contains(imageConsumers, name) {
			if !p.singleton("FIXTURES_REQUIRED", "pe_images") || !p.singleton("DEPENDS", "fixtures") {
				return nil, fmt.Errorf("%s: incompatible fixture relationship", name)
			}
		} else if p["FIXTURES_REQUIRED"] != nil || p["DEPENDS"] != nil {
			return nil, fmt.Errorf("%s: unexpected fixture dependency", name)
		}
		if name == "build_config" && !p.number("PROCESSORS", 2) ||
			name == "fixtures" && preset == "dev" && (!p.number("PROCESSORS", 2) || !p.number("COST", 8)) ||
			name == "guest_image" && preset == "sanitize" && !p.number("PROCESSORS", 2) ||
			name == "native_console" && preset == "sanitize" && !p.number("TIMEOUT", 300) {
			return nil, fmt.Errorf("%s: changed scheduling", name)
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
