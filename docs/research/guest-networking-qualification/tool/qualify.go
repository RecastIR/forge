// NET.1 qualification is a bounded research driver, not a reusable evidence framework.
package main

import (
	"archive/zip"
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path"
	"path/filepath"
	"reflect"
	"regexp"
	"runtime"
	"sort"
	"strconv"
	"strings"
	"time"
)

const scopeRoot = "docs/research/guest-networking-qualification"

type commandRecord struct {
	Name           string            `json:"name"`
	Argv           []string          `json:"argv"`
	Cwd            string            `json:"cwd"`
	Environment    map[string]string `json:"environment"`
	TimeoutSeconds int               `json:"timeout_seconds"`
	Exit           int               `json:"exit"`
	TimedOut       bool              `json:"timed_out"`
	Stdout         string            `json:"stdout"`
	Stderr         string            `json:"stderr"`
}
type receipt struct {
	Schema           int                `json:"schema"`
	ProducerContract string             `json:"producer_contract,omitempty"`
	GoInventory      *goSourceInventory `json:"go_source_inventory,omitempty"`
	DriverBuild      *goDriverBuild     `json:"driver_build,omitempty"`
	CaptureID        string             `json:"capture_id"`
	Profile          string             `json:"profile"`
	Producer         string             `json:"producer"`
	Sources          map[string]string  `json:"sources"`
	Workspace        string             `json:"workspace"`
	Output           string             `json:"output"`
	GOOS             string             `json:"goos"`
	GOARCH           string             `json:"goarch"`
	HostEnvironment  map[string]string  `json:"host_environment"`
	Hosted           map[string]string  `json:"hosted"`
	Commands         []commandRecord    `json:"commands"`
	Instrumentation  string             `json:"instrumentation"`
	BinarySHA256     string             `json:"binary_sha256"`
	Observations     json.RawMessage    `json:"observations"`
	Outcome          string             `json:"outcome"`
	FailureStage     string             `json:"failure_stage"`
	Failure          string             `json:"failure"`
}
type ledgerEntry struct {
	ID       string `json:"id"`
	Path     string `json:"path"`
	SHA256   string `json:"sha256"`
	Producer string `json:"producer"`
	Profile  string `json:"profile"`
	Outcome  string `json:"outcome"`
}
type ledger struct {
	Schema  int           `json:"schema"`
	Entries []ledgerEntry `json:"entries"`
}
type producerContract struct {
	Producer    string             `json:"producer"`
	Profile     string             `json:"profile"`
	Sources     map[string]string  `json:"sources"`
	Workflow    string             `json:"workflow"`
	Version     string             `json:"producer_contract,omitempty"`
	GoInventory *goSourceInventory `json:"go_source_inventory,omitempty"`
}
type contracts struct {
	Schema    int                `json:"schema"`
	Producers []producerContract `json:"producers"`
}

func digest(b []byte) string { s := sha256.Sum256(b); return hex.EncodeToString(s[:]) }
func git(root string, args ...string) ([]byte, error) {
	cmd := exec.Command("git", args...)
	cmd.Dir = root
	b, e := cmd.Output()
	if e != nil {
		return nil, fmt.Errorf("git %v: %w", args, e)
	}
	return b, nil
}
func repository() (string, error) {
	b, e := git(".", "rev-parse", "--show-toplevel")
	return strings.TrimSpace(string(b)), e
}
func scope(profile string, hosted bool) []string {
	names := []string{scopeRoot + "/tool/go.mod", scopeRoot + "/tool/qualify.go", scopeRoot + "/tool/model.go", scopeRoot + "/tool/native_semantics.go"}
	if profile != "model-go" {
		names = append(names, scopeRoot+"/native.cpp")
	}
	if hosted {
		names = append(names, workflowFor(profile))
		if strings.HasPrefix(profile, "darwin-") {
			names = append(names, "cmake/ci_host.py", ".github/actions/native-test/action.yml", ".github/actions/native-setup/action.yml", ".github/actions/llvm/action.yml")
		}
	}
	sort.Strings(names)
	return names
}
func workflowFor(profile string) string {
	if strings.HasPrefix(profile, "windows") {
		return ".github/workflows/net1-research.yml"
	}
	return ".github/workflows/ci.yml"
}
func sourceIdentities(root, revision, profile string, hosted bool, checkWorking bool) (map[string]string, error) {
	out := map[string]string{}
	for _, path := range scope(profile, hosted) {
		b, e := git(root, "show", revision+":"+path)
		if e != nil {
			return nil, e
		}
		out[path] = digest(b)
		if checkWorking {
			current, e := os.ReadFile(filepath.Join(root, filepath.FromSlash(path)))
			if e != nil || !bytes.Equal(b, current) {
				return nil, fmt.Errorf("uncommitted producer source: %s", path)
			}
		}
	}
	return out, nil
}

// Schema 1 retains its original fixed source scope and package command. Schema
// 2 is an explicitly selected producer contract; it cannot be inferred from a
// current verifier or retroactively assigned to a historical receipt.
func validateProducerVersion(r receipt) error {
	switch r.Schema {
	case 1:
		if r.ProducerContract != "" || r.GoInventory != nil || r.DriverBuild != nil {
			return errors.New("historical receipt cannot claim strengthened producer provenance")
		}
	case 2:
		if r.ProducerContract != strengthenedGoContract || r.GoInventory == nil || r.DriverBuild == nil {
			return errors.New("unknown or incomplete strengthened producer contract")
		}
	default:
		return errors.New("unknown receipt schema/producer contract")
	}
	return nil
}

func receiptSourceIdentities(root string, r receipt, checkWorking bool) (map[string]string, error) {
	if e := validateProducerVersion(r); e != nil {
		return nil, e
	}
	sources, e := sourceIdentities(root, r.Producer, r.Profile, r.Hosted["GITHUB_ACTIONS"] == "true", checkWorking)
	if e != nil {
		return nil, e
	}
	if r.Schema == 1 {
		if e = validateHistoricalGoInventory(root, r.Producer, r.GOOS, r.GOARCH); e != nil {
			return nil, e
		}
		return sources, nil
	}
	inventory, e := inspectGoSourceInventory(root, r.Producer, r.GOOS, r.GOARCH, checkWorking)
	if e != nil {
		return nil, e
	}
	if !reflect.DeepEqual(inventory, *r.GoInventory) || !reflect.DeepEqual(inventory, r.DriverBuild.Inventory) || r.DriverBuild.Workspace != r.Workspace {
		return nil, errors.New("capture driver/model source inventories are disconnected")
	}
	if e = validateGoDriverBuild(root, inventory, *r.DriverBuild, checkWorking); e != nil {
		return nil, e
	}
	for name, hash := range goInventorySources(inventory) {
		sources[name] = hash
	}
	return sources, nil
}

