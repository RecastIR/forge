//go:build darwin || linux

// This research-only driver never invokes Forge or executes guest code.
package main

import (
	"flag"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"runtime"
	"strings"

	"github.com/RecastIR/forge/tools/internal/research"
)

type options struct {
	root    string
	output  string
	llvmBin string
	sdk     string
}

func preconditions(o options) []string {
	var reasons []string
	if runtime.GOOS != "darwin" || runtime.GOARCH != "arm64" {
		reasons = append(reasons, "Native macOS ARM64 execution is required.")
	}
	if runtime.Version() != goVersion {
		reasons = append(reasons, "Orchestrator requires "+goVersion+"; observed "+runtime.Version())
	}
	var missing []string
	for _, name := range []string{"xcrun", "xcodebuild"} {
		if _, err := exec.LookPath(name); err != nil {
			missing = append(missing, name)
		}
	}
	for _, name := range []string{"opt", "llc"} {
		info, err := os.Stat(filepath.Join(o.llvmBin, name))
		if o.llvmBin == "" || err != nil || !info.Mode().IsRegular() {
			missing = append(missing, name)
		}
	}
	if len(missing) > 0 {
		reasons = append(reasons, "Unavailable or unselected tools: "+strings.Join(missing, ", "))
	}
	return reasons
}

func nativeCapture(c *capture, o options) error {
	xcrunPath, err := exec.LookPath("xcrun")
	if err != nil {
		return err
	}
	xcrun, err := c.tool("xcrun", xcrunPath, "--version")
	if err != nil {
		return err
	}
	for _, item := range []struct {
		name string
		find string
		args []string
	}{{"clang", "clang++", []string{"--version"}},
		{"linker", "ld", []string{"-version_details"}}} {
		path, err := c.run("find-"+item.name, []string{xcrun, "--sdk", o.sdk, "--find", item.find}, "")
		if err != nil {
			return err
		}
		if _, err := c.tool(item.name, path, item.args...); err != nil {
			return err
		}
	}
	xcodebuild, err := exec.LookPath("xcodebuild")
	if err != nil {
		return err
	}
	if _, err := c.tool("xcodebuild", xcodebuild, "-version"); err != nil {
		return err
	}
	for _, selector := range []string{"path", "version", "build-version"} {
		if _, err := c.run("sdk-"+selector,
			[]string{xcrun, "--sdk", o.sdk, "--show-sdk-" + selector}, ""); err != nil {
			return err
		}
	}
	for _, name := range []string{"opt", "llc"} {
		if _, err := c.tool(name, filepath.Join(o.llvmBin, name), "--version"); err != nil {
			return err
		}
		version := c.report.Tools[name].Version
		matched, err := regexp.MatchString(`LLVM version `+regexp.QuoteMeta(llvmVersion)+`(\s|$)`, version)
		if err != nil {
			return err
		}
		if err := c.check(name+"-selected-version", matched, "required "+llvmVersion+"; observed "+version); err != nil {
			return err
		}
	}
	opt, llc := c.report.Tools["opt"].Path, c.report.Tools["llc"].Path
	for _, level := range []string{"O0", "O2"} {
		c.report.Configurations = append(c.report.Configurations, configuration{Optimization: level, Status: "incomplete"})
		if err := compileConfiguration(c, o, level, xcrun, opt, llc); err != nil {
			return err
		}
		c.report.Configurations[len(c.report.Configurations)-1].Status = "passed"
		if err := c.save(); err != nil {
			return err
		}
	}
	_, err = c.run("incompatible-musttail",
		[]string{opt, "-passes=verify", "-disable-output", c.input("incompatible-musttail.ll")},
		`cannot guarantee tail call.*mismatched.*param`)
	return err
}

