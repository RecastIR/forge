package ctestadmission

import (
	"bytes"
	"encoding/json/jsontext"
	"encoding/json/v2"
	"errors"
	"fmt"
	"slices"
	"strconv"
	"strings"
)

// Independently declared supplement to the mandatory selection. Compare
// against native_oracles.NATIVE_TESTS, never derive it from the preflight
// capture or from potentially incomplete report observations.
var extraNative = []string{
	"backend_lifetime", "compilation_ir_evidence", "compilation_lifetime_evidence",
	"compilation_scalability_harness", "compilation_scalability_summary", "entry_lifecycle_evidence",
	"entry_lifecycle_observer", "imul_contract", "imul_observations", "imul_reference",
	"instruction_qualification", "instruction_qualification_evidence", "instruction_qualification_validation",
	"memory_operand_contract", "memory_operand_observations", "native_abi_contract", "native_archive_contract",
	"provider_pair_boundary", "provider_pair_evidence", "provider_pair_shape", "reference_process_exit",
	"reference_reliability_evidence", "research_evidence", "runtime_host_output", "runtime_startup_contract",
	"runtime_target_profile", "target_contract", "windows_entry_lifecycle", "windows_provider_pair_reference",
	"windows_reference_lifecycle", "windows_reference_reliability", "windows_reference_symbolize",
}

// Retain undecoded values where the policy distinguishes absence, JSON null,
// and malformed data. Unrelated test properties are never interpreted.
type registration struct {
	Name       jsontext.Value `json:"name"`
	Config     jsontext.Value `json:"config"`
	Arguments  jsontext.Value `json:"command"`
	Properties jsontext.Value `json:"properties"`
	Command    []string       `json:"-"`
}

type settings map[string]jsontext.Value

func (r registration) properties(unique bool) (settings, error) {
	if r.Properties == nil {
		return nil, errors.New("'properties'")
	}
	var entries []struct {
		Name  jsontext.Value `json:"name"`
		Value jsontext.Value `json:"value"`
	}
	if r.Properties.Kind() != '[' || json.Unmarshal(r.Properties, &entries) != nil {
		return nil, fmt.Errorf("'%s' object is not iterable", jsonType(r.Properties))
	}
	props := make(settings, len(entries))
	for _, p := range entries {
		if p.Name == nil {
			return nil, errors.New("'name'")
		}
		if p.Value == nil {
			return nil, errors.New("'value'")
		}
		var name string
		if err := json.Unmarshal(p.Name, &name); err != nil {
			return nil, errors.New("invalid CTest property name")
		}
		if unique && props[name] != nil {
			return nil, duplicateKey
		}
		props[name] = p.Value
	}
	return props, nil
}

func matchesString(v jsontext.Value, expected string) bool {
	var got string
	return v.Kind() == '"' && json.Unmarshal(v, &got) == nil && got == expected
}

func (p settings) singleton(key, expected string) bool {
	var got []string
	return json.Unmarshal(p[key], &got) == nil && len(got) == 1 && got[0] == expected
}

// CTest emits both integer and floating point properties. Python compares
// these numerically. Receipt fields instead require actual integer syntax.
func (p settings) number(key string, expected int) bool {
	v := p[key]
	if v.Kind() != '0' {
		return false
	}
	got, err := strconv.ParseFloat(string(v), 64)
	return err == nil && got == float64(expected)
}

func (p settings) disabled() bool {
	v := p["DISABLED"]
	switch v.Kind() {
	case 0, 'n', 'f':
		return false
	case '0':
		return !p.number("DISABLED", 0)
	case '"':
		return !matchesString(v, "")
	case '[', '{':
		return len(bytes.TrimSpace(v[1:len(v)-1])) != 0
	}
	return true
}

// ValidateConfigured validates the original capture independently of report
// membership. BuildDir is the producer's physical preset directory, never
// the directory holding a replay copy. The returned digests own their bytes.
func (s Selection) ValidateConfigured(data []byte, preset, buildDir string) (map[string]string, error) {
	required := s.Native
	switch preset {
	case "release":
		required = s.Release
	case "dev", "sanitize":
	default:
		return nil, errors.New("unknown CTest preset")
	}
	return configure(data, preset, buildDir, required, s.Groups)
}

