//go:build darwin || linux

package main

import (
	"bytes"
	"debug/macho"
	"fmt"
	"path/filepath"
	"reflect"
	"regexp"
	"strings"
)

type nativeCommandContract struct {
	experiment string
	tool       string
	argv       []string
	inputs     []string
	outputs    []string
}

func nativeCommandContracts(report receipt) map[string]nativeCommandContract {
	contracts := map[string]nativeCommandContract{}
	base := report.Configuration["capture_directory"]
	input := func(name string) string {
		return filepath.Join(base, "inputs", "docs", "research", "compilation-units", name)
	}
	for _, level := range []string{"O0", "O2"} {
		directory := filepath.Join(base, level)
		for _, name := range []string{"support", "unit-a", "unit-b"} {
			fixture := input(name + ".ll")
			fixtureRelative := "inputs/docs/research/compilation-units/" + name + ".ll"
			contracts[level+"-verify-"+name] = nativeCommandContract{
				level + "-positive", "opt", []string{"-passes=verify", "-disable-output", fixture}, []string{fixtureRelative}, nil,
			}
			backend, backendRelative := fixture, fixtureRelative
			if level == "O2" {
				backend = filepath.Join(directory, name+".bc")
				backendRelative = level + "/" + name + ".bc"
				contracts[level+"-opt-"+name] = nativeCommandContract{
					level + "-positive", "opt", []string{"-passes=default<O2>", "-verify-each", fixture, "-o", backend},
					[]string{fixtureRelative}, []string{backendRelative},
				}
			}
			object := filepath.Join(directory, name+".o")
			contracts[level+"-object-"+name] = nativeCommandContract{
				level + "-positive", "llc", []string{"-" + level, "-relocation-model=pic", backend, "-filetype=obj", "-o", object},
				[]string{backendRelative}, []string{level + "/" + name + ".o"},
			}
			if name != "support" {
				contracts[level+"-inspect-"+name] = nativeCommandContract{
					level + "-positive", "llvm-objdump", []string{"--macho", "--disassemble", "--reloc", "--syms", object},
					[]string{level + "/" + name + ".o"}, nil,
				}
			}
		}
		link := []string{"-v", "-fuse-ld=" + report.Tools["linker"].Path, "-arch", "arm64", "-isysroot", report.Configuration["sdk_path"], "-mmacosx-version-min=11.0", "-Wl,-undefined,error"}
		for _, variation := range []string{"link", "missing-unit", "duplicate-support"} {
			names := []string{"support.o", "unit-a.o", "unit-b.o"}
			output, experiment := "probe", level+"-positive"
			var outputs []string
			if variation == "link" {
				outputs = []string{level + "/probe"}
			} else {
				output, experiment = variation, level+"-"+variation
			}
			if variation == "missing-unit" {
				names = names[:2]
			} else if variation == "duplicate-support" {
				names = append(names, "duplicate-support.o")
			}
			arguments := append([]string{}, link...)
			var inputs []string
			for _, name := range names {
				arguments = append(arguments, filepath.Join(directory, name))
				inputs = append(inputs, level+"/"+name)
			}
			arguments = append(arguments, "-o", filepath.Join(directory, output))
			contracts[level+"-"+variation] = nativeCommandContract{experiment, "clang", arguments, inputs, outputs}
		}
		contracts[level+"-execute"] = nativeCommandContract{
			level + "-positive", "", []string{filepath.Join(directory, "probe")}, []string{level + "/probe"}, nil,
		}
		contracts[level+"-inspect-executable"] = nativeCommandContract{
			level + "-positive", "llvm-objdump", []string{"--macho", "--disassemble", "--reloc", "--syms", filepath.Join(directory, "probe")}, []string{level + "/probe"}, nil,
		}
	}
	contracts["incompatible-musttail"] = nativeCommandContract{
		"incompatible-musttail", "opt", []string{"-passes=verify", "-disable-output", input("incompatible-musttail.ll")},
		[]string{"inputs/docs/research/compilation-units/incompatible-musttail.ll"}, nil,
	}
	return contracts
}

