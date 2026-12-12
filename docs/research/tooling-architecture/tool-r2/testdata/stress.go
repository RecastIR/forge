// Executed in a disposable copy of the candidate module by stress.py.
package main

import (
	"encoding/json"
	"os"
	"runtime"
	"syscall"
	"time"

	"github.com/RecastIR/forge/tools/internal/ctestreport"
)

func main() {
	raw, err := os.ReadFile(os.Args[1])
	if err != nil {
		panic(err)
	}
	var a, b runtime.MemStats
	runtime.GC()
	runtime.ReadMemStats(&a)
	start := time.Now()
	r, p := ctestreport.Parse(raw)
	ns := time.Since(start).Nanoseconds()
	runtime.ReadMemStats(&b)
	var usage syscall.Rusage
	if syscall.Getrusage(syscall.RUSAGE_SELF, &usage) != nil {
		panic("getrusage")
	}
	row := map[string]any{"wall_ns": ns, "bytes": len(raw), "rss_KiB": usage.Maxrss, "allocated": b.TotalAlloc - a.TotalAlloc, "allocs": b.Mallocs - a.Mallocs}
	if p != nil {
		if r != nil {
			panic("partial report")
		}
		row["code"], row["offset"] = p.Code, p.Offset
	} else {
		row["cases"] = r.Len()
		var streams, chars, attributes, values int
		for _, c := range r.Cases() {
			for _, value := range c.Attributes() {
				attributes++
				values += len(value)
			}
			for s := range c.Streams() {
				streams++
				chars += len(s.Text)
			}
		}
		row["streams"], row["text"], row["attrs"], row["values"] = streams, chars, attributes, values
	}
	if err := json.NewEncoder(os.Stdout).Encode(row); err != nil {
		panic(err)
	}
}
