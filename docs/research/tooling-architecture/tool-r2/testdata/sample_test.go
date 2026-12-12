package main

import (
	"encoding/json/v2"
	"fmt"
	"os"
	"path/filepath"
	"runtime"
	"syscall"
	"testing"
	"time"

	"github.com/RecastIR/forge/tools/internal/ctestreport"
)

func cpu() int64 {
	var r syscall.Rusage
	if err := syscall.Getrusage(syscall.RUSAGE_SELF, &r); err != nil {
		panic(err)
	}
	return r.Utime.Nano() + r.Stime.Nano()
}

func TestSample(t *testing.T) {
	path, preset := os.Getenv("REPORT"), os.Getenv("PRESET")
	data, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	s := mustSelections(t)
	root, run := os.Getenv("C"), os.Getenv("FORGE_TEST_RUN_ID")
	inventory := filepath.Join(filepath.Dir(path), "inventory.json")
	var d definition
	if err := json.Unmarshal(contractBytes, &d); err != nil {
		t.Fatal(err)
	}
	task := os.Getenv("TASK")
	bad := os.Getenv("BAD") != ""
	required := s.Native
	if preset == "release" {
		required = s.Release
	}
	op := func() {
		r, p := ctestreport.Parse(data)
		if (p != nil) != bad || bad && r != nil {
			t.Fatal("wrong disposition", p)
		}
		switch task {
		case "generic":
			if problem := s.checkPolicy(r, required, root); problem != nil {
				t.Fatal(problem)
			}
		case "admit":
			if v := evaluate(r, root, preset, inventory, run, d, s); v.status != 0 {
				t.Fatal(v)
			}
		case "facts":
		default:
			t.Fatal(task)
		}
	}
	op()
	startCPU := cpu()
	start := time.Now()
	n := 0
	for time.Since(start) < 250*time.Millisecond {
		op()
		n++
	}
	wall := time.Since(start).Nanoseconds()
	used := cpu() - startCPU
	var a, b runtime.MemStats
	runtime.ReadMemStats(&a)
	for range 5 {
		op()
	}
	runtime.ReadMemStats(&b)
	fmt.Printf("%d %d %d %d %d\n", n, wall, used, (b.Mallocs-a.Mallocs)/5, (b.TotalAlloc-a.TotalAlloc)/5)
}