func validateCompletedExperiments(directory string, report receipt, rows map[string]command) error {
	if err := validateInspectionInventory(report); err != nil {
		return err
	}
	contracts := nativeCommandContracts(report)
	experiments := map[string]experiment{}
	positions := map[string]int{}
	for index, row := range report.Commands {
		positions[row.Label] = index
	}
	for _, item := range report.Experiments {
		experiments[item.ID] = item
	}
	for label, row := range rows {
		contract, exists := contracts[label]
		if !exists {
			if err := validatePreconditionCommand(report, row); err != nil {
				return err
			}
			continue
		}
		if err := validateNativeCommand(report, row, contract); err != nil {
			return err
		}
		if strings.HasSuffix(label, "-missing-unit") || strings.HasSuffix(label, "-duplicate-support") || label == "incompatible-musttail" {
			positives := []string{"O0-execute"}
			if strings.HasPrefix(label, "O2-") {
				positives = []string{"O2-execute"}
			} else if label == "incompatible-musttail" {
				positives = []string{"O0-execute", "O2-execute"}
			}
			for _, positive := range positives {
				position, exists := positions[positive]
				if !exists || position >= positions[label] || !rows[positive].Passed {
					return fmt.Errorf("negative command %s preceded its successful positive control", label)
				}
			}
		}
		if row.Passed && (strings.HasSuffix(label, "-link") || strings.HasSuffix(label, "-missing-unit") || strings.HasSuffix(label, "-duplicate-support")) {
			raw, err := readRetained(directory, row.Stderr)
			if err != nil {
				return err
			}
			if err := validateLinkInvocation(report, row, string(raw)); err != nil {
				return err
			}
		}
	}
	if err := validateCommandOrder(report.Commands); err != nil {
		return err
	}
	for label, contract := range contracts {
		if experiments[contract.experiment].Status != "passed" {
			continue
		}
		row, exists := rows[label]
		if !exists || !row.Passed || row.State != "passed" {
			return fmt.Errorf("completed experiment %s omits required successful command %s", contract.experiment, label)
		}
	}
	for _, level := range []string{"O0", "O2"} {
		if experiments[level+"-positive"].Status != "passed" {
			continue
		}
		if err := validatePositiveArtifacts(directory, report, rows, level); err != nil {
			return err
		}
	}
	if experiments["preconditions"].Status == "passed" {
		return validateNativeEnvironment(directory, report, rows)
	}
	return nil
}

// The pinned producer executes a bounded, fail-fast sequence. Retained command
// order must be a prefix of that sequence, so observations from a later stage
// cannot be moved earlier to qualify prerequisites that had not yet completed.
func validateCommandOrder(commands []command) error {
	order := []string{"repository-revision", "tool-xcrun", "find-clang", "tool-clang", "find-linker", "tool-linker", "tool-xcodebuild",
		"sdk-path", "sdk-version", "sdk-build-version", "tool-opt", "tool-llc", "tool-llvm-objdump"}
	for _, level := range []string{"O0", "O2"} {
		for _, unit := range []string{"support", "unit-a", "unit-b"} {
			order = append(order, level+"-verify-"+unit)
			if level == "O2" {
				order = append(order, level+"-opt-"+unit)
			}
			order = append(order, level+"-object-"+unit)
			if unit != "support" {
				order = append(order, level+"-inspect-"+unit)
			}
		}
		for _, phase := range []string{"link", "inspect-executable", "execute", "missing-unit", "duplicate-support"} {
			order = append(order, level+"-"+phase)
		}
	}
	order = append(order, "incompatible-musttail")
	if len(commands) > len(order) {
		return fmt.Errorf("unexpected extra native command records")
	}
	for index, row := range commands {
		if row.Label != order[index] {
			return fmt.Errorf("command order violates required phase dependencies: entry %d is %s, require %s", index, row.Label, order[index])
		}
	}
	return nil
}

