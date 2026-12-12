// Package ctestadmission evaluates one completed CTest report. A successful
// outcome says nothing about process settlement or producer qualification.
package ctestadmission

import (
	"context"
	"crypto/sha256"
	"errors"
	"fmt"
	"os"
	"slices"
	"strings"
	"syscall"

	"github.com/RecastIR/forge/tools/internal/ctestinput"
	"github.com/RecastIR/forge/tools/internal/ctestreport"
)

const (
	processPath       = "tests/integration/process-inventory.json"
	maxCanonicalBytes = 1 << 20
	rejectionPrefix   = "Could not validate mandatory CTest results: "
)

// Request has no checkout or selection override. The launcher binds the cwd.
type Request struct {
	Preset, RunID, Report, Inventory string
}

// Outcome contains either a stage note and optional rejection, or a typed
// boundary failure. The command owns publication, including failed writes.
type Outcome struct {
	Status           int
	Note, Detail     string
	IncompleteNote   string // used only when publishing the success note fails
	Kind, Code, Path string
	Offset           *int64
}

func problem(status int, kind, code, detail, path string) Outcome {
	return Outcome{Status: status, Kind: kind, Code: code, Detail: detail, Path: path}
}

func limited(path, detail string) Outcome {
	return problem(3, "resource_limit", "resource_limit", detail, path)
}

// Binding is supplied independently of the acquired files. An absent
// digest never authorizes reusing bytes left by another stage.
type Binding struct {
	ReportSHA, InventorySHA, BuildDir string
}

func (s Selection) Admit(req Request) Outcome {
	return s.admit(context.Background(), req, nil)
}

func (s Selection) AdmitBound(ctx context.Context, req Request, binding Binding) Outcome {
	if binding.BuildDir == "" || binding.ReportSHA == "" {
		return problem(3, "input_access", "unbound_report", "no fresh report for this operation", req.Report)
	}
	return s.admit(ctx, req, &binding)
}

func (s Selection) admit(ctx context.Context, req Request, binding *Binding) Outcome {
	if (req.Preset != "dev" && req.Preset != "sanitize" && req.Preset != "release") ||
		req.RunID == "" || req.Report == "" || req.Inventory == "" || len(req.RunID) > maxRecordBytes {
		return problem(2, "invocation", "usage", "expected a preset, run ID, inventory and report", "")
	}
	data, err := ctestinput.Read(req.Report, ctestreport.MaxReportBytes)
	if err != nil {
		if errors.Is(err, ctestinput.ErrLimit) {
			return limited(req.Report, err.Error())
		}
		return problem(3, "input_access", "read_report", err.Error(), req.Report)
	}
	if binding != nil && fmt.Sprintf("%x", sha256.Sum256(data)) != binding.ReportSHA {
		return problem(3, "input_access", "report_identity", "changed completed report", req.Report)
	}
	report, p := ctestreport.ParseAdmissionContext(ctx, data)
	if ctx.Err() != nil {
		return problem(130, "interrupted", "cancelled", ctx.Err().Error(), req.Report)
	}
	if p != nil {
		out := problem(4, "xml", p.Code, p.Message, req.Report)
		if p.Code == "resource_limit" {
			out = limited(req.Report, p.Message)
		}
		out.Offset = &p.Offset
		return out
	}
	return s.evaluate(req, report, binding)
}

type observations struct {
	methods processInventory
	rows    []observed
}

// Process observations are eligible only after the generic per-name check.
// Bad records become missing oracles. The second, command-bound pass reuses
// these decoded values and cannot change the order of earlier diagnostics.
func (o *observations) check(name string, c ctestreport.Case) (bool, *PolicyError) {
	for _, role := range processRoles {
		if role.name != name {
			continue
		}
		if o.methods == nil {
			raw, err := ctestinput.Read(processPath, maxCanonicalBytes)
			if err == nil {
				o.methods, err = loadProcesses(raw)
			}
			if err != nil {
				return false, inventoryProblem("process_inventory", err)
			}
		}
		row, err := observe(c, role.group, o.methods)
		if errors.Is(err, errLimit) {
			return false, &PolicyError{"resource_limit", err.Error()}
		}
		if err != nil {
			return false, nil
		}
		o.rows = append(o.rows, row)
		break
	}
	return true, nil
}

func inventoryProblem(code string, err error) *PolicyError {
	if errors.Is(err, ctestinput.ErrLimit) || errors.Is(err, errLimit) {
		code = "resource_limit"
	}
	return &PolicyError{code, err.Error()}
}

