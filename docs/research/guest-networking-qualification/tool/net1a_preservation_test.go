package main

import (
	"bytes"
	"encoding/json"
	"os"
	"path/filepath"
	"reflect"
	"strings"
	"testing"
)

const net1ReviewedRevision = "51441f27fefc1b92aca82694b93d811118979075"

// These are historical observations and independent provider records, not
// regenerated expectations. A new model may append evidence but cannot rewrite
// any original receipt, archive, provider snapshot, or production audit.
func TestNET1HistoricalEvidencePreserved(t *testing.T) {
	root, err := repository()
	if err != nil {
		t.Fatal(err)
	}
	paths := []string{
		scopeRoot + "/evidence", scopeRoot + "/provenance",
		scopeRoot + "/development", scopeRoot + "/hosted-provenance.json",
		scopeRoot + "/source-audit.json", scopeRoot + "/source-audit.md",
	}
	args := append([]string{"ls-tree", "-r", "--name-only", net1ReviewedRevision, "--"}, paths...)
	listed, err := git(root, args...)
	if err != nil {
		t.Fatal(err)
	}
	files := strings.Fields(string(listed))
	if len(files) == 0 {
		t.Fatal("empty historical preservation inventory")
	}
	for _, name := range files {
		original, err := git(root, "show", net1ReviewedRevision+":"+name)
		if err != nil {
			t.Fatal(err)
		}
		current, err := os.ReadFile(filepath.Join(root, filepath.FromSlash(name)))
		if err != nil || !bytes.Equal(original, current) {
			t.Fatalf("historical evidence changed: %s (%v)", name, err)
		}
	}
	for _, filename := range []string{"captures.json", "contracts.json"} {
		name := scopeRoot + "/" + filename
		original, err := git(root, "show", net1ReviewedRevision+":"+name)
		if err != nil {
			t.Fatal(err)
		}
		current, err := os.ReadFile(filepath.Join(root, filepath.FromSlash(name)))
		if err != nil {
			t.Fatal(err)
		}
		var old, now map[string]json.RawMessage
		if err = json.Unmarshal(original, &old); err != nil {
			t.Fatal(err)
		}
		if err = json.Unmarshal(current, &now); err != nil {
			t.Fatal(err)
		}
		key := "entries"
		if filename == "contracts.json" {
			key = "producers"
		}
		var oldItems, newItems []any
		if err = json.Unmarshal(old[key], &oldItems); err != nil {
			t.Fatal(err)
		}
		if err = json.Unmarshal(now[key], &newItems); err != nil {
			t.Fatal(err)
		}
		if len(newItems) < len(oldItems) || !reflect.DeepEqual(newItems[:len(oldItems)], oldItems) {
			t.Fatalf("original %s inventory was changed rather than appended", filename)
		}
	}
	t.Logf("preserved %d historical files and both original ledger/contract inventories", len(files))
}
