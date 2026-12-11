// ctest-junit reads the observable testcase facts in a CTest JUnit file.
package main

import (
	"encoding/json"
	"fmt"
	"io"
	"os"
	"strings"
)

const schemaVersion = 1
const usage = "usage: ctest-junit [--] REPORT"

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

func run(args []string, stdout, stderr io.Writer) int {
	fail := func(status int, kind, code, message, path string, offset *int64) int {
		item := diagnostic{schemaVersion, kind, code, message, path, offset}
		if err := json.NewEncoder(stderr).Encode(item); err != nil {
			return 5
		}
		return status
	}

	if len(args) == 1 && (args[0] == "--help" || args[0] == "-h") {
		if _, err := fmt.Fprintln(stdout, usage); err != nil {
			return fail(5, "internal", "write_output", err.Error(), "", nil)
		}
		return 0
	}
	literal := len(args) != 0 && args[0] == "--"
	if literal {
		args = args[1:]
	}
	if len(args) != 1 || args[0] == "" || (!literal && strings.HasPrefix(args[0], "-")) {
		return fail(2, "invocation", "usage", usage, "", nil)
	}
	path := args[0]
	data, err := os.ReadFile(path)
	if err != nil {
		return fail(3, "input_access", "read_report", err.Error(), path, nil)
	}
	cases, problem := scanReport(data, true)
	if problem != nil {
		return fail(4, "xml", problem.code, problem.message, path, &problem.offset)
	}

	// Encoding completes before publishing any bytes. The exit code also
	// lets a consumer reject a short write on an already-open output stream.
	if err := json.NewEncoder(stdout).Encode(report{schemaVersion, cases}); err != nil {
		return fail(5, "internal", "write_output", err.Error(), path, nil)
	}
	return 0
}