func (s Selection) evaluate(req Request, report *ctestreport.Report, binding *Binding) Outcome {
	release := req.Preset == "release"
	required := s.Native
	roles := processRoles[:]
	if release {
		required = s.Release
		roles = roles[:1]
	}
	var processes observations
	missing, p := s.mandatory(report, required, ".", &processes)
	if p != nil {
		if p.Code == "resource_limit" {
			return limited(req.Report, p.Message)
		}
		return problem(3, "input_access", p.Code, p.Message, req.Report)
	}
	// Only run the joint check if every required process produced a row.
	// Joint failures follow all per-name omissions, even unrelated ones.
	if len(processes.rows) == len(roles) {
		count := 0
		for _, c := range report.Cases() {
			if name, _ := c.Attribute("name"); strings.HasPrefix(name, "guest_process") {
				count++
			}
		}
		if count != len(roles) || !coherent(processes.rows, release) {
			for _, role := range roles {
				missing = append(missing, role.name)
			}
		}
	}
	reject := func(detail string) Outcome {
		return Outcome{Status: 1, Note: incomplete(report), Detail: rejectionPrefix + detail}
	}
	for _, channel := range []string{"system-out", "system-err"} {
		if _, p := s.streams(report, channel); p != nil {
			if p.Code == "missing_name" {
				return problem(1, "policy", p.Code, p.Message, req.Report)
			}
			return reject(p.Message)
		}
	}
	if len(missing) > 0 {
		return Outcome{Status: 1, Note: incomplete(report), Detail: missingMessage(missing)}
	}

	if binding != nil && binding.InventorySHA == "" {
		return reject("missing original configured CTest inventory")
	}
	data, err := ctestinput.Read(req.Inventory, maxConfiguredBytes)
	if err != nil {
		if errors.Is(err, ctestinput.ErrLimit) {
			return limited(req.Inventory, err.Error())
		}
		return reject(FileError(err))
	}
	buildDir := ""
	if binding != nil {
		if fmt.Sprintf("%x", sha256.Sum256(data)) != binding.InventorySHA {
			return reject("changed preflight inventory")
		}
		buildDir = binding.BuildDir
	}
	commands, err := s.ValidateConfigured(data, req.Preset, buildDir)
	if err != nil {
		if errors.Is(err, errLimit) {
			return limited(req.Inventory, err.Error())
		}
		return reject(err.Error())
	}
	expected := required
	if !release {
		expected = slices.Concat(required, extraNative)
	}
	if !complete(report, expected) {
		return reject("incomplete configured CTest suite")
	}
	for i, r := range processes.rows {
		name := roles[i].name
		if r.Command != commands[name] || r.Preset != req.Preset || r.Run != req.RunID {
			return reject(name + ": wrong process producer, command or interval")
		}
	}
	var fixture string
	for _, c := range report.Cases() {
		if name, _ := c.Attribute("name"); name == "fixtures" {
			fixture, _ = c.Attribute("time")
			break
		}
	}
	return Outcome{Note: summary(processes.rows, fixture), IncompleteNote: incomplete(report)}
}

func complete(report *ctestreport.Report, expected []string) bool {
	if report.Len() != len(expected) {
		return false
	}
	pending := make(map[string]bool, len(expected))
	for _, name := range expected {
		pending[name] = true
	}
	for _, c := range report.Cases() {
		name, _ := c.Attribute("name")
		if !pending[name] || ExecutionProblem(c) != "" {
			return false
		}
		delete(pending, name)
	}
	return len(pending) == 0
}

func incomplete(report *ctestreport.Report) string {
	var b strings.Builder
	b.WriteString("- Native CTest incomplete. Recorded times may include forced cleanup. ")
	sep := ""
	for _, c := range report.Cases() {
		name, _ := c.Attribute("name")
		if name != "fixtures" && name != processRoles[0].name && name != processRoles[1].name {
			continue
		}
		value, ok := c.Attribute("time")
		if !ok {
			value = "?"
		}
		b.WriteString(sep)
		b.WriteString(name)
		b.WriteByte(' ')
		b.WriteString(value)
		b.WriteByte('s')
		sep = ", "
	}
	return b.String()
}

// FileError formats OS failures at the Python CLI boundary. Keep the path
// spelling supplied by the caller, independent of the filesystem lookup.
func FileError(err error) string {
	var path *os.PathError
	var errno syscall.Errno
	if !errors.As(err, &path) || !errors.As(err, &errno) {
		return err.Error()
	}
	msg := errno.Error()
	name := strings.NewReplacer("\\", "\\\\", "\n", "\\n", "\r", "\\r", "\t", "\\t").Replace(path.Path)
	quote := "'"
	if strings.Contains(name, "'") && !strings.Contains(name, "\"") {
		quote = "\""
	}
	name = strings.ReplaceAll(name, quote, "\\"+quote)
	return fmt.Sprintf("[Errno %d] %s%s: %s%s%s", int(errno), strings.ToUpper(msg[:1]), msg[1:], quote, name, quote)
}