// Strict decoding rejects unknown/missing fields, duplicate object keys and
// numeric coercions. Receipt values are data, never executable commands.
func decodeExact(raw []byte, target any) error {
	if e := rejectDuplicateKeys(raw); e != nil {
		return e
	}
	d := json.NewDecoder(bytes.NewReader(raw))
	d.DisallowUnknownFields()
	if e := d.Decode(target); e != nil {
		return e
	}
	var extra any
	if d.Decode(&extra) != io.EOF {
		return errors.New("trailing JSON")
	}
	var a, b any
	da := json.NewDecoder(bytes.NewReader(raw))
	da.UseNumber()
	if e := da.Decode(&a); e != nil {
		return e
	}
	canonical, e := json.Marshal(target)
	if e != nil {
		return e
	}
	db := json.NewDecoder(bytes.NewReader(canonical))
	db.UseNumber()
	if e = db.Decode(&b); e != nil {
		return e
	}
	if !reflect.DeepEqual(a, b) {
		return errors.New("missing fields or coerced JSON representation")
	}
	return nil
}
func rejectDuplicateKeys(raw []byte) error {
	d := json.NewDecoder(bytes.NewReader(raw))
	d.UseNumber()
	var value func() error
	value = func() error {
		token, e := d.Token()
		if e != nil {
			return e
		}
		delimiter, ok := token.(json.Delim)
		if !ok {
			return nil
		}
		switch delimiter {
		case '{':
			keys := map[string]bool{}
			for d.More() {
				key, e := d.Token()
				if e != nil {
					return e
				}
				s, ok := key.(string)
				if !ok || keys[s] {
					return errors.New("duplicate or invalid object key")
				}
				keys[s] = true
				if e = value(); e != nil {
					return e
				}
			}
			end, e := d.Token()
			if e != nil || end != json.Delim('}') {
				return errors.New("object termination")
			}
		case '[':
			for d.More() {
				if e = value(); e != nil {
					return e
				}
			}
			end, e := d.Token()
			if e != nil || end != json.Delim(']') {
				return errors.New("array termination")
			}
		default:
			return errors.New("unexpected delimiter")
		}
		return nil
	}
	if e := value(); e != nil {
		return e
	}
	if _, e := d.Token(); e != io.EOF {
		return errors.New("trailing JSON")
	}
	return nil
}
func jsonWrite(path string, v any) error {
	b, e := json.MarshalIndent(v, "", "  ")
	if e != nil {
		return e
	}
	return os.WriteFile(path, append(b, '\n'), 0644)
}
func profilePlatform(profile string) (string, string, error) {
	switch profile {
	case "windows-release":
		return "windows", "amd64", nil
	case "darwin-release", "darwin-asan":
		return "darwin", "arm64", nil
	case "linux-portability":
		return "linux", "amd64", nil
	case "model-go":
		return runtime.GOOS, runtime.GOARCH, nil
	default:
		return "", "", fmt.Errorf("unknown profile %q", profile)
	}
}
func instrumentation(profile string) string {
	if profile == "darwin-asan" {
		return "ASan+UBSan: standalone native.cpp and executed paths only; no leak, race, Forge, system-library or kernel qualification"
	}
	return "none"
}
func envMap() map[string]string {
	out := map[string]string{}
	for _, k := range []string{"VCToolsVersion", "WindowsSDKVersion", "ImageOS", "ImageVersion", "RUNNER_OS", "RUNNER_ARCH", "SDKROOT", "MACOSX_DEPLOYMENT_TARGET", "CPATH", "CPLUS_INCLUDE_PATH", "LIBRARY_PATH", "DYLD_LIBRARY_PATH", "LD_PRELOAD", "DEVELOPER_DIR", "ASAN_OPTIONS", "UBSAN_OPTIONS", "LSAN_OPTIONS"} {
		out[k] = os.Getenv(k)
	}
	return out
}
func hostedMap() map[string]string {
	out := map[string]string{}
	for _, k := range []string{"GITHUB_ACTIONS", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "GITHUB_JOB", "GITHUB_EVENT_NAME", "GITHUB_SHA", "GITHUB_WORKFLOW_REF", "GITHUB_HEAD_REF", "GITHUB_REPOSITORY"} {
		out[k] = os.Getenv(k)
	}
	out["event_head"] = ""
	out["event_base"] = ""
	out["event_number"] = ""
	if p := os.Getenv("GITHUB_EVENT_PATH"); p != "" {
		raw, e := os.ReadFile(p)
		if e == nil {
			var event struct {
				Number      int `json:"number"`
				PullRequest struct {
					Head struct {
						SHA string `json:"sha"`
					} `json:"head"`
					Base struct {
						SHA string `json:"sha"`
					} `json:"base"`
				} `json:"pull_request"`
			}
			if json.Unmarshal(raw, &event) == nil {
				out["event_head"] = event.PullRequest.Head.SHA
				if event.Number > 0 {
					out["event_number"] = strconv.Itoa(event.Number)
				}
				out["event_base"] = event.PullRequest.Base.SHA
			}
		}
	}
	return out
}
func planned(name, cwd string, args []string, timeout int, env map[string]string) commandRecord {
	return commandRecord{Name: name, Argv: args, Cwd: cwd, TimeoutSeconds: timeout, Environment: env}
}
func run(c commandRecord) commandRecord {
	ctx, cancel := context.WithTimeout(context.Background(), time.Duration(c.TimeoutSeconds)*time.Second)
	defer cancel()
	cmd := exec.CommandContext(ctx, c.Argv[0], c.Argv[1:]...)
	cmd.Dir = c.Cwd
	inherited := os.Environ()
	for k, v := range c.Environment {
		prefix := k + "="
		filtered := inherited[:0]
		for _, entry := range inherited {
			if !strings.EqualFold(strings.SplitN(entry, "=", 2)[0], k) {
				filtered = append(filtered, entry)
			}
		}
		inherited = append(filtered, prefix+v)
	}
	cmd.Env = inherited
	var stdout, stderr bytes.Buffer
	cmd.Stdout = &stdout
	cmd.Stderr = &stderr
	e := cmd.Run()
	c.Exit = 0
	if e != nil {
		c.Exit = -1
		var exit *exec.ExitError
		if errors.As(e, &exit) {
			c.Exit = exit.ExitCode()
		} else {
			stderr.WriteString(e.Error())
		}
	}
	c.TimedOut = ctx.Err() == context.DeadlineExceeded
	c.Stdout = stdout.String()
	c.Stderr = stderr.String()
	return c
}
func baseEnvironment() map[string]string {
	return map[string]string{"CL": "", "_CL_": "", "CFLAGS": "", "CXXFLAGS": "", "LDFLAGS": "", "ASAN_OPTIONS": "", "UBSAN_OPTIONS": "", "LSAN_OPTIONS": ""}
}
func prefixCommands(r receipt) []commandRecord {
	env := baseEnvironment()
	out := []commandRecord{}
	add := func(name string, args ...string) { out = append(out, planned(name, r.Workspace, args, 30, env)) }
	add("go-identity", "go", "version")
	switch r.GOOS {
	case "windows":
		add("host-identity", "powershell", "-NoProfile", "-Command", "[System.Environment]::OSVersion.VersionString; [System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture")
	default:
		add("host-identity", "uname", "-srm")
	}
	if r.Profile == "model-go" {
		return out
	}
	switch r.GOOS {
	case "windows":
		add("compiler-identity", "cl", "/?")
	case "darwin":
		add("compiler-identity", "/usr/bin/clang++", "--version")
		add("os-identity", "sw_vers")
		add("sdk-path", "xcrun", "--sdk", "macosx", "--show-sdk-path")
		add("sdk-identity", "xcrun", "--sdk", "macosx", "--show-sdk-version")
		add("sdk-build-identity", "xcrun", "--sdk", "macosx", "--show-sdk-build-version")
		add("xcode-identity", "xcodebuild", "-version")
	case "linux":
		add("compiler-identity", "g++", "--version")
	}
	return out
}
func hostPath(r receipt, parts ...string) string {
	for i := range parts {
		parts[i] = strings.ReplaceAll(parts[i], "\\", "/")
	}
	p := path.Join(parts...)
	if r.GOOS == "windows" {
		p = strings.ReplaceAll(p, "/", "\\")
	}
	return p
}
func binaryPath(r receipt) string {
	suffix := ""
	if r.GOOS == "windows" {
		suffix = ".exe"
	}
	return hostPath(r, r.Output, "net1-probe"+suffix)
}
func buildCommand(r receipt) (commandRecord, error) {
	env := baseEnvironment()
	binary := binaryPath(r)
	if r.Profile == "model-go" {
		if r.Schema == 2 {
			if e := validateProducerVersion(r); e != nil {
				return commandRecord{}, e
			}
			return explicitGoBuildCommand(*r.GoInventory, hostPath(r, r.Workspace, scopeRoot, "tool"), binary), nil
		}
		env["GOWORK"] = "off"
		env["GOFLAGS"] = ""
		env["CGO_ENABLED"] = "0"
		return planned("build", hostPath(r, r.Workspace, scopeRoot, "tool"), []string{"go", "build", "-trimpath", "-o", binary, "."}, 120, env), nil
	}
	source := hostPath(r, r.Workspace, scopeRoot, "native.cpp")
	if r.GOOS == "windows" {
		return planned("build", r.Workspace, []string{"cl", "/nologo", "/std:c++17", "/EHsc", "/W4", "/WX", "/O2", source, "/Fe:" + binary, "/Fo:" + hostPath(r, r.Output, "native.obj"), "Ws2_32.lib"}, 120, env), nil
	}
	compiler := "g++"
	if r.GOOS == "darwin" {
		compiler = "/usr/bin/clang++"
	}
	args := []string{compiler, "-std=c++17", "-Wall", "-Wextra", "-Werror", "-pthread"}
	if r.Profile == "darwin-asan" {
		args = append(args, "-O1", "-g", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-fno-omit-frame-pointer")
	} else {
		args = append(args, "-O2")
	}
	if r.GOOS == "darwin" {
		sdk := ""
		for _, c := range r.Commands {
			if c.Name == "sdk-path" {
				sdk = strings.TrimSpace(c.Stdout)
			}
		}
		if sdk == "" || !strings.HasPrefix(sdk, "/") {
			return commandRecord{}, errors.New("missing absolute SDK path")
		}
		args = append(args, "-isysroot", sdk)
	}
	args = append(args, source, "-o", binary)
	return planned("build", r.Workspace, args, 120, env), nil
}
func executeCommand(r receipt) commandRecord {
	env := baseEnvironment()
	if r.Profile == "darwin-asan" {
		env["ASAN_OPTIONS"] = "detect_leaks=0:halt_on_error=1"
		env["UBSAN_OPTIONS"] = "halt_on_error=1:print_stacktrace=1"
	}
	args := []string{binaryPath(r)}
	if r.Profile == "model-go" {
		args = append(args, "model")
	}
	return planned("execute", r.Workspace, args, 90, env)
}
func commandOK(c commandRecord) bool { return c.Exit == 0 && !c.TimedOut }

const firstNetworkingProducer = "f4cfc249ea77f25c4431c8571d36a0ea489fad23"
const firstNativeSourceSHA256 = "edcfd4ef9d1c48678b5844041ed4a16140b93fa838700c59f87204f634a3a67e"
const secondNetworkingProducer = "1bb869aef76ee64ef7f4260243d65ec5bba1a964"

func nativeSourceSchema(source []byte, recordedHash string) (int, error) {
	if digest(source) != recordedHash {
		return 0, errors.New("native schema source digest")
	}
	if recordedHash == firstNativeSourceSHA256 {
		return 1, nil
	}
	// This explicit source-version marker is part of the reviewed current
	// specimen contract. It is not inferred from observations or executed code.
	marker := regexp.MustCompile(`(?m)^\s*constexpr int observationSchema = 2;\s*$`)
	if len(marker.FindAll(source, -1)) != 1 {
		return 0, errors.New("unregistered native producer schema contract")
	}
	return 2, nil
}
func validateNativeSourceSchema(root string, r receipt, raw []byte) error {
	if r.Profile == "model-go" {
		return nil
	}
	source, e := git(root, "show", r.Producer+":"+scopeRoot+"/native.cpp")
	if e != nil {
		return e
	}
	schema, e := nativeSourceSchema(source, r.Sources[scopeRoot+"/native.cpp"])
	if e != nil {
		return e
	}
	if len(raw) == 0 {
		return nil
	}
	if raw[len(raw)-1] != '\n' {
		return errors.New("native schema contract has incomplete observation")
	}
	for _, line := range bytes.Split(raw[:len(raw)-1], []byte{'\n'}) {
		var row nativeRow
		if e = decodeExact(line, &row); e != nil {
			return e
		}
		if row.Schema != schema {
			return errors.New("native observation schema differs from committed producer")
		}
	}
	return nil
}
func isFirstDarwinSemanticFailure(r receipt) bool {
	return r.Producer == firstNetworkingProducer && (r.Profile == "darwin-release" || r.Profile == "darwin-asan") && r.FailureStage == "semantics"
}
func validateFirstDarwinSemanticFailure(r receipt, raw []byte) (int, error) {
	// Audited original source identities select this one historical rejection.
	// The corrected characterizations validate every row, while the original
	// first-failing predicate remains independently evaluated below.
	hashes := map[string]string{
		scopeRoot + "/native.cpp":               firstNativeSourceSHA256,
		scopeRoot + "/tool/native_semantics.go": "a68f92e3cb1b7d7eaff8cca90aaf9f5d399f87ccecb862e8ebc7578e3f1c6c51",
		scopeRoot + "/tool/qualify.go":          "bdfd26b5bfa40ebf7f5dbfad072c4bbb94dbfdd7000835e5afc8008ae5bfbac5",
	}
	for name, hash := range hashes {
		if r.Sources[name] != hash {
			return 0, errors.New("unsupported first-Darwin historical producer contract")
		}
	}
	const originalReason = "NET-H01: invalid accepted TCP_NODELAY observation"
	if !isFirstDarwinSemanticFailure(r) || r.Outcome != "failed" || r.Failure != originalReason || string(r.Observations) != "null" {
		return 0, errors.New("first-Darwin original semantic-failure outcome/reason")
	}
	count, e := validateNative(raw, r.Profile, true)
	if e != nil {
		return 0, fmt.Errorf("first-Darwin failed-capture characterization: %w", e)
	}
	if count != 10 {
		return 0, errors.New("first-Darwin original ten-row inventory")
	}
	lines := bytes.Split(raw[:len(raw)-1], []byte{'\n'})
	var endpoint nativeRow
	for index, line := range lines {
		var row nativeRow
		if e = decodeExact(line, &row); e != nil {
			return 0, e
		}
		if row.Schema != 1 {
			return 0, errors.New("first-Darwin original observation schema")
		}
		if index == 1 {
			endpoint = row
		}
	}
	if endpoint.Scenario != "NET-H01" {
		return 0, errors.New("first-Darwin original first-failing scenario")
	}
	var value int64
	if e = decodeExact(endpoint.Values["accepted_nodelay"], &value); e != nil {
		return 0, e
	}
	// Exact original f4 clause: noDelay == 0 || noDelay == 1. The preceding
	// ABI/endpoint obligations are also checked by the complete typed replay.
	// Nonzero native Boolean bit representation must not rewrite that failure.
	if value == 0 || value == 1 {
		return 0, errors.New("first-Darwin original Boolean rejection no longer reproduced")
	}
	return count, nil
}

func isSecondDarwinSemanticFailure(r receipt) bool {
	return r.Producer == secondNetworkingProducer && (r.Profile == "darwin-release" || r.Profile == "darwin-asan") && r.FailureStage == "semantics"
}
func validateSecondDarwinSemanticFailure(r receipt, raw []byte) (int, error) {
	hashes := map[string]string{
		scopeRoot + "/native.cpp":               "83b2a9878a9bdb046f3c204c28872545dae00887db22b43be8d353459dd5b986",
		scopeRoot + "/tool/native_semantics.go": "00e9956915367b2cff8b1505d63b9cd22f5123388c133740837824a0ddf489c6",
		scopeRoot + "/tool/qualify.go":          "72d0b16dae963839202989dd6ccc7689dffc2fdbb279d2d3c02bf79878b4c0ad",
	}
	for name, hash := range hashes {
		if r.Sources[name] != hash {
			return 0, errors.New("unsupported second-Darwin historical producer contract")
		}
	}
	const originalReason = "NET-H02b: failed_getpeername does not report the expected native failure"
	if !isSecondDarwinSemanticFailure(r) || r.Outcome != "failed" || r.Failure != originalReason || string(r.Observations) != "null" {
		return 0, errors.New("second-Darwin original semantic-failure outcome/reason")
	}
	count, e := validateNative(raw, r.Profile, true)
	if e != nil {
		return 0, fmt.Errorf("second-Darwin failed-capture characterization: %w", e)
	}
	if count != 11 {
		return 0, errors.New("second-Darwin original eleven-row inventory")
	}
	lines := bytes.Split(raw[:len(raw)-1], []byte{'\n'})
	var refusal nativeRow
	if e = decodeExact(lines[4], &refusal); e != nil {
		return 0, e
	}
	if refusal.Schema != 2 || refusal.Scenario != "NET-H02b" {
		return 0, errors.New("second-Darwin original first-failing scenario/schema")
	}
	var result, nativeError int64
	if e = decodeExact(refusal.Values["failed_getpeername_return"], &result); e != nil {
		return 0, e
	}
	if e = decodeExact(refusal.Values["failed_getpeername_error"], &nativeError); e != nil {
		return 0, e
	}
	// Original 1bb errorIs("failed_getpeername", 57) required exactly -1/57.
	// The recorded terminal refusal returned -1/22; all other rows and fields
	// are independently checked above. The original failed outcome survives.
	if result == -1 && nativeError == 57 {
		return 0, errors.New("second-Darwin original peer-error rejection no longer reproduced")
	}
	return count, nil
}

func normalized(raw []byte, profile string, complete bool) (json.RawMessage, int, error) {
	if profile == "model-go" {
		n, e := validateModel(raw)
		if e != nil {
			return nil, 0, e
		}
		var v any
		d := json.NewDecoder(bytes.NewReader(raw))
		d.UseNumber()
		if e = d.Decode(&v); e != nil {
			return nil, 0, e
		}
		b, e := json.Marshal(v)
		return b, n, e
	}
	n, e := validateNative(raw, profile, complete)
	if e != nil {
		return nil, 0, e
	}
	rows := []any{}
	for _, line := range bytes.Split(bytes.TrimSpace(raw), []byte{'\n'}) {
		if len(bytes.TrimSpace(line)) == 0 {
			continue
		}
		var v any
		d := json.NewDecoder(bytes.NewReader(line))
		d.UseNumber()
		if e = d.Decode(&v); e != nil {
			return nil, 0, e
		}
		rows = append(rows, v)
	}
	b, e := json.Marshal(rows)
	return b, n, e
}

func normalizedForReceipt(raw []byte, r receipt, complete bool) (json.RawMessage, int, error) {
	if e := validateProducerVersion(r); e != nil {
		return nil, 0, e
	}
	if r.Profile != "model-go" || r.Schema == 1 {
		return normalized(raw, r.Profile, complete)
	}
	n, e := validateModelV3(raw)
	if e != nil {
		return nil, 0, e
	}
	var decoded any
	d := json.NewDecoder(bytes.NewReader(raw))
	d.UseNumber()
	if e = d.Decode(&decoded); e != nil {
		return nil, 0, e
	}
	encoded, e := json.Marshal(decoded)
	return encoded, n, e
}

func capture(profile, output, driverBuildPath string) error {
	root, e := repository()
	if e != nil {
		return e
	}
	output, e = filepath.Abs(output)
	if e != nil {
		return e
	}
	if _, e = os.Stat(output); !errors.Is(e, os.ErrNotExist) {
		return fmt.Errorf("capture output must not exist: %s", output)
	}
	if e = os.MkdirAll(output, 0755); e != nil {
		return e
	}
	revision, e := git(root, "rev-parse", "HEAD")
	if e != nil {
		return e
	}
	r := receipt{Schema: 2, ProducerContract: strengthenedGoContract, CaptureID: filepath.Base(output), Profile: profile, Producer: strings.TrimSpace(string(revision)), Workspace: root, Output: output, GOOS: runtime.GOOS, GOARCH: runtime.GOARCH, HostEnvironment: envMap(), Hosted: hostedMap(), Commands: []commandRecord{}, Sources: map[string]string{}, Instrumentation: instrumentation(profile), Observations: json.RawMessage("null"), Outcome: "failed"}
	r.CaptureID = profile + "-" + r.Producer[:12]
	if r.Hosted["GITHUB_ACTIONS"] == "true" {
		r.CaptureID += "-run" + r.Hosted["GITHUB_RUN_ID"] + "-attempt" + r.Hosted["GITHUB_RUN_ATTEMPT"]
	} else {
		r.CaptureID += "-" + filepath.Base(output)
	}
	fail := func(stage string, cause error) error {
		r.FailureStage = stage
		r.Failure = cause.Error()
		if e := jsonWrite(filepath.Join(output, "receipt.json"), r); e != nil {
			return e
		}
		return cause
	}
	host, arch, e := profilePlatform(profile)
	if e != nil {
		return fail("source-admission", e)
	}
	if r.GOOS != host || r.GOARCH != arch {
		return fail("host-admission", fmt.Errorf("profile requires %s/%s, observed %s/%s", host, arch, r.GOOS, r.GOARCH))
	}
	if driverBuildPath == "" {
		return fail("source-admission", errors.New("authoritative capture requires the committed bootstrap launcher and --driver-build record"))
	}
	proofBytes, e := os.ReadFile(driverBuildPath)
	if e != nil {
		return fail("source-admission", e)
	}
	var proof goDriverBuild
	if e = decodeExact(proofBytes, &proof); e != nil {
		return fail("source-admission", e)
	}
	r.GoInventory = &proof.Inventory
	r.DriverBuild = &proof
	r.Sources, e = receiptSourceIdentities(root, r, true)
	if e != nil {
		return fail("source-admission", e)
	}
	if r.Hosted["GITHUB_ACTIONS"] == "true" {
		contract := producerContract{Producer: r.Producer, Profile: r.Profile, Sources: r.Sources, Workflow: workflowFor(r.Profile), Version: r.ProducerContract, GoInventory: r.GoInventory}
		if e = validateHosted(root, r, contract); e != nil {
			return fail("hosted-admission", e)
		}
	}
	for _, c := range prefixCommands(r) {
		observed := run(c)
		r.Commands = append(r.Commands, observed)
		if !commandOK(observed) {
			return fail(c.Name, fmt.Errorf("%s exit=%d timeout=%t", c.Name, observed.Exit, observed.TimedOut))
		}
	}
	if e = validateHost(r); e != nil {
		return fail("host-admission", e)
	}
	build, e := buildCommand(r)
	if e != nil {
		return fail("build-contract", e)
	}
	r.Commands = append(r.Commands, run(build))
	if !commandOK(r.Commands[len(r.Commands)-1]) {
		return fail("build", errors.New("native/model build did not complete successfully"))
	}
	binary, e := os.ReadFile(binaryPath(r))
	if e != nil {
		return fail("binary-identity", e)
	}
	r.BinarySHA256 = digest(binary)
	execution := run(executeCommand(r))
	r.Commands = append(r.Commands, execution)
	// Preserve independently valid completed observations even when execution
	// diagnostics reject an otherwise successful process result.
	if observations, _, observationError := normalizedForReceipt([]byte(execution.Stdout), r, false); observationError == nil {
		r.Observations = observations
	}
	if !commandOK(execution) {
		return fail("execute", fmt.Errorf("execute exit=%d timeout=%t", execution.Exit, execution.TimedOut))
	}
	if e = validateExecutionDiagnostics(execution); e != nil {
		return fail(executionDiagnosticFailureStage, e)
	}
	if e = validateNativeSourceSchema(root, r, []byte(execution.Stdout)); e != nil {
		r.Observations = json.RawMessage("null")
		return fail("semantics", e)
	}
	r.Observations, _, e = normalizedForReceipt([]byte(execution.Stdout), r, true)
	if e != nil {
		r.Observations = json.RawMessage("null")
		return fail("semantics", e)
	}
	if _, e = receiptSourceIdentities(root, r, true); e != nil {
		return fail("source-admission", fmt.Errorf("producer changed during capture: %w", e))
	}
	r.Outcome = "passed"
	if e = jsonWrite(filepath.Join(output, "receipt.json"), r); e != nil {
		return e
	}
	fmt.Printf("captured %s at %s\n", profile, r.Producer)
	return nil
}

func outputOf(r receipt, name string) string {
	for _, c := range r.Commands {
		if c.Name == name {
			return c.Stdout + c.Stderr
		}
	}
	return ""
}
func exactMapKeys(values map[string]string, keys []string) bool {
	if len(values) != len(keys) {
		return false
	}
	for _, key := range keys {
		if _, exists := values[key]; !exists {
			return false
		}
	}
	return true
}
func validateHost(r receipt) error {
	if !exactMapKeys(r.HostEnvironment, []string{"VCToolsVersion", "WindowsSDKVersion", "ImageOS", "ImageVersion", "RUNNER_OS", "RUNNER_ARCH", "SDKROOT", "MACOSX_DEPLOYMENT_TARGET", "CPATH", "CPLUS_INCLUDE_PATH", "LIBRARY_PATH", "DYLD_LIBRARY_PATH", "LD_PRELOAD", "DEVELOPER_DIR", "ASAN_OPTIONS", "UBSAN_OPTIONS", "LSAN_OPTIONS"}) {
		return errors.New("host environment inventory")
	}
	if !exactMapKeys(r.Hosted, []string{"GITHUB_ACTIONS", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "GITHUB_JOB", "GITHUB_EVENT_NAME", "GITHUB_SHA", "GITHUB_WORKFLOW_REF", "GITHUB_HEAD_REF", "GITHUB_REPOSITORY", "event_head", "event_base", "event_number"}) {
		return errors.New("hosted metadata inventory")
	}
	host, arch, e := profilePlatform(r.Profile)
	if e != nil {
		return e
	}
	if r.Profile == "model-go" {
		host = r.GOOS
		arch = r.GOARCH
		if host != "linux" && host != "darwin" && host != "windows" {
			return errors.New("model platform")
		}
		if arch != "amd64" && arch != "arm64" {
			return errors.New("model architecture")
		}
	}
	if r.GOOS != host || r.GOARCH != arch {
		return errors.New("profile/platform/ABI mismatch")
	}
	if r.Instrumentation != instrumentation(r.Profile) {
		return errors.New("instrumentation contract")
	}
	goIdentity := outputOf(r, "go-identity")
	if strings.TrimSpace(goIdentity) != "go version go1.26.5 "+r.GOOS+"/"+r.GOARCH {
		return errors.New("Go identity/profile")
	}
	hostIdentity := outputOf(r, "host-identity")
	switch r.GOOS {
	case "windows":
		if !strings.Contains(hostIdentity, "Windows") || !strings.Contains(strings.ToUpper(hostIdentity), "X64") {
			return errors.New("Windows host identity")
		}
	case "darwin":
		if !strings.Contains(hostIdentity, "Darwin") || !strings.Contains(hostIdentity, "arm64") {
			return errors.New("Darwin host identity")
		}
	case "linux":
		if !strings.Contains(hostIdentity, "Linux") || !strings.Contains(hostIdentity, "x86_64") {
			return errors.New("Linux host identity")
		}
	}
	for _, k := range []string{"CPATH", "CPLUS_INCLUDE_PATH", "LIBRARY_PATH", "DYLD_LIBRARY_PATH", "LD_PRELOAD"} {
		if r.HostEnvironment[k] != "" {
			return fmt.Errorf("unadmitted inherited environment %s", k)
		}
	}
	if r.Profile == "model-go" {
		return nil
	}
	compiler := outputOf(r, "compiler-identity")
	switch r.GOOS {
	case "windows":
		if !strings.Contains(compiler, "Microsoft") || !strings.Contains(compiler, "19.44.") || !strings.Contains(compiler, "x64") {
			return errors.New("MSVC 19.44 x64 identity")
		}
		if strings.TrimRight(r.HostEnvironment["VCToolsVersion"], "\\/") != "14.44.35207" || strings.TrimRight(r.HostEnvironment["WindowsSDKVersion"], "\\/") != "10.0.26100.0" {
			return errors.New("Windows toolset/SDK identity")
		}
	case "darwin":
		// Bounded historical tuple audited from cmake/ci_host.py baseline.
		// A new host is a separately admitted profile, not an implicit regex match.
		if strings.SplitN(compiler, "\n", 2)[0] != "Apple clang version 21.0.0 (clang-2100.1.1.101)" || !strings.Contains(compiler, "arm64-apple-darwin") {
			return errors.New("Apple baseline compiler/target identity")
		}
		osIdentity := outputOf(r, "os-identity")
		if !regexp.MustCompile(`(?m)^ProductVersion:\s+26\.`).MatchString(osIdentity) || !regexp.MustCompile(`(?m)^BuildVersion:\s+25G332\s*$`).MatchString(osIdentity) {
			return errors.New("macOS baseline version/build identity")
		}
		if strings.TrimSpace(outputOf(r, "sdk-identity")) != "26.5" || strings.TrimSpace(outputOf(r, "sdk-build-identity")) != "25F70" {
			return errors.New("baseline SDK version/build identity")
		}
		if strings.TrimSpace(outputOf(r, "xcode-identity")) != "Xcode 26.6\nBuild version 17F113" {
			return errors.New("baseline Xcode identity")
		}
		developer := "/Applications/Xcode_26.6.app/Contents/Developer"
		sdk := strings.TrimSpace(outputOf(r, "sdk-path"))
		if r.HostEnvironment["DEVELOPER_DIR"] != developer || !strings.HasPrefix(sdk, developer+"/Platforms/MacOSX.platform/Developer/SDKs/MacOSX") || !strings.HasSuffix(sdk, ".sdk") {
			return errors.New("effective baseline developer/SDK path")
		}
		if r.HostEnvironment["ImageOS"] != "macos26" {
			return errors.New("baseline Darwin hosted image")
		}
	case "linux":
		if !strings.Contains(compiler, "g++") || !strings.Contains(compiler, "Free Software Foundation") {
			return errors.New("GNU compiler identity")
		}
	}
	return nil
}
func sameCommand(actual, expected commandRecord) bool {
	return actual.Name == expected.Name && reflect.DeepEqual(actual.Argv, expected.Argv) && actual.Cwd == expected.Cwd && actual.TimeoutSeconds == expected.TimeoutSeconds && reflect.DeepEqual(actual.Environment, expected.Environment)
}
func validSHA(s string, n int) bool {
	return len(s) == n && regexp.MustCompile(`^[0-9a-f]+$`).MatchString(s)
}
func validateHosted(root string, r receipt, contract producerContract) error {
	if r.Hosted["GITHUB_ACTIONS"] != "true" {
		if r.Profile != "model-go" && r.Profile != "linux-portability" {
			return errors.New("native qualification requires registered hosted provenance")
		}
		if contract.Workflow != "" {
			return errors.New("local contract workflow")
		}
		return nil
	}
	for _, k := range []string{"GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT"} {
		n, e := strconv.ParseUint(r.Hosted[k], 10, 64)
		if e != nil || n == 0 {
			return fmt.Errorf("hosted %s", k)
		}
	}
	if r.Hosted["GITHUB_JOB"] == "" || r.Hosted["GITHUB_REPOSITORY"] != "RecastIR/forge" || r.Hosted["GITHUB_EVENT_NAME"] != "pull_request" {
		return errors.New("hosted event/repository/job")
	}
	expectedJob := map[string]string{"windows-release": "windows", "darwin-release": "macos-dev", "darwin-asan": "macos-sanitize"}[r.Profile]
	if expectedJob == "" || r.Hosted["GITHUB_JOB"] != expectedJob {
		return errors.New("hosted profile/job relationship")
	}
	workflow := workflowFor(r.Profile)
	number, parseError := strconv.ParseUint(r.Hosted["event_number"], 10, 64)
	if parseError != nil || number == 0 || strconv.FormatUint(number, 10) != r.Hosted["event_number"] {
		return errors.New("hosted pull request number")
	}
	expectedWorkflowRef := "RecastIR/forge/" + workflow + "@refs/pull/" + r.Hosted["event_number"] + "/merge"
	if contract.Workflow != workflow || r.Hosted["GITHUB_WORKFLOW_REF"] != expectedWorkflowRef {
		return errors.New("hosted workflow ref/event relationship")
	}
	if r.Hosted["event_head"] != r.Producer {
		return errors.New("hosted checkout is not event head")
	}
	sha := r.Hosted["GITHUB_SHA"]
	if !validSHA(sha, 40) {
		return errors.New("hosted event SHA")
	}
	base := r.Hosted["event_base"]
	if !validSHA(base, 40) {
		return errors.New("hosted base SHA")
	}
	parentsRaw, e := git(root, "show", "--no-patch", "--format=%P", sha)
	if e != nil {
		return fmt.Errorf("hosted synthetic merge object unavailable: %w", e)
	}
	parents := strings.Fields(string(parentsRaw))
	if len(parents) != 2 || parents[0] != base || parents[1] != r.Producer || sha == r.Producer {
		return errors.New("hosted synthetic merge direct base/head relationship")
	}
	// The workflow and composite actions ran from the event merge, while the
	// specimen checkout is the explicit producer. Their executable policy bytes
	// must agree; an ancestor relationship alone is insufficient.
	for _, file := range scope(r.Profile, true) {
		if !strings.HasPrefix(file, ".github/") && file != "cmake/ci_host.py" {
			continue
		}
		executed, e := git(root, "show", sha+":"+file)
		if e != nil {
			return e
		}
		producer, e := git(root, "show", r.Producer+":"+file)
		if e != nil {
			return e
		}
		if !bytes.Equal(executed, producer) {
			return fmt.Errorf("hosted executed policy differs from producer: %s", file)
		}
	}
	return nil
}
func validateReceipt(root string, r receipt, contract producerContract) (int, error) {
	if e := validateProducerVersion(r); e != nil {
		return 0, e
	}
	if e := validateGoContractSelection(r.Schema, r.ProducerContract, contract.Version); e != nil {
		return 0, e
	}
	if !reflect.DeepEqual(r.GoInventory, contract.GoInventory) {
		return 0, errors.New("registered producer Go inventory mismatch")
	}
	if r.CaptureID == "" || !validSHA(r.Producer, 40) {
		return 0, errors.New("receipt identity/schema")
	}
	expectedID := r.Profile + "-" + r.Producer[:12]
	if r.Hosted["GITHUB_ACTIONS"] == "true" {
		expectedID += "-run" + r.Hosted["GITHUB_RUN_ID"] + "-attempt" + r.Hosted["GITHUB_RUN_ATTEMPT"]
	} else {
		expectedID += "-" + path.Base(strings.ReplaceAll(r.Output, "\\", "/"))
	}
	if r.CaptureID != expectedID {
		return 0, errors.New("registered capture identity does not match producer/event")
	}
	for _, directory := range []string{r.Workspace, r.Output} {
		normalizedPath := strings.ReplaceAll(directory, "\\", "/")
		if r.GOOS == "windows" {
			if !regexp.MustCompile(`^[A-Za-z]:/`).MatchString(normalizedPath) {
				return 0, errors.New("Windows command directory identity")
			}
		} else if !strings.HasPrefix(normalizedPath, "/") {
			return 0, errors.New("absolute command directory identity")
		}
		if path.Clean(normalizedPath) != normalizedPath {
			return 0, errors.New("unclean command directory identity")
		}
	}
	if r.Producer != contract.Producer || r.Profile != contract.Profile || !reflect.DeepEqual(r.Sources, contract.Sources) {
		return 0, errors.New("audited historical producer contract")
	}
	sources, e := receiptSourceIdentities(root, r, false)
	if e != nil {
		return 0, e
	}
	if !reflect.DeepEqual(sources, r.Sources) {
		return 0, errors.New("historical source provenance")
	}
	if e = validateHosted(root, r, contract); e != nil {
		return 0, e
	}
	if r.Outcome != "passed" && r.Outcome != "failed" {
		return 0, errors.New("unknown outcome")
	}
	diagnosticFailure := r.Schema == 2 && r.FailureStage == executionDiagnosticFailureStage
	if r.Outcome == "failed" && r.FailureStage != "build" && r.FailureStage != "execute" && r.FailureStage != "semantics" && !diagnosticFailure {
		return 0, fmt.Errorf("unsupported historical failure contract: %s", r.FailureStage)
	}
	prefix := prefixCommands(r)
	if len(r.Commands) < len(prefix) {
		return 0, errors.New("incomplete host/toolchain stages: unsupported failure contract")
	}
	for i, p := range prefix {
		if !sameCommand(r.Commands[i], p) || !commandOK(r.Commands[i]) {
			return 0, fmt.Errorf("historical command contract: %s", p.Name)
		}
	}
	if e = validateHost(r); e != nil {
		return 0, e
	}
	build, e := buildCommand(r)
	if e != nil {
		return 0, e
	}
	if len(r.Commands) <= len(prefix) || !sameCommand(r.Commands[len(prefix)], build) {
		return 0, errors.New("historical build command contract")
	}
	observedBuild := r.Commands[len(prefix)]
	if r.FailureStage == "build" {
		if r.Outcome != "failed" || len(r.Commands) != len(prefix)+1 || commandOK(observedBuild) || r.Failure == "" || r.BinarySHA256 != "" || string(r.Observations) != "null" {
			return 0, errors.New("failed build stage/observation contract")
		}
		if observedBuild.Stdout == "" && observedBuild.Stderr == "" && !observedBuild.TimedOut {
			return 0, errors.New("failed build has no diagnostic")
		}
		return 0, nil
	}
	if !commandOK(observedBuild) || !validSHA(r.BinarySHA256, 64) {
		return 0, errors.New("successful build/binary identity")
	}
	if len(r.Commands) != len(prefix)+2 {
		return 0, errors.New("command inventory")
	}
	execution := r.Commands[len(prefix)+1]
	if !sameCommand(execution, executeCommand(r)) {
		return 0, errors.New("historical execution command contract")
	}
	if e = validateNativeSourceSchema(root, r, []byte(execution.Stdout)); e != nil {
		return 0, e
	}
	complete := commandOK(execution)
	if r.FailureStage == "execute" {
		if r.Outcome != "failed" || complete || r.Failure != fmt.Sprintf("execute exit=%d timeout=%t", execution.Exit, execution.TimedOut) {
			return 0, errors.New("failed execution stage/outcome")
		}
		if r.Profile == "model-go" {
			return 0, errors.New("unsupported historical failure contract: incomplete model")
		}
		decoded, n, e := normalizedForReceipt([]byte(execution.Stdout), r, false)
		if e != nil {
			return 0, fmt.Errorf("unsupported historical failure contract: invalid completed native prefix: %w", e)
		}
		if !equalJSON(decoded, r.Observations) {
			return 0, errors.New("failed prefix raw/normalized disagreement")
		}
		if execution.Stderr == "" && !execution.TimedOut {
			return 0, errors.New("failed execute has no diagnostic")
		}
		return n, nil
	}
	if diagnosticFailure {
		return validateDiagnosticFailureOutcome(r, execution)
	}
	if !complete {
		return 0, errors.New("unclassified execute failure")
	}
	if r.Outcome == "passed" || r.Schema == 2 {
		if e = validateExecutionDiagnostics(execution); e != nil {
			return 0, e
		}
	}
	if isFirstDarwinSemanticFailure(r) {
		return validateFirstDarwinSemanticFailure(r, []byte(execution.Stdout))
	}
	if isSecondDarwinSemanticFailure(r) {
		return validateSecondDarwinSemanticFailure(r, []byte(execution.Stdout))
	}
	decoded, n, semanticError := normalizedForReceipt([]byte(execution.Stdout), r, true)
	if r.FailureStage == "semantics" {
		if r.Outcome != "failed" || semanticError == nil || r.Failure != semanticError.Error() || string(r.Observations) != "null" {
			return 0, errors.New("historical semantic failure predicate")
		}
		return 0, nil
	}
	if r.Outcome != "passed" || r.FailureStage != "" || r.Failure != "" {
		return 0, errors.New("successful outcome contract")
	}
	if semanticError != nil {
		return 0, semanticError
	}
	if !equalJSON(decoded, r.Observations) {
		return 0, errors.New("raw/normalized observation disagreement")
	}
	return n, nil
}
func equalJSON(a, b []byte) bool {
	var x, y any
	d := json.NewDecoder(bytes.NewReader(a))
	d.UseNumber()
	if d.Decode(&x) != nil {
		return false
	}
	d = json.NewDecoder(bytes.NewReader(b))
	d.UseNumber()
	if d.Decode(&y) != nil {
		return false
	}
	return reflect.DeepEqual(x, y)
}
func safeRead(root, relative string) ([]byte, error) {
	if relative == "" || path.IsAbs(relative) || path.Clean(relative) != relative || strings.Contains(relative, "\\") || strings.HasPrefix(relative, "../") {
		return nil, errors.New("unsafe evidence path")
	}
	full := filepath.Join(root, filepath.FromSlash(relative))
	p := full
	for p != root {
		st, e := os.Lstat(p)
		if e != nil {
			return nil, e
		}
		if st.Mode()&os.ModeSymlink != 0 {
			return nil, errors.New("evidence symlink")
		}
		parent := filepath.Dir(p)
		if parent == p {
			return nil, errors.New("evidence escape")
		}
		p = parent
	}
	return os.ReadFile(full)
}
func loadAuthorities(ledgerPath string) (ledger, contracts, string, error) {
	var l ledger
	var c contracts
	abs, e := filepath.Abs(ledgerPath)
	if e != nil {
		return l, c, "", e
	}
	root := filepath.Dir(abs)
	b, e := safeRead(root, filepath.Base(abs))
	if e != nil {
		return l, c, root, e
	}
	if e = decodeExact(b, &l); e != nil {
		return l, c, root, e
	}
	b, e = safeRead(root, "contracts.json")
	if e != nil {
		return l, c, root, e
	}
	if e = decodeExact(b, &c); e != nil {
		return l, c, root, e
	}
	if l.Schema != 1 || c.Schema != 1 {
		return l, c, root, errors.New("ledger/contract schema")
	}
	return l, c, root, nil
}
func findContract(c contracts, r receipt) (producerContract, error) {
	found := []producerContract{}
	for _, candidate := range c.Producers {
		if candidate.Producer == r.Producer && candidate.Profile == r.Profile {
			found = append(found, candidate)
		}
	}
	if len(found) != 1 {
		return producerContract{}, errors.New("missing, duplicate or unregistered producer contract")
	}
	return found[0], nil
}

// Provider snapshots and the original artifact archive are independent inputs
// collected after the job, not fields asserted by its own capture receipt.
// Their committed manifest is a reviewed trust anchor, not a cryptographic
// defense against replacing all repository authorities simultaneously.
type provenanceFile struct {
	Path   string `json:"path"`
	SHA256 string `json:"sha256"`
}
type hostedCapture struct {
	CaptureID         string         `json:"capture_id"`
	ReceiptSHA256     string         `json:"receipt_sha256"`
	RunID             int64          `json:"run_id"`
	RunAttempt        int            `json:"run_attempt"`
	JobID             int64          `json:"job_id"`
	ArtifactID        int64          `json:"artifact_id"`
	RunMetadata       provenanceFile `json:"run_metadata"`
	JobsMetadata      provenanceFile `json:"jobs_metadata"`
	ArtifactsMetadata provenanceFile `json:"artifacts_metadata"`
	Archive           provenanceFile `json:"archive"`
	ReceiptMember     string         `json:"receipt_member"`
}
type hostedProvenance struct {
	Schema   int             `json:"schema"`
	Captures []hostedCapture `json:"captures"`
}
type providerRevision struct {
	SHA string `json:"sha"`
}
type providerPR struct {
	Number uint64           `json:"number"`
	Head   providerRevision `json:"head"`
	Base   providerRevision `json:"base"`
}
type providerRun struct {
	ID         int64  `json:"id"`
	RunAttempt int    `json:"run_attempt"`
	HeadSHA    string `json:"head_sha"`
	HeadBranch string `json:"head_branch"`
	Path       string `json:"path"`
	Event      string `json:"event"`
	Repository struct {
		ID       int64  `json:"id"`
		FullName string `json:"full_name"`
	} `json:"repository"`
	PullRequests []providerPR `json:"pull_requests"`
}
type providerStep struct {
	Name       string `json:"name"`
	Status     string `json:"status"`
	Conclusion string `json:"conclusion"`
	Number     int    `json:"number"`
}
type providerJob struct {
	ID         int64          `json:"id"`
	RunID      int64          `json:"run_id"`
	RunAttempt int            `json:"run_attempt"`
	HeadSHA    string         `json:"head_sha"`
	Name       string         `json:"name"`
	Labels     []string       `json:"labels"`
	Steps      []providerStep `json:"steps"`
}
type providerJobs struct {
	Total int           `json:"total_count"`
	Jobs  []providerJob `json:"jobs"`
}
type providerArtifact struct {
	ID          int64  `json:"id"`
	Name        string `json:"name"`
	Digest      string `json:"digest"`
	Size        int64  `json:"size_in_bytes"`
	WorkflowRun struct {
		ID           int64  `json:"id"`
		RepositoryID int64  `json:"repository_id"`
		HeadSHA      string `json:"head_sha"`
	} `json:"workflow_run"`
}
type providerArtifacts struct {
	Total     int                `json:"total_count"`
	Artifacts []providerArtifact `json:"artifacts"`
}

func loadHostedProvenance(root string) (hostedProvenance, error) {
	result := hostedProvenance{Schema: 1, Captures: []hostedCapture{}}
	raw, e := safeRead(root, "hosted-provenance.json")
	if errors.Is(e, os.ErrNotExist) {
		return result, nil
	}
	if e != nil {
		return result, e
	}
	if e = decodeExact(raw, &result); e != nil {
		return result, e
	}
	if result.Schema != 1 {
		return result, errors.New("hosted provenance schema")
	}
	seen := map[string]bool{}
	for _, c := range result.Captures {
		if c.CaptureID == "" || seen[c.CaptureID] {
			return result, errors.New("duplicate/empty hosted provenance capture")
		}
		seen[c.CaptureID] = true
	}
	return result, nil
}
func hostedBinding(p hostedProvenance, r receipt, raw []byte) (hostedCapture, error) {
	for _, binding := range p.Captures {
		if binding.CaptureID == r.CaptureID {
			if binding.ReceiptSHA256 != digest(raw) {
				return hostedCapture{}, errors.New("hosted provenance receipt digest")
			}
			return binding, nil
		}
	}
	return hostedCapture{}, errors.New("missing independent hosted provenance")
}
func readProvenanceFile(root string, file provenanceFile) ([]byte, error) {
	if !strings.HasPrefix(file.Path, "provenance/") || !validSHA(file.SHA256, 64) {
		return nil, errors.New("provenance file identity")
	}
	raw, e := safeRead(root, file.Path)
	if e != nil {
		return nil, e
	}
	if digest(raw) != file.SHA256 {
		return nil, fmt.Errorf("provenance file digest: %s", file.Path)
	}
	return raw, nil
}
func readProvider(root string, file provenanceFile, target any) error {
	raw, e := readProvenanceFile(root, file)
	if e != nil {
		return e
	}
	if e = rejectDuplicateKeys(raw); e != nil {
		return e
	}
	// Preserve full provider responses, but interpret only the documented fields
	// used by this bounded contract. Unknown provider fields are not claims.
	return json.Unmarshal(raw, target)
}
func expectedHostedNames(profile string) (job, runner, step, artifact string) {
	switch profile {
	case "windows-release":
		return "windows", "windows-2022", "Capture native Windows x64 Winsock observations", "net1-windows-"
	case "darwin-release":
		return "macos-dev", "macos-26", "Capture NET.1 darwin-release observations at exact producer", "net1-darwin-release-"
	case "darwin-asan":
		return "macos-sanitize", "macos-26", "Capture NET.1 darwin-asan observations at exact producer", "net1-darwin-asan-"
	default:
		return "", "", "", ""
	}
}
func validateHostedProvenance(root string, r receipt, receiptBytes []byte, binding hostedCapture) error {
	if r.Hosted["GITHUB_ACTIONS"] != "true" || binding.CaptureID != r.CaptureID || binding.ReceiptSHA256 != digest(receiptBytes) {
		return errors.New("hosted provenance receipt relationship")
	}
	if binding.RunID <= 0 || binding.RunAttempt <= 0 || binding.JobID <= 0 || binding.ArtifactID <= 0 {
		return errors.New("hosted provenance provider identity")
	}
	var run providerRun
	var jobs providerJobs
	var artifacts providerArtifacts
	if e := readProvider(root, binding.RunMetadata, &run); e != nil {
		return e
	}
	if e := readProvider(root, binding.JobsMetadata, &jobs); e != nil {
		return e
	}
	if e := readProvider(root, binding.ArtifactsMetadata, &artifacts); e != nil {
		return e
	}
	if run.ID != binding.RunID || run.RunAttempt != binding.RunAttempt || strconv.FormatInt(run.ID, 10) != r.Hosted["GITHUB_RUN_ID"] || strconv.Itoa(run.RunAttempt) != r.Hosted["GITHUB_RUN_ATTEMPT"] {
		return errors.New("provider run/attempt differs from capture")
	}
	if run.HeadSHA != r.Producer || run.HeadBranch != r.Hosted["GITHUB_HEAD_REF"] || run.Path != workflowFor(r.Profile) || run.Event != "pull_request" || run.Repository.FullName != "RecastIR/forge" || run.Repository.ID <= 0 {
		return errors.New("provider workflow/head/repository differs from capture")
	}
	prNumber, e := strconv.ParseUint(r.Hosted["event_number"], 10, 64)
	if e != nil {
		return e
	}
	matchingPRs := 0
	for _, pr := range run.PullRequests {
		if pr.Number == prNumber {
			matchingPRs++
			if pr.Head.SHA != r.Producer || pr.Base.SHA != r.Hosted["event_base"] {
				return errors.New("provider PR base/head differs from capture")
			}
		}
	}
	if matchingPRs != 1 {
		return errors.New("provider PR association missing or duplicated")
	}
	if jobs.Total != len(jobs.Jobs) || artifacts.Total != len(artifacts.Artifacts) {
		return errors.New("incomplete provider metadata inventory")
	}
	jobName, runner, stepName, artifactPrefix := expectedHostedNames(r.Profile)
	if jobName == "" {
		return errors.New("unsupported hosted provenance profile")
	}
	matchingJobs := 0
	for _, job := range jobs.Jobs {
		if job.ID == binding.JobID {
			matchingJobs++
			if job.RunID != run.ID || job.RunAttempt != run.RunAttempt || job.HeadSHA != r.Producer || job.Name != jobName || job.Name != r.Hosted["GITHUB_JOB"] {
				return errors.New("provider job/run/profile differs from capture")
			}
			matchingLabels := 0
			for _, label := range job.Labels {
				if label == runner {
					matchingLabels++
				}
			}
			if matchingLabels != 1 {
				return errors.New("provider runner profile")
			}
			matchingSteps := 0
			captureNumber := 0
			for _, step := range job.Steps {
				if step.Name == stepName {
					matchingSteps++
					captureNumber = step.Number
					expectedOutcome := "failure"
					if r.Outcome == "passed" {
						expectedOutcome = "success"
					}
					if step.Status != "completed" || step.Conclusion != expectedOutcome || step.Number <= 0 {
						return errors.New("provider capture-stage outcome differs from receipt")
					}
				}
			}
			if matchingSteps != 1 {
				return errors.New("provider capture stage missing or duplicated")
			}
			uploads := 0
			for _, step := range job.Steps {
				if step.Name == "Run actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02" {
					uploads++
					if step.Number <= captureNumber || step.Status != "completed" || step.Conclusion != "success" {
						return errors.New("provider NET.1 artifact upload stage")
					}
				}
			}
			if uploads != 1 {
				return errors.New("provider NET.1 artifact upload missing or duplicated")
			}
		}
	}
	if matchingJobs != 1 {
		return errors.New("provider job identity missing or duplicated")
	}
	matchingArtifacts := 0
	var artifactSize int64
	for _, artifact := range artifacts.Artifacts {
		if artifact.ID == binding.ArtifactID {
			matchingArtifacts++
			artifactSize = artifact.Size
			if artifact.Name != artifactPrefix+strconv.Itoa(binding.RunAttempt) || artifact.WorkflowRun.ID != run.ID || artifact.WorkflowRun.HeadSHA != r.Producer || artifact.WorkflowRun.RepositoryID != run.Repository.ID || artifact.Size <= 0 {
				return errors.New("provider artifact/run/profile relationship")
			}
			if artifact.Digest != "sha256:"+binding.Archive.SHA256 {
				return errors.New("provider artifact archive digest")
			}
		}
	}
	if matchingArtifacts != 1 {
		return errors.New("provider artifact identity missing or duplicated")
	}
	archive, e := readProvenanceFile(root, binding.Archive)
	if e != nil {
		return e
	}
	if artifactSize != int64(len(archive)) {
		return errors.New("provider artifact archive size")
	}
	reader, e := zip.NewReader(bytes.NewReader(archive), int64(len(archive)))
	if e != nil {
		return e
	}
	if binding.ReceiptMember == "" || path.IsAbs(binding.ReceiptMember) || path.Clean(binding.ReceiptMember) != binding.ReceiptMember || strings.Contains(binding.ReceiptMember, "\\") || strings.HasPrefix(binding.ReceiptMember, "../") {
		return errors.New("unsafe artifact receipt member")
	}
	members := map[string]bool{}
	matchingMembers := 0
	for _, member := range reader.File {
		if members[member.Name] {
			return errors.New("duplicate artifact member")
		}
		members[member.Name] = true
		if member.Name != binding.ReceiptMember {
			continue
		}
		matchingMembers++
		if !member.Mode().IsRegular() || member.UncompressedSize64 > 32*1024*1024 {
			return errors.New("artifact receipt member type/size")
		}
		stream, e := member.Open()
		if e != nil {
			return e
		}
		contents, readError := io.ReadAll(io.LimitReader(stream, 32*1024*1024+1))
		closeError := stream.Close()
		if readError != nil {
			return readError
		}
		if closeError != nil {
			return closeError
		}
		if !bytes.Equal(contents, receiptBytes) {
			return errors.New("artifact receipt bytes differ from registered receipt")
		}
	}
	if matchingMembers != 1 {
		return errors.New("artifact receipt member missing or duplicated")
	}
	return nil
}
func hostedProvenanceControls(root string, r receipt, raw []byte, binding hostedCapture) ([]controlResult, error) {
	if e := validateHostedProvenance(root, r, raw, binding); e != nil {
		return nil, e
	}
	var controls []controlResult
	for _, field := range []string{"run", "attempt"} {
		var changed receipt
		encoded, _ := json.Marshal(r)
		if e := decodeExact(encoded, &changed); e != nil {
			return nil, e
		}
		replaced := binding
		if field == "run" {
			replaced.RunID++
			changed.Hosted["GITHUB_RUN_ID"] = strconv.FormatInt(replaced.RunID, 10)
		} else {
			replaced.RunAttempt++
			changed.Hosted["GITHUB_RUN_ATTEMPT"] = strconv.Itoa(replaced.RunAttempt)
		}
		changed.CaptureID = changed.Profile + "-" + changed.Producer[:12] + "-run" + changed.Hosted["GITHUB_RUN_ID"] + "-attempt" + changed.Hosted["GITHUB_RUN_ATTEMPT"]
		encoded, _ = json.Marshal(changed)
		replaced.CaptureID = changed.CaptureID
		replaced.ReceiptSHA256 = digest(encoded)
		e := validateHostedProvenance(root, changed, encoded, replaced)
		if e == nil || !strings.Contains(e.Error(), "provider run/attempt") {
			return nil, fmt.Errorf("provider reassociation control %s did not reject at intended layer: %v", field, e)
		}
		controls = append(controls, controlResult{Name: r.CaptureID + "/provider-" + field + "-reassociation", Result: "rejected", Reason: e.Error()})
	}
	return controls, nil
}

func validateLedger(ledgerPath string, requireNative, requireStrengthenedModel, selfCheck bool) (map[string]any, error) {
	l, contracts, evidenceRoot, e := loadAuthorities(ledgerPath)
	if e != nil {
		return nil, e
	}
	repo, e := repository()
	if e != nil {
		return nil, e
	}
	provenance, e := loadHostedProvenance(evidenceRoot)
	if e != nil {
		return nil, e
	}
	usedProvenance := map[string]bool{}
	registered := map[string]bool{}
	ids := map[string]bool{}
	profiles := map[string]bool{}
	strengthenedModel := false
	report := []map[string]any{}
	controls := []controlResult{}
	if len(l.Entries) == 0 {
		return nil, errors.New("empty capture ledger")
	}
	for _, entry := range l.Entries {
		if ids[entry.ID] || registered[entry.Path] {
			return nil, errors.New("duplicate capture identity or receipt")
		}
		ids[entry.ID] = true
		registered[entry.Path] = true
		b, e := safeRead(evidenceRoot, entry.Path)
		if e != nil {
			return nil, e
		}
		if digest(b) != entry.SHA256 {
			return nil, fmt.Errorf("%s ledger digest", entry.ID)
		}
		var r receipt
		if e = decodeExact(b, &r); e != nil {
			return nil, fmt.Errorf("%s: %w", entry.ID, e)
		}
		if r.CaptureID != entry.ID || r.Profile != entry.Profile || r.Producer != entry.Producer || r.Outcome != entry.Outcome {
			return nil, errors.New("ledger/receipt identity, profile or outcome substitution")
		}
		contract, e := findContract(contracts, r)
		if e != nil {
			return nil, e
		}
		n, e := validateBoundReceipt(repo, b, entry, contract)
		if e != nil {
			return nil, fmt.Errorf("%s: %w", entry.ID, e)
		}
		if r.Hosted["GITHUB_ACTIONS"] == "true" {
			binding, e := hostedBinding(provenance, r, b)
			if e != nil {
				return nil, e
			}
			if e = validateHostedProvenance(evidenceRoot, r, b, binding); e != nil {
				return nil, fmt.Errorf("%s: %w", entry.ID, e)
			}
			usedProvenance[r.CaptureID] = true
			if selfCheck {
				items, e := hostedProvenanceControls(evidenceRoot, r, b, binding)
				if e != nil {
					return nil, e
				}
				controls = append(controls, items...)
			}
		}
		if r.Outcome == "passed" {
			profiles[r.Profile] = true
			if r.Profile == "model-go" && r.Schema == 2 && r.ProducerContract == strengthenedGoContract {
				strengthenedModel = true
			}
		}
		report = append(report, map[string]any{"id": entry.ID, "outcome": r.Outcome, "profile": r.Profile, "observations": n})
		if selfCheck {
			items, e := receiptControls(repo, r, contract)
			if e != nil {
				return nil, e
			}
			controls = append(controls, items...)
		}
	}
	for _, binding := range provenance.Captures {
		if !usedProvenance[binding.CaptureID] {
			return nil, errors.New("unregistered hosted provenance capture")
		}
	}
	// Inventory is reconstructed, not inferred from listed successes. Failed
	// receipts and unregistered additions are equally authoritative inventory.
	evidenceDir := filepath.Join(evidenceRoot, "evidence")
	if e = filepath.WalkDir(evidenceDir, func(p string, d os.DirEntry, err error) error {
		if err != nil {
			return err
		}
		if d.Type()&os.ModeSymlink != 0 {
			return errors.New("evidence symlink")
		}
		if !d.IsDir() && d.Name() != "receipt.json" {
			return fmt.Errorf("unregistered evidence file: %s", p)
		}
		if !d.IsDir() && d.Name() == "receipt.json" {
			rel, e := filepath.Rel(evidenceRoot, p)
			if e != nil {
				return e
			}
			if !registered[filepath.ToSlash(rel)] {
				return fmt.Errorf("unregistered committed evidence: %s", rel)
			}
		}
		return nil
	}); e != nil {
		return nil, e
	}
	if requireNative {
		for _, profile := range []string{"windows-release", "darwin-release", "darwin-asan", "model-go"} {
			if !profiles[profile] {
				return nil, fmt.Errorf("missing required successful profile: %s", profile)
			}
		}
	}
	if requireStrengthenedModel && !strengthenedModel {
		return nil, errors.New("missing required successful strengthened model contract: network-lifecycle-v3 with " + strengthenedGoContract)
	}
	if selfCheck {
		items, e := modelControls()
		if e != nil {
			return nil, e
		}
		controls = append(controls, items...)
		items, e = modelV3Controls()
		if e != nil {
			return nil, e
		}
		controls = append(controls, items...)
		items, e = goSourceControls(repo)
		if e != nil {
			return nil, e
		}
		controls = append(controls, items...)
	}
	return map[string]any{"schema": 1, "status": "passed", "captures": report, "controls": controls, "required_native": requireNative, "required_strengthened_model": requireStrengthenedModel}, nil
}

// The same envelope path is used by historical validation and coordinated
// corruption controls. Recomputed outer digests must still reach semantic checks.
func validateBoundReceipt(root string, raw []byte, entry ledgerEntry, contract producerContract) (int, error) {
	if digest(raw) != entry.SHA256 {
		return 0, errors.New("ledger receipt digest")
	}
	var r receipt
	if err := decodeExact(raw, &r); err != nil {
		return 0, err
	}
	if r.CaptureID != entry.ID || r.Profile != entry.Profile || r.Producer != entry.Producer || r.Outcome != entry.Outcome {
		return 0, errors.New("ledger/receipt identity, profile or outcome substitution")
	}
	return validateReceipt(root, r, contract)
}
func uncheckedNativeNormalized(raw []byte) (json.RawMessage, error) {
	rows := []any{}
	for _, line := range bytes.Split(bytes.TrimSpace(raw), []byte{'\n'}) {
		if len(line) == 0 {
			continue
		}
		var row any
		d := json.NewDecoder(bytes.NewReader(line))
		d.UseNumber()
		if err := d.Decode(&row); err != nil {
			return nil, err
		}
		rows = append(rows, row)
	}
	return json.Marshal(rows)
}
func coordinatedNativeControls(root string, original receipt, contract producerContract) ([]controlResult, error) {
	windows := original.Profile == "windows-release"
	scenarios := []string{"NET-H03", "NET-H04", "NET-H02", "NET-H03"}
	if windows {
		scenarios = []string{"NET-W05", "NET-W06", "NET-W04", "NET-W05"}
	}
	fields := []string{"after_consume_receive_return", "truncated_prefix_hex", "refused_connect_return", "before_return"}
	connectionErrorField := "failure_so_error"
	var first nativeRow
	firstLine := bytes.SplitN([]byte(original.Commands[len(original.Commands)-1].Stdout), []byte{'\n'}, 2)[0]
	if err := decodeExact(firstLine, &first); err != nil {
		return nil, err
	}
	if first.Schema == 2 {
		fields[2] = "nonlistener_connect_return"
		connectionErrorField = "nonlistener_so_error"
	}
	values := []json.RawMessage{json.RawMessage("1"), json.RawMessage(`"414244"`), json.RawMessage("0"), json.RawMessage("2")}
	if windows {
		writeMaskField := "failure_ready_write"
		if first.Schema == 2 {
			writeMaskField = "nonlistener_ready_write"
		}
		scenarios = append(scenarios, "NET-W04")
		fields = append(fields, writeMaskField)
		values = append(values, json.RawMessage("true"))
	} else {
		scenarios = append(scenarios, "NET-H01")
		fields = append(fields, "client")
		values = append(values, json.RawMessage(`"4294967297"`))
	}
	var controls []controlResult
	for i, scenario := range scenarios {
		originalRaw, _ := json.Marshal(original)
		var changed receipt
		if err := decodeExact(originalRaw, &changed); err != nil {
			return nil, err
		}
		index := len(changed.Commands) - 1
		raw, err := changeNative([]byte(changed.Commands[index].Stdout), scenario, func(v map[string]json.RawMessage) {
			v[fields[i]] = values[i]
			if i == 2 {
				v[connectionErrorField] = json.RawMessage("0")
			}
			if !windows && scenario == "NET-H01" && fields[i] == "client" {
				v["listener"] = json.RawMessage(`"4294967296"`)
				v["client"] = json.RawMessage(`"4294967297"`)
				v["accepted"] = json.RawMessage(`"4294967298"`)
			}
		})
		if err != nil {
			return nil, err
		}
		changed.Commands[index].Stdout = string(raw)
		changed.Observations, err = uncheckedNativeNormalized(raw)
		if err != nil {
			return nil, err
		}
		encoded, _ := json.Marshal(changed)
		entry := ledgerEntry{ID: changed.CaptureID, Path: "evidence/control/receipt.json", SHA256: digest(encoded), Producer: changed.Producer, Profile: changed.Profile, Outcome: changed.Outcome}
		_, rejected := validateBoundReceipt(root, encoded, entry, contract)
		if rejected == nil {
			return nil, fmt.Errorf("coordinated native envelope accepted: %s", scenario)
		}
		if !strings.Contains(rejected.Error(), scenario) {
			return nil, fmt.Errorf("coordinated control did not reach intended semantic layer: %s: %w", scenario, rejected)
		}
		if !windows && scenario == "NET-H01" && fields[i] == "client" && !strings.Contains(rejected.Error(), "native signed 32-bit descriptor range") {
			return nil, fmt.Errorf("coordinated descriptor-width control missed its semantic predicate: %w", rejected)
		}
		controls = append(controls, controlResult{Name: original.CaptureID + "/coordinated-envelope/" + scenario + "/" + fields[i], Result: "rejected", Reason: rejected.Error()})
	}
	return controls, nil
}

func historicalDarwinFailureControls(root string, original receipt, contract producerContract) ([]controlResult, error) {
	var controls []controlResult
	firstScenario := "NET-H01"
	if isSecondDarwinSemanticFailure(original) {
		firstScenario = "NET-H02b"
	}
	for _, scenario := range []string{firstScenario, "NET-H08", "inventory"} {
		originalBytes, _ := json.Marshal(original)
		var changed receipt
		if e := decodeExact(originalBytes, &changed); e != nil {
			return nil, e
		}
		index := len(changed.Commands) - 1
		raw := []byte(changed.Commands[index].Stdout)
		expectedReason := "native scenario inventory"
		if scenario == "inventory" {
			lines := bytes.Split(raw[:len(raw)-1], []byte{'\n'})
			raw = append(bytes.Join(lines[:len(lines)-1], []byte{'\n'}), '\n')
		} else {
			var e error
			raw, e = changeNative(raw, scenario, func(values map[string]json.RawMessage) {
				if scenario == "NET-H01" {
					values["accepted_nodelay"] = json.RawMessage("0")
				} else if scenario == "NET-H02b" {
					values["failed_getpeername_error"] = json.RawMessage("57")
				} else {
					values["send_total"] = json.RawMessage("0")
				}
			})
			if e != nil {
				return nil, e
			}
			expectedReason = scenario
			if scenario == "NET-H01" {
				expectedReason = "original Boolean rejection"
			} else if scenario == "NET-H02b" {
				expectedReason = "original peer-error rejection"
			}
		}
		changed.Commands[index].Stdout = string(raw)
		encoded, _ := json.Marshal(changed)
		entry := ledgerEntry{ID: changed.CaptureID, Path: "evidence/control/receipt.json", SHA256: digest(encoded), Producer: changed.Producer, Profile: changed.Profile, Outcome: changed.Outcome}
		_, rejected := validateBoundReceipt(root, encoded, entry, contract)
		if rejected == nil || !strings.Contains(rejected.Error(), expectedReason) {
			return nil, fmt.Errorf("historical Darwin failed-capture control %s did not reach intended layer: %v", scenario, rejected)
		}
		name := original.CaptureID + "/historical-failure/" + scenario
		if scenario == "NET-H02b" {
			name += "/removed-original-rejection"
		}
		controls = append(controls, controlResult{Name: name, Result: "rejected", Reason: rejected.Error()})
	}
	return controls, nil
}

func receiptControls(root string, original receipt, contract producerContract) ([]controlResult, error) {
	controls := []controlResult{}
	mutations := []struct {
		Name  string
		Alter func(*receipt)
	}{
		{"historical-timeout", func(r *receipt) { r.Commands[0].TimeoutSeconds++ }},
		{"historical-environment-override", func(r *receipt) { r.Commands[0].Environment["CXXFLAGS"] = "-fno-sanitize=all" }},
		{"historical-command-override", func(r *receipt) {
			r.Commands[len(prefixCommands(*r))].Argv = append(r.Commands[len(prefixCommands(*r))].Argv, "unrelated.cpp")
		}},
		{"historical-stage-order", func(r *receipt) { r.Commands[0], r.Commands[1] = r.Commands[1], r.Commands[0] }},
		{"instrumentation-substitution", func(r *receipt) { r.Instrumentation = "all Forge and operating-system code instrumented" }},
		{"platform-substitution", func(r *receipt) { r.GOARCH = "386" }},
		{"receipt-and-ledger-identity-substitution", func(r *receipt) { r.CaptureID = "substituted-capture" }},
		{"producer-source-substitution", func(r *receipt) {
			for k := range r.Sources {
				r.Sources[k] = strings.Repeat("0", 64)
				break
			}
		}},
		{"raw-normalized-substitution", func(r *receipt) { r.Observations = json.RawMessage(`{"replacement":true}`) }},
		{"outcome-substitution", func(r *receipt) {
			if r.Outcome == "passed" {
				r.Outcome = "failed"
			} else {
				r.Outcome = "passed"
			}
		}},
	}
	if original.Hosted["GITHUB_ACTIONS"] == "true" {
		mutations = append(mutations, struct {
			Name  string
			Alter func(*receipt)
		}{"hosted-workflow-substitution", func(r *receipt) {
			r.Hosted["GITHUB_WORKFLOW_REF"] = "RecastIR/forge/.github/workflows/other.yml@refs/heads/main"
		}})
	}
	for _, mutation := range mutations {
		raw, _ := json.Marshal(original)
		var r receipt
		if e := decodeExact(raw, &r); e != nil {
			return nil, e
		}
		mutation.Alter(&r)
		_, e := validateReceipt(root, r, contract)
		if e == nil {
			return nil, fmt.Errorf("negative receipt control accepted: %s", mutation.Name)
		}
		controls = append(controls, controlResult{Name: original.CaptureID + "/" + mutation.Name, Result: "rejected", Reason: e.Error()})
	}
	if original.Outcome == "passed" && original.Profile != "model-go" {
		execution := original.Commands[len(original.Commands)-1]
		native, e := nativeControls([]byte(execution.Stdout), original.Profile)
		if e != nil {
			return nil, e
		}
		for _, item := range native {
			item.Name = original.CaptureID + "/native-semantic/" + item.Name
			controls = append(controls, item)
		}

		coordinated, e := coordinatedNativeControls(root, original, contract)
		if e != nil {
			return nil, e
		}
		controls = append(controls, coordinated...)
	}
	if isFirstDarwinSemanticFailure(original) || isSecondDarwinSemanticFailure(original) {
		items, e := historicalDarwinFailureControls(root, original, contract)
		if e != nil {
			return nil, e
		}
		controls = append(controls, items...)
	}
	diagnostics, e := executionDiagnosticControls(root, original, contract)
	if e != nil {
		return nil, e
	}
	controls = append(controls, diagnostics...)
	return controls, nil
}

func registerReceipt(receiptPath, ledgerPath string) error {
	root, e := repository()
	if e != nil {
		return e
	}
	receiptPath, e = filepath.Abs(receiptPath)
	if e != nil {
		return e
	}
	ledgerPath, e = filepath.Abs(ledgerPath)
	if e != nil {
		return e
	}
	directory := filepath.Dir(ledgerPath)
	b, e := os.ReadFile(receiptPath)
	if e != nil {
		return e
	}
	var r receipt
	if e = decodeExact(b, &r); e != nil {
		return e
	}
	l := ledger{Schema: 1, Entries: []ledgerEntry{}}
	c := contracts{Schema: 1, Producers: []producerContract{}}
	if _, e = os.Stat(ledgerPath); e == nil {
		l, c, _, e = loadAuthorities(ledgerPath)
		if e != nil {
			return e
		}
	} else if !errors.Is(e, os.ErrNotExist) {
		return e
	}
	workflow := ""
	if r.Hosted["GITHUB_ACTIONS"] == "true" {
		workflow = workflowFor(r.Profile)
	}
	contract := producerContract{Producer: r.Producer, Profile: r.Profile, Sources: r.Sources, Workflow: workflow, Version: r.ProducerContract, GoInventory: r.GoInventory}
	if _, e = validateReceipt(root, r, contract); e != nil {
		return e
	}
	if r.Hosted["GITHUB_ACTIONS"] == "true" {
		provenance, e := loadHostedProvenance(directory)
		if e != nil {
			return e
		}
		binding, e := hostedBinding(provenance, r, b)
		if e != nil {
			return e
		}
		if e = validateHostedProvenance(directory, r, b, binding); e != nil {
			return e
		}
	}
	existing := false
	for _, item := range c.Producers {
		if item.Producer == r.Producer && item.Profile == r.Profile {
			if !reflect.DeepEqual(item, contract) {
				return errors.New("existing producer contract conflicts")
			}
			existing = true
		}
	}
	if !existing {
		c.Producers = append(c.Producers, contract)
	}
	relative, e := filepath.Rel(directory, receiptPath)
	if e != nil {
		return e
	}
	relative = filepath.ToSlash(relative)
	if !strings.HasPrefix(relative, "evidence/") {
		return errors.New("registered receipt must be below evidence/")
	}
	if _, e = safeRead(directory, relative); e != nil {
		return e
	}
	for _, entry := range l.Entries {
		if entry.ID == r.CaptureID || entry.Path == relative {
			return errors.New("capture already registered")
		}
	}
	l.Entries = append(l.Entries, ledgerEntry{r.CaptureID, relative, digest(b), r.Producer, r.Profile, r.Outcome})
	if e = jsonWrite(filepath.Join(directory, "contracts.json"), c); e != nil {
		return e
	}
	return jsonWrite(ledgerPath, l)
}
func main() {
	if len(os.Args) < 2 {
		fmt.Fprintln(os.Stderr, "usage: net1 {capture|model|validate|register|self-check}")
		os.Exit(2)
	}
	var err error
	switch os.Args[1] {
	case "model":
		err = json.NewEncoder(os.Stdout).Encode(produceModelV3())
	case "self-check":
		var results []controlResult
		results, err = modelControls()
		if err == nil {
			var strengthened []controlResult
			strengthened, err = modelV3Controls()
			results = append(results, strengthened...)
		}
		if err == nil {
			var root string
			root, err = repository()
			if err == nil {
				var sources []controlResult
				sources, err = goSourceControls(root)
				results = append(results, sources...)
			}
		}
		if err == nil {
			err = json.NewEncoder(os.Stdout).Encode(map[string]any{"schema": 1, "controls": results})
		}
	case "capture":
		f := flag.NewFlagSet("capture", flag.ContinueOnError)
		profile := f.String("profile", "", "profile")
		output := f.String("output", "", "new output directory")
		driverBuild := f.String("driver-build", "", "build record from the committed bootstrap launcher")
		err = f.Parse(os.Args[2:])
		if err == nil {
			if *profile == "" || *output == "" {
				err = errors.New("profile and output required")
			} else {
				err = capture(*profile, *output, *driverBuild)
			}
		}
	case "validate":
		f := flag.NewFlagSet("validate", flag.ContinueOnError)
		ledgerPath := f.String("ledger", "../captures.json", "authoritative ledger")
		required := f.Bool("require-native", false, "require Windows, Darwin release, Darwin ASan/UBSan and model success")
		strengthened := f.Bool("require-strengthened-model", false, "require independently qualified network-lifecycle-v3 model evidence")
		self := f.Bool("self-check", false, "run semantic and provenance corruption controls")
		err = f.Parse(os.Args[2:])
		if err == nil {
			var report map[string]any
			report, err = validateLedger(*ledgerPath, *required, *strengthened, *self)
			if err == nil {
				err = json.NewEncoder(os.Stdout).Encode(report)
			}
		}
	case "register":
		f := flag.NewFlagSet("register", flag.ContinueOnError)
		receiptPath := f.String("receipt", "", "retained receipt")
		ledgerPath := f.String("ledger", "../captures.json", "ledger")
		err = f.Parse(os.Args[2:])
		if err == nil {
			err = registerReceipt(*receiptPath, *ledgerPath)
		}
	default:
		err = errors.New("unknown command")
	}
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
