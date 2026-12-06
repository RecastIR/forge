package research

import (
	"math"
	"testing"
)

func near(a, b float64) bool { return math.Abs(a-b) < 1e-9 }

func TestSummarizeOddCount(t *testing.T) {
	s := Summarize([]float64{5, 1, 3, 9, 7})
	if s.Count != 5 || !near(s.Median, 5) || !near(s.Min, 1) || !near(s.Max, 9) || !near(s.Mean, 5) {
		t.Fatalf("unexpected summary %+v", s)
	}
	// Deviations from 5 are {4, 2, 0, 4, 2}: median 2.
	if !near(s.MAD, 2) || !near(s.RelativeMAD, 0.4) {
		t.Fatalf("unexpected MAD %+v", s)
	}
	// Rank position 0.4 between 1 and 3.
	if !near(s.P10, 1.8) || !near(s.P90, 8.2) {
		t.Fatalf("unexpected quantiles %+v", s)
	}
}

func TestSummarizeEvenCountInterpolates(t *testing.T) {
	s := Summarize([]float64{4, 1, 2, 3})
	if !near(s.Median, 2.5) {
		t.Fatalf("median %v", s.Median)
	}
}

func TestSummarizeEmpty(t *testing.T) {
	if s := Summarize(nil); s.Count != 0 {
		t.Fatalf("expected empty summary, got %+v", s)
	}
}

func TestRelativeSpread(t *testing.T) {
	if got := RelativeSpread([]float64{9, 10, 11}); !near(got, 0.2) {
		t.Fatalf("spread %v", got)
	}
}
