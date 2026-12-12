package ctestsession

import (
	"encoding/json"
	"fmt"
	"os"
	"slices"
	"strings"
)

// The approved source of dependency identities is a reviewed Git object,
// never the current vendor directory, receipt or a report from the worker.
const (
	reviewedContract = "docs/research/tooling-architecture/tool-r2/contract.json"
	reviewedSHA      = "5bb3ea884a6e20295ceacd4d89c17eae0299d6500446c75354186151c04b6465"
	xmlModule        = "github.com/go-xml-experiment/xml"
	xmlVersion       = "v0.0.0-20261108153755-5b6beafd8ca9"
)

func dependencyReview() (*review, error) {
	raw, err := os.ReadFile(reviewedContract)
	if err != nil || sum(raw) != reviewedSHA {
		return nil, fmt.Errorf("unverified xmltext review")
	}
	// Decode only the dependency material. The R2 local application and
	// standard package sets predate the combined worker.
	var contract struct {
		Files   map[string]string
		Module  struct{ Path, Version, Revision, Sum, ModSum string }
		Targets map[string]struct {
			Discovery struct {
				Packages map[string]struct {
					Selected struct{ GoFiles []string }
				}
			}
		}
	}
	if err := json.Unmarshal(raw, &contract); err != nil {
		return nil, err
	}
	m := contract.Module
	r := &review{
		Module: m.Path, Version: m.Version, Revision: m.Revision, Target: target,
		ModuleSHA: contract.Files["tools/go.mod"], Sum: m.Sum, ModSum: m.ModSum,
		Vendor: map[string]string{}, Active: map[string][]string{},
	}
	for path, digest := range contract.Files {
		if strings.HasPrefix(path, "tools/vendor/") {
			r.Vendor[path] = digest
		}
	}
	for name, p := range contract.Targets[target].Discovery.Packages {
		if strings.HasPrefix(name, xmlModule+"/") {
			r.Packages = append(r.Packages, name)
			r.Active[name] = p.Selected.GoFiles
		}
	}
	slices.Sort(r.Packages)
	if r.Module != xmlModule || r.Version != xmlVersion || len(r.Packages) != 3 || len(r.Vendor) != 26 {
		return nil, fmt.Errorf("missing dependency review for %s", target)
	}
	return r, nil
}
