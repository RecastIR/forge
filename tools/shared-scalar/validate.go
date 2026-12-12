package main

import (
	"debug/elf"
	"debug/macho"
	"fmt"
	"os"
	"path/filepath"
	"reflect"
	"regexp"
	"strings"
	"time"
)

var sha256Pattern = regexp.MustCompile(`^[0-9a-f]{64}$`)
var revisionPattern = regexp.MustCompile(`^[0-9a-f]{40}$`)
var versionLine = regexp.MustCompile(`(?m)^[ \t]*(clang|LLVM) version ([^ \t\r\n]+)(?:[ \t][^\r\n]*)?$`)

func validate(root, output string) (validation, error) {
	var e evidence
	data, err := os.ReadFile(filepath.Join(output, "evidence.json"))
	if err != nil {
		return validation{}, err
	}
	if err = strictJSON(data, &e); err != nil {
		return validation{}, fmt.Errorf("malformed evidence: %w", err)
	}
	if e.Schema != schema || e.Result != "CAPTURED" || e.Failure != "" || !revisionPattern.MatchString(e.Revision) ||
		e.Iterations < 1 || e.Iterations > 100000 || e.TimeoutSecs < 1 || e.TimeoutSecs > 60 ||
		!filepath.IsAbs(e.Root) || !filepath.IsAbs(e.Output) || !strings.HasPrefix(e.GoVersion, "go") {
		return validation{}, fmt.Errorf("failed, incomplete or incompatible capture metadata")
	}
	if _, err := time.Parse(time.RFC3339, e.CreatedUTC); err != nil {
		return validation{}, fmt.Errorf("invalid capture time: %w", err)
	}
	if e.GOOS != "linux" && e.GOOS != "darwin" || e.GOARCH != "amd64" && e.GOARCH != "arm64" {
		return validation{}, fmt.Errorf("unsupported experimental host profile")
	}
	if err := validateFiles(root, output, e); err != nil {
		return validation{}, err
	}
	commands, err := validateCommands(output, e)
	if err != nil {
		return validation{}, err
	}
	if err := validateToolVersions(e, output); err != nil {
		return validation{}, err
	}
	if err := validateIdentity(output, e, commands); err != nil {
		return validation{}, err
	}
	var records int
	for _, config := range []string{"O0", "O2"} {
		data, err := os.ReadFile(filepath.Join(output, commands[config+"-execute"].Stdout))
		if err != nil {
			return validation{}, err
		}
		count, err := validateObservations(data, e.Iterations)
		if err != nil {
			return validation{}, fmt.Errorf("%s native results: %w", config, err)
		}
		records += count
		if err := validateHelperIR(filepath.Join(output, config, "native/helpers.ll")); err != nil {
			return validation{}, fmt.Errorf("%s helper lowering: %w", config, err)
		}
		if err := validateObjectTargets(output, config, e); err != nil {
			return validation{}, err
		}
	}
	result := validation{Evidence: "ACCEPTED", Native: "BLOCKED", Architecture: "CONDITIONAL",
		Reason: "native macOS ARM64 execution unavailable; these are supplemental host observations and cross-target lowering only", Records: records}
	if e.GOOS == "darwin" && e.GOARCH == "arm64" {
		result.Native = "COMPLETE"
		result.Reason = "bounded native evidence complete; architectural review and all admission restrictions remain required"
	}
	return result, nil
}