func validateInspectionInventory(report receipt) error {
	objects := map[string]bool{}
	for _, row := range report.ObjectInspections {
		key := row.Optimization + "/" + row.Unit
		if objects[key] || (row.Optimization != "O0" && row.Optimization != "O2") || (row.Unit != "unit-a" && row.Unit != "unit-b") ||
			row.Object.Path != key+".o" || row.Command != row.Optimization+"-inspect-"+row.Unit || row.Passed && row.Error != "" {
			return fmt.Errorf("duplicate, misattributed or contradictory object inspection %s", key)
		}
		objects[key] = true
	}
	executables := map[string]bool{}
	for _, row := range report.ExecutableInspections {
		if executables[row.Optimization] || (row.Optimization != "O0" && row.Optimization != "O2") ||
			row.Executable.Path != row.Optimization+"/probe" || row.Command != row.Optimization+"-inspect-executable" || row.Passed && row.Error != "" {
			return fmt.Errorf("duplicate, misattributed or contradictory executable inspection %s", row.Optimization)
		}
		executables[row.Optimization] = true
	}
	if report.Status == "passed" && (len(objects) != 4 || len(executables) != 2) {
		return fmt.Errorf("native success omits required object or final-image inspections")
	}
	return nil
}

func validatePreconditionCommand(report receipt, row command) error {
	contracts := map[string]nativeCommandContract{
		"repository-revision": {argv: []string{"git", "rev-parse", "HEAD"}},
	}
	for _, name := range []string{"xcrun", "xcodebuild", "clang", "linker", "opt", "llc", "llvm-objdump"} {
		argument := "--version"
		if name == "xcodebuild" {
			argument = "-version"
		} else if name == "linker" {
			argument = "-version_details"
		}
		contracts["tool-"+name] = nativeCommandContract{tool: name, argv: []string{report.Tools[name].Path, argument}}
	}
	for name, selected := range map[string]string{"clang": "clang++", "linker": "ld"} {
		contracts["find-"+name] = nativeCommandContract{tool: "xcrun", argv: []string{report.Tools["xcrun"].Path, "--sdk", report.Configuration["sdk_selector"], "--find", selected}}
	}
	for _, selector := range []string{"path", "version", "build-version"} {
		contracts["sdk-"+selector] = nativeCommandContract{tool: "xcrun", argv: []string{report.Tools["xcrun"].Path, "--sdk", report.Configuration["sdk_selector"], "--show-sdk-" + selector}}
	}
	contract, exists := contracts[row.Label]
	if !exists || row.Experiment != "preconditions" || !reflect.DeepEqual(row.Argv, contract.argv) || row.Directory != report.Configuration["repository_root"] {
		return fmt.Errorf("command %s is outside the reviewed precondition/ownership contract", row.Label)
	}
	if len(row.Inputs) != 0 || len(row.Outputs) != 0 {
		return fmt.Errorf("precondition command %s has unexpected artifact operands", row.Label)
	}
	if row.Passed && contract.tool != "" {
		tool := report.Tools[contract.tool]
		if row.Executable.Path != tool.Path || row.Executable.SHA256 != tool.SHA256 || row.Executable.Size != tool.Size {
			return fmt.Errorf("precondition %s used a different selected executable", row.Label)
		}
	}
	return nil
}

func artifactPaths(items []artifact) []string {
	var paths []string
	for _, item := range items {
		paths = append(paths, item.Path)
	}
	return paths
}

