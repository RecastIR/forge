package ctestadmission

import (
	"encoding/json"
	"fmt"
	"slices"
	"strings"

	"github.com/RecastIR/forge/tools/internal/ctestreport"
)

const Truncation = "[This part of the test output was removed since it exceeds the threshold of "

type Selection struct {
	Native   []string `json:"native"`
	Release  []string `json:"release"`
	Behavior []string `json:"behavior"`
	Groups   []string `json:"lift_groups"`
}

// The projection is native even for an input from the Release gate.
type Evidence struct {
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

type PolicyError struct {
	Code, Message string
}

func anonymous(i int) *PolicyError {
	return &PolicyError{"missing_name", fmt.Sprintf("testcase[%d] is missing the 'name' attribute", i)}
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
				i := strings.IndexByte(text, Truncation[0])
				if i < 0 {
					break
				}
				text = text[i:]
			}
			if text[0] == Truncation[matched] {
				matched++
				if matched == len(Truncation) {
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
func (selection Selection) streams(cases *ctestreport.Report, element string) (map[string]string, *PolicyError) {
	selected := make(map[string]string)
	var missing *PolicyError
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
			return nil, &PolicyError{"truncated", name + ": truncated CTest " + element}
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

func ExecutionProblem(t ctestreport.Case) string {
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

func (selection Selection) MissingOracles(cases *ctestreport.Report, required []string, root string) ([]string, *PolicyError) {
	return selection.mandatory(cases, required, root, nil)
}

func (selection Selection) mandatory(cases *ctestreport.Report, required []string, root string, completed *observations) ([]string, *PolicyError) {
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
		if ExecutionProblem(t) != "" {
			missing = append(missing, name)
			continue
		}
		if completed != nil {
			ok, problem := completed.check(name, t)
			if problem != nil {
				return nil, problem
			}
			if !ok {
				missing = append(missing, name)
				continue
			}
		}
		if !slices.Contains(selection.Groups, name) {
			continue
		}

		// Only an otherwise successful lift group needs the canonical file.
		if inventory == nil {
			groups, err := selection.loadInventory(root, completed != nil)
			if err != nil {
				return nil, inventoryProblem("lift_inventory", err)
			}
			inventory = groups
		}
		text, ok := t.First(ctestreport.Stdout)
		if completed != nil {
			if err := boundLift(text); err != nil {
				return nil, inventoryProblem("lift_inventory", err)
			}
		}
		if !ok || validateLift(name, inventory[name], text) != nil {
			missing = append(missing, name)
		}
	}
	return missing, nil
}

func (selection Selection) CheckPolicy(cases *ctestreport.Report, required []string, root string) *PolicyError {
	missing, problem := selection.MissingOracles(cases, required, root)
	if problem != nil {
		return problem
	}

	for _, element := range []string{"system-out", "system-err"} {
		if _, problem := selection.streams(cases, element); problem != nil {
			return problem
		}
	}
	if len(missing) != 0 {
		return &PolicyError{"missing_oracles", missingMessage(missing)}
	}
	return nil
}

func (selection Selection) ProjectEvidence(cases *ctestreport.Report, root string) (Evidence, *PolicyError) {
	rows := make([]caseRow, cases.Len())
	for i, t := range cases.Cases() {
		name, ok := t.Attribute("name")
		if !ok {
			return Evidence{}, anonymous(i)
		}
		rows[i] = caseRow{name, nil, t.Failure, t.Skipped, t.Error}
		if status, ok := t.Attribute("status"); ok {
			rows[i].status = &status
		}
	}
	slices.SortStableFunc(rows, func(a, b caseRow) int { return strings.Compare(a.name, b.name) })

	out, problem := selection.streams(cases, "system-out")
	if problem != nil {
		return Evidence{}, problem
	}
	stderr, problem := selection.streams(cases, "system-err")
	if problem != nil {
		return Evidence{}, problem
	}
	missing, problem := selection.MissingOracles(cases, selection.Native, root)
	if problem != nil {
		return Evidence{}, problem
	}
	return Evidence{rows, out, stderr, missing}, nil
}

func missingMessage(missing []string) string {
	return "Required CTest oracles did not pass exactly once: " + strings.Join(missing, ", ") +
		". Activate the documented build-tools environment before running the native gate."
}
