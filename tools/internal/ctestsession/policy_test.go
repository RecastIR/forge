package ctestsession

import (
	"maps"
	"os"
	"runtime/debug"
	"slices"
	"testing"
)

func TestXmltextReview(t *testing.T) {
	t.Chdir("../../..")
	policy, err := dependencyReview()
	if err != nil {
		t.Fatal(err)
	}
	if err := selections(); err != nil {
		t.Fatal(err)
	}
	count := 0
	for _, files := range policy.Active {
		count += len(files)
	}
	if count != 23 || policy.Revision != "5b6beafd8ca94efda9d0e4961792d42877fc7c71" {
		t.Fatal("wrong reviewed source selection")
	}
	root, err := os.Getwd()
	if err != nil {
		t.Fatal(err)
	}
	tree := checkout{Root: root}
	if err := tree.inventory([]string{"tools/go.mod", "tools/go.sum", "tools/vendor"}); err != nil {
		t.Fatal(err)
	}
	if err := policy.verify(tree); err != nil {
		t.Fatal(err)
	}
	if (*review)(nil).verify(tree) == nil {
		t.Fatal("bootstrap accepted worker dependencies")
	}
	for name, digest := range tree.Sources {
		if digest == "" {
			continue
		}
		for _, remove := range []bool{true, false} {
			bad := checkout{Sources: maps.Clone(tree.Sources)}
			if remove {
				delete(bad.Sources, name)
			} else {
				bad.Sources[name] = sum([]byte("changed"))
			}
			if policy.verify(bad) == nil {
				t.Errorf("accepted drift in %s, remove=%v", name, remove)
			}
		}
	}
	tree.Sources["tools/vendor/extra/package.go"] = sum([]byte("package extra"))
	if policy.verify(tree) == nil {
		t.Fatal("accepted an added package")
	}
}

func TestLinkedMetadata(t *testing.T) {
	policy := &review{Module: xmlModule, Version: xmlVersion}
	good := &debug.Module{Path: xmlModule, Version: xmlVersion}
	if name, err := linked([]*debug.Module{good}, policy); err != nil || name != xmlModule+"@"+xmlVersion {
		t.Fatal(name, err)
	}
	if _, err := linked([]*debug.Module{good}, nil); err == nil {
		t.Fatal("bootstrap linked against xmltext")
	}
	for _, deps := range [][]*debug.Module{
		nil, {good, good}, {{Path: xmlModule, Version: "v1.2.3"}},
		{{Path: "example.invalid", Version: xmlVersion}},
		{{Path: xmlModule, Version: xmlVersion, Replace: good}},
		{{Path: xmlModule, Version: xmlVersion, Sum: "non-vendored"}},
	} {
		if _, err := linked(deps, policy); err == nil {
			t.Errorf("accepted incorrect linked metadata: %v", deps)
		}
	}
}

func TestBoundAdmission(t *testing.T) {
	args := []string{"--admit", "--preset", "dev", "--run-id", "run", "--inventory", "config", "--", "report"}
	for _, preset := range []string{"dev", "sanitize", "release"} {
		args[2] = preset
		if !boundRoot(args, "/checkout") {
			t.Fatal("rejected admission", preset)
		}
	}
	for _, index := range []int{1, 2, 3, 5, 7} {
		bad := slices.Clone(args)
		bad[index] = "--root=/other"
		if boundRoot(bad, "/checkout") {
			t.Fatal("accepted injected flag", index)
		}
	}
	if boundRoot(args[:8], "/checkout") || boundRoot(append(args, "--root", "/other"), "/checkout") {
		t.Fatal("accepted wrong argument count")
	}
}
