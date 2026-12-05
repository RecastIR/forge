package main

import (
	"bufio"
	"crypto/sha256"
	"encoding/hex"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"
)

// commandOutput returns trimmed stdout, or "unavailable: <error>" so a missing tool is
// recorded as unavailable instead of silently omitted.
func commandOutput(name string, args ...string) string {
	out, err := exec.Command(name, args...).Output()
	if err != nil {
		return "unavailable: " + err.Error()
	}
	return strings.TrimSpace(string(out))
}

func fileSHA256(path string) (string, error) {
	file, err := os.Open(path)
	if err != nil {
		return "", err
	}
	defer file.Close()
	hash := sha256.New()
	if _, err := io.Copy(hash, file); err != nil {
		return "", err
	}
	return hex.EncodeToString(hash.Sum(nil)), nil
}

// cmakeCache reads selected entries from a CMakeCache.txt.
func cmakeCache(buildDir string, keys ...string) map[string]string {
	values := map[string]string{}
	file, err := os.Open(filepath.Join(buildDir, "CMakeCache.txt"))
	if err != nil {
		return values
	}
	defer file.Close()
	wanted := map[string]bool{}
	for _, key := range keys {
		wanted[key] = true
	}
	scanner := bufio.NewScanner(file)
	for scanner.Scan() {
		line := scanner.Text()
		name, value, found := strings.Cut(line, "=")
		if !found {
			continue
		}
		name, _, _ = strings.Cut(name, ":")
		if wanted[name] {
			values[name] = value
		}
	}
	return values
}

// Host conditions that can change between the start and end of a run.
type Conditions struct {
	LoadAverage string `json:"loadAverage"`
	Battery     string `json:"battery"`
	Thermal     string `json:"thermal"`
	LowPower    string `json:"lowPowerMode"`
}

func hostConditions() Conditions {
	lowPower := "unavailable"
	for _, line := range strings.Split(commandOutput("pmset", "-g"), "\n") {
		if strings.Contains(line, "lowpowermode") {
			lowPower = strings.TrimSpace(line)
		}
	}
	return Conditions{
		LoadAverage: commandOutput("sysctl", "-n", "vm.loadavg"),
		Battery:     commandOutput("pmset", "-g", "batt"),
		Thermal:     commandOutput("pmset", "-g", "therm"),
		LowPower:    lowPower,
	}
}

type Identity struct {
	Revision    string            `json:"revision"`
	TreeStatus  string            `json:"treeStatus"`
	ProductName string            `json:"productName"`
	OSVersion   string            `json:"osVersion"`
	OSBuild     string            `json:"osBuild"`
	Machine     string            `json:"machine"`
	Model       string            `json:"model"`
	CPU         string            `json:"cpu"`
	Performance string            `json:"performanceCores"`
	Efficiency  string            `json:"efficiencyCores"`
	PageSize    string            `json:"hostPageSize"`
	Compiler    string            `json:"compiler"`
	CMake       string            `json:"cmake"`
	SDK         string            `json:"sdk"`
	SDKPath     string            `json:"sdkPath"`
	Go          string            `json:"go"`
	ObjdumpPath string            `json:"objdump"`
	BuildCache  map[string]string `json:"buildCache"`
	Binaries    map[string]string `json:"binarySha256"`
	Before      Conditions        `json:"conditionsBefore"`
	After       *Conditions       `json:"conditionsAfter,omitempty"`
	Unavailable []string          `json:"unavailable"`
	Notes       []string          `json:"notes"`
}

func collectIdentity(root, buildDir, objdump string, binaries map[string]string) (Identity, error) {
	cache := cmakeCache(buildDir, "CMAKE_BUILD_TYPE", "CMAKE_CXX_COMPILER", "CMAKE_CXX_FLAGS",
		"CMAKE_CXX_FLAGS_RELEASE", "CMAKE_INTERPROCEDURAL_OPTIMIZATION", "CMAKE_OSX_SYSROOT",
		"FORGE_RUNTIME_ONLY", "FORGE_ENABLE_SANITIZERS")
	compiler := cache["CMAKE_CXX_COMPILER"]
	if compiler == "" {
		compiler = "c++"
	}
	hashes := map[string]string{}
	for name, path := range binaries {
		hash, err := fileSHA256(path)
		if err != nil {
			return Identity{}, err
		}
		hashes[name] = hash
	}
	firstLine := func(text string) string {
		line, _, _ := strings.Cut(text, "\n")
		return line
	}
	return Identity{
		Revision:    commandOutput("git", "-C", root, "rev-parse", "HEAD"),
		TreeStatus:  commandOutput("git", "-C", root, "status", "--porcelain"),
		ProductName: commandOutput("sw_vers", "-productName"),
		OSVersion:   commandOutput("sw_vers", "-productVersion"),
		OSBuild:     commandOutput("sw_vers", "-buildVersion"),
		Machine:     commandOutput("uname", "-m"),
		Model:       commandOutput("sysctl", "-n", "hw.model"),
		CPU:         commandOutput("sysctl", "-n", "machdep.cpu.brand_string"),
		Performance: commandOutput("sysctl", "-n", "hw.perflevel0.physicalcpu"),
		Efficiency:  commandOutput("sysctl", "-n", "hw.perflevel1.physicalcpu"),
		PageSize:    commandOutput("sysctl", "-n", "hw.pagesize"),
		Compiler:    firstLine(commandOutput(compiler, "--version")),
		CMake:       firstLine(commandOutput("cmake", "--version")),
		SDK:         commandOutput("xcrun", "--show-sdk-version"),
		SDKPath:     commandOutput("xcrun", "--show-sdk-path"),
		Go:          runtime.Version(),
		ObjdumpPath: objdump,
		BuildCache:  cache,
		Binaries:    hashes,
		Before:      hostConditions(),
		Unavailable: []string{
			"hardware performance counters: macOS exposes no unprivileged PMU access to this harness",
			"core pinning: macOS has no affinity API; the harness requests QOS_CLASS_USER_INTERACTIVE only",
		},
	}, nil
}
