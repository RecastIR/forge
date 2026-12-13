// Run from the trusted repository root. Each compiled control replaces the
// native stop primitive with a guard. The fixture's wait still consumes a
// real, harmless child, even if the variant misreports retirement.
package main

import (
	"context"
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"time"
)

type variant struct {
	name, source, anchor, replacement   string
	test, subtest, observed, diagnostic string
}

const sample = "exit, err := o.bindTerminal(retryInterrupted(until, o.ops.exit, pid))\n\t\tvar members []int"
const rawSample = "exit, err := retryInterrupted(until, o.ops.exit, pid)"
const authority = `o.record("authority", exit, nil, err)`

var cases = []variant{
	{name: "intact", test: "TestTerminalOwner", subtest: "C04-authority-settle", observed: "samples=3 stops=0 waits=1 probes=1 conflicts=settle=changed,reap=changed retired=false streams=partial"},
	{"forget-authority", "owner.go", authority, authority + "\n o.firstTerminal = nil",
		"TestTerminalOwner", "C04-authority-settle", "samples=3 stops=0 waits=1 probes=1 conflicts= retired=true streams=retained", "terminal conflict evidence:"},
	{"unchecked-settlement", "owner.go", sample, rawSample + "\n var members []int",
		"TestTerminalOwner", "C04-authority-settle", "samples=3 stops=0 waits=1 probes=1 conflicts=reap=changed retired=false streams=partial", "terminal conflict evidence:"},
	{"unchecked-reap", "owner.go", "exit, err = o.bindTerminal(exit, err)", "/* skipped wait comparison */",
		"TestTerminalOwner", "C06-settle-wait", "samples=3 stops=1 waits=1 probes=1 conflicts= retired=true streams=retained", "terminal conflict evidence:"},
	{"unchecked-poll", "owner.go", sample, rawSample + "\n if !witnessed { exit,err=o.bindTerminal(exit,err) }\n var members []int",
		"TestTerminalOwner", "C10-intermediate", "samples=5 stops=1 waits=1 probes=1 conflicts=reap=changed retired=false streams=partial", "terminal conflict evidence:"},
	{"missing-poll-evidence", "owner.go", `o.record("settlement_poll", exit, nil, nil)`, "/* lost intermediate terminal sample */",
		"TestTerminalOwner", "C10-compressed", "samples=6 stops=1 waits=1 probes=1 conflicts= retired=true streams=retained", "missing or repeated intermediate evidence"},
	{"unlatched-failure", "owner.go", "r.Retired = o.err == nil && !o.lost", "r.Retired = !o.lost",
		"TestTerminalOwner", "C11-latched", "samples=3 stops=0 waits=1 probes=1 conflicts=settle=changed retired=true streams=retained", "retirement failure not latched"},
	{"replay-bypass", "validate_owner.go", "if err := replayTerminals(r.Steps); err != nil {", "if err := replayTerminals(r.Steps); false {",
		"TestTerminalReplay", "C04-hidden", "eligible=false error=<nil>", "terminal replay decision:"},
	{"publish-conflict", "capture.go", "if row.Owner.PID != 0 && !row.Owner.Retired {", "if false {",
		"TestTerminalOwner", "C14-stream", "samples=2 stops=0 waits=1 probes=1 conflicts=settle=changed retired=false streams=retained", "published contradictory streams"},
}

func require(ok bool, format string, args ...any) {
	if !ok {
		panic(fmt.Sprintf(format, args...))
	}
}

func read(path string) []byte {
	data, err := os.ReadFile(path)
	require(err == nil, "%v", err)
	return data
}

func write(path string, data []byte) {
	err := os.WriteFile(path, data, 0600)
	require(err == nil, "%v", err)
}

func substitute(s, old, new string) string {
	require(strings.Count(s, old) == 1, "nonunique or missing mutation anchor %q", old)
	return strings.Replace(s, old, new, 1)
}

func run(dir string, limit time.Duration, args []string, expected int) (string, int) {
	ctx, cancel := context.WithTimeout(context.Background(), limit)
	defer cancel()
	cmd := exec.CommandContext(ctx, args[0], args[1:]...)
	cmd.Dir = dir
	data, err := cmd.CombinedOutput()
	require(ctx.Err() == nil && cmd.ProcessState != nil && cmd.ProcessState.ExitCode() == expected, "%v: %v\n%s", args, err, data)
	return string(data), cmd.ProcessState.ExitCode()
}

func exercise(pkg, work string, v variant) map[string]any {
	replacements := map[string]string{}
	for _, file := range []string{"owner.go", "capture.go", "validate_owner.go"} {
		path := filepath.Join(pkg, file)
		src := string(read(path))
		if file == "owner.go" {
			src = substitute(src, "return syscall.Kill(-pid, syscall.SIGKILL)", `panic("native stop in omission control")`)
		}
		if file == v.source {
			src = substitute(src, v.anchor, v.replacement)
		}
		dst := filepath.Join(work, file)
		write(dst, []byte(src))
		replacements[path] = dst
	}
	config, err := json.Marshal(map[string]any{"Replace": replacements})
	require(err == nil, "%v", err)
	overlay, binary := filepath.Join(work, "overlay.json"), filepath.Join(work, v.name)
	write(overlay, config)
	build := []string{"go", "test", "-mod=readonly", "-c", "-overlay", overlay, "-o", binary, "."}
	run(pkg, 120*time.Second, build, 0)

	test := []string{binary, "-test.v", "-test.timeout=15s", "-test.run", "^" + v.test + "$/^" + v.subtest + "$"}
	expected, verdict, prefix := 1, "FAIL", "terminal-boundary="
	if v.name == "intact" {
		expected, verdict = 0, "PASS"
	}
	if v.test == "TestTerminalReplay" {
		prefix = "replay-boundary="
	}
	output, actual := run(pkg, 20*time.Second, test, expected)
	marker := prefix + v.subtest + " " + v.observed
	require(strings.Count(output, prefix) == 1 && strings.Contains(output, marker+"\n") &&
		strings.Contains(output, "--- "+verdict+": "+v.test+"/"+v.subtest+" ") &&
		strings.Contains(output, v.diagnostic) && !strings.Contains(output, "panic:"), "%s missed required observation %q or diagnostic %q\n%s", v.name, marker, v.diagnostic, output)
	return map[string]any{"build": build, "run": test, "binary_sha256": fmt.Sprintf("%x", sha256.Sum256(read(binary))),
		"expected_exit": expected, "exit": actual, "expected_boundary": marker, "expected_diagnostic": v.diagnostic, "output": output}
}

func main() {
	root, err := os.Getwd()
	require(err == nil, "%v", err)
	pkg := filepath.Join(root, "tools/compilation-units")
	rawVersion, _ := run(pkg, 10*time.Second, []string{"go", "version"}, 0)
	version := strings.TrimSpace(rawVersion)
	require(version == "go version go1.27.4 darwin/arm64", "unexpected compiler %q", version)
	work, err := os.MkdirTemp(filepath.Join(root, "build/tmp"), "terminal-overlays-")
	require(err == nil, "%v", err)
	defer func() {
		if err := os.RemoveAll(work); err != nil {
			panic(err)
		}
	}()
	controls := map[string]any{}
	for _, v := range cases {
		controls[v.name] = exercise(pkg, work, v)
	}
	enc := json.NewEncoder(os.Stdout)
	enc.SetIndent("", "  ")
	if err := enc.Encode(map[string]any{"go": version, "directory": pkg, "controls": controls}); err != nil {
		panic(err)
	}
}
