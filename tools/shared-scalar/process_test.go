package main

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

func TestCommandTimeoutIsRetainedAndNeverPassed(t *testing.T) {
	output := t.TempDir()
	if err := os.Mkdir(filepath.Join(output, "logs"), 0755); err != nil {
		t.Fatal(err)
	}
	e := evidence{Output: output}
	r := recorder{e: &e, timeout: 100 * time.Millisecond}
	_, err := r.command("timeout", output, "/bin/sh", "-c", "printf started; sleep 30")
	if err == nil || len(e.Commands) != 1 || e.Commands[0].Status != "TIMED_OUT" {
		t.Fatalf("timeout not retained: error=%v commands=%+v", err, e.Commands)
	}
	data, err := os.ReadFile(filepath.Join(output, "logs/timeout.stdout"))
	if err != nil || !strings.Contains(string(data), "started") {
		t.Fatalf("partial timeout output lost: %s, %v", data, err)
	}
}