func validateNativeCommand(report receipt, row command, contract nativeCommandContract) error {
	if row.Experiment != contract.experiment {
		return fmt.Errorf("command %s is attributed to a different experiment", row.Label)
	}
	wanted := contract.argv
	if contract.tool != "" {
		tool, exists := report.Tools[contract.tool]
		unstartedFailure := row.ReturnCode == nil && row.Cleanup.Presence == "not-started" && !row.Passed && row.ValidationError != ""
		if !exists || tool.Path == "" || !unstartedFailure && (row.Executable.Path != tool.Path || row.Executable.SHA256 != tool.SHA256 || row.Executable.Size != tool.Size) {
			return fmt.Errorf("command %s did not use its identified %s executable", row.Label, contract.tool)
		}
		wanted = append([]string{tool.Path}, wanted...)
	}
	if !reflect.DeepEqual(row.Argv, wanted) {
		return fmt.Errorf("command %s arguments differ from the reviewed mechanism experiment", row.Label)
	}
	if row.Directory != report.Configuration["repository_root"] {
		return fmt.Errorf("command %s working directory differs from its producer", row.Label)
	}
	if row.Passed && (!reflect.DeepEqual(artifactPaths(row.Inputs), contract.inputs) || !reflect.DeepEqual(artifactPaths(row.Outputs), contract.outputs)) {
		return fmt.Errorf("command %s artifact inventory differs from its actual required operands", row.Label)
	}
	if row.Passed && contract.tool == "" {
		if len(row.Inputs) != 1 || row.Executable.Path != row.Argv[0] || row.Executable.SHA256 != row.Inputs[0].SHA256 || row.Executable.Size != row.Inputs[0].Size {
			return fmt.Errorf("executed artifact differs from the positive link product")
		}
	}
	return nil
}

func validatePositiveArtifacts(directory string, report receipt, rows map[string]command, level string) error {
	link := rows[level+"-link"]
	if len(link.Inputs) != 3 || len(link.Outputs) != 1 {
		return fmt.Errorf("%s positive link does not consume three independent objects", level)
	}
	for index, name := range []string{"support", "unit-a", "unit-b"} {
		producer := rows[level+"-object-"+name]
		if len(producer.Outputs) != 1 || producer.Outputs[0] != link.Inputs[index] {
			return fmt.Errorf("%s linked object %s differs from independently generated product", level, name)
		}
		raw, err := readRetained(directory, producer.Outputs[0])
		if err != nil {
			return err
		}
		if _, err := inspectionImage(raw, macho.TypeObj); err != nil {
			return err
		}
		symbols, err := inspectFixtureSymbols(raw, name)
		if err != nil {
			return err
		}
		if name == "support" {
			continue
		}
		var observation *tailInspection
		for index := range report.ObjectInspections {
			candidate := &report.ObjectInspections[index]
			if candidate.Optimization == level && candidate.Unit == name {
				if observation != nil {
					return fmt.Errorf("duplicate %s %s object inspection", level, name)
				}
				observation = candidate
			}
		}
		if observation == nil || !observation.Passed || observation.Error != "" || observation.Object != producer.Outputs[0] || observation.Command != level+"-inspect-"+name {
			return fmt.Errorf("%s %s tail observation is absent or not bound to the linked object", level, name)
		}
		own, other := "a", "b"
		if name == "unit-b" {
			own, other = "b", "a"
		}
		actual, err := inspectTailObject(raw, "_build1_tail_"+own, "_build1_tail_"+other)
		if err != nil || actual != observation.Transfer {
			return fmt.Errorf("%s %s retained tail-transfer claim contradicts its actual instructions/relocations: %v", level, name, err)
		}
		if !reflect.DeepEqual(symbols, observation.Symbols) {
			return fmt.Errorf("%s %s symbol observation contradicts the linked object", level, name)
		}
		inspection := rows[observation.Command]
		if len(inspection.Inputs) != 1 || inspection.Inputs[0] != observation.Object {
			return fmt.Errorf("%s %s inspection command consumed a different object", level, name)
		}
		text, err := readRetained(directory, inspection.Stdout)
		if err != nil || len(text) == 0 {
			return fmt.Errorf("%s %s has no raw object disassembly: %v", level, name, err)
		}
		if err := validateObjectDump(string(text), actual); err != nil {
			return fmt.Errorf("%s %s raw object inspection: %w", level, name, err)
		}
	}
	execution := rows[level+"-execute"]
	if len(execution.Inputs) != 1 || execution.Inputs[0] != link.Outputs[0] {
		return fmt.Errorf("%s executed product differs from positive link output", level)
	}
	executable, err := readRetained(directory, link.Outputs[0])
	if err != nil {
		return err
	}
	if _, err := inspectionImage(executable, macho.TypeExec); err != nil {
		return err
	}
	var linked *linkedTailInspection
	for index := range report.ExecutableInspections {
		candidate := &report.ExecutableInspections[index]
		if candidate.Optimization == level {
			if linked != nil {
				return fmt.Errorf("duplicate %s executable inspection", level)
			}
			linked = candidate
		}
	}
	if linked == nil || !linked.Passed || linked.Error != "" || linked.Executable != link.Outputs[0] || linked.Command != level+"-inspect-executable" || len(linked.Transfers) != 2 {
		return fmt.Errorf("%s executable inspection is not bound to the executed artifact", level)
	}
	linkedCommand := rows[linked.Command]
	if len(linkedCommand.Inputs) != 1 || linkedCommand.Inputs[0] != linked.Executable {
		return fmt.Errorf("%s executable inspection consumed different bytes", level)
	}
	dump, err := readRetained(directory, linkedCommand.Stdout)
	if err != nil {
		return err
	}
	for index, pair := range [][2]string{{"_build1_tail_a", "_build1_tail_b"}, {"_build1_tail_b", "_build1_tail_a"}} {
		transfer, err := inspectLinkedTail(executable, pair[0], pair[1])
		if err != nil || transfer != linked.Transfers[index] || !bytes.Contains(dump, []byte(pair[0]+":")) {
			return fmt.Errorf("%s linked executable transfer contradicts artifact/disassembly: %v", level, err)
		}
		if err := validateDisassembledBranch(string(dump), transfer.Function, transfer.BranchAddress, transfer.Instruction); err != nil {
			return fmt.Errorf("%s raw linked disassembly contradicts its actual transfer: %w", level, err)
		}
	}
	stdout, err := readRetained(directory, execution.Stdout)
	if err != nil {
		return err
	}
	stderr, err := readRetained(directory, execution.Stderr)
	if err != nil || len(stdout) != 0 || len(stderr) != 0 || execution.ReturnCode == nil || *execution.ReturnCode != 0 {
		return fmt.Errorf("%s fixture exit-bit observations or quiet execution do not match: %v", level, err)
	}
	return nil
}

