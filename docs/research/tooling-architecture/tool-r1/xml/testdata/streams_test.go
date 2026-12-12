package main

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"os"
	"reflect"
	"testing"
)

// This test can run in each disposable package, independent of CLI JSON V1.
// Every occurrence, even a present empty stream, has one digest entry.
func TestOrderedStreams(t *testing.T) {
	type pair struct{ Out, Err []string }
	var controls []struct {
		Path, Digest string
		Cases        []pair
	}
	raw, err := os.ReadFile(os.Getenv("EXPECT_STREAMS"))
	if err != nil {
		t.Fatal(err)
	}
	if err := json.Unmarshal(raw, &controls); err != nil || len(controls) != 54 {
		t.Fatal("incomplete controls", err)
	}
	for _, row := range controls {
		data, err := os.ReadFile(row.Path)
		if err != nil || fmt.Sprintf("%x", sha256.Sum256(data)) != row.Digest {
			t.Fatal("wrong input", row.Path, err)
		}
		cases, problem := scanReport(data, true)
		if problem != nil || len(cases) != len(row.Cases) {
			t.Fatalf("%s: %v", row.Path, problem)
		}
		// Exercise facts after the caller relinquishes the input buffer.
		clear(data)
		for i, c := range cases {
			var got pair
			for _, s := range c.Out {
				got.Out = append(got.Out, fmt.Sprintf("%x", sha256.Sum256([]byte(s))))
			}
			for _, s := range c.Err {
				got.Err = append(got.Err, fmt.Sprintf("%x", sha256.Sum256([]byte(s))))
			}
			if !reflect.DeepEqual(got, row.Cases[i]) {
				t.Fatalf("%s case %d direct streams differ", row.Path, i)
			}
		}
	}
}
