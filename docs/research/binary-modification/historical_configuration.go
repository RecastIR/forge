package main

import (
	"bytes"
	"encoding/hex"
	"fmt"
	"io/fs"
	"os"
	"path"
	"path/filepath"
	"reflect"
	"strings"
)

// These checks describe the successful, reviewed v1 capture. They do not run
// historical tools or infer the completeness of their subprocess/library inputs.
// reviewed must come from the independently selected historical Git record, not
// from the capture directory being checked.
func validateHistoricalConfiguration(receipt Receipt, contract Contract, files map[string][]byte, reviewed Receipt) error {
	commandNames := []string{"platform", "go-version", "gcc-version", "objdump-version", "objdump-original", "objdump-derived", "native-build", "native-execute"}
	if contract.Version != "PATCH.0/research-v1" || !reflect.DeepEqual(contract.Commands, commandNames) || len(reviewed.Commands) != len(commandNames) {
		return fmt.Errorf("unsupported historical capture configuration")
	}
	if receipt.Version != contract.Version || receipt.Host != "linux/amd64" || reviewed.Host != receipt.Host || len(receipt.Commands) != len(commandNames) {
		return fmt.Errorf("capture host or command inventory contradicts the reviewed profile")
	}

	for index, name := range commandNames {
		command, authority := receipt.Commands[index], reviewed.Commands[index]
		if command.Name != name || authority.Name != name || command.Outcome != "completed" || command.Exit != 0 || len(command.Arguments) == 0 {
			return fmt.Errorf("command %s lacks the reviewed successful execution state", name)
		}
		if err := validateHistoricalToolIdentity(command.Tool); err != nil {
			return fmt.Errorf("command %s tool identity: %w", name, err)
		}
		if command.Tool != authority.Tool {
			return fmt.Errorf("command %s tool differs from the independently reviewed historical identity", name)
		}
		if command.Stdout != name+".stdout" || command.Stderr != name+".stderr" {
			return fmt.Errorf("command %s redirects its retained observation identity", name)
		}
		for _, file := range []string{command.Stdout, command.Stderr} {
			if _, present := files[file]; !present {
				return incompletef("command %s observation unavailable: %s", name, file)
			}
		}
		if len(files[command.Stderr]) != 0 {
			return fmt.Errorf("command %s has stderr absent from the successful historical profile", name)
		}
	}

	if receipt.Commands[2].Tool != receipt.Commands[6].Tool {
		return fmt.Errorf("GCC version and native build use different tool identities")
	}
	if receipt.Commands[3].Tool != receipt.Commands[4].Tool || receipt.Commands[3].Tool != receipt.Commands[5].Tool {
		return fmt.Errorf("objdump version and PE inspections use different tool identities")
	}
	if err := validateHistoricalArguments(receipt, reviewed); err != nil {
		return err
	}

	// The first line is the applicable version observation. Copyright/license
	// lines are informational; a matching version mentioned there is not enough.
	expectedFirstLines := map[string]string{
		"gcc-version.stdout":     "gcc (Debian 14.2.0-19) 14.2.0",
		"objdump-version.stdout": "GNU objdump (GNU Binutils for Debian) 2.44",
	}
	for name, expected := range expectedFirstLines {
		first, _, _ := bytes.Cut(files[name], []byte{'\n'})
		if string(first) != expected {
			return fmt.Errorf("%s does not identify the reviewed applicable version", name)
		}
	}
	if string(files["platform.stdout"]) != "Linux x86_64\n" || string(files["go-version.stdout"]) != "go version go1.27.4 linux/amd64\n" {
		return fmt.Errorf("platform or Go observation contradicts the Linux x86_64 capture profile")
	}
	if len(files["native-build.stdout"]) != 0 {
		return fmt.Errorf("native build output contradicts the reviewed silent successful compilation")
	}

	native, present := files["native-probe"]
	if !present {
		return incompletef("native execution artifact unavailable: native-probe")
	}
	artifact, present := receipt.Artifacts["native-probe"]
	if !present || artifact != receipt.Commands[7].Tool || identity(native) != artifact {
		return fmt.Errorf("native execution tool, artifact identity and retained bytes disagree")
	}

	return validateHistoricalUnavailableLanes(receipt, contract, files, reviewed)
}

func validateHistoricalToolIdentity(value Identity) error {
	if value.Size <= 0 || len(value.SHA256) != 64 || strings.ToLower(value.SHA256) != value.SHA256 {
		return fmt.Errorf("expected positive size and canonical lowercase SHA-256")
	}
	if decoded, err := hex.DecodeString(value.SHA256); err != nil || len(decoded) != 32 {
		return fmt.Errorf("tool digest is not SHA-256 hexadecimal")
	}
	return nil
}

