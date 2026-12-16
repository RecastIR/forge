package ctestsession

import (
	"bytes"
	"encoding/base64"
	"encoding/json"
	"fmt"
	"maps"
	"os"
	"path/filepath"
	"runtime"
	"slices"
	"strings"
)

const moduleText = "module " + module + "\n\ngo 1.27\n\ntoolchain " + pin + "\n"

// Only a reviewed, independently pinned policy can open this boundary.
// Source hashes include vendor/modules.txt and all inactive vendored files.
type review struct {
	Module, Version, Revision, Target, ModuleSHA, Sum, ModSum string
	Vendor                                                    map[string]string
	Packages                                                  []string
	Active                                                    map[string][]string
}

func checksum(value string) bool {
	raw, err := base64.StdEncoding.DecodeString(strings.TrimPrefix(value, "h1:"))
	return strings.HasPrefix(value, "h1:") && err == nil && len(raw) == 32
}
func (r *review) verify(c checkout) error {
	deps := map[string]string{}
	for key, h := range c.Sources {
		if strings.HasPrefix(key, "tools/vendor/") && h != "" {
			deps[key] = h
		}
	}
	if r == nil {
		if c.Sources["tools/go.mod"] != sum([]byte(moduleText)) || c.Sources["tools/go.sum"] != "" || len(deps) != 0 {
			return fmt.Errorf("unexpected dependency or module identity")
		}
		return nil
	}
	sums := r.Module + " " + r.Version + " " + r.Sum + "\n" + r.Module + " " + r.Version + "/go.mod " + r.ModSum + "\n"
	if r.Module == "" || r.Version == "" || !validHex(r.Revision, 40) || r.Target != target || !checksum(r.Sum) || !checksum(r.ModSum) || c.Sources["tools/go.mod"] != r.ModuleSHA || c.Sources["tools/go.sum"] != sum([]byte(sums)) || len(r.Packages) == 0 || len(deps) == 0 || !maps.Equal(deps, r.Vendor) {
		return fmt.Errorf("dependency review mismatch")
	}
	return nil
}

type listed struct {
	Dir, ImportPath string
	Standard        bool
	Module          *struct {
		Main          bool
		Path, Version string
		Replace       json.RawMessage
	}
	GoFiles, EmbedFiles, EmbedPatterns, SFiles, SysoFiles, CgoFiles, CFiles, CXXFiles, MFiles, HFiles, FFiles, SwigFiles, SwigCXXFiles []string
}
type closure struct {
	Packages    map[string][]string
	StandardSHA string
}

