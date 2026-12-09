// shared-scalar captures isolated CONC.2a experiments. It never grants production
// guest execution or architectural qualification.
package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"path/filepath"
	"time"
)

// V1 did not establish competing-write coverage and cannot satisfy this contract.
const schema = "forge.shared-scalar.v2"
const llvmVersion = "23.1.5"
const fixtureDir = "docs/research/shared-scalar-memory/fixtures"
const armTarget = "arm64-apple-macosx11.0.0"

type fileRecord struct {
	Path   string `json:"path"`
	SHA256 string `json:"sha256"`
	Bytes  int64  `json:"bytes"`
}

type commandRecord struct {
	ID        string   `json:"id"`
	Argv      []string `json:"argv"`
	Directory string   `json:"directory"`
	Status    string   `json:"status"`
	ExitCode  *int     `json:"exit_code"`
	Stdout    string   `json:"stdout"`
	Stderr    string   `json:"stderr"`
}

type toolRecord struct {
	Name    string `json:"name"`
	Path    string `json:"path"`
	SHA256  string `json:"sha256"`
	Version string `json:"version_command"`
}

type evidence struct {
	Schema       string          `json:"schema"`
	CreatedUTC   string          `json:"created_utc"`
	Revision     string          `json:"revision"`
	TreeStatus   string          `json:"tree_status"`
	Root         string          `json:"root"`
	Output       string          `json:"output"`
	GOOS         string          `json:"goos"`
	GOARCH       string          `json:"goarch"`
	GoVersion    string          `json:"go_version"`
	NativeTarget string          `json:"native_target"`
	Iterations   int             `json:"iterations"`
	TimeoutSecs  int             `json:"timeout_seconds"`
	Sources      []fileRecord    `json:"sources"`
	Tools        []toolRecord    `json:"tools"`
	Commands     []commandRecord `json:"commands"`
	Artifacts    []fileRecord    `json:"artifacts"`
	Result       string          `json:"result"`
	Failure      string          `json:"failure,omitempty"`
}

type validation struct {
	Evidence     string `json:"evidence"`
	Native       string `json:"native"`
	Architecture string `json:"architecture"`
	Reason       string `json:"reason"`
	Records      int    `json:"records"`
}

func main() {
	if err := run(os.Args[1:]); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}

func run(args []string) error {
	if len(args) == 0 {
		return fmt.Errorf("usage: shared-scalar capture|validate [options]")
	}
	flags := flag.NewFlagSet(args[0], flag.ContinueOnError)
	root := flags.String("root", "..", "repository root")
	out := flags.String("out", "", "new evidence directory (capture only)")
	input := flags.String("evidence", "", "evidence directory (validate only)")
	llvm := flags.String("llvm-bin", "", "pinned LLVM 23.1.5 binary directory")
	iterations := flags.Int("iterations", 2000, "trials per case, 1..100000")
	timeout := flags.Int("timeout-seconds", 60, "per-command bound, 1..60 seconds")
	requireNative := flags.Bool("require-native", false, "fail unless native macOS ARM64 observations are complete")
	if err := flags.Parse(args[1:]); err != nil {
		return err
	}
	if len(flags.Args()) != 0 {
		return fmt.Errorf("unexpected positional arguments: %v", flags.Args())
	}
	absRoot, err := filepath.Abs(*root)
	if err != nil {
		return err
	}
	switch args[0] {
	case "capture":
		if *out == "" || *llvm == "" || *iterations < 1 || *iterations > 100000 || *timeout < 1 || *timeout > 60 {
			return fmt.Errorf("capture requires --out, --llvm-bin, iterations 1..100000 and timeout 1..60")
		}
		absOut, err := filepath.Abs(*out)
		if err != nil {
			return err
		}
		absLLVM, err := filepath.Abs(*llvm)
		if err != nil {
			return err
		}
		if err := capture(absRoot, absOut, absLLVM, *iterations, time.Duration(*timeout)*time.Second); err != nil {
			return err
		}
		*input = absOut
	case "validate":
		if *input == "" {
			return fmt.Errorf("validate requires --evidence")
		}
	default:
		return fmt.Errorf("unknown action %q", args[0])
	}
	result, err := validate(absRoot, *input)
	if err != nil {
		return err
	}
	data, err := json.MarshalIndent(result, "", "  ")
	if err != nil {
		return err
	}
	fmt.Println(string(data))
	if *requireNative && result.Native != "COMPLETE" {
		return fmt.Errorf("native macOS ARM64 qualification is BLOCKED: %s", result.Reason)
	}
	return nil
}
