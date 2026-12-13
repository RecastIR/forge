// Package ctestpublish renders completed CTest admission outcomes.
package ctestpublish

import (
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"syscall"

	"github.com/RecastIR/forge/tools/internal/ctestadmission"
)

type Diagnostic struct {
	SchemaVersion int    `json:"schema_version"`
	Kind          string `json:"kind"`
	Code          string `json:"code"`
	Message       string `json:"message"`
	Path          string `json:"path,omitempty"`
	ByteOffset    *int64 `json:"byte_offset,omitempty"`
}

func Failure(stderr io.Writer, status int, kind, code, message, path string, offset *int64) int {
	item := Diagnostic{1, kind, code, message, path, offset}
	if err := json.NewEncoder(stderr).Encode(item); err != nil {
		return 5
	}
	return status
}

// CheckDirectory checks a physical absolute publication directory, including
// its ancestors. A dangling marker still reserves the directory.
func CheckDirectory(dir string) error {
	if !filepath.IsAbs(dir) {
		return fmt.Errorf("expected absolute publication directory: %s", dir)
	}
	for ; dir != "/"; dir = filepath.Dir(dir) {
		for _, name := range []string{".forge-ctest-managed", ".ctest-unsettled", "guest-process.active"} {
			marker := filepath.Join(dir, name)
			if _, err := os.Lstat(marker); !errors.Is(err, os.ErrNotExist) {
				return fmt.Errorf("managed or unsettled publication directory: %s", marker)
			}
		}
	}
	return nil
}

func appendNote(path, note string) error {
	// Direct admission has no outer stage to check the summary destination.
	parent, _ := filepath.Split(path)
	if parent == "" {
		parent = "."
	}
	dir, err := filepath.EvalSymlinks(parent)
	if err != nil {
		return err
	}
	dir, err = filepath.Abs(dir)
	if err != nil {
		return err
	}
	if err = CheckDirectory(dir); err != nil {
		return err
	}
	st, err := os.Lstat(path)
	if err == nil && st.Mode()&os.ModeSymlink != 0 {
		path, err = filepath.EvalSymlinks(path)
		if err != nil {
			return err
		}
		path, err = filepath.Abs(path)
		if err != nil {
			return err
		}
		if err = CheckDirectory(filepath.Dir(path)); err != nil {
			return err
		}
		st, err = os.Lstat(path)
	}
	if err != nil && !errors.Is(err, os.ErrNotExist) {
		return err
	}
	if err == nil && st.Mode().IsRegular() && st.Sys().(*syscall.Stat_t).Nlink != 1 {
		return fmt.Errorf("multiply linked summary: %s", path)
	}
	f, err := os.OpenFile(path, os.O_CREATE|os.O_WRONLY|os.O_APPEND|syscall.O_NONBLOCK|syscall.O_NOFOLLOW, 0666)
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
func Publish(out ctestadmission.Outcome, path string, stderr io.Writer) int {
	if out.Kind != "" {
		return Failure(stderr, out.Status, out.Kind, out.Code, out.Detail, out.Path, out.Offset)
	}
	if path != "" {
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
