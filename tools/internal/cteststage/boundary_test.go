package cteststage

import (
	"testing"

	rw "github.com/RecastIR/forge/tools/internal/reservedwait"
	"github.com/RecastIR/forge/tools/internal/reservedwait/testkit"
)

// TestQ3b1ExpiryWitness also compiles against the original e522ad4 adapter.
// There, the primary wait reached the boundary and the script failed the
// test on the next lifecycle call. Corrected, the cutoff leaves the whole
// allowance, so the running group is stopped, reaped and found absent.
func TestQ3b1ExpiryWitness(t *testing.T) {
	x := testkit.New(t, "R7-cutoff", false)
	var p process
	err := p.runReserved(x.Context, x.Platform, rw.Launch{}, nil, nil)
	end, bounded := x.Context.Deadline()
	if !bounded || err == nil || p.settled() || !p.Lifecycle.Trace.Retired || x.Now.After(end) ||
		x.Stops != 1 || x.Consumed != 1 || x.Absence != 1 || x.Releases != 1 {
		t.Fatal("cutoff did not retire the group before the boundary", p, err)
	}
}