func validateNativeEnvironment(directory string, report receipt, rows map[string]command) error {
	if report.Host["system"] != "darwin" || report.Host["machine"] != "arm64" || report.Host["go"] != goVersion {
		return fmt.Errorf("required pinned native Darwin ARM64 environment was not observed")
	}
	expected := map[string]string{
		"llvm_version": llvmVersion, "go_version": goVersion, "target": "arm64-apple-macosx11.0.0",
		"data_layout": "e-m:o-i64:64-i128:128-n32:64-S128", "relocation_model": "pic", "optimizations": "O0,O2",
	}
	for key, value := range expected {
		if report.Configuration[key] != value {
			return fmt.Errorf("unqualified environment configuration %s=%q", key, report.Configuration[key])
		}
	}
	if report.Provenance == nil {
		return fmt.Errorf("completed native preconditions omit build provenance")
	}
	if report.Provenance.BuildSettings["GOOS"] != "darwin" || report.Provenance.BuildSettings["GOARCH"] != "arm64" {
		return fmt.Errorf("runner binary was not built for the required native host")
	}
	orchestrator, exists := report.Tools["orchestrator"]
	if !exists || orchestrator.SHA256 != report.Provenance.Executable.SHA256 || orchestrator.Size != report.Provenance.Executable.Size || orchestrator.Version != goVersion {
		return fmt.Errorf("executed orchestrator differs from retained build product")
	}
	revision, exists := rows["repository-revision"]
	if !exists || !revision.Passed || revision.Experiment != "preconditions" || !reflect.DeepEqual(revision.Argv, []string{"git", "rev-parse", "HEAD"}) {
		return fmt.Errorf("repository revision has no completed precondition observation")
	}
	revisionText, err := readRetained(directory, revision.Stdout)
	if err != nil || strings.TrimSpace(string(revisionText)) != report.Provenance.Revision {
		return fmt.Errorf("executing repository revision differs from built producer: %v", err)
	}
	for _, name := range []string{"xcrun", "xcodebuild", "clang", "linker", "opt", "llc", "llvm-objdump"} {
		tool, exists := report.Tools[name]
		row, ran := rows["tool-"+name]
		if !exists || !ran || !row.Passed || row.Experiment != "preconditions" || !filepath.IsAbs(tool.Path) || tool.Size <= 0 || !regexp.MustCompile(`^[0-9a-f]{64}$`).MatchString(tool.SHA256) {
			return fmt.Errorf("native tool %s has no completed, identified version observation", name)
		}
		if row.Executable.Path != tool.Path || row.Executable.SHA256 != tool.SHA256 || row.Executable.Size != tool.Size {
			return fmt.Errorf("native tool %s identity differs from actual version command", name)
		}
		versionArgument := "--version"
		if name == "xcodebuild" {
			versionArgument = "-version"
		} else if name == "linker" {
			versionArgument = "-version_details"
		}
		if !reflect.DeepEqual(row.Argv, []string{tool.Path, versionArgument}) || len(row.Inputs) != 0 || len(row.Outputs) != 0 {
			return fmt.Errorf("native tool %s has a different version observation command", name)
		}
		raw, err := readRetained(directory, row.Stdout)
		if err != nil || strings.TrimSpace(string(raw)) == "" || strings.TrimSpace(string(raw)) != tool.Version {
			return fmt.Errorf("native tool %s version differs from raw observation: %v", name, err)
		}
		if name == "opt" || name == "llc" || name == "llvm-objdump" {
			if !regexp.MustCompile(`LLVM version ` + regexp.QuoteMeta(llvmVersion) + `(\s|$)`).Match(raw) {
				return fmt.Errorf("unqualified %s toolchain version", name)
			}
		}
	}
	for _, selector := range []string{"path", "version", "build-version"} {
		row, exists := rows["sdk-"+selector]
		if !exists || !row.Passed || row.Experiment != "preconditions" {
			return fmt.Errorf("native SDK %s observation is missing", selector)
		}
		if !reflect.DeepEqual(row.Argv, []string{report.Tools["xcrun"].Path, "--sdk", report.Configuration["sdk_selector"], "--show-sdk-" + selector}) ||
			row.Executable.Path != report.Tools["xcrun"].Path || row.Executable.SHA256 != report.Tools["xcrun"].SHA256 || row.Executable.Size != report.Tools["xcrun"].Size {
			return fmt.Errorf("native SDK %s was observed using a different selection command", selector)
		}
		raw, err := readRetained(directory, row.Stdout)
		if err != nil || strings.TrimSpace(string(raw)) == "" {
			return fmt.Errorf("native SDK %s observation is empty: %v", selector, err)
		}
		if strings.TrimSpace(string(raw)) != report.Configuration["sdk_"+selector] {
			return fmt.Errorf("selected SDK %s differs from native observation", selector)
		}
	}
	for name, selected := range map[string]string{"clang": "clang++", "linker": "ld"} {
		row, exists := rows["find-"+name]
		if !exists || !row.Passed || row.Experiment != "preconditions" || !reflect.DeepEqual(row.Argv, []string{report.Tools["xcrun"].Path, "--sdk", report.Configuration["sdk_selector"], "--find", selected}) {
			return fmt.Errorf("native %s discovery command is missing or inconsistent", name)
		}
		if row.Executable.Path != report.Tools["xcrun"].Path || row.Executable.SHA256 != report.Tools["xcrun"].SHA256 || row.Executable.Size != report.Tools["xcrun"].Size {
			return fmt.Errorf("native %s discovery used a different xcrun", name)
		}
		raw, err := readRetained(directory, row.Stdout)
		if err != nil || strings.TrimSpace(string(raw)) == "" || strings.TrimSpace(string(raw)) != report.Tools[name].SelectionPath {
			return fmt.Errorf("native %s discovery path differs from selected producer: %v", name, err)
		}
	}
	return nil
}

