package main

import (
	"encoding/json"
	"fmt"
	"io/fs"
	"os"
	"os/exec"
	"path/filepath"
	"reflect"
	"runtime"
	"sort"
	"strconv"
	"strings"
	"time"

	"github.com/RecastIR/forge/tools/internal/research"
)

type step struct {
	id      string
	argv    []string
	outputs []string
}

func capture(root, output, llvm string, iterations int, timeout time.Duration) (err error) {
	if err = os.MkdirAll(filepath.Dir(output), 0755); err != nil {
		return err
	}
	if err = os.Mkdir(output, 0755); err != nil {
		return fmt.Errorf("evidence output must be a new directory: %w", err)
	}
	e := evidence{
		Schema: schema, CreatedUTC: time.Now().UTC().Format(time.RFC3339), Root: root,
		Output: output, GOOS: runtime.GOOS, GOARCH: runtime.GOARCH, GoVersion: runtime.Version(),
		Iterations: iterations, TimeoutSecs: int(timeout.Seconds()), Result: "FAILED",
	}
	defer func() {
		var inventoryErr error
		e.Artifacts, inventoryErr = inventory(output, func(path string) bool { return path != "evidence.json" })
		if err == nil && inventoryErr != nil {
			err = inventoryErr
		}
		if err != nil {
			e.Failure = err.Error()
			e.Result = "FAILED"
		}
		data, encodeErr := json.MarshalIndent(e, "", "  ")
		if encodeErr == nil {
			encodeErr = os.WriteFile(filepath.Join(output, "evidence.json"), append(data, '\n'), 0644)
		}
		if err == nil && encodeErr != nil {
			err = encodeErr
		}
	}()
	if err = os.Mkdir(filepath.Join(output, "logs"), 0755); err != nil {
		return err
	}
	r := recorder{e: &e, timeout: timeout, deadline: time.Now().Add(5 * time.Minute)}
	if e.Sources, err = sourceInventory(root); err != nil {
		return err
	}
	for _, source := range e.Sources {
		data, readErr := os.ReadFile(filepath.Join(root, source.Path))
		if readErr != nil {
			return readErr
		}
		dest := filepath.Join(output, "sources", source.Path)
		if err = os.MkdirAll(filepath.Dir(dest), 0755); err != nil {
			return err
		}
		if err = os.WriteFile(dest, data, 0644); err != nil {
			return err
		}
	}
	if e.Revision, err = r.command("revision", root, "git", "rev-parse", "HEAD"); err != nil {
		return err
	}
	if e.TreeStatus, err = r.command("tree-status", root, "git", "status", "--porcelain=v1"); err != nil {
		return err
	}
	if _, err = r.command("host", root, "uname", "-srm"); err != nil {
		return err
	}
	for _, name := range []string{"clang++", "opt", "llc", "llvm-objdump"} {
		if err = r.tool(name, filepath.Join(llvm, name), "--version"); err != nil {
			return err
		}
	}
	if e.NativeTarget, err = r.command("native-target", root, filepath.Join(llvm, "clang++"), "-dumpmachine"); err != nil {
		return err
	}
	linkDriver := filepath.Join(llvm, "clang++")
	if runtime.GOOS == "darwin" {
		if runtime.GOARCH != "arm64" {
			return fmt.Errorf("Darwin qualification requires an ARM64 host")
		}
		e.NativeTarget = armTarget
		if linkDriver, err = r.command("link-driver-path", root, "xcrun", "--find", "clang++"); err != nil {
			return err
		}
		if _, err = r.command("sdk-version", root, "xcrun", "--sdk", "macosx", "--show-sdk-version"); err != nil {
			return err
		}
		sdk, err := r.command("sdk-path", root, "xcrun", "--sdk", "macosx", "--show-sdk-path")
		if err != nil {
			return err
		}
		if _, err = r.command("os-version", root, "sw_vers"); err != nil {
			return err
		}
		if _, err = r.command("apple-cxx-header-search", root, appleHeaderSearch(linkDriver, sdk, e.NativeTarget)...); err != nil {
			return err
		}
	}
	if err = r.tool("link-driver", linkDriver, "--version"); err != nil {
		return err
	}
	linker, err := r.command("linker-path", root, linkDriver, "-print-prog-name=ld")
	if err != nil {
		return err
	}
	linker, err = exec.LookPath(linker)
	if err != nil {
		return fmt.Errorf("native linker lookup: %w", err)
	}
	linkerFlag := "--version"
	if runtime.GOOS == "darwin" {
		linkerFlag = "-version_details"
	}
	if err = r.tool("linker", linker, linkerFlag); err != nil {
		return err
	}
	if err = validateToolVersions(e, output); err != nil {
		return err
	}
	steps, err := experimentPlan(e, output)
	if err != nil {
		return err
	}
	for _, item := range steps {
		for _, path := range item.outputs {
			if err = os.MkdirAll(filepath.Dir(filepath.Join(output, path)), 0755); err != nil {
				return err
			}
		}
		if _, err = r.command(item.id, output, item.argv...); err != nil {
			return err
		}
	}
	current, err := sourceInventory(root)
	if err != nil {
		return err
	}
	if !reflect.DeepEqual(current, e.Sources) {
		return fmt.Errorf("experiment source changed during capture; rerun with stable sources")
	}
	if err := verifyToolFiles(e.Tools); err != nil {
		return err
	}
	endRevision, err := r.command("revision-after", root, "git", "rev-parse", "HEAD")
	if err != nil {
		return err
	}
	if endRevision != e.Revision {
		return fmt.Errorf("repository revision changed during capture")
	}
	e.Result = "CAPTURED"
	return nil
}

