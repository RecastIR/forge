package main

import (
	"crypto/sha256"
	"encoding/base64"
	"encoding/json"
	"fmt"
	"os"
	"reflect"
	"strings"
	"testing"
)

func mustSelections(t testing.TB) selections {
	t.Helper()
	selection, err := policySelections()
	if err != nil {
		t.Fatal(err)
	}
	return selection
}

func TestEmbeddedSelectionProvenance(t *testing.T) {
	data, err := json.Marshal(mustSelections(t))
	if err != nil {
		t.Fatal(err)
	}
	// Compact ordered JSON exported from the four incumbent Python tuples at 8ad875fa.
	const incumbent = "c316e81f13fe3436bb526d9574c78cda45e090a99209878c04b4f87b2361a17f"
	if digest := fmt.Sprintf("%x", sha256.Sum256(data)); digest != incumbent {
		t.Fatalf("embedded selection drift: %s, incumbent %s", digest, incumbent)
	}
}

func TestSelectionControls(t *testing.T) {
	raw, err := os.ReadFile("testdata/selection-controls.json")
	if err != nil {
		t.Fatal(err)
	}
	var fixture struct {
		Base  string
		Cases []struct {
			ID, Before, After, RawBase64 string
			Accept                       bool
		}
	}
	if err := json.Unmarshal(raw, &fixture); err != nil {
		t.Fatal(err)
	}
	for _, c := range fixture.Cases {
		t.Run(c.ID, func(t *testing.T) {
			input := []byte(fixture.Base)
			if c.RawBase64 != "" {
				input, err = base64.StdEncoding.DecodeString(c.RawBase64)
				if err != nil {
					t.Fatal(err)
				}
			} else if c.Before != "" {
				if strings.Count(fixture.Base, c.Before) != 1 {
					t.Fatal("missing or ambiguous fixture replacement")
				}
				input = []byte(strings.Replace(fixture.Base, c.Before, c.After, 1))
			}
			got, err := decodeSelections(input)
			if (err == nil) != c.Accept {
				t.Fatalf("accepted=%t, want %t (%v)", err == nil, c.Accept, err)
			}
			if c.Accept {
				var expected selections
				if err := json.Unmarshal(input, &expected); err != nil || !reflect.DeepEqual(got, expected) {
					t.Fatalf("selection differs from fixture: %#v; %v", got, err)
				}
			} else if !reflect.DeepEqual(got, selections{}) {
				t.Fatalf("invalid selection returned partial data: %#v", got)
			}
		})
	}
}
