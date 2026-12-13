// Package ctestsession owns one opt-in, job-local CTest reader lifetime.
package ctestsession

import (
	"crypto/sha1"
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"io"
	"io/fs"
	"maps"
	"os"
	"os/exec"
	"path/filepath"
	"slices"
	"strings"
	"syscall"
)

const (
	selection        = "tools/ctest-junit/selections.json"
	pins             = "tools/ctest-junit-go-distributions.json"
	processInventory = "tests/integration/process-inventory.json"
)

// Project inputs used by the native presets, including test runners outside
// tests/. Retained qualification captures stay with their independent readers.
var application = []string{
	"Makefile", "CMakeLists.txt", "CMakePresets.json", "cmake", "cli", "compiler", "runtime", "tests",
	"conan", "conan.lock", "conanfile.py", "requirements-build.txt", "tools", ".github",
	".gitignore", ".clang-format", ".clang-tidy",
	"docs/research/evidence_revisions.py", "docs/research/test_evidence_revisions.py",
	"docs/research/compilation-backend-lifetimes", "docs/research/compilation-scalability",
	"docs/research/guest-instruction-qualification", "docs/research/multi-image-reference-qualification",
	"docs/research/runtime-leaf-qualification", "docs/research/runtime-component-sourcing",
	"docs/research/reference-process-reliability", "docs/research/entry-lifecycle",
	"docs/research/cpu3d-sequences", "docs/research/cpu3e-memory-events", "docs/research/cpu3f-scalability",
}

const historicalHandoff = "docs/research/tooling-architecture/tool-r6/handoff.py"

var guarded = slices.Concat(application, []string{reviewedContract, historicalHandoff})

// Supply the expected application projection independently of the job input.
// Keep the private launcher dependency-free.
func (c checkout) applicationSHA() string {
	var lines []string
	for name, digest := range c.Sources {
		if digest != "" && name != reviewedContract && name != historicalHandoff {
			lines = append(lines, name+"\x00"+digest+"\n")
		}
	}
	slices.Sort(lines)
	return sum([]byte(strings.Join(lines, "")))
}

type identity struct {
	Device, Inode uint64
	UID           uint32
}

func physical(path string, dir bool) (identity, error) {
	var zero identity
	real, err := filepath.EvalSymlinks(path)
	if err != nil || !filepath.IsAbs(path) || real != path {
		return zero, fmt.Errorf("nonphysical path %q", path)
	}
	info, err := os.Lstat(path)
	if err != nil {
		return zero, err
	}
	st := info.Sys().(*syscall.Stat_t)
	if int(st.Uid) != os.Geteuid() || info.Mode().Perm()&0022 != 0 ||
		(dir && !info.IsDir()) || (!dir && (!info.Mode().IsRegular() || st.Nlink != 1)) {
		return zero, fmt.Errorf("unowned, writable or aliased path %q", path)
	}
	return identity{uint64(st.Dev), uint64(st.Ino), st.Uid}, nil
}

func sum(data []byte) string { return fmt.Sprintf("%x", sha256.Sum256(data)) }
func validHex(s string, n int) bool {
	_, err := hex.DecodeString(s)
	return err == nil && len(s) == n && strings.ToLower(s) == s
}
func hashFile(path string) (string, error) {
	f, err := os.Open(path)
	if err != nil {
		return "", err
	}
	defer f.Close()
	h := sha256.New()
	if _, err = io.Copy(h, f); err != nil {
		return "", err
	}
	return hex.EncodeToString(h.Sum(nil)), nil
}

type checkout struct {
	Root, Git, Revision string
	Directory, Admin    identity
	Sources             map[string]string
}