func verifyToolFiles(tools []toolRecord) error {
	for _, tool := range tools {
		hash, err := research.FileSHA256(tool.Path)
		if err != nil || hash != tool.SHA256 {
			return fmt.Errorf("tool %s changed or became unavailable during capture", tool.Name)
		}
	}
	return nil
}

func appleHeaderSearch(driver, sdk, target string) []string {
	return []string{driver, "-std=c++20", "--target=" + target, "-isysroot", sdk, "-E", "-v", "-x", "c++", "/dev/null"}
}

func appleHeaderFlags(driver, sdk, search string) ([]string, error) {
	_, search, started := strings.Cut(search, "#include <...> search starts here:\n")
	search, _, ended := strings.Cut(search, "End of search list.")
	if !started || !ended {
		return nil, fmt.Errorf("missing Apple C++ include search list")
	}
	sdkHeaders := filepath.Join(sdk, "usr", "include", "c++", "v1")
	toolchainHeaders := filepath.Join(filepath.Dir(driver), "..", "include", "c++", "v1")
	for _, line := range strings.Split(search, "\n") {
		header := strings.TrimSpace(line)
		if !strings.HasSuffix(header, "/include/c++/v1") {
			continue
		}
		clean := filepath.Clean(header)
		if !filepath.IsAbs(header) || (clean != sdkHeaders && clean != toolchainHeaders) {
			return nil, fmt.Errorf("Apple driver selected libc++ headers outside its SDK and toolchain: %s", header)
		}
		return []string{"-nostdinc++", "-isystem", header}, nil
	}
	return nil, fmt.Errorf("missing Apple libc++ headers in C++ include search list")
}

func experimentPlan(e evidence, output string) ([]step, error) {
	tool := make(map[string]string)
	for _, item := range e.Tools {
		tool[item.Name] = item.Path
	}
	for _, name := range []string{"clang++", "opt", "llc", "llvm-objdump", "link-driver", "linker"} {
		if tool[name] == "" {
			return nil, fmt.Errorf("missing tool %s", name)
		}
	}
	var steps []step
	add := func(id string, argv []string, outputs ...string) {
		steps = append(steps, step{id: id, argv: argv, outputs: outputs})
	}
	sources := filepath.Join(e.Output, "sources", fixtureDir)
	path := func(name string) string { return filepath.Join(e.Output, name) }
	sysroot := []string{}
	var headerFlags []string
	if e.GOOS == "darwin" {
		sdkPath, err := os.ReadFile(filepath.Join(output, "logs/sdk-path.stdout"))
		sdk := strings.TrimSpace(string(sdkPath))
		if err != nil || !filepath.IsAbs(sdk) {
			return nil, fmt.Errorf("missing native SDK path")
		}
		sysroot = []string{"-isysroot", sdk}
		search, err := os.ReadFile(filepath.Join(output, "logs/apple-cxx-header-search.stderr"))
		if err != nil {
			return nil, fmt.Errorf("read Apple C++ include search evidence: %w", err)
		}
		// Keep the pinned frontend with headers chosen by the driver that links the SDK libc++.
		headerFlags, err = appleHeaderFlags(tool["link-driver"], sdk, string(search))
		if err != nil {
			return nil, err
		}
	}
	environment := append([]string{tool["clang++"]}, headerFlags...)
	environment = append(environment, "-std=c++20", "--target="+e.NativeTarget)
	environment = append(environment, sysroot...)
	environment = append(environment, "-dM", "-E", "-x", "c++", "-include", "version", "/dev/null")
	add("cxx-environment", environment)
	for _, config := range []string{"O0", "O2"} {
		pipeline := "verify"
		if config == "O2" {
			pipeline = "default<O2>"
		}
		for _, target := range []struct{ name, triple string }{{"arm64", armTarget}, {"native", e.NativeTarget}} {
			for _, input := range []string{"optimization", "atomic-access"} {
				base := config + "/" + target.name + "/" + input
				id := config + "-" + target.name + "-" + input
				ir, object := base+".ll", base+".o"
				add(id+"-opt", []string{tool["opt"], "-S", "-verify-each", "-mtriple=" + target.triple,
					"-passes=" + pipeline, filepath.Join(sources, input+".ll"), "-o", path(ir)}, ir)
				add(id+"-object", []string{tool["llc"], "-" + config, "-mtriple=" + target.triple,
					"-relocation-model=pic", "-filetype=obj", path(ir), "-o", path(object)}, object)
				add(id+"-disassembly", []string{tool["llvm-objdump"], "--disassemble", path(object)})
			}
		}
		var objects []string
		for _, input := range []string{"native", "helpers"} {
			base := config + "/native/" + input
			flags := append([]string{tool["clang++"]}, headerFlags...)
			flags = append(flags, "-std=c++20", "-pthread", "-Wall", "-Wextra", "-Werror",
				"-"+config, "--target="+e.NativeTarget)
			flags = append(flags, sysroot...)
			add(config+"-"+input+"-compile", append(append([]string{}, flags...), "-c",
				filepath.Join(sources, input+".cpp"), "-o", path(base+".o")), base+".o")
			add(config+"-"+input+"-ir", append(append([]string{}, flags...), "-S", "-emit-llvm",
				filepath.Join(sources, input+".cpp"), "-o", path(base+".ll")), base+".ll")
			objects = append(objects, path(base+".o"))
		}
		binary := config + "/native/experiment"
		link := []string{tool["link-driver"], "--target=" + e.NativeTarget, "--ld-path=" + tool["linker"], "-pthread"}
		link = append(link, sysroot...)
		link = append(link, objects...)
		link = append(link, path(config+"/native/atomic-access.o"), "-o", path(binary))
		// -### retains the selected actual linker and complete driver expansion.
		add(config+"-link-plan", append(append([]string{}, link...), "-###"))
		add(config+"-link", link, binary)
		add(config+"-disassembly", []string{tool["llvm-objdump"], "--disassemble", path(binary)})
		add(config+"-execute", []string{path(binary), "--iterations", strconv.Itoa(e.Iterations)})
	}
	return steps, nil
}

