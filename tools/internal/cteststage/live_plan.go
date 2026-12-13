package cteststage

import (
	"crypto/sha256"
	"encoding/json/v2"
	"errors"
	"fmt"
	"io"
	"maps"
	"os"
	"path/filepath"
	"slices"
	"strconv"
	"strings"
	"syscall"
)

const LiveUsage = "ctest-junit --live-stage --scope dev|sanitize|native|release --run-id ID --evidence DIR --revision SHA [--registration-only]"
const maxEnvelope = 1 << 20

// Trusted job inputs, selected before the sealed entry sanitizes its own
// environment. There are no caller-supplied child commands or outcomes.
type LiveRequest struct {
	Source, SourceSHA, ReleaseFilter, ManagedKey string
	Environment                                  map[string]string
}

type Live struct {
	Config
	LiveRequest
	Revision, BuildRoot       string
	RegistrationOnly, Fixture bool
}

func digestFile(path string, limit int64) (string, error) {
	f, err := os.OpenFile(path, os.O_RDONLY|syscall.O_NOFOLLOW|syscall.O_NONBLOCK, 0)
	if err != nil {
		return "", err
	}
	defer f.Close()
	st, err := f.Stat()
	if err != nil || !regular(st) || st.Size() > limit {
		return "", fmt.Errorf("invalid or oversized file %s", path)
	}
	h := sha256.New()
	n, err := io.Copy(h, io.LimitReader(f, limit+1))
	after, e := os.Lstat(path)
	if err != nil || e != nil || n != st.Size() || !same(st, after) {
		return "", fmt.Errorf("changed file %s", path)
	}
	return fmt.Sprintf("%x", h.Sum(nil)), nil
}

func regular(st os.FileInfo) bool {
	return st.Mode().IsRegular() && st.Sys().(*syscall.Stat_t).Nlink == 1
}

func same(a, b os.FileInfo) bool {
	return os.SameFile(a, b) && regular(b) && a.Size() == b.Size() && a.ModTime() == b.ModTime()
}

func physicalDir(path string) (os.FileInfo, error) {
	real, err := filepath.EvalSymlinks(path)
	if err != nil || real != path || !filepath.IsAbs(path) {
		return nil, fmt.Errorf("expected physical directory %q", path)
	}
	st, err := os.Stat(path)
	if err != nil || !st.IsDir() || st.Mode().Perm()&0022 != 0 || int(st.Sys().(*syscall.Stat_t).Uid) != os.Geteuid() {
		return nil, fmt.Errorf("unowned directory %q", path)
	}
	return st, nil
}

// Production requires the exact source digest supplied by the independent
// launcher. Controlled fixtures have their own invocation and must still use
// the authenticated Make recipe, endpoint and preset definitions.
func (l Live) verifySource() error {
	if _, err := physicalDir(l.Source); err != nil {
		return err
	}
	expected := map[string]string{}
	if !l.Fixture && (l.SourceSHA == "" || l.SourceSHA != os.Getenv("FORGE_SEALED_SOURCE_SHA")) {
		return errors.New("application projection differs from sealed revision")
	}
	for _, file := range []string{"Makefile", "CMakePresets.json", "cmake/workflow.py", "cmake/ctest_owner.py", "cmake/build_guard.py"} {
		sum, err := digestFile(file, maxEnvelope)
		if err != nil {
			return err
		}
		expected[file] = sum
	}
	var lines []string
	err := filepath.WalkDir(l.Source, func(path string, d os.DirEntry, err error) error {
		if err != nil {
			return err
		}
		if path == l.Source+"/build" && d.IsDir() {
			return filepath.SkipDir
		}
		if d.IsDir() {
			return nil
		}
		rel, _ := filepath.Rel(l.Source, path)
		if strings.ContainsAny(rel, "\r\n") || len(lines) >= 8192 {
			return errors.New("unsupported staged source")
		}
		digest, err := digestFile(path, 64<<20)
		if err != nil {
			return err
		}
		if want, ok := expected[rel]; ok {
			if digest != want {
				return fmt.Errorf("unreviewed live owner %s", rel)
			}
			delete(expected, rel)
		}
		lines = append(lines, rel+"\x00"+digest+"\n")
		return nil
	})
	if err != nil {
		return err
	}
	slices.Sort(lines)
	if len(expected) != 0 || fmt.Sprintf("%x", sha256.Sum256([]byte(strings.Join(lines, "")))) != l.SourceSHA {
		return errors.New("staged source identity")
	}
	return nil
}

