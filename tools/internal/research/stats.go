package research

import (
	"math"
	"sort"
)

// Summary describes one sample distribution. Quantiles use linear interpolation between
// closest ranks. MAD is the median absolute deviation from the median.
type Summary struct {
	Count  int     `json:"count"`
	Median float64 `json:"median"`
	Mean   float64 `json:"mean"`
	Min    float64 `json:"min"`
	Max    float64 `json:"max"`
	P10    float64 `json:"p10"`
	P90    float64 `json:"p90"`
	MAD    float64 `json:"mad"`
	// RelativeMAD is MAD / median, a scale-free dispersion measure.
	RelativeMAD float64 `json:"relativeMad"`
}

// Quantile interpolates the q-quantile of an ascending slice.
func Quantile(sorted []float64, q float64) float64 {
	if len(sorted) == 0 {
		return math.NaN()
	}
	position := q * float64(len(sorted)-1)
	lower := int(math.Floor(position))
	upper := int(math.Ceil(position))
	weight := position - float64(lower)
	return sorted[lower]*(1-weight) + sorted[upper]*weight
}

// Summarize computes the distribution summary of values in any order.
func Summarize(values []float64) Summary {
	if len(values) == 0 {
		return Summary{}
	}
	sorted := append([]float64(nil), values...)
	sort.Float64s(sorted)
	sum := 0.0
	for _, value := range sorted {
		sum += value
	}
	median := Quantile(sorted, 0.5)
	deviations := make([]float64, len(sorted))
	for i, value := range sorted {
		deviations[i] = math.Abs(value - median)
	}
	sort.Float64s(deviations)
	mad := Quantile(deviations, 0.5)
	relative := 0.0
	if median != 0 {
		relative = mad / median
	}
	return Summary{
		Count:       len(sorted),
		Median:      median,
		Mean:        sum / float64(len(sorted)),
		Min:         sorted[0],
		Max:         sorted[len(sorted)-1],
		P10:         Quantile(sorted, 0.1),
		P90:         Quantile(sorted, 0.9),
		MAD:         mad,
		RelativeMAD: relative,
	}
}

// RelativeSpread is (max - min) / median over per-process medians: how far independent
// processes disagree about the same candidate.
func RelativeSpread(values []float64) float64 {
	summary := Summarize(values)
	if summary.Count == 0 || summary.Median == 0 {
		return 0
	}
	return (summary.Max - summary.Min) / summary.Median
}