func sourceInventory(root string) ([]fileRecord, error) {
	// A directory walk alone would make a deleted required input disappear from
	// both the current inventory and a rewritten receipt while old outputs remain.
	for _, path := range []string{
		fixtureDir + "/optimization.ll", fixtureDir + "/atomic-access.ll", fixtureDir + "/native.cpp",
		fixtureDir + "/helpers.cpp", fixtureDir + "/helpers.h",
		"tools/shared-scalar/main.go", "tools/shared-scalar/capture.go", "tools/shared-scalar/process.go",
		"tools/shared-scalar/protocol.go", "tools/shared-scalar/validate.go", "tools/internal/research/identity.go",
	} {
		file, err := recordFile(root, path)
		if err != nil || file.Bytes == 0 {
			return nil, fmt.Errorf("required experiment source missing or empty: %s", path)
		}
	}
	var files []fileRecord
	for _, dir := range []string{fixtureDir, "tools/shared-scalar", "tools/internal/research"} {
		items, err := inventory(filepath.Join(root, dir), func(path string) bool {
			return filepath.Ext(path) != ".md"
		})
		if err != nil {
			return nil, err
		}
		for _, item := range items {
			item.Path = filepath.ToSlash(filepath.Join(dir, item.Path))
			files = append(files, item)
		}
	}
	for _, name := range []string{".github/actions/llvm/action.yml", "cmake/ci_host.py", "tools/go.mod"} {
		item, err := recordFile(root, name)
		if err != nil {
			return nil, err
		}
		files = append(files, item)
	}
	sort.Slice(files, func(i, j int) bool { return files[i].Path < files[j].Path })
	return files, nil
}

func inventory(root string, include func(string) bool) ([]fileRecord, error) {
	var files []fileRecord
	err := filepath.WalkDir(root, func(path string, entry fs.DirEntry, walkErr error) error {
		if walkErr != nil {
			return walkErr
		}
		if entry.IsDir() {
			return nil
		}
		relative, err := filepath.Rel(root, path)
		if err != nil {
			return err
		}
		relative = filepath.ToSlash(relative)
		if !include(relative) {
			return nil
		}
		item, err := recordFile(root, relative)
		if err != nil {
			return err
		}
		files = append(files, item)
		return nil
	})
	return files, err
}

func recordFile(root, relative string) (fileRecord, error) {
	if relative == "" || filepath.IsAbs(relative) || filepath.Clean(relative) != relative || strings.HasPrefix(relative, "..") {
		return fileRecord{}, fmt.Errorf("invalid artifact path %q", relative)
	}
	path := filepath.Join(root, relative)
	info, err := os.Lstat(path)
	if err != nil {
		return fileRecord{}, err
	}
	if !info.Mode().IsRegular() {
		return fileRecord{}, fmt.Errorf("artifact must be a regular file: %s", relative)
	}
	hash, err := research.FileSHA256(path)
	return fileRecord{Path: relative, SHA256: hash, Bytes: info.Size()}, err
}
