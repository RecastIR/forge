package main

import (
	"bytes"
	"encoding/json"
	"encoding/xml"
	"io"
	"os"
	"reflect"
	"runtime"
	"syscall"
	"testing"
	"time"
)

func TestStreams(t *testing.T) {
	raw := []byte("<r><testcase name='a'><system-out/><system-err>α<![CDATA[b]]>&amp;<!--x-->c<u/>tail</system-err><system-out>after</system-out><system-err/></testcase></r>")
	c, err := scanReport(raw, true)
	if err != nil || len(c) != 1 || !reflect.DeepEqual(c[0].Out, []string{"", "after"}) || !reflect.DeepEqual(c[0].Err, []string{"αb&c", ""}) {
		t.Fatalf("streams %#v %#v", c, err)
	}
}

func cpu() int64 {
	var r syscall.Rusage
	if err := syscall.Getrusage(syscall.RUSAGE_SELF, &r); err != nil {
		panic(err)
	}
	return r.Utime.Nano() + r.Stime.Nano()
}
func TestSample(t *testing.T) {
	path := os.Getenv("REPORT")
	if path == "" {
		t.Skip()
	}
	raw, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	bad := os.Getenv("BAD") != ""
	scan := func(collect bool) []testcase {
		c, p := scanReport(raw, collect)
		if (p != nil) != bad || (bad && c != nil) {
			t.Fatalf("report %#v", p)
		}
		return c
	}
	c := scan(true)
	tasks := map[string]func(){"facts": func() { scan(true) }, "walk": func() { scan(false) }}
	if !bad {
		s := mustSelections(t)
		required := s.Native
		if os.Getenv("SUITE") == "release" {
			required = s.Release
		}
		check := func(c []testcase) {
			if p := s.checkPolicy(c, required, os.Getenv("C")); (p != nil) != (os.Getenv("FAIL") != "") {
				t.Fatalf("policy %#v", p)
			}
		}
		tasks["policy"] = func() { check(c) }
		tasks["complete"] = func() { check(scan(true)) }
		tasks["serialize"] = func() {
			if err := json.NewEncoder(io.Discard).Encode(report{schemaVersion, c}); err != nil {
				t.Fatal(err)
			}
		}
		tasks["raw"] = func() {
			d := xml.NewDecoder(bytes.NewReader(raw))
			for {
				_, e := d.RawToken()
				if e == io.EOF {
					return
				}
				if e != nil {
					t.Fatal(e)
				}
			}
		}
	}
	stats := map[string][][5]int64{}
	for name, f := range tasks {
		if phase := os.Getenv("PHASE"); phase != "" && name != phase {
			continue
		}
		f()
		n := 7
		if len(raw) < 50000 {
			n = 100
		}
		if os.Getenv("PHASE") != "" {
			n = 55
		}
		for range 5 {
			var a, b runtime.MemStats
			runtime.ReadMemStats(&a)
			c := cpu()
			start := time.Now()
			for range n {
				f()
			}
			ns := time.Since(start).Nanoseconds()
			used := cpu() - c
			runtime.ReadMemStats(&b)
			stats[name] = append(stats[name], [5]int64{int64(n), ns, used, int64(b.Mallocs - a.Mallocs), int64(b.TotalAlloc - a.TotalAlloc)})
		}
	}
	if err := json.NewEncoder(os.Stdout).Encode(stats); err != nil {
		t.Fatal(err)
	}
}