type historicalCaptureOptions struct {
	source string
	output string
	goTool string
}

// Parse only the original producer's capture options. Reject duplicates and
// positional tails instead of relying on flag's last-value/stop-at-positional
// behavior. Recorded Linux paths use path, independent of the replay host OS.
func historicalCaptureInvocation(arguments []string) (historicalCaptureOptions, error) {
	options := historicalCaptureOptions{source: ".", goTool: "go"}
	if len(arguments) < 2 || arguments[1] != "capture" || !path.IsAbs(arguments[0]) || path.Clean(arguments[0]) != arguments[0] || path.Base(arguments[0]) != "binary-modification" {
		return options, fmt.Errorf("historical invocation does not select the capture action")
	}
	seen := map[string]bool{}
	for index := 2; index < len(arguments); index += 2 {
		name := arguments[index]
		if index+1 >= len(arguments) || seen[name] || (name != "-source" && name != "-out" && name != "-go") {
			return options, fmt.Errorf("historical invocation contains an unknown, duplicate or incomplete option")
		}
		value := arguments[index+1]
		if value == "" || strings.ContainsAny(value, "\\\x00") {
			return options, fmt.Errorf("historical invocation contains an invalid option value")
		}
		seen[name] = true
		switch name {
		case "-source":
			options.source = value
		case "-out":
			options.output = value
		case "-go":
			options.goTool = value
		}
	}
	if !seen["-out"] || !seen["-go"] {
		return options, fmt.Errorf("historical capture lacks its explicit output or Go selection")
	}
	return options, nil
}

func validateHistoricalArguments(receipt Receipt, reviewed Receipt) error {
	options, err := historicalCaptureInvocation(receipt.Invocation)
	if err != nil {
		return err
	}
	if !reflect.DeepEqual(receipt.Invocation, reviewed.Invocation) {
		return fmt.Errorf("capture invocation differs from the independently selected historical record")
	}
	if len(receipt.Commands[7].Arguments) != 1 || len(receipt.Commands[1].Arguments) != 2 {
		return fmt.Errorf("native execution or Go provenance argument inventory is invalid")
	}
	capturedRoot := path.Dir(receipt.Commands[7].Arguments[0])
	if !path.IsAbs(capturedRoot) || path.Clean(capturedRoot) != capturedRoot || strings.ContainsAny(capturedRoot, "\\\x00") {
		return fmt.Errorf("recorded native execution lacks a canonical Linux capture location")
	}
	if !safeHistoricalMember(options.output) || !strings.HasSuffix(capturedRoot, "/"+options.output) {
		return fmt.Errorf("capture output option and recorded artifact directory disagree")
	}
	captureWorkingDirectory := strings.TrimSuffix(capturedRoot, "/"+options.output)
	if !path.IsAbs(captureWorkingDirectory) || options.source != "." || !strings.HasSuffix(captureWorkingDirectory, "/docs/research/binary-modification") {
		return fmt.Errorf("capture source selection contradicts the historical producer directory")
	}
	if !path.IsAbs(options.goTool) || path.Clean(options.goTool) != options.goTool || receipt.Commands[1].Arguments[0] != options.goTool {
		return fmt.Errorf("capture Go selection and version observation use different executables")
	}
	expected := [][]string{
		{"uname", "-sm"},
		{options.goTool, "version"},
		{"gcc", "--version"},
		{"objdump", "--version"},
		{"objdump", "-x", "-d", path.Join(capturedRoot, "original.exe")},
		{"objdump", "-x", "-d", path.Join(capturedRoot, "derived.exe")},
		{"gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-pedantic", path.Join(capturedRoot, "producer/fixtures/native-probe.c"), "-o", path.Join(capturedRoot, "native-probe")},
		{path.Join(capturedRoot, "native-probe")},
	}
	for index, arguments := range expected {
		if !reflect.DeepEqual(receipt.Commands[index].Arguments, arguments) || !reflect.DeepEqual(arguments, reviewed.Commands[index].Arguments) {
			return fmt.Errorf("command %s arguments contradict the historical build and observation chain", receipt.Commands[index].Name)
		}
	}
	return nil
}