// clang -v prints a quoted invocation, not JSON or a shell program. Decode only
// words, quotes and escapes; never evaluate substitutions or execute the text.
func quotedInvocation(line string) ([]string, error) {
	var words []string
	var word strings.Builder
	quote := rune(0)
	escape, started := false, false
	for _, char := range line {
		if escape {
			word.WriteRune(char)
			escape, started = false, true
			continue
		}
		if char == '\\' && quote != '\'' {
			escape, started = true, true
			continue
		}
		if quote != 0 {
			if char == quote {
				quote = 0
			} else {
				word.WriteRune(char)
			}
			continue
		}
		if char == '\'' || char == '"' {
			quote, started = char, true
			continue
		}
		if char == ' ' || char == '\t' || char == '\r' {
			if started {
				words = append(words, word.String())
				word.Reset()
				started = false
			}
			continue
		}
		word.WriteRune(char)
		started = true
	}
	if quote != 0 || escape {
		return nil, fmt.Errorf("unterminated quoted native tool invocation")
	}
	if started {
		words = append(words, word.String())
	}
	return words, nil
}

func uniqueArgument(arguments []string, name string) (string, error) {
	value, count := "", 0
	for index, arg := range arguments {
		if arg == name {
			if index+1 >= len(arguments) {
				return "", fmt.Errorf("missing value for %s", name)
			}
			value, count = arguments[index+1], count+1
		}
	}
	if count != 1 {
		return "", fmt.Errorf("require exactly one %s argument, observed %d", name, count)
	}
	return value, nil
}

