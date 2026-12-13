//go:build darwin || linux

// This research-only driver never invokes Forge or executes guest code.
package main

import (
	"context"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"os"
	"os/exec"
	"os/signal"
	"path/filepath"
	"regexp"
	"runtime"
	"strings"
	"syscall"
)

type options struct {
	root          string
	output        string
	llvmBin       string
	sdk           string
	buildManifest string
}

func preconditions(o options) []string {
	var reasons []string
	if runtime.GOOS != "darwin" || runtime.GOARCH != "arm64" {
		reasons = append(reasons, "Native macOS ARM64 execution is required.")
	}
	if runtime.Version() != goVersion {
		reasons = append(reasons, "Orchestrator requires "+goVersion+"; observed "+runtime.Version())
	}
	if o.buildManifest == "" {
		reasons = append(reasons, "A producer build manifest is required for native qualification.")
	}
	var missing []string
	for _, name := range []string{"xcrun", "xcodebuild"} {
		if _, err := exec.LookPath(name); err != nil {
			missing = append(missing, name)
		}
	}
	for _, name := range []string{"opt", "llc", "llvm-objdump"} {
		info, err := os.Stat(filepath.Join(o.llvmBin, name))
		if o.llvmBin == "" || err != nil || !info.Mode().IsRegular() || info.Mode().Perm()&0o111 == 0 {
			missing = append(missing, name)
		}
	}
	if len(missing) > 0 {
		reasons = append(reasons, "Unavailable or unselected tools: "+strings.Join(missing, ", "))
	}
	return reasons
}

func nativeTools(c *capture, o options) error {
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
		observed, err := c.run("sdk-"+selector,
			[]string{xcrun, "--sdk", o.sdk, "--show-sdk-" + selector}, "")
		if err != nil {
			return err
		}
		if observed == "" {
			return fmt.Errorf("missing SDK %s observation", selector)
		}
		c.report.Configuration["sdk_"+selector] = observed
	}
	for _, name := range []string{"opt", "llc", "llvm-objdump"} {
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
	return nil
}

func nativeCapture(c *capture, o options) error {
	if err := nativeTools(c, o); err != nil {
		return err
	}
	if err := c.endExperiment("passed"); err != nil {
		return err
	}
	opt, llc := c.report.Tools["opt"].Path, c.report.Tools["llc"].Path
	for _, level := range []string{"O0", "O2"} {
		if err := compileConfiguration(c, level, opt, llc); err != nil {
			return err
		}
	}
	return c.experiment("incompatible-musttail", func() error {
		input := c.input("incompatible-musttail.ll")
		_, err := c.runBound("incompatible-musttail",
			[]string{opt, "-passes=verify", "-disable-output", input},
			`cannot guarantee tail call.*mismatched.*param`, []string{input}, nil)
		return err
	})
}

func (c *capture) link(label string, arguments, inputs, outputs []string, rejection string) error {
	selected := c.report.Tools["linker"]
	before, err := fileIdentity(selected.Path)
	if err != nil || before.SHA256 != selected.SHA256 || before.Size != selected.Size {
		return fmt.Errorf("selected linker changed before invocation: %v", err)
	}
	_, err = c.runBound(label, arguments, rejection, inputs, outputs)
	if err != nil {
		return err
	}
	after, err := fileIdentity(selected.Path)
	if err != nil || before != after {
		return fmt.Errorf("selected linker changed during invocation: %v", err)
	}
	row := c.report.Commands[len(c.report.Commands)-1]
	stderr, err := os.ReadFile(filepath.Join(c.output, row.Stderr.Path))
	if err != nil {
		return err
	}
	return validateLinkInvocation(c.report, row, string(stderr))
}