func ParseLive(args []string, input io.Reader) (Live, error) {
	var l Live
	if len(args) == 10 && args[9] == "--registration-only" {
		l.RegistrationOnly = true
		args = args[:9]
	}
	l.Fixture = len(args) > 0 && args[0] == "--fixture-stage"
	if len(args) != 9 || (!l.Fixture && args[0] != "--live-stage") || args[7] != "--revision" || len(args[8]) != 40 || strings.Trim(args[8], "0123456789abcdef") != "" {
		return l, errors.New(LiveUsage)
	}
	l.Revision = args[8]
	raw, err := io.ReadAll(io.LimitReader(input, maxEnvelope+1))
	if err != nil || len(raw) > maxEnvelope || json.Unmarshal(raw, &l.LiveRequest, json.RejectUnknownMembers(true)) != nil || l.Environment == nil {
		return l, errors.New("invalid live job description")
	}
	if len(l.ManagedKey) != 64 || strings.Trim(l.ManagedKey, "0123456789abcdef") != "" {
		return l, errors.New("invalid managed root key")
	}
	env := l.Environment
	for _, key := range []string{"MAKEFLAGS", "GNUMAKEFLAGS", "MAKEFILES", "MFLAGS", "FORGE_LIVE_HANDOFF", "FORGE_CTEST_REVISION", "FORGE_SEALED_LOCK_FD", "FORGE_SEALED_SOURCE_SHA"} {
		if _, ok := env[key]; ok {
			return l, fmt.Errorf("reserved live environment: %s", key)
		}
	}
	if env["CTEST_ARGS"] != "" {
		return l, errors.New("unexpected CTest arguments, repeat or rerun request")
	}
	for key := range env {
		if key == "" || strings.ContainsAny(key, "=\x00") {
			return l, errors.New("invalid child environment key")
		}
	}
	l.Config, err = parseConfig(args[:7], func(k string) string { return env[k] })
	if err != nil {
		return l, err
	}
	if err = l.CheckPaths(); err != nil {
		return l, err
	}
	if _, err = physicalDir(l.Evidence); err != nil {
		return l, err
	}
	if env["FORGE_TEST_RUN_ID"] != l.RunID || env["FORGE_LIVE_HANDOFF"] != "" || (l.Scope == "release") != (l.ReleaseFilter != "") {
		return l, errors.New("missing or incompatible live run, filter or handoff")
	}
	root := env["BUILD_ROOT"]
	if root == "" {
		root = "build"
	}
	if !filepath.IsAbs(root) {
		root = l.Source + "/" + root
	}
	cwd, err := os.Getwd()
	if err != nil {
		return l, err
	}
	for _, dir := range []string{root, l.Source} {
		if dir == cwd || strings.HasPrefix(dir, cwd+"/") || dir == l.Evidence || strings.HasPrefix(dir, l.Evidence+"/") || strings.HasPrefix(l.Evidence, dir+"/") {
			return l, errors.New("live workspace overlaps checkout or records")
		}
		if _, err = physicalDir(dir); err != nil {
			return l, err
		}
	}
	if (root == l.Source || strings.HasPrefix(root, l.Source+"/")) && root != l.Source+"/build" {
		return l, errors.New("unexpected in-source build root")
	}
	l.BuildRoot = root
	if exact := env["BUILD_DIR"]; exact != "" && (l.Scope == "native" || exact != root+"/"+l.Scope) {
		return l, errors.New("BUILD_DIR differs from selected configuration")
	}
	for _, out := range []string{l.Summary, l.GitHubOutput, l.Timing} {
		if out == root || strings.HasPrefix(out, root+"/") || out == l.Source || strings.HasPrefix(out, l.Source+"/") {
			return l, errors.New("publication aliases build or source")
		}
	}
	if strings.HasPrefix(l.Source+"/", root+"/") || strings.HasPrefix(cwd+"/", root+"/") || strings.HasPrefix(cwd+"/", l.Source+"/") {
		return l, errors.New("invalid nested root")
	}
	return l, l.verifySource()
}

