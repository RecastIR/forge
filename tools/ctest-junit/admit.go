package main

import (
	"errors"
	"fmt"
	"io"
	"os"
	"syscall"

	"github.com/RecastIR/forge/tools/internal/ctestadmission"
)

const admissionUsage = "ctest-junit --admit --preset dev|sanitize|release --run-id ID --inventory FILE -- REPORT"

// Keep the spelling fixed for independent validation by the sealed owner.
// The report and captured configuration never select repository policy.
func admit(args []string) ctestadmission.Outcome {
	if len(args) != 9 || args[1] != "--preset" || args[3] != "--run-id" || args[5] != "--inventory" || args[7] != "--" {
		return ctestadmission.Outcome{Status: 2, Kind: "invocation", Code: "usage", Detail: admissionUsage}
	}
	selection, err := policySelections()
	if err != nil {
		return ctestadmission.Outcome{Status: 5, Kind: "internal", Code: "selection_data", Detail: err.Error()}
	}
	return selection.Admit(ctestadmission.Request{Preset: args[2], RunID: args[4], Inventory: args[6], Report: args[8]})
}

func appendNote(path, note string) error {
	f, err := os.OpenFile(path, os.O_CREATE|os.O_WRONLY|os.O_APPEND|syscall.O_NONBLOCK, 0666)
	if err != nil {
		return err
	}
	_, err = fmt.Fprintln(f, note)
	closeErr := f.Close()
	if err != nil {
		return err
	}
	return closeErr
}

func summaryError(err error) string {
	class := "OSError"
	switch {
	case errors.Is(err, syscall.EISDIR):
		class = "IsADirectoryError"
	case errors.Is(err, syscall.ENOTDIR):
		class = "NotADirectoryError"
	case errors.Is(err, os.ErrPermission):
		class = "PermissionError"
	case errors.Is(err, os.ErrNotExist):
		class = "FileNotFoundError"
	case errors.Is(err, syscall.EPIPE):
		class = "BrokenPipeError"
	}
	return class + ": " + ctestadmission.FileError(err)
}

// The stage file precedes stderr, including on a failed run. Never emit a
// successful note if its file write failed. Interpreter frames are not part
// of the Go diagnostic.
func publish(out ctestadmission.Outcome, stderr io.Writer) int {
	if path := os.Getenv("GITHUB_STEP_SUMMARY"); path != "" {
		if err := appendNote(path, out.Note); err != nil {
			message := summaryError(err)
			// The incumbent enters its incomplete-run handler after a failed
			// success append. Preserve both errors if that write also fails.
			if out.Status == 0 && out.IncompleteNote != "" {
				if second := appendNote(path, out.IncompleteNote); second != nil {
					message += "\n\nDuring handling of the above exception, another exception occurred:\n\n" + summaryError(second)
				} else {
					message = out.IncompleteNote + "\nCould not validate mandatory CTest results: " + ctestadmission.FileError(err)
				}
			}
			if _, werr := fmt.Fprintln(stderr, message); werr != nil {
				return 5
			}
			return 1
		}
	}
	if _, err := fmt.Fprintln(stderr, out.Note); err != nil {
		return 5
	}
	if out.Detail != "" {
		if _, err := fmt.Fprintln(stderr, out.Detail); err != nil {
			return 5
		}
	}
	return out.Status
}