func validateObjectTargets(output, config string, e evidence) error {
	for _, input := range []string{"optimization", "atomic-access"} {
		path := filepath.Join(output, config, "arm64", input+".o")
		object, err := macho.Open(path)
		if err != nil {
			return fmt.Errorf("invalid ARM64 Mach-O object %s: %w", path, err)
		}
		valid := object.Cpu == macho.CpuArm64 && object.Type == macho.TypeObj
		object.Close()
		if !valid {
			return fmt.Errorf("cross-target object is not ARM64 Mach-O: %s", path)
		}
	}
	binary := filepath.Join(output, config, "native/experiment")
	if e.GOOS == "darwin" {
		file, err := macho.Open(binary)
		if err != nil {
			return err
		}
		defer file.Close()
		if file.Cpu != macho.CpuArm64 || file.Type != macho.TypeExec {
			return fmt.Errorf("native executable is not ARM64 Mach-O")
		}
		return nil
	}
	file, err := elf.Open(binary)
	if err != nil {
		return err
	}
	defer file.Close()
	machine := elf.EM_X86_64
	if e.GOARCH == "arm64" {
		machine = elf.EM_AARCH64
	}
	if file.Class != elf.ELFCLASS64 || file.Machine != machine || file.Type != elf.ET_EXEC && file.Type != elf.ET_DYN {
		return fmt.Errorf("native executable ELF architecture/type does not match captured host")
	}
	return nil
}

func validateFiles(root, output string, e evidence) error {
	current, err := sourceInventory(root)
	if err != nil {
		return err
	}
	if !reflect.DeepEqual(e.Sources, current) {
		return fmt.Errorf("source inventory/digests differ from current experiment; historical evidence is inapplicable")
	}
	for _, item := range e.Sources {
		snapshot, err := recordFile(output, "sources/"+item.Path)
		if err != nil || snapshot.SHA256 != item.SHA256 || snapshot.Bytes != item.Bytes {
			return fmt.Errorf("missing or incompatible source snapshot %s", item.Path)
		}
	}
	actual, err := inventory(output, func(path string) bool { return path != "evidence.json" })
	if err != nil {
		return err
	}
	if !reflect.DeepEqual(e.Artifacts, actual) {
		return fmt.Errorf("artifact inventory/digests differ; missing, changed, duplicate or unexpected artifacts")
	}
	return nil
}

func validateCommands(output string, e evidence) (map[string]commandRecord, error) {
	commands := map[string]commandRecord{}
	for _, command := range e.Commands {
		if command.ID == "" || commands[command.ID].ID != "" || command.Status != "PASSED" || command.ExitCode == nil ||
			*command.ExitCode != 0 || len(command.Argv) == 0 || command.Stdout != "logs/"+command.ID+".stdout" ||
			command.Stderr != "logs/"+command.ID+".stderr" {
			return nil, fmt.Errorf("missing, duplicate, failed or malformed command %s", command.ID)
		}
		for _, path := range []string{command.Stdout, command.Stderr} {
			if _, err := recordFile(output, path); err != nil {
				return nil, err
			}
		}
		commands[command.ID] = command
	}
	plan, err := experimentPlan(e, output)
	if err != nil {
		return nil, err
	}
	expected := map[string]bool{}
	for _, item := range plan {
		command, ok := commands[item.id]
		if !ok || !reflect.DeepEqual(command.Argv, item.argv) || command.Directory != e.Output {
			return nil, fmt.Errorf("missing or incompatible experimental command %s", item.id)
		}
		expected[item.id] = true
		for _, argument := range item.argv {
			prefix := filepath.Join(e.Output, "sources") + string(filepath.Separator)
			if strings.HasPrefix(argument, prefix) {
				input := "sources/" + filepath.ToSlash(strings.TrimPrefix(argument, prefix))
				file, err := recordFile(output, input)
				if err != nil || file.Bytes == 0 {
					return nil, fmt.Errorf("missing or empty planned source input %s", input)
				}
			}
		}
		for _, path := range item.outputs {
			file, err := recordFile(output, path)
			if err != nil || file.Bytes == 0 {
				return nil, fmt.Errorf("missing or empty experimental output %s", path)
			}
		}
		if strings.HasSuffix(item.id, "disassembly") {
			file, err := recordFile(output, command.Stdout)
			if err != nil || file.Bytes == 0 {
				return nil, fmt.Errorf("empty disassembly %s", item.id)
			}
		}
	}
	for _, id := range identityCommandIDs(e) {
		if commands[id].ID == "" {
			return nil, fmt.Errorf("missing identity command %s", id)
		}
		expected[id] = true
	}
	if len(expected) != len(commands) {
		return nil, fmt.Errorf("unexpected command inventory")
	}
	ordered := identityPrefix(e)
	for _, item := range plan {
		ordered = append(ordered, item.id)
	}
	ordered = append(ordered, "revision-after")
	if len(ordered) != len(e.Commands) {
		return nil, fmt.Errorf("incomplete capture sequence")
	}
	for i, id := range ordered {
		if e.Commands[i].ID != id {
			return nil, fmt.Errorf("capture command %d must be %s; stale or reordered receipts", i, id)
		}
	}
	return commands, nil
}

