package cteststage

import (
	"context"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"syscall"
	"time"

	"github.com/RecastIR/forge/tools/internal/ctestadmission"
	"github.com/RecastIR/forge/tools/internal/ctestpublish"
)

// A diagnostic inspection has no oracle stage and cannot admit a failed run.
type Result struct {
	Preset             string
	External, Status   int
	Inspection, Oracle *int
	Publication        error
}

type Owner struct {
	Selection      ctestadmission.Selection
	Stdout, Stderr io.Writer
	Now            func() time.Time
}

// Run accepts the validated output of Decode. Only scalar outcomes survive
// the call to one stage. The caller retains the original files on every exit.
func (o Owner) Run(ctx context.Context, op *Operation) ([]Result, int) {
	c, rows := op.config, op.rows
	var results []Result
	for _, row := range rows {
		if ctx.Err() != nil {
			return results, 130
		}
		if row.Preset == "release" && !slices.Equal(strings.Split(strings.TrimSuffix(strings.TrimPrefix(row.ReleaseFilter, "^("), ")$"), "|"), o.Selection.Release) {
			fmt.Fprintln(o.Stderr, "Release filter differs from the original selection")
			return results, 2
		}
		result := o.stage(ctx, c, row)
		results = append(results, result)
		if result.Status != 0 {
			return results, result.Status
		}
		if ctx.Err() != nil {
			return results, 130
		}
	}
	if len(results) == 0 || (c.Scope == "native" && len(results) != 2) {
		fmt.Fprintln(o.Stderr, "incomplete native operation")
		return results, 2
	}
	return results, 0
}

func (o Owner) stage(ctx context.Context, c Config, row Completion) Result {
	name := row.Preset
	release := name == "release"
	if name == "dev" {
		name = "debug"
	}
	dir := filepath.Join(c.Evidence, row.Preset)
	result := Result{Preset: row.Preset, External: *row.MakeExit}
	if n := len(row.Steps); n > 0 && result.External == 0 {
		result.External = *row.Steps[n-1].Exit
		if result.External < 0 {
			result.External = 128 - result.External
		}
	}
	result.Status = result.External
	pub := publication{Config: c, now: o.Now}
	start := o.Now()
	if !release {
		pub.Timing = filepath.Join(dir, "stages.tsv")
	}

	if err := pub.check(dir); err != nil {
		if result.Status == 0 {
			result.Status = 1
		}
		if _, err := fmt.Fprintln(o.Stderr, err); err != nil && result.External == 0 {
			result.Status = 5
		}
		if release {
			pub.record(name, start, result.Status)
		}
		return pub.finish(result, o.Stderr)
	}
	if !release {
		pub.write(pub.Timing, "stage\tseconds\texit_code\n", true)
		if pub.err != nil {
			pub.Timing = ""
		}
	}
	if row.Stdout != "" {
		_, err := io.WriteString(o.Stdout, row.Stdout)
		pub.failure(err)
	}
	config := "Debug"
	if release {
		config = "Release"
	}
	for i, t := range row.Steps {
		step := row.Preset + " " + config + " " + [...]string{"CMake configure", "build", "CTest"}[i]
		pub.write(pub.Summary, fmt.Sprintf("- %s took %.1fs (exit %d)\n", step, *t.Seconds, *t.Exit), false)
		pub.write(pub.Timing, fmt.Sprintf("%s\t%.1f\t%d\n", step, *t.Seconds, *t.Exit), false)
	}
	return o.finishStage(ctx, c, row, result, &pub, dir, name, start, nil, nil)
}