type plan struct {
	Invocation
	dir, config, token      string
	registration, execution []string
	env                     map[string]string
	directory               os.FileInfo
}

func (l Live) plan(preset string) (plan, error) {
	var p plan
	var err error
	p.Invocation, err = l.Invocation(Completion{Preset: preset, BuildRoot: l.BuildRoot, ReleaseFilter: l.ReleaseFilter})
	if err != nil {
		return p, err
	}
	p.dir = l.BuildRoot + "/" + preset
	p.directory, err = physicalDir(p.dir)
	if err != nil {
		return p, err
	}
	for _, base := range []string{l.BuildRoot, p.dir} {
		for _, marker := range []string{"guest-process.active", ".ctest-unsettled"} {
			if err = absent(base + "/" + marker); err != nil {
				return p, err
			}
		}
	}
	p.token, err = RunIdentity("")
	if err != nil {
		return p, err
	}
	p.config = "Debug"
	prefix := []string{"ctest", "--preset", preset}
	if p.dir != l.Source+"/build/"+preset {
		prefix = []string{"ctest", "--test-dir", p.dir, "--output-on-failure", "--no-tests=error"}
	}
	if preset == "release" {
		p.config = "Release"
	}
	prefix = append(prefix, "-C", p.config)
	p.execution = append(slices.Clone(prefix), "--test-output-size-passed", "1048576", "--test-output-size-failed", "1048576", "--output-junit", p.dir+"/required-tests.xml")
	if preset == "release" {
		prefix = append(prefix, "-R", l.ReleaseFilter)
		p.execution = append(p.execution, "-R", l.ReleaseFilter)
	} else if l.Matched {
		p.execution = append(p.execution, "--timeout", "900")
	}
	p.registration = append(prefix, "--show-only=json-v1")
	p.env = maps.Clone(l.Environment)
	p.env["BUILD_ROOT"] = l.BuildRoot
	p.env["CTEST_PARALLEL_LEVEL"] = strconv.Itoa(p.Workers)
	p.env["FORGE_NATIVE_GATE"] = preset
	p.env["FORGE_LIVE_HANDOFF"] = p.token
	p.env["FORGE_CI_TIMING_SUMMARY"] = p.Summary
	p.env["CMAKE_ARGS"] = p.CMakeArgs
	if p.Provision {
		p.env["FORGE_TEST_PROVISIONING"] = "1"
		p.Timing = l.Evidence + "/" + preset + "/stages.tsv"
		if p.LocalCapture {
			p.MemoryFile = p.dir + "/local-memory." + p.token + "/memory-events.json"
		}
		p.env["FORGE_MEMORY_EVENT_EVIDENCE"] = p.MemoryFile
		p.env["FORGE_MEMORY_EVENT_CONFIGURATION"] = p.MemoryConfig
	} else {
		delete(p.env, "FORGE_MEMORY_EVENT_EVIDENCE")
		delete(p.env, "FORGE_MEMORY_EVENT_CONFIGURATION")
	}
	p.env["FORGE_CI_TIMING_FILE"] = p.Timing
	return p, nil
}
