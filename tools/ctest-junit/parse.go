package main

import (
	"maps"

	"github.com/RecastIR/forge/tools/internal/ctestreport"
)

// The public v1 projection deliberately omits stream multiplicity and locations.
// Only the JSON command needs writable maps and nullable strings.
func projectV1(r *ctestreport.Report) []testcase {
	cases := make([]testcase, r.Len())
	for i, c := range r.Cases() {
		t := testcase{Attributes: maps.Collect(c.Attributes()), Failure: c.Failure, Skipped: c.Skipped, Error: c.Error}
		if out, ok := c.First(ctestreport.Stdout); ok {
			t.SystemOut = &out
		}
		if errText, ok := c.First(ctestreport.Stderr); ok {
			t.SystemErr = &errText
		}
		cases[i] = t
	}
	return cases
}
