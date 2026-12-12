package main

import (
	"encoding/json"
	"fmt"
	"regexp"
	"slices"
	"strings"

	"github.com/RecastIR/forge/tools/internal/ctestreport"
)

const truncation = "[This part of the test output was removed since it exceeds the threshold of "

func filter(required []string) string {
	names := make([]string, len(required))
	for i, name := range required {
		names[i] = regexp.QuoteMeta(name)
	}
	return "^(" + strings.Join(names, "|") + ")$"
}

// The projection is native even for an input from the Release gate.
type evidence struct {
	Cases    []caseRow         `json:"cases"`
	Behavior map[string]string `json:"behavior"`
	Stderr   map[string]string `json:"stderr"`
	Missing  []string          `json:"missing_oracles"`
}

type caseRow struct {
	name                      string
	status                    *string
	failure, skipped, errored bool
}

func (r caseRow) MarshalJSON() ([]byte, error) {
	return json.Marshal([5]any{r.name, r.status, r.failure, r.skipped, r.errored})
}

type policyError struct {
	code, message string
}

func anonymous(i int) *policyError {
	return &policyError{"missing_name", fmt.Sprintf("testcase[%d] is missing the 'name' attribute", i)}
}

// The marker contains just one '['. On mismatch the only possible
// overlapping start is the current byte. Carry a partial match across
// direct children of this channel only, without joining whole streams.
func truncated(c ctestreport.Case, channel ctestreport.Channel) bool {
	matched := 0
	for stream := range c.Streams() {
		if stream.Channel != channel {
			continue
		}
		text := stream.Text
		for len(text) > 0 {
			if matched == 0 {
				i := strings.IndexByte(text, truncation[0])
				if i < 0 {
					break
				}
				text = text[i:]
			}
			if text[0] == truncation[matched] {
				matched++
				if matched == len(truncation) {
					return true
				}
				text = text[1:]
			} else {
				matched = 0
			}
		}
	}
	return false
}

// Check every occurrence, even one whose text is later overwritten. Python
// finishes the truncation scan before requiring a name for this stream.
func (selection selections) streams(cases *ctestreport.Report, element string) (map[string]string, *policyError) {
	selected := make(map[string]string)
	var missing *policyError
	for i, t := range cases.Cases() {
		name, ok := t.Attribute("name")
		if !ok && missing == nil {
			missing = anonymous(i)
		}

		channel := ctestreport.Channel(element)
		stream, present := t.First(channel)
		if !present {
			continue
		}
		if slices.Contains(selection.Native, name) && truncated(t, channel) {
			return nil, &policyError{"truncated", name + ": truncated CTest " + element}
		}
		if slices.Contains(selection.Behavior, name) {
			selected[name] = stream
		}
	}
	if missing != nil {
		return nil, missing
	}
	return selected, nil
}

func executionProblem(t ctestreport.Case) string {
	switch status, ok := t.Attribute("status"); {
	case !ok:
		return "missing_status"
	case status != "run":
		return "unexpected_status"
	case t.Failure:
		return "failure"
	case t.Skipped:
		return "skipped"
	case t.Error:
		return "error"
	}
	return ""
}

func (selection selections) missingOracles(cases *ctestreport.Report, required []string, root string) ([]string, *policyError) {
	byName := make(map[string][]int, cases.Len())
	for i, t := range cases.Cases() {
		name, _ := t.Attribute("name")
		byName[name] = append(byName[name], i)
	}

	var inventory liftInventory
	missing := make([]string, 0)
	for _, name := range required {
		positions := byName[name]
		if len(positions) != 1 {
			missing = append(missing, name)
			continue
		}
		t := cases.At(positions[0])
		if executionProblem(t) != "" {
			missing = append(missing, name)
			continue
		}
		if !slices.Contains(selection.Groups, name) {
			continue
		}

		// Only an otherwise successful lift group needs the canonical file.
		if inventory == nil {
			groups, err := selection.loadInventory(root)
			if err != nil {
				return nil, &policyError{"lift_inventory", err.Error()}
			}
			inventory = groups
		}
		if text, ok := t.First(ctestreport.Stdout); !ok || validateLift(name, inventory[name], text) != nil {
			missing = append(missing, name)
		}
	}
	return missing, nil
}

func (selection selections) checkPolicy(cases *ctestreport.Report, required []string, root string) *policyError {
	missing, problem := selection.missingOracles(cases, required, root)
	if problem != nil {
		return problem
	}

	for _, element := range []string{"system-out", "system-err"} {
		if _, problem := selection.streams(cases, element); problem != nil {
			return problem
		}
	}
	if len(missing) != 0 {
		return &policyError{"missing_oracles", "Required CTest oracles did not pass exactly once: " + strings.Join(missing, ", ") +
			". Activate the documented build-tools environment before running the native gate."}
	}
	return nil
}

func (selection selections) projectEvidence(cases *ctestreport.Report, root string) (evidence, *policyError) {
	rows := make([]caseRow, cases.Len())
	for i, t := range cases.Cases() {
		name, ok := t.Attribute("name")
		if !ok {
			return evidence{}, anonymous(i)
		}
		rows[i] = caseRow{name, nil, t.Failure, t.Skipped, t.Error}
		if status, ok := t.Attribute("status"); ok {
			rows[i].status = &status
		}
	}
	slices.SortStableFunc(rows, func(a, b caseRow) int { return strings.Compare(a.name, b.name) })

	out, problem := selection.streams(cases, "system-out")
	if problem != nil {
		return evidence{}, problem
	}
	stderr, problem := selection.streams(cases, "system-err")
	if problem != nil {
		return evidence{}, problem
	}
	missing, problem := selection.missingOracles(cases, selection.Native, root)
	if problem != nil {
		return evidence{}, problem
	}
	return evidence{rows, out, stderr, missing}, nil
}