func compileConfiguration(c *capture, level, opt, llc string) error {
	directory := filepath.Join(c.output, level)
	objects := []string{}
	link := []string{c.report.Tools["clang"].Path, "-v", "-fuse-ld=" + c.report.Tools["linker"].Path,
		"-arch", "arm64", "-isysroot", c.report.Configuration["sdk_path"],
		"-mmacosx-version-min=11.0", "-Wl,-undefined,error"}
	if err := c.experiment(level+"-positive", func() error {
		if err := os.Mkdir(directory, 0o700); err != nil {
			return err
		}
		for _, name := range []string{"support", "unit-a", "unit-b"} {
			original := c.input(name + ".ll")
			if _, err := c.runBound(level+"-verify-"+name,
				[]string{opt, "-passes=verify", "-disable-output", original}, "", []string{original}, nil); err != nil {
				return err
			}
			backendInput := original
			if level == "O2" {
				backendInput = filepath.Join(directory, name+".bc")
				if _, err := c.runBound(level+"-opt-"+name,
					[]string{opt, "-passes=default<O2>", "-verify-each", original, "-o", backendInput}, "",
					[]string{original}, []string{backendInput}); err != nil {
					return err
				}
			}
			object := filepath.Join(directory, name+".o")
			arguments := []string{llc, "-" + level, "-relocation-model=pic", backendInput, "-filetype=obj", "-o", object}
			if _, err := c.runBound(level+"-object-"+name, arguments, "", []string{backendInput}, []string{object}); err != nil {
				return err
			}
			if err := c.macho(object, 1); err != nil {
				return err
			}
			objects = append(objects, object)
			if name != "support" {
				if err := c.inspectObject(level, name, object); err != nil {
					return err
				}
			}
		}
		executable := filepath.Join(directory, "probe")
		arguments := append(append([]string{}, link...), objects...)
		if err := c.link(level+"-link", append(arguments, "-o", executable), objects, []string{executable}, ""); err != nil {
			return err
		}
		if err := c.macho(executable, 2); err != nil {
			return err
		}
		if err := c.inspectExecutable(level, executable); err != nil {
			return err
		}
		if _, err := c.runBound(level+"-execute", []string{executable}, "", []string{executable}, nil); err != nil {
			return err
		}
		observation := c.report.Commands[len(c.report.Commands)-1]
		return c.check(level+"-quiet-execution", observation.Stdout.Size == 0 && observation.Stderr.Size == 0,
			"fixture assertion bitmask: direct=51, recursion=11, tail=3, shared=48, context_count=100002; exit 0 and empty stdout/stderr required")
	}); err != nil {
		return err
	}
	if err := c.experiment(level+"-missing-unit", func() error {
		arguments := append(append([]string{}, link...), objects[:2]...)
		return c.link(level+"-missing-unit", append(arguments, "-o", filepath.Join(directory, "missing-unit")),
			objects[:2], nil, `undefined symbols?.*build1_direct_b`)
	}); err != nil {
		return err
	}
	return c.experiment(level+"-duplicate-support", func() error {
		duplicate := filepath.Join(directory, "duplicate-support.o")
		original, err := c.identify(objects[0])
		if err != nil || c.artifacts[original.Path] != original {
			return fmt.Errorf("support object changed before negative mutation: %v", err)
		}
		data, err := os.ReadFile(objects[0])
		if err != nil {
			return err
		}
		if err := os.WriteFile(duplicate, data, 0o400); err != nil {
			return err
		}
		identity, err := c.remember(duplicate)
		if err != nil || identity.SHA256 != original.SHA256 || identity.Size != original.Size {
			return fmt.Errorf("duplicate support differs from qualified positive input: %v", err)
		}
		inputs := append(append([]string{}, objects...), duplicate)
		arguments := append(append([]string{}, link...), inputs...)
		return c.link(level+"-duplicate-support", append(arguments, "-o", filepath.Join(directory, "duplicate-support")),
			inputs, nil, `duplicate symbol.*build1_image_cell`)
	})
}

func commandContext() (context.Context, context.CancelFunc) {
	return signal.NotifyContext(context.Background(), syscall.SIGINT, syscall.SIGTERM)
}

func runCapture(o options) (int, error) {
	ctx, stop := commandContext()
	defer stop()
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
	c, captureErr := newCapture(o.root, o.output, o.sdk)
	if c == nil {
		return 1, captureErr
	}
	c.ctx = ctx
	if captureErr == nil {
		captureErr = c.beginExperiment("preconditions")
	}
	if captureErr == nil {
		_, captureErr = c.run("repository-revision", []string{"git", "rev-parse", "HEAD"}, "")
	}
	if captureErr == nil {
		var executable string
		executable, captureErr = os.Executable()
		if captureErr == nil {
			var identity toolIdentity
			identity, captureErr = fileIdentity(executable)
			identity.Version = runtime.Version()
			c.report.Tools["orchestrator"] = identity
		}
	}
	if captureErr == nil && o.buildManifest != "" {
		// Portable executions can validate their producer binding even when
		// native host prerequisites subsequently keep all mechanisms blocked.
		captureErr = c.captureProvenance(o)
	}
	if captureErr == nil {
		reasons := preconditions(o)
		if len(reasons) > 0 {
			c.report.Reasons = reasons
			captureErr = c.endExperiment("blocked", reasons...)
		} else {
			o.llvmBin, captureErr = filepath.Abs(o.llvmBin)
			if captureErr == nil {
				captureErr = nativeCapture(c, o)
			}
		}
	}
	if captureErr != nil {
		c.report.Error = captureErr.Error()
	}
	finishErr := c.finish()
	fmt.Printf("%s: %s\n", c.report.Status, filepath.Join(c.output, "receipt.json"))
	if err := errors.Join(captureErr, finishErr); err != nil {
		return 1, err
	}
	if c.report.Status != "passed" {
		return 2, nil
	}
	return 0, nil
}

func main() {
	var o options
	var verify, prepare string
	flag.StringVar(&o.root, "root", "../..", "repository root")
	flag.StringVar(&o.output, "out", "build/tmp/compilation-units-native", "new output directory, relative to root")
	flag.StringVar(&o.llvmBin, "llvm-bin", "", "selected LLVM 23.1.5 bin directory")
	flag.StringVar(&o.sdk, "sdk", "macosx", "selected xcrun SDK")
	flag.StringVar(&o.buildManifest, "build-manifest", "", "producer build manifest from -prepare-build")
	flag.StringVar(&verify, "verify", "", "validate retained evidence without executing native tools")
	flag.StringVar(&prepare, "prepare-build", "", "prepare a source-bound runner in a new directory")
	flag.Parse()
	code := 0
	var err error
	switch {
	case verify != "" && prepare != "":
		code, err = 1, fmt.Errorf("-verify and -prepare-build are mutually exclusive")
	case prepare != "":
		err = prepareBuild(o.root, prepare)
		if err != nil {
			code = 1
		}
	case verify != "":
		var result validationResult
		result, err = verifyCapture(o.root, verify)
		if err == nil {
			err = json.NewEncoder(os.Stdout).Encode(result)
		}
		if err != nil {
			code = 1
		} else if !result.NativeQualified {
			code = 2
		}
	default:
		code, err = runCapture(o)
	}
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
	}
	os.Exit(code)
}
