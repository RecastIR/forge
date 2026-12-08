package main

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestHistoricalReplaySeparatesCurrentSourceRepresentations(t *testing.T) {
	options := historicalTestOptions(t)
	options.History = historicalTestCompleteStore(t, options)
	path := testHistoricalPackage + "/fixture.go"
	for _, representation := range []string{"symlink", "directory", "missing-regular-blob"} {
		t.Run(representation, func(t *testing.T) {
			// All mutations belong to the independent temporary history store.
			// The original producer, capture and their objects stay available.
			historicalTestGit(t, options.History, nil, "read-tree", testHistoricalProducer)
			contents := []byte("Current-source applicability fixture: " + representation + "\n")
			blob := strings.TrimSpace(string(historicalTestGit(t, options.History, contents, "hash-object", "-w", "--stdin")))
			mode, member := "100644", path
			switch representation {
			case "symlink":
				mode = "120000"
			case "directory":
				removal := []byte("0 " + strings.Repeat("0", 40) + "\t" + path + "\n")
				historicalTestGit(t, options.History, removal, "update-index", "--index-info")
				member += "/current.go"
			}
			historicalTestGit(t, options.History, nil, "update-index", "--add", "--cacheinfo", mode+","+blob+","+member)
			tree := strings.TrimSpace(string(historicalTestGit(t, options.History, nil, "write-tree")))
			candidate := options
			candidate.ApplicabilityRevision = historicalTestCommit(t, options.History, tree, testHistoricalProducer)
			if representation == "missing-regular-blob" {
				if err := os.Remove(filepath.Join(options.History, "objects", blob[:2], blob[2:])); err != nil {
					t.Fatal(err)
				}
			}
			result := historicalTestOutcome(t, candidate, 0)
			if representation == "missing-regular-blob" {
				if result.Applicability.Status != "unknown" || result.Applicability.Reason == "" {
					t.Fatalf("missing current object did not leave applicability unknown: %+v", result.Applicability)
				}
			} else if result.Applicability.Status != "changed" || result.Applicability.Revision != candidate.ApplicabilityRevision || !contains(result.Applicability.ChangedPaths, path) {
				t.Fatalf("current source representation did not remain a separate source change: %+v", result.Applicability)
			}
		})
	}
}

func TestHistoricalReplaySeparatesWorkingTreeSourceSymlink(t *testing.T) {
	options := historicalTestOptions(t)
	original := filepath.Join(options.Source, "fixture.go")
	options.Source = historicalTestRelocatedSource(t, options.Source)
	filename := filepath.Join(options.Source, "fixture.go")
	if err := os.Remove(filename); err != nil {
		t.Fatal(err)
	}
	// Identical bytes behind a symlink still change the source representation.
	if err := os.Symlink(original, filename); err != nil {
		t.Fatal(err)
	}
	result := historicalTestOutcome(t, options, 0)
	if result.WorkingTreeApplicability.Status != "changed" || !contains(result.WorkingTreeApplicability.ChangedPaths, "fixture.go") {
		t.Fatalf("working-tree symlink was not reported independently: %+v", result.WorkingTreeApplicability)
	}
}
