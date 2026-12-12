// Run only through resources.py in an offline source overlay.
package main

import (
	"encoding/json"
	"errors"
	"os"
	"os/exec"
	"runtime"
	"syscall"
	"time"

	"github.com/RecastIR/forge/tools/internal/ctestinput"
	"github.com/RecastIR/forge/tools/internal/ctestreport"
)

type sample struct {
	Code      string `json:"code"`
	Message   string `json:"message,omitempty"`
	Offset    int64  `json:"offset,omitempty"`
	Cases     int    `json:"cases,omitempty"`
	Streams   int    `json:"streams,omitempty"`
	Text      int    `json:"text_bytes,omitempty"`
	WallNS    int64  `json:"wall_ns"`
	CPUNS     int64  `json:"cpu_ns"`
	Allocs    uint64 `json:"allocs"`
	Allocated uint64 `json:"allocated_bytes"`
	PeakBytes int64  `json:"peak_rss_bytes"`
}

func measure(path string) sample {
	var before, after runtime.MemStats
	runtime.GC()
	runtime.ReadMemStats(&before)
	start := time.Now()
	data, err := ctestinput.Read(path, ctestreport.MaxReportBytes)
	var row sample
	var report *ctestreport.Report
	switch {
	case errors.Is(err, ctestinput.ErrLimit) && data == nil:
		row.Code = "acquisition_limit"
	case err != nil:
		panic(err)
	default:
		r, p := ctestreport.ParseAdmission(data)
		if p == nil {
			report = r
			row.Code, row.Cases = "parsed", r.Len()
		} else if r == nil {
			row.Code, row.Message, row.Offset = p.Code, p.Message, p.Offset
		} else {
			panic("observations published on failure")
		}
	}
	row.WallNS = time.Since(start).Nanoseconds()
	runtime.ReadMemStats(&after)
	row.Allocated = after.TotalAlloc - before.TotalAlloc
	row.Allocs = after.Mallocs - before.Mallocs
	if report != nil {
		for _, c := range report.Cases() {
			for s := range c.Streams() {
				row.Streams++
				row.Text += len(s.Text)
			}
		}
	}
	return row
}

func main() {
	var row sample
	if len(os.Args) == 2 {
		// Start the measured process from a small parent. A Python fixture
		// generator can otherwise contaminate child peak RSS on Linux.
		cmd := exec.Command(os.Args[0], "child", os.Args[1])
		cmd.Stderr = os.Stderr
		out, err := cmd.Output()
		if err != nil {
			panic(err)
		}
		if err := json.Unmarshal(out, &row); err != nil {
			panic(err)
		}
		state := cmd.ProcessState
		row.CPUNS = (state.UserTime() + state.SystemTime()).Nanoseconds()
		row.PeakBytes = state.SysUsage().(*syscall.Rusage).Maxrss
		if runtime.GOOS == "linux" {
			row.PeakBytes *= 1024
		}
	} else {
		row = measure(os.Args[2])
	}
	if err := json.NewEncoder(os.Stdout).Encode(row); err != nil {
		panic(err)
	}
}
