// ctest-junit reads CTest facts and optionally evaluates experimental oracle policy.
package main

import (
	"crypto/sha256"
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"os"
	"regexp"
	"strings"

	"github.com/RecastIR/forge/tools/internal/ctestadmission"
	"github.com/RecastIR/forge/tools/internal/ctestreport"
)

const schemaVersion = 1
const usage = "usage: ctest-junit [--] REPORT"
const policyUsage = "ctest-junit --policy [--suite native|release] [--root DIR] ([--] REPORT | --ctest-regex)\n" +
	"       ctest-junit --evidence [--root DIR] [--] REPORT"

type report struct {
	SchemaVersion int        `json:"schema_version"`
	Cases         []testcase `json:"cases"`
}

type testcase struct {
	Attributes map[string]string `json:"attributes"`
	Failure    bool              `json:"failure"`
	Skipped    bool              `json:"skipped"`
	Error      bool              `json:"error"`
	SystemOut  *string           `json:"system_out"`
	SystemErr  *string           `json:"system_err"`
}

type diagnostic struct {
	SchemaVersion int    `json:"schema_version"`
	Kind          string `json:"kind"`
	Code          string `json:"code"`
	Message       string `json:"message"`
	Path          string `json:"path,omitempty"`
	ByteOffset    *int64 `json:"byte_offset,omitempty"`
}

func main() {
	os.Exit(run(os.Args[1:], os.Stdout, os.Stderr))
}

func filter(required []string) string {
	names := make([]string, len(required))
	for i, name := range required {
		names[i] = regexp.QuoteMeta(name)
	}
	return "^(" + strings.Join(names, "|") + ")$"
}

type options struct {
	mode, path, root, suite string
	regex                   bool
}

func parseOptions(args []string) (options, error) {
	var opts options
	if len(args) > 0 && (args[0] == "--policy" || args[0] == "--evidence") {
		opts.mode = args[0]
		flags := flag.NewFlagSet("ctest-junit", flag.ContinueOnError)
		flags.SetOutput(io.Discard)
		flags.StringVar(&opts.root, "root", ".", "repository root")
		opts.suite = "native"
		if opts.mode == "--policy" {
			flags.StringVar(&opts.suite, "suite", "native", "native or release")
			flags.BoolVar(&opts.regex, "ctest-regex", false, "print exact filter")
		}
		if err := flags.Parse(args[1:]); err != nil {
			return options{}, err
		}
		if opts.suite != "native" && opts.suite != "release" {
			return options{}, fmt.Errorf("unknown suite %q", opts.suite)
		}
		if opts.root == "" {
			return options{}, fmt.Errorf("missing repository root")
		}
		args = flags.Args()
		if opts.regex {
			if len(args) != 0 {
				return options{}, fmt.Errorf("--ctest-regex does not accept a report")
			}
			return opts, nil
		}
	} else if len(args) > 0 && args[0] == "--" {
		args = args[1:]
	} else if len(args) > 0 && strings.HasPrefix(args[0], "-") {
		return options{}, fmt.Errorf("%s", usage)
	}
	if len(args) != 1 || args[0] == "" {
		if opts.mode != "" {
			return options{}, fmt.Errorf("one CTest JUnit report is required")
		}
		return options{}, fmt.Errorf("%s", usage)
	}
	opts.path = args[0]
	return opts, nil
}

func run(args []string, stdout, stderr io.Writer) int {
	fail := func(status int, kind, code, message, path string, offset *int64) int {
		item := diagnostic{schemaVersion, kind, code, message, path, offset}
		if err := json.NewEncoder(stderr).Encode(item); err != nil {
			return 5
		}
		return status
	}
	writeErr := func(err error, path string) int {
		if err != nil {
			return fail(5, "internal", "write_output", err.Error(), path, nil)
		}
		return 0
	}

	if len(args) == 1 && (args[0] == "--help" || args[0] == "-h") {
		_, err := fmt.Fprintln(stdout, usage+"\n       "+policyUsage+"\n       "+admissionUsage)
		return writeErr(err, "")
	}
	if len(args) == 1 && args[0] == "--provisioning-selection-sha256" {
		if _, err := policySelections(); err != nil {
			return fail(5, "internal", "selection_data", err.Error(), "", nil)
		}
		_, err := fmt.Fprintf(stdout, "%x\n", sha256.Sum256(embeddedSelections))
		return writeErr(err, "")
	}
	if len(args) > 0 && args[0] == "--admit" {
		out := admit(args)
		if out.Kind != "" {
			return fail(out.Status, out.Kind, out.Code, out.Detail, out.Path, out.Offset)
		}
		return publish(out, stderr)
	}
	opts, err := parseOptions(args)
	if err != nil {
		return fail(2, "invocation", "usage", err.Error(), "", nil)
	}
	var selection selections
	var required []string
	if opts.mode != "" {
		selection, err = policySelections()
		if err != nil {
			return fail(5, "internal", "selection_data", err.Error(), "", nil)
		}
		required = selection.Native
		if opts.suite == "release" {
			required = selection.Release
		}
	}
	if opts.regex {
		_, err := fmt.Fprintln(stdout, filter(required))
		return writeErr(err, "")
	}

	path := opts.path
	data, err := os.ReadFile(path)
	if err != nil {
		return fail(3, "input_access", "read_report", err.Error(), path, nil)
	}
	cases, problem := ctestreport.Parse(data)
	if problem != nil {
		return fail(4, "xml", problem.Code, problem.Message, path, &problem.Offset)
	}

	// Complete validation before publishing a result. Even a failed output
	// write must make the command unsuccessful.
	var result ctestadmission.Evidence
	var rejection *ctestadmission.PolicyError
	switch opts.mode {
	case "--policy":
		rejection = selection.CheckPolicy(cases, required, opts.root)
	case "--evidence":
		result, rejection = selection.ProjectEvidence(cases, opts.root)
	default:
		return writeErr(json.NewEncoder(stdout).Encode(report{schemaVersion, projectV1(cases)}), path)
	}
	if rejection != nil {
		if rejection.Code == "lift_inventory" {
			return fail(3, "input_access", rejection.Code, rejection.Message, path, nil)
		}
		if opts.mode == "--policy" && rejection.Code != "missing_name" {
			message := rejection.Message
			if rejection.Code == "truncated" {
				message = "Could not validate mandatory CTest results: " + message
			}
			if _, err := fmt.Fprintln(stderr, message); err != nil {
				return 5
			}
			return 1
		}
		return fail(1, "policy", rejection.Code, rejection.Message, path, nil)
	}
	if opts.mode == "--evidence" {
		return writeErr(json.NewEncoder(stdout).Encode(result), path)
	}
	return 0
}
