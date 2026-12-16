// Package q5b exercises a frozen synthetic scenario. No command runner.
package q5b

import (
	"bufio"
	"compress/gzip"
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"io"
	"math"
	"os"
	"path/filepath"
	"testing"
)

type obj = map[string]any
type seq = []any
type times = map[string]int64

const sec int64 = 1_000_000_000
const mib = 1 << 20

func must(err error) {
	if err != nil {
		panic(err)
	}
}
func insist(ok bool, why string) {
	if !ok {
		panic(why)
	}
}
func canonical(o any) []byte { b, e := json.Marshal(o); must(e); return b }
func digest(b []byte) string { return fmt.Sprintf("%x", sha256.Sum256(b)) }

type overflow struct{}

func add(ns ...int64) int64 {
	var n int64
	for _, v := range ns {
		if v < 0 || n > math.MaxInt64-v {
			panic(overflow{})
		}
		n += v
	}
	return n
}
func units(n, scale int64) int64 {
	if n < 0 || scale <= 0 || n > math.MaxInt64/scale {
		panic(overflow{})
	}
	return n * scale
}

func read(name string, dest any) {
	f, e := os.Open(name)
	must(e)
	defer f.Close()
	b, e := io.ReadAll(io.LimitReader(f, 4*mib+1))
	must(e)
	insist(len(b) <= 4*mib, "input bound")
	must(json.Unmarshal(b, dest))
}

func scan(name string, compressed bool, visit func(int, []byte)) {
	f, e := os.Open(name)
	must(e)
	defer f.Close()
	var src io.Reader = f
	if compressed {
		z, e := gzip.NewReader(f)
		must(e)
		defer z.Close()
		src = z
	}
	s := bufio.NewScanner(io.LimitReader(src, 128*mib+1))
	s.Buffer(make([]byte, 64*1024), 3*mib)
	n, size := 0, 0
	for s.Scan() {
		b := s.Bytes()
		size += len(b) + 1
		insist(n < 40001 && size <= 128*mib, "table bound")
		visit(n, b)
		n++
	}
	must(s.Err())
}

func emit(name string, fill func(func(any))) {
	f, e := os.OpenFile(filepath.Join(os.Getenv("Q5_OUT"), name), os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0600)
	must(e)
	defer f.Close()
	z := gzip.NewWriter(f)
	enc := json.NewEncoder(z)
	fill(func(o any) { must(enc.Encode(o)) })
	must(z.Close())
	must(f.Sync())
}

type scenario struct {
	Focal, Use, Companion, Cheap, Shared string
	Before                               times `json:"prelude_ns"`
	After                                times `json:"after_start_ns"`
	Hold                                 times `json:"bounds_ns"`
	Actual                               times `json:"observations_ns"`
	Authority                            struct {
		Source, Nonstart, Clock, Domain string
		Generation                      int64
		Scale                           int64 `json:"lower_ns_per_remaining_tick"`
	}
}
type limits struct {
	Lift      int64               `json:"lift_ceiling_s"`
	Cleanup   int64               `json:"command_cleanup_ns"`
	Caps      times               `json:"job_seconds"`
	Targets   map[string][2]int64 `json:"watchdog_target_seconds"`
	Workers   times
	Builds    int64 `json:"build_workers"`
	Protected times `json:"protected_counts"`
	Synthetic struct {
		Dispatch   scenario
		Allocation int64 `json:"allocation_s"`
		Planning   struct {
			Service  []int64 `json:"service_ns"`
			Drain    int64   `json:"drain_ns"`
			Logical  int64   `json:"logical_ns"`
			Build    int64   `json:"build_ns"`
			Prepare  int64   `json:"prepare_ns"`
			Transfer int64   `json:"transfer_ns"`
			Readback int64   `json:"readback_ns"`
			Finish   int64   `json:"finish_ns"`
			Gap      int64   `json:"gap_ns"`
		}
	}
}
type row struct {
	ID, Acquisition, Expected, Condition string
	Deadline                             *int64 `json:"deadline_s"`
	Command                              *string
	After                                []string
	Identity                             struct{ Lane, Kind string }
	Inputs                               struct {
		Executable any
		Products   map[string]any
		Properties json.RawMessage
	}
	Streams map[string]*int64
	Files   times
}

func (r *row) window() int64 {
	if r.Deadline == nil {
		return -1
	}
	return units(*r.Deadline, sec)
}
func (r *row) launched() bool { return r.Acquisition == "acquired" }

func records(profile string) ([]*row, map[string]string) {
	var rows []*row
	jobs := map[string]string{}
	scan(filepath.Join(os.Getenv("Q5_RECORDS"), profile, "handoff.jsonl.gz"), true, func(n int, b []byte) {
		if n == 0 {
			var head struct {
				Context struct {
					Lanes map[string]struct{ Producer string }
				}
			}
			must(json.Unmarshal(b, &head))
			for lane, v := range head.Context.Lanes {
				jobs[lane] = v.Producer
			}
			return
		}
		r := new(row)
		must(json.Unmarshal(b, r))
		insist(r.launched() == (r.Command != nil), r.ID)
		rows = append(rows, r)
	})
	return rows, jobs
}

func TestChecked(t *testing.T) {
	if add(0, math.MaxInt64) != math.MaxInt64 || units(10, sec) != 10000000000 {
		t.Fatal("duration")
	}
	for _, f := range []func(){func() { add(math.MaxInt64, 1) }, func() { add(-1) }, func() { units(math.MaxInt64, sec) }} {
		func() {
			defer func() {
				if _, ok := recover().(overflow); !ok {
					t.Fatal("no rejection")
				}
			}()
			f()
		}()
	}
}