func identityCommandIDs(e evidence) []string {
	return append(identityPrefix(e), "revision-after")
}

func identityPrefix(e evidence) []string {
	ids := []string{"revision", "tree-status", "host", "identity-clang++", "identity-opt", "identity-llc", "identity-llvm-objdump", "native-target"}
	if e.GOOS == "darwin" {
		ids = append(ids, "link-driver-path", "sdk-version", "sdk-path", "os-version", "apple-cxx-header-search")
	}
	return append(ids, "identity-link-driver", "linker-path", "identity-linker")
}

func validateToolVersions(e evidence, output string) error {
	names := map[string]bool{}
	for _, tool := range e.Tools {
		if names[tool.Name] || !filepath.IsAbs(tool.Path) || !sha256Pattern.MatchString(tool.SHA256) || tool.Version != "identity-"+tool.Name {
			return fmt.Errorf("missing, duplicate or invalid tool identity %s", tool.Name)
		}
		names[tool.Name] = true
		data, err := os.ReadFile(filepath.Join(output, "logs/"+tool.Version+".stdout"))
		if err != nil {
			return err
		}
		stderr, err := os.ReadFile(filepath.Join(output, "logs/"+tool.Version+".stderr"))
		if err != nil {
			return err
		}
		banner := strings.TrimSpace(string(data) + string(stderr))
		if banner == "" {
			return fmt.Errorf("empty tool version %s", tool.Name)
		}
		if tool.Name != "linker" && tool.Name != "link-driver" {
			family := "LLVM"
			if tool.Name == "clang++" {
				family = "clang"
			}
			versions := versionLine.FindAllStringSubmatch(banner, -1)
			if len(versions) != 1 || versions[0][1] != family || versions[0][2] != llvmVersion {
				return fmt.Errorf("%s must report exactly one stable %s version %s identity", tool.Name, family, llvmVersion)
			}
		}
	}
	if !reflect.DeepEqual(sortedKeys(names), []string{"clang++", "link-driver", "linker", "llc", "llvm-objdump", "opt"}) {
		return fmt.Errorf("incomplete tool inventory")
	}
	return nil
}

