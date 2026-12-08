package main

import (
	"bufio"
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"sort"
	"strconv"
	"strings"
)

// Pointer counters distinguish an absent field from an observed zero.
type observation struct {
	Case         string            `json:"case"`
	Width        int               `json:"width"`
	Mode         string            `json:"mode"`
	Writer       string            `json:"writer"`
	Reader       string            `json:"reader"`
	Iterations   *uint64           `json:"iterations"`
	Observations *uint64           `json:"observations"`
	Forbidden    *uint64           `json:"forbidden"`
	Outcomes     map[string]uint64 `json:"outcomes"`
	Status       string            `json:"status"`
}

func observationKey(o observation) string {
	return strings.Join([]string{o.Case, strconv.Itoa(o.Width), o.Mode, o.Writer, o.Reader}, "/")
}

func expectedObservations(iterations int) map[string]uint64 {
	expected := map[string]uint64{}
	for _, width := range []int{8, 16, 32, 64} {
		for _, mode := range []string{"relaxed", "acqrel", "seq_cst"} {
			for _, writer := range []string{"checked", "optimized"} {
				for _, reader := range []string{"checked", "optimized"} {
					cases := []string{"sequential", "atomicity"}
					if mode != "relaxed" {
						cases = append(cases, "publication", "polling")
					}
					if width == 64 {
						cases = append(cases, "mp", "sb", "lb")
					}
					for _, name := range cases {
						o := observation{Case: name, Width: width, Mode: mode, Writer: writer, Reader: reader}
						expected[observationKey(o)] = uint64(iterations)
					}
				}
			}
		}
		o := observation{Case: "authority", Width: width, Mode: "seq_cst", Writer: "checked", Reader: "checked"}
		expected[observationKey(o)] = 6
	}
	return expected
}

func validateObservations(data []byte, iterations int) (int, error) {
	expected := expectedObservations(iterations)
	seen := map[string]bool{}
	scanner := bufio.NewScanner(bytes.NewReader(data))
	scanner.Buffer(make([]byte, 4096), 1<<20)
	for scanner.Scan() {
		if len(bytes.TrimSpace(scanner.Bytes())) == 0 {
			return 0, fmt.Errorf("empty native output line")
		}
		var o observation
		if err := strictJSON(scanner.Bytes(), &o); err != nil {
			return 0, fmt.Errorf("malformed native observation: %w", err)
		}
		key := observationKey(o)
		trials, known := expected[key]
		if !known || seen[key] {
			return 0, fmt.Errorf("unexpected or duplicate native case %s", key)
		}
		seen[key] = true
		if o.Iterations == nil || o.Observations == nil || o.Forbidden == nil || o.Outcomes == nil ||
			*o.Iterations != trials || *o.Observations != trials || *o.Forbidden != 0 || o.Status != "passed" {
			return 0, fmt.Errorf("missing, failed or incomplete observations for %s", key)
		}
		if err := validateOutcomes(o, trials); err != nil {
			return 0, fmt.Errorf("%s: %w", key, err)
		}
	}
	if err := scanner.Err(); err != nil {
		return 0, err
	}
	if len(seen) != len(expected) {
		return 0, fmt.Errorf("incomplete native matrix: got %d, require %d", len(seen), len(expected))
	}
	return len(seen), nil
}

func validateOutcomes(o observation, trials uint64) error {
	var keys, forbidden []string
	switch o.Case {
	case "sequential":
		keys, forbidden = []string{"okay", "mismatch"}, []string{"mismatch"}
	case "atomicity":
		keys, forbidden = []string{"a", "b", "invalid"}, []string{"invalid"}
	case "publication":
		keys, forbidden = []string{"okay", "stale", "timeout"}, []string{"stale", "timeout"}
	case "polling":
		keys, forbidden = []string{"observed", "timeout"}, []string{"timeout"}
	case "authority":
		keys, forbidden = []string{"rejected", "accepted"}, []string{"accepted"}
	case "mp", "sb", "lb":
		keys, forbidden = []string{"00", "01", "10", "11", "invalid"}, []string{"invalid"}
		if o.Case == "mp" && o.Mode != "relaxed" {
			forbidden = append(forbidden, "10")
		}
		if o.Case == "sb" && o.Mode == "seq_cst" {
			forbidden = append(forbidden, "00")
		}
		if o.Case == "lb" && o.Mode != "relaxed" {
			forbidden = append(forbidden, "11")
		}
	default:
		return fmt.Errorf("unknown experiment family")
	}
	if len(o.Outcomes) != len(keys) {
		return fmt.Errorf("wrong outcome inventory")
	}
	var total uint64
	for _, key := range keys {
		count, ok := o.Outcomes[key]
		if !ok || count > trials || total > trials-count {
			return fmt.Errorf("missing outcome or invalid count for %s", key)
		}
		total += count
	}
	if total != trials {
		return fmt.Errorf("outcomes total %d does not match trials %d", total, trials)
	}
	for _, key := range forbidden {
		if o.Outcomes[key] != 0 {
			return fmt.Errorf("forbidden or incomplete outcome %s observed %d times", key, o.Outcomes[key])
		}
	}
	return nil
}

func strictJSON(data []byte, target any) error {
	// encoding/json otherwise accepts duplicate keys, concealing contradictory
	// claims such as two different status fields in the same receipt.
	keys := json.NewDecoder(bytes.NewReader(data))
	if err := checkKeys(keys); err != nil {
		return err
	}
	if _, err := keys.Token(); err != io.EOF {
		return fmt.Errorf("trailing JSON content")
	}
	decoder := json.NewDecoder(bytes.NewReader(data))
	decoder.DisallowUnknownFields()
	return decoder.Decode(target)
}

func checkKeys(decoder *json.Decoder) error {
	token, err := decoder.Token()
	if err != nil {
		return err
	}
	if token == nil {
		return fmt.Errorf("null is not a valid evidence value")
	}
	delim, isDelim := token.(json.Delim)
	if !isDelim {
		return nil
	}
	switch delim {
	case '{':
		seen := map[string]bool{}
		for decoder.More() {
			key, err := decoder.Token()
			if err != nil {
				return err
			}
			name, ok := key.(string)
			if !ok || seen[name] {
				return fmt.Errorf("duplicate or invalid JSON key %v", key)
			}
			seen[name] = true
			if err := checkKeys(decoder); err != nil {
				return err
			}
		}
	case '[':
		for decoder.More() {
			if err := checkKeys(decoder); err != nil {
				return err
			}
		}
	default:
		return fmt.Errorf("unexpected JSON delimiter")
	}
	_, err = decoder.Token()
	return err
}

func sortedKeys[T any](items map[string]T) []string {
	keys := make([]string, 0, len(items))
	for key := range items {
		keys = append(keys, key)
	}
	sort.Strings(keys)
	return keys
}
