package ctestadmission

import (
	"bytes"
	"encoding/json/jsontext"
	"encoding/json/v2"
	"errors"
	"fmt"
	"io"
	"math"
	"math/big"
	"slices"
	"strconv"
	"strings"
	"unicode"

	"github.com/RecastIR/forge/tools/internal/ctestreport"
)

// Keep absolute nanoseconds exact until after interval subtraction, including
// observations beyond uint64. Python 3.12 limits decimal integer conversions
// to 4300 digits. Signs, booleans and float syntax are not positive integers.
type nanoseconds struct{ value big.Int }

func (n *nanoseconds) UnmarshalJSON(raw []byte) error {
	if len(raw) <= maxIntegerDigits && raw[0] >= '1' && raw[0] <= '9' {
		if _, ok := n.value.SetString(string(raw), 10); ok {
			return nil
		}
	}
	return errors.New("expected positive integer nanoseconds")
}

func (n *nanoseconds) compare(other *nanoseconds) int {
	return n.value.Cmp(&other.value)
}

func (n *nanoseconds) since(start *nanoseconds) float64 {
	delta, _ := new(big.Int).Sub(&n.value, &start.value).Float64()
	return delta / 1e9
}

type terminal struct {
	Start    nanoseconds `json:"start_ns"`
	End      nanoseconds `json:"end_ns"`
	Run      string      `json:"run"`
	Preset   string      `json:"preset"`
	Command  string      `json:"command"`
	Artifact string      `json:"artifact"`
}

type observed struct {
	terminal
	seconds float64
}

// Python float accepts decimal Unicode digits and underscore separators,
// but does not accept the hexadecimal literals supported by ParseFloat.
func duration(text string, watchdog int) (float64, bool) {
	text = strings.TrimSpace(text)
	if strings.ContainsAny(text, "xX") {
		return 0, false
	}
	if strings.IndexFunc(text, func(r rune) bool { return r > 127 }) >= 0 {
		text = strings.Map(decimalDigit, text)
	}
	v, err := strconv.ParseFloat(text, 64)
	return v, err == nil && v > 0 && v <= float64(watchdog)
}

func decimalDigit(r rune) rune {
	if r > 127 && unicode.IsDigit(r) {
		// Go 1.27 uses Unicode 17. Keep decimal ranges absent from the
		// CPython 3.12 Unicode 15 table unconverted so float parsing fails.
		switch {
		case r >= 0x10d40 && r <= 0x10d49, r >= 0x116d0 && r <= 0x116e3,
			r >= 0x11bf0 && r <= 0x11bf9, r >= 0x11de0 && r <= 0x11de9,
			r >= 0x16130 && r <= 0x16139, r >= 0x16d70 && r <= 0x16d79,
			r >= 0x1ccf0 && r <= 0x1ccf9, r >= 0x1e5f1 && r <= 0x1e5fa:
			return r
		}
		// Nd code points form contiguous runs of decimal ten-digit sets.
		start := r
		for unicode.IsDigit(start - 1) {
			start--
		}
		return '0' + (r-start)%10
	}
	return r
}

func observe(c ctestreport.Case, group string, d processInventory) (observed, error) {
	g, ok := d[group]
	if !ok {
		return observed{}, errors.New("unknown process group")
	}
	watchdog := processRoles[0].watchdog
	if group == "managed" {
		watchdog = processRoles[1].watchdog
	}
	text, _ := c.Attribute("time")
	seconds, valid := duration(text, watchdog)
	if !valid {
		return observed{}, errors.New("invalid CTest duration")
	}
	var out string
	var stdout, stderr int
	for s := range c.Streams() {
		switch s.Channel {
		case ctestreport.Stdout:
			stdout++
			out = s.Text
		case ctestreport.Stderr:
			stderr++
		}
	}
	if stdout != 1 || stderr > 1 {
		return observed{}, errors.New("ambiguous CTest streams")
	}
	if !strings.HasSuffix(out, "\n") {
		return observed{}, errors.New("interrupted terminal record")
	}

	result := observed{seconds: seconds}
	index := 0
	for line := range strings.FieldsFuncSeq(out, liftLineBreak) {
		raw, found := strings.CutPrefix(line, "process record ")
		if !found {
			continue
		}
		if len(raw) > maxRecordBytes {
			return observed{}, fmt.Errorf("%w: process record exceeds %d bytes", errLimit, maxRecordBytes)
		}
		if err := result.readRecord([]byte(raw), group, index, g); err != nil {
			return observed{}, err
		}
		index++
	}
	if index != len(g.order)+2 {
		return observed{}, errors.New("incomplete process records")
	}
	return result, nil
}