func compileConfiguration(c *capture, o options, level, xcrun, opt, llc string) error {
	directory := filepath.Join(c.output, level)
	if err := os.Mkdir(directory, 0o700); err != nil {
		return err
	}
	var objects []string
	for _, name := range []string{"support", "unit-a", "unit-b"} {
		original := c.input(name + ".ll")
		if _, err := c.run(level+"-verify-"+name,
			[]string{opt, "-passes=verify", "-disable-output", original}, ""); err != nil {
			return err
		}
		backendInput := original
		if level == "O2" {
			backendInput = filepath.Join(directory, name+".bc")
			if _, err := c.run(level+"-opt-"+name,
				[]string{opt, "-passes=default<O2>", "-verify-each", original, "-o", backendInput}, ""); err != nil {
				return err
			}
		}
		object := filepath.Join(directory, name+".o")
		arguments := []string{llc, "-" + level, "-relocation-model=pic", backendInput}
		if _, err := c.run(level+"-object-"+name,
			append(arguments, "-filetype=obj", "-o", object), ""); err != nil {
			return err
		}
		if err := c.macho(object, 1); err != nil {
			return err
		}
		objects = append(objects, object)
		if name == "support" {
			continue
		}
		assembly := filepath.Join(directory, name+".s")
		if _, err := c.run(level+"-assembly-"+name,
			append(arguments, "-filetype=asm", "-o", assembly), ""); err != nil {
			return err
		}
		text, err := os.ReadFile(assembly)
		if err != nil {
			return err
		}
		other := "a"
		if name == "unit-a" {
			other = "b"
		}
		symbol := "_build1_tail_" + other
		branch := regexp.MustCompile(`(?m)^\s*b\s+` + symbol + `\b`).Match(text)
		call := regexp.MustCompile(`(?m)^\s*bl\s+` + symbol + `\b`).Match(text)
		if err := c.check(level+"-tail-branch-"+name, branch && !call,
			"required external branch without native call to "+symbol); err != nil {
			return err
		}
	}

	executable := filepath.Join(directory, "probe")
	link := []string{xcrun, "--sdk", o.sdk, "clang++", "-arch", "arm64",
		"-mmacosx-version-min=11.0", "-Wl,-undefined,error"}
	arguments := append(append([]string{}, link...), objects...)
	if _, err := c.run(level+"-link", append(arguments, "-o", executable), ""); err != nil {
		return err
	}
	if err := c.macho(executable, 2); err != nil {
		return err
	}
	if _, err := c.run(level+"-execute", []string{executable}, ""); err != nil {
		return err
	}
	observation := c.report.Commands[len(c.report.Commands)-1]
	quiet := true
	for _, stream := range []artifact{observation.Stdout, observation.Stderr} {
		info, err := os.Stat(filepath.Join(c.output, stream.Path))
		if err != nil {
			return err
		}
		quiet = quiet && info.Size() == 0
	}
	if err := c.check(level+"-quiet-execution", quiet, "required exit 0 with empty stdout/stderr"); err != nil {
		return err
	}
	arguments = append(append([]string{}, link...), objects[:2]...)
	if _, err := c.run(level+"-missing-unit", append(arguments, "-o", filepath.Join(directory, "missing-unit")),
		`undefined symbols?.*build1_direct_b`); err != nil {
		return err
	}
	duplicate := filepath.Join(directory, "duplicate-support.o")
	data, err := os.ReadFile(objects[0])
	if err != nil {
		return err
	}
	if err := os.WriteFile(duplicate, data, 0o600); err != nil {
		return err
	}
	arguments = append(append([]string{}, link...), objects...)
	_, err = c.run(level+"-duplicate-support",
		append(arguments, duplicate, "-o", filepath.Join(directory, "duplicate-support")),
		`duplicate symbol.*build1_image_cell`)
	return err
}

func runCapture(o options) (int, error) {
	var err error
	o.root, err = filepath.Abs(o.root)
	if err != nil {
		return 1, err
	}
	if !filepath.IsAbs(o.output) {
		o.output = filepath.Join(o.root, o.output)
	}
	if err := os.MkdirAll(filepath.Dir(o.output), 0o700); err != nil {
		return 1, err
	}
	if err := os.Mkdir(o.output, 0o700); err != nil {
		return 1, fmt.Errorf("a new output directory is required: %w", err)
	}
	c, err := newCapture(o.root, o.output, o.sdk)
	if err != nil {
		return 1, err
	}
	_, captureErr := c.run("repository-revision", []string{"git", "rev-parse", "HEAD"}, "")
	if captureErr == nil {
		var path string
		path, captureErr = os.Executable()
		if captureErr == nil {
			var hash string
			hash, captureErr = research.FileSHA256(path)
			c.report.Tools["orchestrator"] = toolIdentity{Path: path, SHA256: hash, Version: runtime.Version()}
		}
	}
	if captureErr == nil {
		reasons := preconditions(o)
		if len(reasons) > 0 {
			c.report.Status, c.report.Reasons = "blocked", reasons
			for _, level := range []string{"O0", "O2"} {
				c.report.Configurations = append(c.report.Configurations,
					configuration{Optimization: level, Status: "not_run", Reasons: reasons})
			}
		} else {
			o.llvmBin, captureErr = filepath.Abs(o.llvmBin)
			if captureErr == nil {
				captureErr = nativeCapture(c, o)
			}
			if captureErr == nil {
				c.report.Status = "passed"
			}
		}
	}
	if captureErr != nil {
		c.report.Status, c.report.Error = "failed", captureErr.Error()
	}
	if err := c.finish(); err != nil {
		return 1, err
	}
	fmt.Printf("%s: %s\n", c.report.Status, filepath.Join(c.output, "receipt.json"))
	if c.report.Status == "blocked" {
		return 2, nil
	}
	if captureErr != nil {
		return 1, captureErr
	}
	return 0, nil
}

func main() {
	var o options
	flag.StringVar(&o.root, "root", "../..", "repository root")
	flag.StringVar(&o.output, "out", "build/tmp/compilation-units-native", "new output directory, relative to root")
	flag.StringVar(&o.llvmBin, "llvm-bin", "", "selected LLVM 23.1.5 bin directory")
	flag.StringVar(&o.sdk, "sdk", "macosx", "selected xcrun SDK")
	flag.Parse()
	code, err := runCapture(o)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
	}
	os.Exit(code)
}
