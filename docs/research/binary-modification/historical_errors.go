package main

import (
	"errors"
	"fmt"
)

// Unavailable evidence is not a semantic contradiction. Keep the repository's
// valid/invalid/incomplete convention through wrapping and the CLI boundary.
type incompleteEvidence struct{ subject string }

func (err *incompleteEvidence) Error() string { return err.subject }

func incompletef(format string, args ...any) error {
	return &incompleteEvidence{subject: fmt.Sprintf(format, args...)}
}

func isIncomplete(err error) bool {
	var missing *incompleteEvidence
	return errors.As(err, &missing)
}

func evidenceExitCode(err error) int {
	if err == nil {
		return 0
	}
	if isIncomplete(err) {
		return 2
	}
	return 1
}
