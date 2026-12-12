package ctestsession

import (
	"bytes"
	"debug/buildinfo"
	"debug/elf"
	"debug/macho"
	"encoding/json"
	jsonv2 "encoding/json/v2"
	"fmt"
	"io/fs"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"runtime/debug"
	"slices"
	"strings"
	"unicode/utf16"
)

const (
	pin      = "go1.27.4"
	target   = runtime.GOOS + "/" + runtime.GOARCH
	module   = "github.com/RecastIR/forge/tools"
	reader   = module + "/ctest-junit"
	launcher = module + "/ctest-session"
)

type distribution struct {
	Archive    string `json:"archive"`
	ArchiveSHA string `json:"archive_sha256"`
	TreeSHA    string `json:"tree_sha256"`
	DriverSHA  string `json:"driver_sha256"`
}

func release() (distribution, error) {
	var releases map[string]map[string]distribution
	raw, err := os.ReadFile(pins)
	if err != nil {
		return distribution{}, err
	}
	if err = jsonv2.Unmarshal(raw, &releases, jsonv2.RejectUnknownMembers(true)); err != nil {
		return distribution{}, err
	}
	d := releases[pin][target]
	if d.Archive != pin+"."+runtime.GOOS+"-"+runtime.GOARCH+".tar.gz" || !validHex(d.DriverSHA, 64) || !validHex(d.TreeSHA, 64) || !validHex(d.ArchiveSHA, 64) {
		return d, fmt.Errorf("distribution pin")
	}
	return d, nil
}

// Reproduce the existing archive-derived sorted, ASCII JSON identity including
// execute bits. No symlinks or auxiliary installed files are accepted.
func installation(root string, d distribution) error {
	var entries [][3]any
	err := filepath.WalkDir(root, func(path string, entry fs.DirEntry, err error) error {
		if err != nil {
			return err
		}
		if entry.IsDir() {
			return nil
		}
		info, err := entry.Info()
		if err != nil || !info.Mode().IsRegular() {
			return fmt.Errorf("unexpected installation entry %q", path)
		}
		hash, err := hashFile(path)
		if err != nil {
			return err
		}
		name := strings.TrimPrefix(path, root+"/")
		if name == "bin/go" && hash != d.DriverSHA {
			return fmt.Errorf("driver identity")
		}
		entries = append(entries, [3]any{name, info.Mode()&0111 != 0, hash})
		return nil
	})
	if err != nil {
		return err
	}
	slices.SortFunc(entries, func(a, b [3]any) int { return strings.Compare(a[0].(string), b[0].(string)) })
	var buf, ascii bytes.Buffer
	enc := json.NewEncoder(&buf)
	enc.SetEscapeHTML(false)
	if err := enc.Encode(entries); err != nil {
		return err
	}
	for _, r := range buf.String() {
		if r < 127 {
			ascii.WriteByte(byte(r))
			continue
		}
		for _, u := range utf16.Encode([]rune{r}) {
			fmt.Fprintf(&ascii, "\\u%04x", u)
		}
	}
	if sum(ascii.Bytes()) != d.TreeSHA {
		return fmt.Errorf("installed distribution identity")
	}
	return nil
}

func feature() string {
	if runtime.GOARCH == "amd64" {
		return "GOAMD64=v1"
	}
	return "GOARM64=v8.0"
}

type compiler struct{ job string }

func (c compiler) command(tree checkout, args ...string) ([]byte, error) {
	root := c.job + "/go"
	cmd := exec.Command(root+"/bin/go", args...)
	cmd.Dir = filepath.Join(tree.Root, "tools")
	cmd.Env = []string{"PATH=/usr/bin:/bin", "LC_ALL=C", "GOENV=off", "GOFLAGS=", "GOWORK=off", "GOPROXY=off", "GOSUMDB=off", "GOTOOLCHAIN=local", "CGO_ENABLED=0", "GOOS=" + runtime.GOOS, "GOARCH=" + runtime.GOARCH, feature(), "GOROOT=" + root, "GOPATH=/dev/null", "GOMODCACHE=/dev/null", "GOCACHE=" + c.job + "/cache", "GOTMPDIR=" + c.job + "/tmp"}
	cmd.Stderr = os.Stderr
	return cmd.Output()
}

type executable struct {
	SHA256, Package string
	LinkedModule    string
	Settings        []string
	File            identity
}

// Vendored modules have an empty linked sum. Both h1s and every byte of
// vendor are verified independently from the original, pinned R2 review.
func linked(deps []*debug.Module, policy *review) (string, error) {
	if policy == nil && len(deps) == 0 {
		return "", nil
	}
	if policy == nil || len(deps) != 1 || deps[0] == nil || deps[0].Replace != nil ||
		deps[0].Path != policy.Module || deps[0].Version != policy.Version || deps[0].Sum != "" {
		return "", fmt.Errorf("unexpected linked dependencies")
	}
	return deps[0].Path + "@" + deps[0].Version, nil
}

func inspect(path, pkg string, policy *review) (executable, error) {
	var result executable
	id, err := physical(path, false)
	if err != nil {
		return result, err
	}
	info, err := os.Stat(path)
	if err != nil || info.Mode().Perm() != 0500 {
		return result, fmt.Errorf("executable mode")
	}
	if runtime.GOOS == "linux" {
		f, err := elf.Open(path)
		if err != nil {
			return result, err
		}
		defer f.Close()
		if f.Class != elf.ELFCLASS64 || f.Type != elf.ET_EXEC || f.Machine != map[string]elf.Machine{"amd64": elf.EM_X86_64, "arm64": elf.EM_AARCH64}[runtime.GOARCH] {
			return result, fmt.Errorf("invalid ELF target")
		}
	} else {
		f, err := macho.Open(path)
		if err != nil {
			return result, err
		}
		defer f.Close()
		if f.Type != macho.TypeExec || f.Cpu != map[string]macho.Cpu{"amd64": macho.CpuAmd64, "arm64": macho.CpuArm64}[runtime.GOARCH] {
			return result, fmt.Errorf("invalid Mach-O target")
		}
	}
	b, err := buildinfo.ReadFile(path)
	if err != nil || b.GoVersion != pin || b.Path != pkg || b.Main.Path != module || b.Main.Replace != nil ||
		b.Main.Version != "(devel)" || b.Main.Sum != "" || (pkg == reader) != (policy != nil) {
		return result, fmt.Errorf("unexpected executable provenance for %s", pkg)
	}
	dependency, err := linked(b.Deps, policy)
	if err != nil {
		return result, err
	}
	settings := []string{"-buildmode=exe", "-compiler=gc", "-trimpath=true", "CGO_ENABLED=0", "GOARCH=" + runtime.GOARCH, "GOOS=" + runtime.GOOS, feature()}
	for _, setting := range b.Settings {
		field := setting.Key + "=" + setting.Value
		if setting.Key == "-pgo" && pkg == reader && strings.HasSuffix(field, "default.pgo") {
			settings = append(settings, field)
		} else if !slices.Contains(settings, field) {
			return result, fmt.Errorf("unexpected build setting %q", field)
		}
	}
	for _, want := range settings {
		found := false
		for _, s := range b.Settings {
			if s.Key+"="+s.Value == want {
				found = true
			}
		}
		if !found {
			return result, fmt.Errorf("missing build setting %s", want)
		}
	}
	hash, err := hashFile(path)
	return executable{hash, pkg, dependency, settings, id}, err
}
