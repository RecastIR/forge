package ctestadmission

import (
	"encoding/json/jsontext"
	"encoding/json/v2"
	"errors"
	"fmt"
	"regexp"
	"slices"
)

var processRoles = [...]struct {
	name, group      string
	watchdog, target int
}{
	{"guest_process", "process", 95, 75},
	{"guest_process_managed", "managed", 65, 50},
}

var sha256Text = regexp.MustCompile("^[a-f0-9]{64}$")

// Sorted fields maintain the producer's canonical encoding. Pointers keep
// absent and null counts distinct from a (valid) explicitly reported zero.
// Decode signed integers so JSON -0 canonicalizes to 0 as in json.loads.
type methodSummary struct {
	Batches     *int32 `json:"batches"`
	Calls       *int32 `json:"calls"`
	Occurrences *int32 `json:"occurrences"`
	Products    *int32 `json:"products"`
	SHA256      string `json:"sha256"`
	Subtests    *int32 `json:"subtests"`
}

func (m methodSummary) valid() bool {
	for _, count := range [...]*int32{m.Subtests, m.Batches, m.Calls, m.Products, m.Occurrences} {
		if count == nil || *count < 0 {
			return false
		}
	}
	return sha256Text.MatchString(m.SHA256)
}

func (m methodSummary) counts() [5]int32 {
	return [5]int32{*m.Subtests, *m.Batches, *m.Calls, *m.Products, *m.Occurrences}
}

type methodGroup struct {
	order   []string
	methods map[string]methodSummary
	digest  string
}

type processInventory map[string]methodGroup

// The canonical file is the only declaration of method names, their order,
// and expected observations. Retain insertion order separately from the
// key-sorted representation used for the terminal digest.
func (g *methodGroup) UnmarshalJSONFrom(d *jsontext.Decoder) error {
	if start, err := d.ReadToken(); err != nil || start.Kind() != '{' {
		return errors.New("expected process method object")
	}
	g.methods = make(map[string]methodSummary)
	for d.PeekKind() != '}' {
		key, err := d.ReadToken()
		if err != nil {
			return err
		}
		name := key.String()
		var method methodSummary
		if err := json.UnmarshalDecode(d, &method, json.RejectUnknownMembers(true)); err != nil {
			return err
		}
		if name == "" || !method.valid() {
			return errors.New("invalid process method summary")
		}
		g.order = append(g.order, name)
		g.methods[name] = method
	}
	if _, err := d.ReadToken(); err != nil {
		return err
	}
	digest, err := producerDigest(g.methods)
	g.digest = digest
	return err
}

func loadProcesses(data []byte) (processInventory, error) {
	if err := checkJSON(data, 32, "process inventory"); err != nil {
		return nil, err
	}
	var groups processInventory
	if err := json.Unmarshal(data, &groups); err != nil {
		return nil, err
	}
	const managed = "test_memory_event_qualification"
	ordinary := groups["process"].order
	if len(groups) != 2 || !slices.Equal(groups["managed"].order, []string{managed}) ||
		len(ordinary) != 27 || slices.Contains(ordinary, managed) || !slices.Contains(ordinary, "test_native_fault_retirement") {
		return nil, errors.New("invalid process method partition")
	}
	for i, expected := range [][5]uint64{{162, 64, 623, 146, 424}, {88, 29, 281, 58, 206}} {
		group := processRoles[i].group
		var totals [5]uint64
		for _, method := range groups[group].methods {
			for j, count := range method.counts() {
				totals[j] += uint64(count)
			}
		}
		if totals != expected {
			return nil, fmt.Errorf("%s: reviewed process totals differ", group)
		}
	}
	return groups, nil
}