func validateIdentity(output string, e evidence, commands map[string]commandRecord) error {
	read := func(id string) string {
		data, _ := os.ReadFile(filepath.Join(output, "logs/"+id+".stdout"))
		return strings.TrimSpace(string(data))
	}
	if read("revision") != e.Revision || read("revision-after") != e.Revision || read("tree-status") != e.TreeStatus {
		return fmt.Errorf("revision/tree metadata does not match raw identity output")
	}
	toolPaths := map[string]string{}
	for _, tool := range e.Tools {
		toolPaths[tool.Name] = tool.Path
	}
	expected := map[string][]string{
		"revision": {"git", "rev-parse", "HEAD"}, "revision-after": {"git", "rev-parse", "HEAD"},
		"tree-status": {"git", "status", "--porcelain=v1"}, "host": {"uname", "-srm"},
		"native-target": {toolPaths["clang++"], "-dumpmachine"},
		"linker-path":   {toolPaths["link-driver"], "-print-prog-name=ld"},
	}
	if e.GOOS == "darwin" {
		expected["link-driver-path"] = []string{"xcrun", "--find", "clang++"}
		expected["sdk-version"] = []string{"xcrun", "--sdk", "macosx", "--show-sdk-version"}
		expected["sdk-path"] = []string{"xcrun", "--sdk", "macosx", "--show-sdk-path"}
		expected["os-version"] = []string{"sw_vers"}
		expected["apple-cxx-header-search"] = appleHeaderSearch(toolPaths["link-driver"], read("sdk-path"), e.NativeTarget)
		if read("link-driver-path") != toolPaths["link-driver"] {
			return fmt.Errorf("selected native link driver identity mismatch")
		}
	}
	for id, argv := range expected {
		if !reflect.DeepEqual(commands[id].Argv, argv) || commands[id].Directory != e.Root {
			return fmt.Errorf("incompatible identity command %s", id)
		}
	}
	uname := strings.Fields(read("host"))
	machine, system := "x86_64", "Linux"
	if e.GOARCH == "arm64" {
		machine = "aarch64"
	}
	if e.GOOS == "darwin" {
		system, machine = "Darwin", "arm64"
	}
	if len(uname) != 3 || uname[0] != system || uname[2] != machine {
		return fmt.Errorf("host metadata does not match actual uname capture")
	}
	if e.GOOS == "darwin" {
		if e.GOARCH != "arm64" || e.NativeTarget != armTarget || !strings.Contains(read("native-target"), "apple") ||
			read("sdk-path") == "" || read("sdk-version") == "" || read("os-version") == "" {
			return fmt.Errorf("missing or inconsistent native macOS ARM64/SDK identity")
		}
	} else if e.NativeTarget != read("native-target") || !strings.Contains(e.NativeTarget, "linux") ||
		(e.GOARCH == "amd64" && !strings.HasPrefix(e.NativeTarget, "x86_64")) ||
		(e.GOARCH == "arm64" && !strings.HasPrefix(e.NativeTarget, "aarch64")) {
		return fmt.Errorf("compiler native target incompatible with recorded host")
	}
	macros := read("cxx-environment")
	libcxx := strings.Contains(macros, "#define _LIBCPP_VERSION")
	if !strings.Contains(macros, "#define __clang_major__ 23") ||
		(!libcxx && (e.GOOS == "darwin" || !strings.Contains(macros, "#define __GLIBCXX__"))) {
		return fmt.Errorf("missing compiler/C++ standard-library environment identity")
	}
	for _, tool := range e.Tools {
		version := commands[tool.Version]
		flag := "--version"
		if tool.Name == "linker" && e.GOOS == "darwin" {
			flag = "-version_details"
		}
		if !reflect.DeepEqual(version.Argv, []string{tool.Path, flag}) || version.Directory != e.Root {
			return fmt.Errorf("tool banner captured by incompatible command: %s", tool.Name)
		}
		if tool.Name == "linker" {
			for _, config := range []string{"O0", "O2"} {
				plan, err := os.ReadFile(filepath.Join(output, "logs/"+config+"-link-plan.stderr"))
				if err != nil || !strings.Contains(string(plan), tool.Path) {
					return fmt.Errorf("actual selected linker absent from driver expansion")
				}
			}
		}
	}
	return nil
}

func validateHelperIR(path string) error {
	data, err := os.ReadFile(path)
	if err != nil {
		return err
	}
	text := string(data)
	for _, width := range []int{8, 16, 32, 64} {
		for _, operation := range []string{"load", "store"} {
			orders := []string{"monotonic", "acquire", "seq_cst"}
			if operation == "store" {
				orders[1] = "release"
			}
			for _, order := range orders {
				pattern := fmt.Sprintf(`(?m)\b%s atomic volatile i%d\b[^\n]*\b%s, align %d\b`, operation, width, order, width/8)
				if !regexp.MustCompile(pattern).MatchString(text) {
					return fmt.Errorf("missing aligned volatile atomic %s i%d %s in actual helper IR", operation, width, order)
				}
			}
		}
	}
	return nil
}