// Enumeration is policy, not a list supplied by the receipt. Include ignored,
// inactive and nested files so newly eligible packages and embeds cannot hide.
func (j Job) scan() (checkout, error) {
	revision := j.Revision
	var c checkout
	root, err := os.Getwd()
	if err != nil {
		return c, err
	}
	c.Root = root
	if c.Directory, err = physical(root, true); err != nil {
		return c, err
	}
	read := func(path string) (string, error) {
		if _, err := physical(path, false); err != nil {
			return "", err
		}
		raw, err := os.ReadFile(path)
		return string(raw), err
	}
	dot := filepath.Join(root, ".git")
	link, err := read(dot)
	if err != nil || !strings.HasPrefix(link, "gitdir: ") || !strings.HasSuffix(link, "\n") {
		return c, fmt.Errorf("linked worktree required")
	}
	c.Git = strings.TrimSuffix(strings.TrimPrefix(link, "gitdir: "), "\n")
	if c.Admin, err = physical(c.Git, true); err != nil {
		return c, err
	}
	if filepath.Base(filepath.Dir(c.Git)) != "worktrees" || filepath.Base(filepath.Dir(filepath.Dir(c.Git))) != ".git" {
		return c, fmt.Errorf("unsupported git layout")
	}
	for name, want := range map[string]string{"HEAD": revision, "gitdir": dot, "commondir": "../..", "locked": "forge-ctest:" + j.Root} {
		got, err := read(filepath.Join(c.Git, name))
		if err != nil || got != want+"\n" {
			return c, fmt.Errorf("changed worktree %s", name)
		}
	}
	if !validHex(revision, 40) {
		return c, fmt.Errorf("invalid revision")
	}
	c.Revision = revision
	err = c.inventory(guarded)
	return c, err
}

func (c *checkout) inventory(paths []string) error {
	c.Sources = map[string]string{}
	for _, name := range paths {
		err := filepath.WalkDir(filepath.Join(c.Root, name), func(path string, d fs.DirEntry, err error) error {
			if err != nil {
				return err
			}
			if _, err := physical(path, d.IsDir()); err != nil {
				return err
			}
			key := strings.TrimPrefix(path, c.Root+"/")
			if d.IsDir() {
				c.Sources[key+"/"] = ""
				return nil
			}
			digest, err := hashFile(path)
			if err == nil {
				c.Sources[key] = digest
			}
			return err
		})
		if err != nil {
			return err
		}
	}
	return nil
}

// Discover the launcher against the same private module that built it. The
// separate live worker checkout includes a required third-party module.
func (j Job) bootstrapSource(live checkout) (checkout, error) {
	staged := checkout{Root: j.Root + "/src"}
	if err := staged.inventory([]string{"tools"}); err != nil {
		return staged, err
	}
	want := map[string]string{
		"tools/": "", "tools/internal/": "", "tools/go.mod": sum([]byte(moduleText)),
		"tools/sealed-ctest.sh": live.Sources["tools/sealed-ctest.sh"], pins: live.Sources[pins],
	}
	for name, digest := range live.Sources {
		if strings.HasPrefix(name, "tools/ctest-session/") || strings.HasPrefix(name, "tools/internal/ctestsession/") {
			want[name] = digest
		}
	}
	if !maps.Equal(staged.Sources, want) {
		return staged, fmt.Errorf("bootstrap inputs differ from reviewed staging")
	}
	return staged, nil
}

// Compare real bytes with the immutable tree, independent of index stat caches,
// clean filters, and assume-unchanged bits. Git is construction-only.
func (c checkout) authenticate() error {
	git := func(args ...string) (string, error) {
		cmd := exec.Command("git", args...)
		cmd.Env = []string{"PATH=/usr/bin:/bin", "GIT_NO_REPLACE_OBJECTS=1", "LC_ALL=C"}
		cmd.Stderr = os.Stderr
		data, err := cmd.Output()
		return string(data), err
	}
	status, err := git("status", "--porcelain", "--ignored", "--untracked-files=all")
	if err != nil || status != "" {
		return fmt.Errorf("unclean checkout: %s %v", status, err)
	}
	listing, err := git(append([]string{"ls-tree", "-rz", c.Revision, "--"}, guarded...)...)
	if err != nil {
		return err
	}
	count := 0
	for item := range strings.SplitSeq(listing, "\x00") {
		if item == "" {
			continue
		}
		meta, name, ok := strings.Cut(item, "\t")
		if !ok || !(strings.HasPrefix(meta, "100644 blob ") || strings.HasPrefix(meta, "100755 blob ")) {
			return fmt.Errorf("unsupported Git entry %s", name)
		}
		// SHA-1 here is only the Git object format. Independently bind
		// the live bytes by SHA-256 in the session.
		data, err := os.ReadFile(name)
		blob := sha1.New()
		fmt.Fprintf(blob, "blob %d%c", len(data), 0)
		blob.Write(data)
		if err != nil || sum(data) != c.Sources[name] || hex.EncodeToString(blob.Sum(nil)) != meta[len("100644 blob "):] {
			return fmt.Errorf("unverified source %s", name)
		}
		count++
	}
	for name := range c.Sources {
		if !strings.HasSuffix(name, "/") {
			count--
		}
	}
	if count != 0 {
		return fmt.Errorf("unexpected source membership")
	}
	return nil
}