func validateLinkInvocation(report receipt, row command, stderr string) error {
	linker := report.Tools["linker"].Path
	if linker == "" || report.Configuration["sdk_path"] == "" {
		return fmt.Errorf("actual linker or SDK identity is absent")
	}
	var invocation []string
	for _, line := range strings.Split(stderr, "\n") {
		// Driver diagnostics can contain apostrophes and other prose that is
		// not an invocation; only inspect indented, quoted executable lines.
		trimmed := strings.TrimSpace(line)
		if !strings.HasPrefix(trimmed, `"`) {
			continue
		}
		words, err := quotedInvocation(trimmed)
		if err != nil {
			return err
		}
		if len(words) == 0 || words[0] != linker {
			continue
		}
		if invocation != nil {
			return fmt.Errorf("multiple native linker invocations were observed")
		}
		invocation = words
	}
	if invocation == nil {
		return fmt.Errorf("%s raw driver output does not establish the selected actual linker", row.Label)
	}
	for name, expected := range map[string]string{"-arch": "arm64", "-syslibroot": report.Configuration["sdk_path"], "-undefined": "error"} {
		actual, err := uniqueArgument(invocation, name)
		if err != nil || actual != expected {
			return fmt.Errorf("actual linker %s does not match selected experiment: %v", name, err)
		}
	}
	wantOutput, err := uniqueArgument(row.Argv, "-o")
	if err != nil {
		return err
	}
	output, err := uniqueArgument(invocation, "-o")
	if err != nil || output != wantOutput {
		return fmt.Errorf("actual linker output differs from driver output: %v", err)
	}
	var actualInputs, expectedInputs []string
	for _, arg := range invocation[1:] {
		if strings.HasSuffix(arg, ".o") {
			actualInputs = append(actualInputs, arg)
		}
	}
	for _, arg := range row.Argv[1:] {
		if strings.HasSuffix(arg, ".o") {
			expectedInputs = append(expectedInputs, arg)
		}
	}
	if len(actualInputs) == 0 || !reflect.DeepEqual(actualInputs, expectedInputs) {
		return fmt.Errorf("actual linker object inventory differs from driver operands")
	}
	if err := validateLinkerOperands(report, invocation, expectedInputs); err != nil {
		return err
	}
	minimum := ""
	platforms := 0
	for index, arg := range invocation {
		if arg == "-platform_version" {
			if index+3 >= len(invocation) || invocation[index+1] != "macos" {
				return fmt.Errorf("actual linker platform contract is malformed")
			}
			platforms++
			minimum = invocation[index+2]
			if normalizedVersion(invocation[index+3]) == "" || normalizedVersion(invocation[index+3]) != normalizedVersion(report.Configuration["sdk_version"]) {
				return fmt.Errorf("actual linker SDK version differs from selected SDK observation")
			}
		} else if arg == "-macosx_version_min" {
			if index+1 >= len(invocation) {
				return fmt.Errorf("actual linker deployment contract is malformed")
			}
			platforms++
			minimum = invocation[index+1]
		}
	}
	if platforms != 1 || (minimum != "11.0" && minimum != "11.0.0") {
		return fmt.Errorf("actual linker deployment target differs from macOS 11.0")
	}
	return nil
}

