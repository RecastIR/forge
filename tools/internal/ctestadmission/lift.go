package ctestadmission

import (
	"encoding/json/jsontext"
	"encoding/json/v2"
	"errors"
	"fmt"
	"io"
	"maps"
	"os"
	"path/filepath"
	"slices"
	"strings"

	"github.com/RecastIR/forge/tools/internal/ctestinput"
)

// Decimal strings keep Python's exact integers, including counts above uint64.
// The pinned Python 3.12 reader has its default 4300-digit conversion limit.
type count string

func (c *count) UnmarshalJSON(raw []byte) error {
	n := string(raw)
	if n == "-0" {
		n = "0"
	}
	if len(n) > 4300 || n[0] < '0' || n[0] > '9' || strings.ContainsAny(n, ".eE") {
		return errors.New("expected a nonnegative integer count")
	}
	*c = count(n)
	return nil
}

type operations map[string]count

func (got operations) matches(want operations) bool {
	// Only disassembly can request additional chunks. A missing minimum is zero.
	for key, n := range want {
		if key != "llvm-objdump" && got[key] != n {
			return false
		}
	}
	for key := range got {
		if key != "llvm-objdump" && want[key] == "" {
			return false
		}
	}
	observed, minimum := got["llvm-objdump"], want["llvm-objdump"]
	if observed == "" {
		observed = "0"
	}
	return len(observed) > len(minimum) || len(observed) == len(minimum) && observed >= minimum
}

type liftCase struct {
	name       string
	Subtests   []string   `json:"subtests"`
	Operations operations `json:"operations"`
}

type orderedCases []liftCase
type liftInventory map[string]orderedCases

// Only this level of the canonical inventory is ordered. jsontext rejects
// duplicate object names at every depth, including escaped aliases.
func (cases *orderedCases) UnmarshalJSONFrom(d *jsontext.Decoder) error {
	if token, err := d.ReadToken(); err != nil || token.Kind() != '{' {
		return errors.New("expected group case object")
	}
	for d.PeekKind() != '}' {
		key, err := d.ReadToken()
		if err != nil {
			return err
		}
		c := liftCase{name: key.String()}
		if err := json.UnmarshalDecode(d, &c, json.RejectUnknownMembers(true)); err != nil {
			return err
		}
		if c.name == "" || c.Subtests == nil || c.Operations == nil || slices.Contains(c.Subtests, "") {
			return fmt.Errorf("incomplete case definition %q", c.name)
		}
		*cases = append(*cases, c)
	}
	_, err := d.ReadToken()
	return err
}

func (selection Selection) decodeInventory(raw []byte) (liftInventory, error) {
	var groups liftInventory
	if err := json.Unmarshal(raw, &groups); err != nil {
		return nil, err
	}
	if len(groups) != len(selection.Groups) {
		return nil, errors.New("unexpected lift group inventory")
	}
	seen := make(map[string]bool)
	for _, group := range selection.Groups {
		if len(groups[group]) == 0 {
			return nil, fmt.Errorf("empty or missing group %s", group)
		}
		for _, c := range groups[group] {
			if seen[c.name] {
				return nil, fmt.Errorf("duplicate assignment of %s", c.name)
			}
			seen[c.name] = true
		}
	}
	return groups, nil
}

func (selection Selection) loadInventory(root string, bounded bool) (liftInventory, error) {
	path := filepath.Join(root, "tests", "integration", "lift-inventory.json")
	var data []byte
	var err error
	if bounded {
		data, err = ctestinput.Read(path, maxCanonicalBytes)
		if err == nil {
			err = checkJSON(data, 32, "lift inventory")
		}
	} else {
		data, err = os.ReadFile(path)
	}
	if err != nil {
		return nil, err
	}
	groups, err := selection.decodeInventory(data)
	if err != nil {
		return nil, fmt.Errorf("%s: %w", path, err)
	}
	return groups, nil
}

const liftPrefix = "lift record "

func liftLineBreak(r rune) bool {
	// Empty lines (including between CR and LF) cannot start a record.
	return strings.ContainsRune("\n\r\v\f\x1c\x1d\x1e\u0085\u2028\u2029", r)
}

func validateLift(group string, cases orderedCases, output string) error {
	if len(cases) == 0 {
		return errors.New("missing group definition")
	}
	index := 0
	for line := range strings.FieldsFuncSeq(output, liftLineBreak) {
		raw, ok := strings.CutPrefix(line, liftPrefix)
		if !ok {
			continue
		}
		if err := checkRecord(group, cases, index, raw); err != nil {
			return fmt.Errorf("%s record %d: %w", group, index, err)
		}
		index++
	}
	if index != len(cases)+2 {
		return fmt.Errorf("%s: incomplete lift run", group)
	}
	return nil
}

func checkRecord(group string, cases orderedCases, index int, raw string) error {
	d := jsontext.NewDecoder(strings.NewReader(raw))
	if start, err := d.ReadToken(); err != nil || start.Kind() != '[' {
		return errors.New("expected a lift record array")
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
		var selected []string
		if err := json.UnmarshalDecode(d, &selected); err != nil {
			return err
		}
		if kind != "selected" || name != group || !slices.EqualFunc(selected, cases, func(s string, c liftCase) bool { return s == c.name }) {
			return errors.New("unexpected lift selection")
		}
	case index <= len(cases):
		c := cases[index-1]
		var subtests []string
		if err := json.UnmarshalDecode(d, &subtests); err != nil {
			return err
		}
		if kind != "passed" || name != c.name || subtests == nil || !slices.Equal(subtests, c.Subtests) {
			return fmt.Errorf("unexpected observation for %s", c.name)
		}
		var observed operations
		if err := json.UnmarshalDecode(d, &observed); err != nil {
			return err
		}
		if observed == nil || !observed.matches(c.Operations) {
			return fmt.Errorf("unexpected operations for %s", c.name)
		}
	case index == len(cases)+1:
		var fixture operations
		if err := json.UnmarshalDecode(d, &fixture); err != nil {
			return err
		}
		expected := operations{}
		if group == "lift_writable_code" {
			expected["forge inspect"] = "1"
		}
		if kind != "complete" || name != group || fixture == nil || !maps.Equal(fixture, expected) {
			return errors.New("unexpected completion or fixture inspection")
		}
	default:
		return errors.New("unexpected extra record")
	}

	if end, err := d.ReadToken(); err != nil || end.Kind() != ']' {
		return errors.New("unexpected record length")
	}
	if _, err := d.ReadToken(); err != io.EOF {
		return errors.New("trailing record data")
	}
	return nil
}

// Historical lift checks retain their original unbounded interface.
func boundLift(text string) error {
	for line := range strings.FieldsFuncSeq(text, liftLineBreak) {
		raw, ok := strings.CutPrefix(line, liftPrefix)
		if !ok {
			continue
		}
		if len(raw) > maxRecordBytes {
			return fmt.Errorf("%w: lift record exceeds %d bytes", errLimit, maxRecordBytes)
		}
		if err := checkJSON([]byte(raw), 32, "lift record"); errors.Is(err, errLimit) {
			return err
		}
	}
	return nil
}
