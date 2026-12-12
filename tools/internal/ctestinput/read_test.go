package ctestinput

import (
	"errors"
	"io"
	"math"
	"os"
	"path/filepath"
	"strings"
	"syscall"
	"testing"
	"testing/iotest"
)

func TestRead(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, "report")
	for _, body := range []string{"", "abc", "abcd", "abcde"} {
		if err := os.WriteFile(path, []byte(body), 0600); err != nil {
			t.Fatal(err)
		}
		data, err := Read(path, 4)
		if len(body) <= 4 {
			if err != nil || string(data) != body {
				t.Fatal(body, data, err)
			}
		} else if data != nil || !errors.Is(err, ErrLimit) {
			t.Fatal(data, err)
		}
	}
	pipe := filepath.Join(dir, "fifo")
	if err := syscall.Mkfifo(pipe, 0600); err != nil {
		t.Fatal(err)
	}
	for _, bad := range []string{dir, pipe, os.DevNull, filepath.Join(dir, "missing")} {
		if data, err := Read(bad, 4); data != nil || err == nil || errors.Is(err, ErrLimit) {
			t.Fatal(bad, data, err)
		}
	}
}

func TestIncompleteOrOverlong(t *testing.T) {
	for _, tc := range []struct {
		body        string
		size, limit int64
		want        error
	}{
		{"", math.MaxInt64, 4, ErrLimit},
		{"", -1, 4, ErrLimit},
		{"abc", 4, 4, io.ErrUnexpectedEOF},
		{"abcde", 4, 4, ErrLimit},
		{"abcd", 3, 4, nil},
	} {
		data, err := readSize(strings.NewReader(tc.body), tc.size, tc.limit)
		if data != nil || err == nil || tc.want != nil && !errors.Is(err, tc.want) {
			t.Fatal(tc, data, err)
		}
	}
	fault := errors.New("probe failed")
	reader := io.MultiReader(strings.NewReader("abcd"), iotest.ErrReader(fault))
	if data, err := readSize(reader, 4, 4); data != nil || !errors.Is(err, fault) {
		t.Fatal(data, err)
	}
}

func TestReplacedFile(t *testing.T) {
	path := filepath.Join(t.TempDir(), "report")
	f, err := os.Create(path)
	if err != nil {
		t.Fatal(err)
	}
	defer f.Close()
	if err := os.Rename(path, path+".old"); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(path, nil, 0600); err != nil {
		t.Fatal(err)
	}
	if data, err := snapshot(f, 4); data != nil || err == nil {
		t.Fatal(data, err)
	}
}
