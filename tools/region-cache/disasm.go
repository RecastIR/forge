package main

import (
	"fmt"
	"os/exec"
	"regexp"
	"sort"
	"strings"
)

// Function is one disassembled symbol from the timing binary.
type Function struct {
	Name         string   `json:"name"`
	Instructions int      `json:"instructions"`
	Bytes        int      `json:"bytes"`
	Calls        []string `json:"calls"`
	Loads        int      `json:"loads"`
	Stores       int      `json:"stores"`
	text         string
}

// Assertion records one check that the timed work survived optimization.
type Assertion struct {
	Function string `json:"function"`
	Check    string `json:"check"`
	Passed   bool   `json:"passed"`
}

var (
	symbolHeader = regexp.MustCompile(`^([0-9a-f]+) <(.+)>:$`)
	instruction  = regexp.MustCompile(`^\s*([0-9a-f]+):\s+(\S+)(.*)$`)
	callTarget   = regexp.MustCompile(`<(.+?)(\+0x[0-9a-f]+)?>\s*$`)
)

// disassemble returns the research loops and the code-size probes from the binary.
func disassemble(objdump, binary string) ([]Function, error) {
	out, err := exec.Command(objdump, "-d", "-C", "--no-show-raw-insn", binary).Output()
	if err != nil {
		return nil, fmt.Errorf("%s: %w", objdump, err)
	}
	var functions []Function
	var current *Function
	var first, last uint64
	finish := func() {
		if current != nil {
			current.Bytes = int(last-first) + 4
			functions = append(functions, *current)
		}
		current = nil
	}
	for _, line := range strings.Split(string(out), "\n") {
		if match := symbolHeader.FindStringSubmatch(line); match != nil {
			finish()
			name := match[2]
			if strings.Contains(name, "forge::research::loops::") || strings.Contains(name, "forgeRegionCache") {
				current = &Function{Name: name}
				fmt.Sscanf(match[1], "%x", &first)
				last = first
			}
			continue
		}
		if current == nil {
			continue
		}
		match := instruction.FindStringSubmatch(line)
		if match == nil {
			continue
		}
		fmt.Sscanf(match[1], "%x", &last)
		current.Instructions++
		current.text += line + "\n"
		mnemonic := match[2]
		switch {
		case mnemonic == "bl" || mnemonic == "b" && strings.Contains(match[3], "<"):
			// Record calls and tail branches to other functions, not branches within this one.
			if target := callTarget.FindStringSubmatch(match[3]); target != nil && target[1] != current.Name {
				current.Calls = append(current.Calls, target[1])
			}
		case strings.HasPrefix(mnemonic, "ldr") || strings.HasPrefix(mnemonic, "ldp") || strings.HasPrefix(mnemonic, "ldu"):
			current.Loads++
		case strings.HasPrefix(mnemonic, "str") || strings.HasPrefix(mnemonic, "stp") || strings.HasPrefix(mnemonic, "stu"):
			current.Stores++
		}
	}
	finish()
	sort.Slice(functions, func(i, j int) bool { return functions[i].Name < functions[j].Name })
	return functions, nil
}

func callsMatching(function Function, fragment string) bool {
	for _, call := range function.Calls {
		if strings.Contains(call, fragment) {
			return true
		}
	}
	return false
}

// assertSurvival checks each timed loop for the work its candidate must perform. The miss
// paths and the production resolver must remain calls; reads must load and writes store.
func assertSurvival(functions []Function) []Assertion {
	var assertions []Assertion
	add := func(function Function, check string, passed bool) {
		assertions = append(assertions, Assertion{function.Name, check, passed})
	}
	for _, function := range functions {
		if !strings.Contains(function.Name, "forge::research::loops::") || strings.Contains(function.Name, "accessFailed") {
			continue
		}
		// A mutation batch delegates its accesses to the sequential read loop it calls.
		if strings.Contains(function.Name, "mutationBatches") {
			add(function, "calls the sequential read loop", callsMatching(function, "sequentialRead"))
			continue
		}
		switch {
		case strings.Contains(function.Name, "ProductionAccess"):
			add(function, "calls forge_rt_resolve_process_scalar", callsMatching(function, "forge_rt_resolve_process_scalar"))
		case strings.Contains(function.Name, "RegionCache"):
			add(function, "calls the out-of-line miss path", callsMatching(function, "RegionCache") && callsMatching(function, "fill"))
		case strings.Contains(function.Name, "SortedResolver"):
			add(function, "calls the out-of-line sorted resolver", callsMatching(function, "resolveSorted"))
		}
		if strings.Contains(function.Name, "sequentialWrite") {
			add(function, "contains a store", function.Stores > 0)
		} else {
			add(function, "contains a load", function.Loads > 0)
		}
	}
	return assertions
}
