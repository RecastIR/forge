// Package ctestinput acquires completed local admission evidence.
package ctestinput

import (
	"errors"
	"fmt"
	"io"
	"math"
	"os"
	"syscall"
)

var ErrLimit = errors.New("input exceeds byte limit")

// Read copies one regular file, rejecting detected changes during acquisition.
// The caller still owns completion of the producer before admission.
func Read(path string, limit int64) ([]byte, error) {
	// Never wait for a FIFO writer, including after a path substitution.
	f, err := os.OpenFile(path, os.O_RDONLY|syscall.O_NONBLOCK|syscall.O_NOCTTY, 0)
	if err != nil {
		return nil, err
	}
	data, err := snapshot(f, limit)
	closeErr := f.Close()
	if err != nil {
		return nil, &os.PathError{Op: "read", Path: path, Err: err}
	}
	if closeErr != nil {
		return nil, closeErr
	}
	return data, nil
}

func snapshot(f *os.File, limit int64) ([]byte, error) {
	before, err := f.Stat()
	if err != nil {
		return nil, err
	}
	if !before.Mode().IsRegular() {
		return nil, errors.New("expected a regular file")
	}
	data, err := readSize(f, before.Size(), limit)
	if err != nil {
		return nil, err
	}
	after, err := os.Stat(f.Name())
	if err != nil {
		return nil, err
	}
	if !os.SameFile(before, after) || before.Size() != after.Size() || !before.ModTime().Equal(after.ModTime()) {
		return nil, errors.New("input changed during acquisition")
	}
	return data, nil
}

func readSize(r io.Reader, size, limit int64) ([]byte, error) {
	if size < 0 || size > math.MaxInt || size > limit {
		return nil, fmt.Errorf("%w (%d bytes)", ErrLimit, limit)
	}
	data := make([]byte, int(size))
	if _, err := io.ReadFull(r, data); err != nil {
		return nil, fmt.Errorf("incomplete input: %w", err)
	}
	// Check EOF even for an exact-limit file, without allocating limit+1.
	var extra [1]byte
	n, err := r.Read(extra[:])
	if n != 0 {
		if size == limit {
			return nil, fmt.Errorf("%w (%d bytes)", ErrLimit, limit)
		}
		return nil, errors.New("input grew during acquisition")
	}
	if err != io.EOF {
		if err == nil {
			err = io.ErrNoProgress
		}
		return nil, err
	}
	return data, nil
}
