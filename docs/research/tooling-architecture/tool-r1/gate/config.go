package main

import (
	"crypto/sha256"
	_ "embed"
	"encoding/json/jsontext"
	"encoding/json/v2"
	"fmt"
	"os"
	"path/filepath"
	"slices"
	"strings"
)

//go:embed contract.json
var contractBytes []byte

type definition struct {
	Extra  []string                  `json:"extra"`
	Groups map[string]map[string]any `json:"groups"`
	Order  map[string][]string       `json:"order"`
}

type registration struct {
	Name       string   `json:"name"`
	Config     *string  `json:"config"`
	Command    []string `json:"command"`
	Properties []struct {
		Name  string `json:"name"`
		Value any    `json:"value"`
	} `json:"properties"`
}

func (r registration) properties() (map[string]any, error) {
	m := map[string]any{}
	for _, p := range r.Properties {
		if _, ok := m[p.Name]; ok {
			return nil, fmt.Errorf("duplicate process inventory key")
		}
		m[p.Name] = p.Value
	}
	return m, nil
}
func singleton(v any, s string) bool {
	a, ok := v.([]any)
	return ok && len(a) == 1 && a[0] == s
}

// Canonical JSON on the measured ASCII, integral observation domain.
func fingerprint(v any) string {
	data, err := json.Marshal(v, json.Deterministic(true), jsontext.ReorderRawObjects(true))
	if err != nil {
		return ""
	}
	return fmt.Sprintf("%x", sha256.Sum256(data))
}

func configuration(path, preset string, s selections, d definition) (map[string]string, error) {
	var input struct {
		Tests []registration `json:"tests"`
	}
	data, err := os.ReadFile(path)
	if err != nil {
		return nil, err
	}
	if err = json.Unmarshal(data, &input); err != nil {
		return nil, err
	}
	expected := s.Release
	config := "Release"
	if preset != "release" {
		expected = slices.Concat(s.Native, d.Extra)
		config = "Debug"
	}
	rows := map[string]registration{}
	inventoryError := fmt.Errorf("%s: configured CTest inventory differs from the required suite", preset)
	for _, r := range input.Tests {
		if _, ok := rows[r.Name]; ok {
			return nil, inventoryError
		}
		rows[r.Name] = r
	}
	if len(rows) != len(expected) {
		return nil, inventoryError
	}
	for _, name := range expected {
		if _, ok := rows[name]; !ok {
			return nil, inventoryError
		}
	}
	fixture := rows["fixtures"]
	setup := fixture.Command
	props, err := fixture.properties()
	if err != nil {
		return nil, err
	}
	if len(setup) < 4 || !singleton(props["FIXTURES_SETUP"], "pe_images") {
		return nil, fmt.Errorf("invalid process fixture command")
	}
	if preset != "release" {
		for i, name := range s.Groups {
			row := rows[name]
			p, err := row.properties()
			if err != nil {
				return nil, err
			}
			a := row.Command
			if len(a) != 7 || a[1] != "-B" || !strings.HasSuffix(a[2], "/tests/integration/test_functions.py") || a[3] != name ||
				a[5] != setup[3] || !singleton(p["FIXTURES_REQUIRED"], "pe_images") || !singleton(p["DEPENDS"], "fixtures") ||
				!singleton(p["RESOURCE_LOCK"], "lift_cli") || p["TIMEOUT"] != []float64{75, 55, 50}[i] ||
				(p["DISABLED"] != nil && p["DISABLED"] != false) {
				return nil, fmt.Errorf("%s: invalid lift command, fixture, scheduling or watchdog", name)
			}
		}
	}
	for name, r := range rows {
		if !slices.Contains(processNames, name) {
			for _, arg := range r.Command {
				if filepath.Base(arg) == "test_process.py" || strings.HasPrefix(name, "guest_process") {
					return nil, fmt.Errorf("invalid guest_process group selection or budget")
				}
			}
		}
	}
	if setup[1] != "-B" || !strings.HasSuffix(setup[2], "/tests/fixtures/generate.py") {
		return nil, fmt.Errorf("invalid process fixture command")
	}
	fixtures := setup[3]
	build := filepath.Dir(filepath.Dir(fixtures))
	if !filepath.IsAbs(fixtures) || fixtures != filepath.Join(build, "fixtures", config) {
		return nil, fmt.Errorf("wrong process fixture configuration")
	}
	exe := rows["native_executable"].Command
	commands := map[string]string{}
	for i, name := range selectedProcesses(preset) {
		r := rows[name]
		p, err := r.properties()
		if err != nil {
			return nil, err
		}
		_, cost := p["COST"]
		if (r.Config != nil && *r.Config != config) || !singleton(p["FIXTURES_REQUIRED"], "pe_images") || !singleton(p["DEPENDS"], "fixtures") ||
			!singleton(p["RESOURCE_LOCK"], "guest_process") || p["SKIP_RETURN_CODE"] != float64(77) || p["TIMEOUT"] != watchdog[i] ||
			p["WORKING_DIRECTORY"] != build+"/tests" || len(p) > 7 || (len(p) == 7 && !cost) {
			return nil, fmt.Errorf("%s: invalid scheduling, fixture or watchdog", name)
		}
		a := r.Command
		if len(a) < 18 {
			return nil, fmt.Errorf("%s: incomplete process command", name)
		}
		llvm := filepath.Dir(a[6])
		objects := build + "/tests/CMakeFiles/"
		script := filepath.Dir(filepath.Dir(setup[2])) + "/integration/test_process.py"
		prefix := []string{setup[0], "-B", script, "--group=" + groups[i], build + "/forge", fixtures, llvm + "/opt", llvm + "/llc", build + "/tests/lift_contract",
			objects + "process_harness.dir/support/process.cpp.o", objects + "abi_service_harness.dir/support/abi_services.cpp.o", build + "/libforge_runtime.a"}
		tools := []string{"--mc", llvm + "/llvm-mc", "--link", llvm + "/lld-link", "--dlltool", llvm + "/llvm-dlltool", "--clang", llvm + "/clang", "--readobj", llvm + "/llvm-readobj"}
		link := a[12:]
		flags := link[4 : len(link)-2]
		var want []string
		if preset == "sanitize" {
			want = []string{"-fsanitize=address,undefined"}
		}
		native := rows["native"].Command
		if !slices.Equal(prefix, a[:12]) || !filepath.IsAbs(llvm) || !slices.Equal(setup[4:], tools) ||
			len(exe) < 13 || exe[4] != fixtures || exe[5] != a[4] || !slices.Equal(exe[7:9], a[6:8]) || exe[11] != a[9] ||
			!slices.Equal(exe[13:], slices.Concat([]string{a[11], link[2]}, flags)) ||
			(preset != "release" && (len(native) < 10 || !slices.Equal(native[10:], link))) ||
			link[0] != "xcrun" || link[1] != "--sdk" || link[2] == "" || !filepath.IsAbs(link[3]) ||
			(!slices.Equal(flags, want) && !slices.Equal(flags, append(want, "-mmacosx-version-min=15.0"))) ||
			!slices.Equal(link[len(link)-2:], []string{"-arch", "arm64"}) {
			return nil, fmt.Errorf("%s: wrong native CTest command", name)
		}
		if i == 1 && !slices.Equal(a[4:], rows[processNames[0]].Command[4:]) {
			return nil, fmt.Errorf("different native process products")
		}
		commands[name] = fingerprint(a)
	}
	return commands, nil
}
