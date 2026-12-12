// Package cteststage owns live shadow CTest operations and completed-stage replay.
package cteststage

import (
	"crypto/rand"
	"encoding/hex"
	"encoding/json/v2"
	"errors"
	"fmt"
	"io"
	"path/filepath"
	"runtime"
	"slices"
	"strconv"
	"strings"
)

type Config struct {
	Scope, RunID, Evidence        string
	Workers                       int
	Matched                       bool
	MemoryFile, MemoryConfig      string
	CMakeArgs, Cache              string
	GitHubOutput, Summary, Timing string
}

const Usage = "ctest-junit --replay-stage --scope dev|sanitize|native|release --run-id ID --evidence DIR"

// RunIdentity is for a fresh simulated invocation. Replay never substitutes
// a generated ID for the original producer's identity.
func RunIdentity(inherited string) (string, error) {
	if inherited != "" {
		return inherited, nil
	}
	var b [16]byte
	if _, err := rand.Read(b[:]); err != nil {
		return "", err
	}
	b[6] = b[6]&15 | 64
	b[8] = b[8]&63 | 128
	return fmt.Sprintf("%x-%x-%x-%x-%x", b[:4], b[4:6], b[6:8], b[8:10], b[10:]), nil
}

func Parse(args []string, env func(string) string) (Config, error) {
	if len(args) == 0 || args[0] != "--replay-stage" {
		return Config{}, errors.New(Usage)
	}
	return parseConfig(args, env)
}

func parseConfig(args []string, env func(string) string) (Config, error) {
	var c Config
	if len(args) != 7 || args[1] != "--scope" ||
		args[3] != "--run-id" || args[4] == "" || args[5] != "--evidence" || !filepath.IsAbs(args[6]) ||
		!slices.Contains([]string{"dev", "sanitize", "release", "native"}, args[2]) {
		return c, errors.New(Usage)
	}
	c.Scope, c.RunID, c.Evidence = args[2], args[4], args[6]
	if id := env("FORGE_TEST_RUN_ID"); id != "" && id != c.RunID {
		return c, errors.New("conflicting FORGE_TEST_RUN_ID")
	}
	workers := env("CTEST_PARALLEL_LEVEL")
	if workers == "" {
		workers = "1"
	}
	n, err := strconv.ParseUint(workers, 10, 31)
	if err != nil || n == 0 || workers[0] == '0' {
		return c, errors.New("CTEST_PARALLEL_LEVEL must be a decimal integer from 1 to 2147483647 without leading zeros.")
	}
	if runtime.GOOS != "darwin" || runtime.GOARCH != "arm64" {
		return c, errors.New("Full native tests require macOS arm64.")
	}
	c.Workers = int(n)
	c.Matched = env("FORGE_MACOS_TOOLCHAIN") == "matched"
	c.MemoryFile, c.MemoryConfig = env("FORGE_MEMORY_EVENT_EVIDENCE"), env("FORGE_MEMORY_EVENT_CONFIGURATION")
	c.CMakeArgs, c.Cache = env("CMAKE_ARGS"), env("FORGE_PRESET_CCACHE")
	c.GitHubOutput, c.Summary = env("GITHUB_OUTPUT"), env("GITHUB_STEP_SUMMARY")
	if c.Scope == "release" {
		c.Timing = env("FORGE_CI_TIMING_FILE")
	}
	return c, nil
}

type Step struct {
	Seconds *float64 `json:"seconds"`
	Exit    *int     `json:"exit"`
}

// Steps are the observed configure, build and CTest prefix, in that order.
// PreflightSHA can only come from the original capture, never a later listing.
type Completion struct {
	Preset        string   `json:"preset"`
	RunID         string   `json:"run_id"`
	BuildRoot     string   `json:"build_root"`
	MakeExit      *int     `json:"make_exit"`
	Steps         []Step   `json:"steps"`
	ReportSHA     string   `json:"report_sha256"`
	PreflightSHA  string   `json:"preflight_sha256"`
	ReleaseFilter string   `json:"release_filter"`
	MakeArgs      []string `json:"make_args"`
	Stdout        string   `json:"stdout"`
}

func validDigest(s string) bool {
	if s == "" {
		return true
	}
	if len(s) != 64 {
		return false
	}
	_, err := hex.DecodeString(s)
	return err == nil && strings.ToLower(s) == s
}

type Operation struct {
	config Config
	rows   []Completion
}

