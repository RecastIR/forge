package ctestadmission

import (
	"errors"
	"fmt"
	"slices"
	"strings"
)

// Match pathlib.PurePosixPath for paths derived from the fixture and LLVM
// commands. In particular '..' remains lexical and exactly two leading
// slashes survive. Never clean the command vector used for its digest.
func posixPath(path string) string {
	var b strings.Builder
	if strings.HasPrefix(path, "/") {
		b.WriteByte('/')
		if strings.HasPrefix(path, "//") && !strings.HasPrefix(path, "///") {
			b.WriteByte('/')
		}
	}
	separator := false
	for part := range strings.SplitSeq(path, "/") {
		if part == "" || part == "." {
			continue
		}
		if separator {
			b.WriteByte('/')
		}
		b.WriteString(part)
		separator = true
	}
	return b.String()
}

func directoryPrefix(path string) string {
	return path[:strings.LastIndexByte(path, '/')+1]
}

func configuredProcesses(rows map[string]registration, config, preset string) (map[string]string, error) {
	roles := processRoles[:]
	if preset == "release" {
		roles = roles[:1]
	}
	for name, row := range rows {
		if name == roles[0].name || len(roles) == 2 && name == roles[1].name {
			continue
		}
		for _, arg := range row.Command {
			if strings.Contains(arg, "test_process.py") {
				path := posixPath(arg)
				if path == "test_process.py" || strings.HasSuffix(path, "/test_process.py") {
					return nil, errors.New("invalid guest_process group selection or budget")
				}
			}
		}
	}

	fixture := rows["fixtures"]
	setup := fixture.Command
	if len(setup) < 4 || setup[1] != "-B" || !strings.HasSuffix(setup[2], "/tests/fixtures/generate.py") {
		return nil, errors.New("invalid process fixture command")
	}
	props, err := fixture.properties(true)
	if err != nil {
		return nil, err
	}
	if !props.singleton("FIXTURES_SETUP", "pe_images") {
		return nil, errors.New("invalid process fixture command")
	}
	fixtures := posixPath(setup[3])
	build, ok := strings.CutSuffix(fixtures, "fixtures/"+config)
	if !ok || !strings.HasPrefix(build, "/") || !strings.HasSuffix(build, "/") {
		return nil, errors.New("wrong process fixture configuration")
	}
	commands := make(map[string]string, len(roles))
	for _, role := range roles {
		row := rows[role.name]
		props, err := row.properties(true)
		if err != nil {
			return nil, err
		}
		_, cost := props["COST"]
		if row.Config != nil && !matchesString(row.Config, config) ||
			!props.singleton("FIXTURES_REQUIRED", "pe_images") || !props.singleton("DEPENDS", "fixtures") ||
			!props.singleton("RESOURCE_LOCK", "guest_process") || !props.number("SKIP_RETURN_CODE", 77) ||
			!props.number("TIMEOUT", role.watchdog) || !matchesString(props["WORKING_DIRECTORY"], build+"tests") ||
			len(props) > 7 || len(props) == 7 && !cost {
			return nil, fmt.Errorf("%s: invalid scheduling, fixture or watchdog", role.name)
		}
		if len(row.Command) < 18 {
			return nil, fmt.Errorf("%s: incomplete process command", role.name)
		}
		if !processCommand(rows, row.Command, role.group, preset, build, fixtures) {
			return nil, fmt.Errorf("%s: wrong native CTest command", role.name)
		}
		digest, err := producerDigest(row.Command)
		if err != nil {
			return nil, err
		}
		commands[role.name] = digest
	}
	if len(roles) == 2 && !slices.Equal(rows[roles[0].name].Command[4:], rows[roles[1].name].Command[4:]) {
		return nil, errors.New("different native process products")
	}
	return commands, nil
}

func processCommand(rows map[string]registration, command []string, group, preset, build, fixtures string) bool {
	setup := rows["fixtures"].Command
	script := strings.TrimSuffix(posixPath(setup[2]), "fixtures/generate.py") + "integration/test_process.py"
	llvm := directoryPrefix(posixPath(command[6]))
	objects := build + "tests/CMakeFiles/"
	prefix := []string{setup[0], "-B", script, "--group=" + group, build + "forge", fixtures,
		llvm + "opt", llvm + "llc", build + "tests/lift_contract",
		objects + "process_harness.dir/support/process.cpp.o",
		objects + "abi_service_harness.dir/support/abi_services.cpp.o", build + "libforge_runtime.a"}
	tools := []string{"--mc", llvm + "llvm-mc", "--link", llvm + "lld-link", "--dlltool", llvm + "llvm-dlltool",
		"--clang", llvm + "clang", "--readobj", llvm + "llvm-readobj"}
	if !strings.HasPrefix(llvm, "/") || !slices.Equal(command[:12], prefix) || !slices.Equal(setup[4:], tools) {
		return false
	}

	linker := command[12:]
	flags := linker[4 : len(linker)-2]
	var expected []string
	if preset == "sanitize" {
		expected = []string{"-fsanitize=address,undefined"}
	}
	if linker[0] != "xcrun" || linker[1] != "--sdk" || linker[2] == "" || !strings.HasPrefix(linker[3], "/") ||
		!slices.Equal(flags, expected) && !slices.Equal(flags, append(expected, "-mmacosx-version-min=15.0")) ||
		!slices.Equal(linker[len(linker)-2:], []string{"-arch", "arm64"}) {
		return false
	}
	executable := rows["native_executable"].Command
	native := rows["native"].Command
	return len(executable) >= 13 && executable[4] == fixtures && executable[5] == command[4] &&
		slices.Equal(executable[7:9], command[6:8]) && executable[11] == command[9] &&
		slices.Equal(executable[13:], slices.Concat([]string{command[11], linker[2]}, flags)) &&
		(preset == "release" || len(native) >= 10 && slices.Equal(native[10:], linker))
}