func normalizedVersion(value string) string {
	if !regexp.MustCompile(`^[0-9]+(\.[0-9]+)*$`).MatchString(value) {
		return ""
	}
	parts := strings.Split(value, ".")
	for len(parts) > 1 && parts[len(parts)-1] == "0" {
		parts = parts[:len(parts)-1]
	}
	return strings.Join(parts, ".")
}

func validateLinkerOperands(report receipt, arguments, expectedObjects []string) error {
	objects := map[string]bool{}
	for _, object := range expectedObjects {
		objects[object] = true
	}
	plainFlags := map[string]bool{
		"-demangle": true, "-no_deduplicate": true, "-dynamic": true,
		"-pie": true, "-no_pie": true, "-adhoc_codesign": true,
		"-no_warn_duplicate_libraries": true, "-headerpad_max_install_names": true,
	}
	valueFlags := map[string]bool{"-arch": true, "-o": true, "-syslibroot": true, "-undefined": true, "-macosx_version_min": true}
	for index := 1; index < len(arguments); index++ {
		arg := arguments[index]
		if objects[arg] || plainFlags[arg] || arg == "-lSystem" || arg == "-lc++" || arg == "-lc++abi" {
			continue
		}
		if valueFlags[arg] {
			if index+1 >= len(arguments) {
				return fmt.Errorf("truncated actual linker option %s", arg)
			}
			index++
			continue
		}
		if arg == "-platform_version" {
			if index+3 >= len(arguments) {
				return fmt.Errorf("truncated actual linker platform selection")
			}
			index += 3
			continue
		}
		if arg == "-lto_library" || arg == "-L" || arg == "-F" {
			if index+1 >= len(arguments) || !selectedSystemPath(report, arguments[index+1]) {
				return fmt.Errorf("actual linker %s dependency is outside the selected SDK/toolchain", arg)
			}
			index++
			continue
		}
		if (strings.HasPrefix(arg, "-L") || strings.HasPrefix(arg, "-F")) && len(arg) > 2 && selectedSystemPath(report, arg[2:]) {
			continue
		}
		return fmt.Errorf("unreviewed actual linker operand %q; indirect files, extra archives/bitcode and positional inputs cannot qualify", arg)
	}
	return nil
}

func selectedSystemPath(report receipt, path string) bool {
	if !filepath.IsAbs(path) || filepath.Clean(path) != path {
		return false
	}
	roots := []string{report.Configuration["sdk_path"]}
	for _, name := range []string{"clang", "linker"} {
		if selected := report.Tools[name].Path; selected != "" {
			roots = append(roots, filepath.Dir(filepath.Dir(selected)))
		}
	}
	for _, root := range roots {
		if root == "" || root == "/" {
			continue
		}
		relative, err := filepath.Rel(root, path)
		if err == nil && relative != ".." && !strings.HasPrefix(relative, ".."+string(filepath.Separator)) {
			return true
		}
	}
	return false
}