func validateHistoricalUnavailableLanes(receipt Receipt, contract Contract, files map[string][]byte, reviewed Receipt) error {
	lanes := []string{"forge-original", "forge-derived", "windows-reference", "darwin-translated-original", "darwin-translated-modified"}
	if !reflect.DeepEqual(contract.Blocked, lanes) || len(receipt.Blocked) != len(lanes) || len(reviewed.Blocked) != len(lanes) {
		return fmt.Errorf("historical unavailable-lane inventory is incomplete or unexpected")
	}
	for index, id := range lanes {
		lane := receipt.Blocked[index]
		if lane.ID != id || reviewed.Blocked[index].ID != id || lane.Classification != "unavailable-not-executed" || lane != reviewed.Blocked[index] {
			return fmt.Errorf("unavailable lane %s contradicts its historical disposition or reason", id)
		}
	}
	raw, present := files["prerequisites.json"]
	if !present {
		return incompletef("historical environment prerequisite observation unavailable")
	}
	var prerequisites map[string]string
	if err := decodeStrict(raw, &prerequisites); err != nil {
		return fmt.Errorf("invalid historical prerequisite observation: %w", err)
	}
	if !reflect.DeepEqual(sortedKeys(prerequisites), []string{"clang", "forge", "llvm-config", "wine", "wine64", "xcrun"}) {
		return fmt.Errorf("historical prerequisite inventory is incomplete or unexpected")
	}
	for name, disposition := range prerequisites {
		if disposition != "not-found-in-PATH" {
			return fmt.Errorf("prerequisite %s contradicts the historical unavailable execution lanes", name)
		}
	}
	return nil
}

func safeHistoricalMember(name string) bool {
	if name == "" || name == "." || path.IsAbs(name) || path.Clean(name) != name || strings.ContainsAny(name, "\\:\x00") {
		return false
	}
	for _, part := range strings.Split(name, "/") {
		if part == ".." {
			return false
		}
	}
	return true
}

// The expected inventory comes from the selected producer contract. Actual
// filesystem contents never enlarge it. This is offline, static-tree validation;
// it is not a concurrent hostile-filesystem publication primitive.
func validateHistoricalInventory(output string, producerNames, artifactNames []string) error {
	expected := map[string]bool{"receipt.json": true}
	directories := map[string]bool{".": true}
	add := func(name string) error {
		if !safeHistoricalMember(name) || expected[name] {
			return fmt.Errorf("unsafe or duplicate expected capture member: %q", name)
		}
		expected[name] = true
		for parent := path.Dir(name); parent != "."; parent = path.Dir(parent) {
			directories[parent] = true
		}
		return nil
	}
	for _, name := range producerNames {
		if !safeHistoricalMember(name) {
			return fmt.Errorf("unsafe archived producer member: %q", name)
		}
		if err := add("producer/" + name); err != nil {
			return err
		}
	}
	for _, name := range artifactNames {
		if err := add(name); err != nil {
			return err
		}
	}
	for name := range expected {
		if directories[name] {
			return fmt.Errorf("capture member is both file and parent directory: %s", name)
		}
	}

	root, err := filepath.Abs(output)
	if err != nil {
		return fmt.Errorf("resolve capture directory: %w", err)
	}
	// Check the selected root and its ancestors with Lstat. WalkDir itself
	// refuses to follow later symlink entries, including producer/fixtures.
	parents := []string{}
	for current := root; ; current = filepath.Dir(current) {
		parents = append(parents, current)
		if filepath.Dir(current) == current {
			break
		}
	}
	for index := len(parents) - 1; index >= 0; index-- {
		info, err := os.Lstat(parents[index])
		if err != nil {
			return incompletef("capture directory component unavailable: %s: %v", parents[index], err)
		}
		if info.Mode()&os.ModeSymlink != 0 || !info.IsDir() {
			return fmt.Errorf("capture directory uses a symlink or non-directory component: %s", parents[index])
		}
	}
	seen := map[string]bool{}
	err = filepath.WalkDir(root, func(filename string, entry fs.DirEntry, walkError error) error {
		if walkError != nil {
			return incompletef("capture member unavailable: %s: %v", filename, walkError)
		}
		relative, err := filepath.Rel(root, filename)
		if err != nil {
			return fmt.Errorf("resolve retained member: %w", err)
		}
		name := filepath.ToSlash(relative)
		if name != "." && !safeHistoricalMember(name) {
			return fmt.Errorf("retained member escapes capture directory: %s", name)
		}
		if entry.Type()&os.ModeSymlink != 0 {
			return fmt.Errorf("symlink substitution in retained capture: %s", name)
		}
		if entry.IsDir() {
			if !directories[name] {
				return fmt.Errorf("unexpected retained directory: %s", name)
			}
			return nil
		}
		info, err := entry.Info()
		if err != nil {
			return incompletef("retained member unavailable: %s: %v", name, err)
		}
		if !info.Mode().IsRegular() || !expected[name] || seen[name] {
			return fmt.Errorf("nonregular, unexpected or duplicate retained member: %s", name)
		}
		seen[name] = true
		return nil
	})
	if err != nil {
		return err
	}
	for _, name := range sortedKeys(expected) {
		if !seen[name] {
			return incompletef("required retained capture file unavailable: %s", name)
		}
	}
	return nil
}