// Live callers have already emitted the actual nested timings and observed
// Make. Replay supplies authenticated historical steps. Keep the verdict and
// failure ordering identical without replaying side effects.
func (o Owner) finishStage(ctx context.Context, c Config, row Completion, result Result, pub *publication, dir, name string, start time.Time, verify func() error, live *observation) Result {
	release := row.Preset == "release"
	if !release {
		pub.record(name, start, result.External)
		start = o.Now()
	}
	if release && result.External != 0 {
		pub.record(name, start, result.External)
		return pub.finish(result, o.Stderr)
	}

	// Preserve the first failure across both diagnostic evaluation and I/O.
	if ctx.Err() != nil {
		if result.Status == 0 {
			result.Status = 130
		}
		return pub.finish(result, o.Stderr)
	}
	req := ctestadmission.Request{Preset: row.Preset, RunID: c.RunID, Report: filepath.Join(dir, "required-tests.xml"), Inventory: filepath.Join(dir, "inventory.json")}
	binding := ctestadmission.Binding{ReportSHA: row.ReportSHA, InventorySHA: row.PreflightSHA, BuildDir: filepath.Join(row.BuildRoot, row.Preset)}
	admitStart := time.Now()
	out := o.Selection.AdmitBound(ctx, req, binding)
	if live != nil {
		live.Admission = time.Since(admitStart).Nanoseconds()
	}
	if verify != nil {
		recheck := time.Now()
		if err := verify(); err != nil {
			out = ctestadmission.Outcome{Kind: "input_access", Code: "evidence_drift", Detail: err.Error(), Status: 3}
		}
		live.Recheck = time.Since(recheck).Nanoseconds()
	}
	if ctx.Err() != nil {
		if result.Status == 0 {
			result.Status = 130
		}
		return pub.finish(result, o.Stderr)
	}
	status := ctestpublish.Publish(out, c.Summary, o.Stderr)
	if result.External != 0 {
		result.Inspection = &status
		return pub.finish(result, o.Stderr)
	}
	if live != nil && ctx.Err() != nil && status == 0 {
		result.Status = 130
		return pub.finish(result, o.Stderr)
	}
	result.Oracle = &status
	result.Status = status
	if !release {
		name = row.Preset + "_oracles"
	}
	pub.record(name, start, status)
	return pub.finish(result, o.Stderr)
}

type publication struct {
	Config
	now func() time.Time
	err error
}

func (p *publication) check(dir string) error {
	if actual, err := filepath.EvalSymlinks(dir); err != nil || actual != dir {
		return errors.New("expected a physical replay directory")
	}
	if _, err := os.Lstat(filepath.Join(dir, "guest-process.active")); !errors.Is(err, os.ErrNotExist) {
		return errors.New("Unsettled guest process owner. Preserve this build and use a fresh BUILD_ROOT.")
	}
	return ctestpublish.CheckDirectory(dir)
}

// Outputs belong to a private replay workspace. Never mutate an authentic
// timing file or admit an alias of evidence as an output.
func (c Config) CheckPaths() error {
	root, err := os.Getwd()
	if err != nil {
		return err
	}
	seen := make(map[string]bool)
	for _, path := range []string{c.Evidence, c.Summary, c.GitHubOutput, c.Timing} {
		if path == "" {
			continue
		}
		if !filepath.IsAbs(path) || filepath.Clean(path) != path || path == root || strings.HasPrefix(path, root+"/") || seen[path] {
			return fmt.Errorf("expected distinct absolute paths outside the sealed checkout: %s", path)
		}
		seen[path] = true
		parent, err := filepath.EvalSymlinks(filepath.Dir(path))
		if err == nil {
			if parent != filepath.Dir(path) {
				return fmt.Errorf("indirect output directory: %s", path)
			}
			if err := ctestpublish.CheckDirectory(parent); err != nil {
				return err
			}
		}
		if st, err := os.Lstat(path); err == nil && (st.Mode()&os.ModeSymlink != 0 || (!st.IsDir() && st.Sys().(*syscall.Stat_t).Nlink != 1)) {
			return fmt.Errorf("aliased replay path: %s", path)
		}
		if path != c.Evidence && strings.HasPrefix(path, c.Evidence+"/") {
			return errors.New("output aliases the replay evidence directory")
		}
	}
	return nil
}

func (p *publication) failure(err error) {
	if p.err == nil {
		p.err = err
	}
}

func (p *publication) write(path, line string, header bool) {
	if path == "" {
		return
	}
	flags := os.O_CREATE | os.O_WRONLY | os.O_APPEND | syscall.O_NOFOLLOW | syscall.O_NONBLOCK
	if header {
		flags |= os.O_EXCL
	}
	f, err := os.OpenFile(path, flags, 0600)
	if err != nil {
		p.failure(err)
		return
	}
	_, err = io.WriteString(f, line)
	p.failure(err)
	p.failure(f.Close())
}

func (p *publication) record(name string, start time.Time, status int) {
	seconds := p.now().Unix() - start.Unix()
	outcome := "success"
	if status != 0 {
		outcome = "failure"
	}
	p.write(p.GitHubOutput, name+"="+outcome+"\n", false)
	p.write(p.Summary, fmt.Sprintf("- %s took %ds (exit %d)\n", name, seconds, status), false)
	p.write(p.Timing, fmt.Sprintf("%s\t%d\t%d\n", name, seconds, status), false)
}

func (p *publication) finish(result Result, stderr io.Writer) Result {
	if p.err != nil {
		result.Publication = p.err
		fmt.Fprintf(stderr, "stage publication failed: %v\n", p.err)
		if result.Status == 0 {
			result.Status = 5
		}
	}
	return result
}
