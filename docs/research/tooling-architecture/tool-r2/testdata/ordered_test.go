package main

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"os"
	"reflect"
	"testing"

	"github.com/RecastIR/forge/tools/internal/ctestreport"
)

func TestAllOrderedStreams(t *testing.T) {
	type pair struct{ Channel, Hash string }
	var controls []struct {
		Path, Digest string
		Cases        [][]pair
	}
	raw, err := os.ReadFile(os.Getenv("EXPECT_STREAMS"))
	if err != nil || json.Unmarshal(raw, &controls) != nil || len(controls) != 54 {
		t.Fatal("bad ledger", err)
	}
	for _, row := range controls {
		data, err := os.ReadFile(row.Path)
		if err != nil || fmt.Sprintf("%x", sha256.Sum256(data)) != row.Digest {
			t.Fatal(row.Path, err)
		}
		r, p := ctestreport.Parse(data)
		clear(data)
		if p != nil || r.Len() != len(row.Cases) {
			t.Fatal(row.Path, p)
		}
		for i, c := range r.Cases() {
			got := []pair{}
			for s := range c.Streams() {
				got = append(got, pair{string(s.Channel), fmt.Sprintf("%x", sha256.Sum256([]byte(s.Text)))})
			}
			if !reflect.DeepEqual(got, row.Cases[i]) {
				t.Fatalf("%s: stream mismatch at occurrence %d", row.Path, i)
			}
		}
	}
}