func (c Config) Decode(r io.Reader) (*Operation, error) {
	const limit = 1 << 20
	b, err := io.ReadAll(io.LimitReader(r, limit+1))
	if err != nil {
		return nil, err
	}
	if len(b) > limit {
		return nil, errors.New("stage input exceeds 1 MiB")
	}
	var rows []Completion
	if err = json.Unmarshal(b, &rows, json.RejectUnknownMembers(true)); err != nil {
		return nil, err
	}
	expected := []string{c.Scope}
	if c.Scope == "native" {
		expected = []string{"dev", "sanitize"}
	}
	if len(rows) == 0 || len(rows) > len(expected) {
		return nil, errors.New("unexpected completed stage count")
	}
	for i, row := range rows {
		if row.Preset != expected[i] || row.RunID != c.RunID || !filepath.IsAbs(row.BuildRoot) ||
			filepath.Clean(row.BuildRoot) != row.BuildRoot || (i > 0 && row.BuildRoot != rows[0].BuildRoot) ||
			!validDigest(row.ReportSHA) || !validDigest(row.PreflightSHA) {
			return nil, fmt.Errorf("incompatible %s completion identity", expected[i])
		}
		if row.MakeExit == nil || *row.MakeExit < 0 || *row.MakeExit > 255 || len(row.Steps) > 3 ||
			(*row.MakeExit == 0 && len(row.Steps) != 3) {
			return nil, fmt.Errorf("invalid or incomplete %s execution", row.Preset)
		}
		for j, step := range row.Steps {
			if step.Seconds == nil || *step.Seconds < 0 || *step.Seconds > 1e9 || step.Exit == nil ||
				*step.Exit < -127 || *step.Exit > 255 || (*step.Exit != 0 && j != len(row.Steps)-1) {
				return nil, fmt.Errorf("invalid %s timing sequence", row.Preset)
			}
		}
		if _, err := c.Invocation(row); err != nil {
			return nil, err
		}
	}
	return &Operation{c, rows}, nil
}

// Invocation describes the incumbent Make boundary. It is compared with
// observed argv in controlled runs and is never interpreted by a shell.
type Invocation struct {
	Argv                                                              []string
	CMakeArgs, MemoryFile, MemoryConfig, RunID, Gate, Timing, Summary string
	Workers                                                           int
	Provision, LocalCapture                                           bool
}

func (c Config) Invocation(row Completion) (Invocation, error) {
	dir := filepath.Join(row.BuildRoot, row.Preset)
	plan := Invocation{CMakeArgs: c.CMakeArgs, RunID: c.RunID, Gate: row.Preset, Workers: c.Workers,
		Summary: c.Summary, Timing: c.Timing}
	if strings.ContainsAny(dir, "\x00\r\n\"$\\") {
		return plan, errors.New("unsafe CTEST_ARGS path")
	}
	args := "--test-output-size-passed 1048576 --test-output-size-failed 1048576 --output-junit \"" + dir + "/required-tests.xml\""
	if row.Preset == "release" {
		if !strings.HasPrefix(row.ReleaseFilter, "^(") || !strings.HasSuffix(row.ReleaseFilter, ")$") ||
			strings.ContainsAny(row.ReleaseFilter, "\x00\r\n\"\\") || strings.Count(row.ReleaseFilter, "$") != 1 {
			return plan, errors.New("missing or invalid incumbent Release filter")
		}
		args += " -R \"" + row.ReleaseFilter + "$\""
		if c.Cache != "" {
			plan.CMakeArgs += " -DCMAKE_CXX_COMPILER_LAUNCHER=\"" + c.Cache + "\""
		}
	} else {
		if row.ReleaseFilter != "" {
			return plan, errors.New("unexpected native filter")
		}
		plan.Provision = true
		plan.Timing = dir + "/stages.tsv"
		plan.MemoryFile, plan.MemoryConfig = c.MemoryFile, c.MemoryConfig
		if c.MemoryFile == "" {
			plan.LocalCapture = true
			plan.MemoryConfig = row.Preset
		}
		if c.Matched {
			args += " --timeout 900"
		}
	}
	plan.Argv = []string{"make", "test", "PRESET=" + row.Preset, "BUILD_TESTING=ON", "CTEST_ARGS=" + args}
	if row.MakeArgs != nil && !slices.Equal(plan.Argv, row.MakeArgs) {
		return plan, errors.New("different Make argument vector")
	}
	return plan, nil
}