func (c compiler) discover(tree checkout, pkg string, r *review) (closure, error) {
	out := closure{Packages: map[string][]string{}}
	if err := r.verify(tree); err != nil {
		return out, err
	}
	build := flags
	if r == nil {
		build = bootstrapBuild
	}
	args := append([]string{"list", "-deps", "-json"}, build...)
	data, err := c.command(tree, append(args, pkg)...)
	if err != nil {
		return out, fmt.Errorf("discovery: %w", err)
	}
	dec := json.NewDecoder(bytes.NewReader(data))
	var std bytes.Buffer
	var external []string
	for dec.More() {
		var p listed
		if err := dec.Decode(&p); err != nil {
			return out, err
		}
		if p.Standard {
			if p.Dir != filepath.Join(c.job, "go/src", p.ImportPath) {
				return out, fmt.Errorf("external standard package %s", p.ImportPath)
			}
			p.Dir = ""
			if err := json.NewEncoder(&std).Encode(p); err != nil {
				return out, err
			}
			continue
		}
		if p.Module == nil || p.Module.Replace != nil {
			return out, fmt.Errorf("unexpected package %s", p.ImportPath)
		}
		var dir string
		switch {
		case p.Module.Main && p.Module.Path == module && strings.HasPrefix(p.ImportPath, module+"/"):
			dir = "tools/" + strings.TrimPrefix(p.ImportPath, module+"/")
			if pkg == launcher && p.ImportPath != launcher && p.ImportPath != module+"/internal/ctestsession" {
				return out, fmt.Errorf("unexpected bootstrap package")
			}
		case r != nil && p.Module.Path == r.Module && p.Module.Version == r.Version && slices.Contains(r.Packages, p.ImportPath):
			dir = "tools/vendor/" + p.ImportPath
			if r.Active != nil && (!slices.Equal(p.GoFiles, r.Active[p.ImportPath]) || len(p.EmbedFiles) != 0) {
				return out, fmt.Errorf("unreviewed dependency source selection %s", p.ImportPath)
			}
			external = append(external, p.ImportPath)
		default:
			return out, fmt.Errorf("unexpected dependency %s", p.ImportPath)
		}
		if p.Dir != filepath.Join(tree.Root, dir) || len(p.SFiles)+len(p.SysoFiles)+len(p.CgoFiles)+len(p.CFiles)+len(p.CXXFiles)+len(p.MFiles)+len(p.HFiles)+len(p.FFiles)+len(p.SwigFiles)+len(p.SwigCXXFiles) > 0 {
			return out, fmt.Errorf("unsupported source or local assembly in %s %v", p.ImportPath, p.SFiles)
		}
		files := slices.Concat(p.GoFiles, p.EmbedFiles)
		if p.ImportPath == reader {
			if !slices.Equal(p.EmbedFiles, []string{"selections.json"}) || !slices.Equal(p.EmbedPatterns, p.EmbedFiles) {
				return out, fmt.Errorf("missing canonical embed")
			}
			if tree.Sources[dir+"/default.pgo"] != "" {
				files = append(files, "default.pgo")
			}
		} else if len(p.EmbedFiles) != 0 {
			return out, fmt.Errorf("unapproved embed in %s", p.ImportPath)
		}
		for _, file := range files {
			name := dir + "/" + file
			if tree.Sources[name] == "" {
				return out, fmt.Errorf("unbound compiler input %s", name)
			}
			out.Packages[p.ImportPath] = append(out.Packages[p.ImportPath], name)
		}
	}
	slices.Sort(external)
	if r != nil && !slices.Equal(external, r.Packages) {
		return out, fmt.Errorf("target dependency closure")
	}
	if pkg == reader {
		if !reservedInputs(out.Packages[module+"/internal/reservedwait"]) {
			return out, fmt.Errorf("unexpected reserved wait selection")
		}
		local := []string{reader, module + "/internal/ctestreport", module + "/internal/ctestinput", module + "/internal/ctestadmission", module + "/internal/ctestpublish", module + "/internal/cteststage", module + "/internal/reservedwait"}
		if len(out.Packages) != len(local)+len(external) {
			return out, fmt.Errorf("unexpected worker package closure")
		}
		for _, name := range local {
			if len(out.Packages[name]) == 0 {
				return out, fmt.Errorf("missing worker package %s", name)
			}
		}
	}
	if len(out.Packages[pkg]) == 0 || std.Len() == 0 {
		return out, fmt.Errorf("incomplete compiler closure")
	}
	out.StandardSHA = sum(std.Bytes())
	return out, nil
}

// The independent owner validates canonical data before the staged probe.
// Python loader parity remains a separate control.
func selections() error {
	raw, err := os.ReadFile(selection)
	if err != nil {
		return err
	}
	if sum(raw) != "614553edd37326f519453d36bbdc31d179009b6c7438861c95dd3e645f6b2ac4" {
		return fmt.Errorf("unreviewed canonical selections")
	}
	if digest, err := hashFile(processInventory); err != nil || digest != "a72e82e609baef2296352cb96a14190f13dd7967fb3fc0b94f061078611f0e43" {
		return fmt.Errorf("unreviewed canonical process inventory")
	}
	return nil
}

// The launcher authenticates bytes against the checkout. Also constrain
// the worker's active subset, independently of the compiler's file list.
func reservedInputs(files []string) bool {
	const dir = "tools/internal/reservedwait/"
	return slices.Equal(files, []string{dir + "observe.go", dir + "observe_" + runtime.GOOS + ".go", dir + "owner.go"})
}