func configure(data []byte, preset, buildDir string, required, liftGroups []string) (map[string]string, error) {
	if len(data) > maxConfiguredBytes {
		return nil, fmt.Errorf("%w: configured inventory exceeds %d bytes", errLimit, maxConfiguredBytes)
	}
	data = bytes.TrimPrefix(data, []byte("\xef\xbb\xbf"))
	invalid := checkJSON(data, 64, "configured inventory")
	if invalid != nil {
		if errors.Is(invalid, errLimit) || errors.Is(invalid, duplicateKey) {
			return nil, invalid
		}
		// Recover only the field-specific diagnostic for Python's non-JSON
		// constants. The original failure remains binding even if a constant
		// occurs in ignored metadata and all policy checks otherwise pass.
		var found bool
		data, found = quoteNonfinite(data)
		if !found || checkJSON(data, 64, "configured inventory") != nil {
			return nil, invalid
		}
	}
	expected := required
	if preset != "release" {
		expected = slices.Concat(required, extraNative)
	}
	rows, err := configuredRows(data, preset, expected, liftGroups)
	if err != nil {
		return nil, err
	}
	config := "Release"
	if preset != "release" {
		config = "Debug"
		if err := checkLiftConfiguration(rows, liftGroups); err != nil {
			return nil, err
		}
	}
	commands, err := configuredProcesses(rows, config, preset)
	if err != nil {
		return nil, err
	}
	if invalid != nil {
		return nil, invalid
	}
	if buildDir != "" && rows["fixtures"].Command[3] != buildDir+"/fixtures/"+config {
		return nil, errors.New("configured inventory belongs to another build directory")
	}
	return commands, nil
}

func configuredRows(data []byte, preset string, expected, liftGroups []string) (map[string]registration, error) {
	var input struct {
		Tests jsontext.Value `json:"tests"`
	}
	if jsontext.Value(data).Kind() != '{' || json.Unmarshal(data, &input) != nil {
		return nil, indexError(jsontext.Value(data))
	}
	if input.Tests == nil {
		return nil, errors.New("'tests'")
	}
	if input.Tests.Kind() != '[' {
		return nil, fmt.Errorf("'%s' object is not iterable", jsonType(input.Tests))
	}

	var tests []*registration
	if err := json.Unmarshal(input.Tests, &tests); err != nil {
		var raw []jsontext.Value
		if json.Unmarshal(input.Tests, &raw) == nil {
			for _, row := range raw {
				if row.Kind() != '{' {
					return nil, indexError(row)
				}
			}
		}
		return nil, errors.New("invalid configured CTest inventory")
	}
	rows := make(map[string]registration, len(tests))
	different := fmt.Errorf("%s: configured CTest inventory differs from the required suite", preset)
	var previous string
	for _, r := range tests {
		if r == nil {
			return nil, errors.New("'NoneType' object is not subscriptable")
		}
		if r.Name == nil {
			return nil, errors.New("'name'")
		}
		kind := jsonType(r.Name)
		if previous != "" && previous != kind {
			return nil, fmt.Errorf("'<' not supported between instances of '%s' and '%s'", kind, previous)
		}
		previous = kind
		var name string
		if kind == "str" && json.Unmarshal(r.Name, &name) == nil {
			rows[name] = *r
		}
	}
	if len(tests) != len(expected) || len(rows) != len(expected) {
		return nil, different
	}
	for _, name := range expected {
		if _, ok := rows[name]; !ok {
			return nil, different
		}
	}

	// Every command participates in alias detection, even if its remaining
	// registration properties have no role in completed-report admission.
	for _, name := range expected {
		r := rows[name]
		if r.Arguments == nil {
			if name == "native" {
				return nil, errors.New("'command'")
			}
			continue
		}
		if r.Arguments.Kind() != '[' {
			if strings.HasPrefix(name, "guest_process") || preset != "release" && (name == "fixtures" || slices.Contains(liftGroups, name)) {
				return nil, fmt.Errorf("object of type '%s' has no len()", jsonType(r.Arguments))
			}
			return nil, fmt.Errorf("'%s' object is not iterable", jsonType(r.Arguments))
		}
		if err := decodeArguments(r.Arguments, &r.Command); err != nil {
			return nil, err
		}
		rows[name] = r
	}
	return rows, nil
}

func checkLiftConfiguration(rows map[string]registration, groups []string) error {
	fixture := rows["fixtures"]
	setup, err := fixture.properties(false)
	if err != nil {
		return err
	}
	if !setup.singleton("FIXTURES_SETUP", "pe_images") || len(fixture.Command) < 4 {
		return errors.New("invalid lift PE fixture setup")
	}
	budgets := [...]int{75, 55, 50}
	if len(groups) != len(budgets) {
		return errors.New("missing or redundant configured lift suite")
	}
	for i, name := range groups {
		row := rows[name]
		props, err := row.properties(false)
		if err != nil {
			return err
		}
		cmd := row.Command
		if len(cmd) != 7 || cmd[1] != "-B" || !strings.HasSuffix(cmd[2], "/tests/integration/test_functions.py") ||
			cmd[3] != name || cmd[5] != fixture.Command[3] || !props.singleton("FIXTURES_REQUIRED", "pe_images") ||
			!props.singleton("DEPENDS", "fixtures") || !props.singleton("RESOURCE_LOCK", "lift_cli") ||
			!props.number("TIMEOUT", budgets[i]) || props.disabled() {
			return fmt.Errorf("%s: invalid lift command, fixture, scheduling or watchdog", name)
		}
	}
	return nil
}