// Compare each method including its digest in selection order. Exact typed
// equality and exact fields also enforce the producer's ordered method list
// digest without re-encoding untrusted observations.
func (r *observed) readRecord(raw []byte, group string, index int, g methodGroup) error {
	if err := checkJSON(raw, 32, "process record"); err != nil {
		return err
	}
	d := jsontext.NewDecoder(bytes.NewBuffer(raw))
	if start, err := d.ReadToken(); err != nil || start.Kind() != '[' {
		return errors.New("expected process record array")
	}
	var kind, name string
	if err := json.UnmarshalDecode(d, &kind); err != nil {
		return err
	}
	if err := json.UnmarshalDecode(d, &name); err != nil {
		return err
	}

	switch {
	case index == 0:
		var methods []string
		if kind != "selected" || name != group || json.UnmarshalDecode(d, &methods) != nil || !slices.Equal(methods, g.order) {
			return errors.New("incorrect process selection")
		}
	case index <= len(g.order):
		var got methodSummary
		want := g.methods[g.order[index-1]]
		if kind != "passed" || name != g.order[index-1] || json.UnmarshalDecode(d, &got, json.RejectUnknownMembers(true)) != nil ||
			!got.valid() || got.counts() != want.counts() || got.SHA256 != want.SHA256 {
			return errors.New("incomplete or changed process methods, cases or operations")
		}
	case index == len(g.order)+1:
		var digest string
		if kind != "complete" || name != group || json.UnmarshalDecode(d, &digest) != nil || digest != g.digest {
			return errors.New("missing process completion")
		}
		if err := json.UnmarshalDecode(d, &r.terminal, json.RejectUnknownMembers(true)); err != nil {
			return err
		}
		if r.Start.value.Sign() <= 0 || r.End.compare(&r.Start) <= 0 || r.End.since(&r.Start) > r.seconds+0.01 ||
			r.Run == "" || !slices.Contains([]string{"dev", "sanitize", "release"}, r.Preset) ||
			!sha256Text.MatchString(r.Command) || !sha256Text.MatchString(r.Artifact) {
			return errors.New("wrong process producer, command or interval")
		}
	default:
		return errors.New("extra process record")
	}
	if end, err := d.ReadToken(); err != nil || end.Kind() != ']' {
		return errors.New("unexpected process record length")
	}
	if _, err := d.ReadToken(); err != io.EOF {
		return errors.New("trailing process record data")
	}
	return nil
}

func coherent(rows []observed, release bool) bool {
	if len(rows) == 0 || (rows[0].Preset == "release") != release {
		return false
	}
	if release {
		return len(rows) == 1
	}
	if len(rows) != 2 {
		return false
	}
	a, b := &rows[0], &rows[1]
	if a.Run != b.Run || a.Preset != b.Preset || a.seconds+b.seconds > 160 {
		return false
	}
	if a.Start.compare(&b.Start) > 0 {
		a, b = b, a
	}
	return a.End.compare(&b.Start) <= 0 && !math.IsInf(b.End.since(&a.Start), 0)
}

func summary(rows []observed, fixture string) string {
	start, end := &rows[0].Start, &rows[0].End
	var total, elapsed float64
	var parts []string
	add := func(name string, seconds float64, target int) {
		review := ""
		if seconds > float64(target) {
			review = ", review"
		}
		parts = append(parts, fmt.Sprintf("%s %.3fs (target %ds%s)", name, seconds, target, review))
	}
	for i := range rows {
		r := &rows[i]
		if r.Start.compare(start) < 0 {
			start = &r.Start
		}
		if r.End.compare(end) > 0 {
			end = &r.End
		}
		elapsed += r.End.since(&r.Start)
		total += r.seconds
		target := processRoles[i].target
		if len(rows) == 1 {
			target = 45
		}
		add(processRoles[i].group, r.seconds, target)
	}
	if len(rows) == 2 {
		add("combined", total, 125)
	}
	span := end.since(start)
	if fixture == "" {
		fixture = "unreported"
	}
	return fmt.Sprintf("- guest_process %s, observed owner span %.3fs, inter-group gap %.3fs, fixture %ss. Forced cleanup excluded.", strings.Join(parts, ", "), span, span-elapsed, fixture)
}
