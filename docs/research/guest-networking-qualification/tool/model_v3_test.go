package main

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"
	"testing"
	"time"
)

func TestModelV3CausalControls(t *testing.T) {
	raw, err := json.Marshal(produceModelV3())
	if err != nil {
		t.Fatal(err)
	}
	if count, err := validateModelV3(raw); err != nil || count != 15 {
		t.Fatalf("model v3: count=%d error=%v", count, err)
	}
	controls, err := modelV3Controls()
	if err != nil {
		t.Fatal(err)
	}
	negative, positive := 0, 0
	for _, control := range controls {
		switch control.Result {
		case "rejected":
			negative++
		case "accepted":
			positive++
		default:
			t.Fatalf("unexpected control outcome: %+v", control)
		}
	}
	if negative != 19 || positive != 5 {
		t.Fatalf("control inventory: negative=%d positive=%d", negative, positive)
	}
	t.Logf("15 executed schedules; %d negative and %d positive causal controls", negative, positive)
}

func TestModelV3GuardNecessityPreconditions(t *testing.T) {
	m := produceModelV3()
	socket := v3FindTransition(&m, "NET-M03", "deliver-ready", "", "EA")
	s := &socket.Before
	a, b := v3ResourceAt(s, "NET-M03/resource/A"), v3ResourceAt(s, "NET-M03/resource/B")
	original, replacement := v3OwnerAt(s, a.Owner), v3OwnerAt(s, b.Owner)
	oldEvent := v3EventAt(s, "NET-M03/event/EA")
	oldReg := v3RegistrationAt(s, oldEvent.Registration)
	newReg := v3ActiveRegistration(s, b.ID)
	if !s.ProcessOpen || socket.Admitted || v3LiveBinding(s, b.ID) == nil || newReg == nil || !newReg.NativeHeld ||
		!original.Live || !replacement.Live || original.FD == replacement.FD || !oldEvent.Detached || oldReg.NativeHeld ||
		oldReg.Generation != newReg.Generation || oldEvent.Binding == newReg.Binding || oldEvent.Resource == b.ID {
		t.Fatal("M03 does not isolate the socket-incarnation guard against an otherwise live replacement")
	}
	if oldEvent.Slot != v3LiveBinding(s, b.ID).Slot {
		t.Fatal("M03 did not reuse the guest socket slot")
	}

	registration := v3FindTransition(&m, "NET-M15", "deliver-ready", "", "EA")
	s = &registration.Before
	oldEvent = v3EventAt(s, "NET-M15/event/EA")
	oldReg = v3RegistrationAt(s, oldEvent.Registration)
	newReg = v3ActiveRegistration(s, oldEvent.Resource)
	liveBinding := v3LiveBinding(s, oldEvent.Resource)
	if !s.ProcessOpen || registration.Admitted || liveBinding == nil || oldEvent.Binding != liveBinding.ID ||
		oldEvent.Owner != v3ResourceAt(s, liveBinding.Resource).Owner || newReg == nil || !newReg.NativeHeld ||
		oldReg.Generation == newReg.Generation || oldReg.Resource != newReg.Resource || oldReg.Binding != newReg.Binding {
		t.Fatal("M15 does not isolate registration incarnation on the same live socket and binding")
	}

	for _, tc := range []struct {
		id      string
		allowed bool
	}{{"NET-M07", false}, {"NET-M09", true}} {
		e := v3FindTransition(&m, tc.id, "deliver-completion", "A", "NA")
		n := e.Before.Notifications[0]
		op := e.Before.Operations[0]
		if e.Before.ProcessOpen != tc.allowed || e.Admitted != tc.allowed || len(e.Before.Registrations) != 0 ||
			!n.TargetLive || n.Settlements != 0 || !op.Terminal || !op.PublicationDecided || op.Published != 4 || op.Bytes != 4 {
			t.Fatalf("%s: cutoff is not the sole differing completion admission condition", tc.id)
		}
	}
}

func TestModelV3SeparateBindingOwnerAndOperationLifetimes(t *testing.T) {
	m := produceModelV3()
	e := v3FindTransition(&m, "NET-M12", "publish-result", "A", "OA")
	s := &e.After
	op := s.Operations[0]
	a, b := v3ResourceAt(s, "NET-M12/resource/A"), v3ResourceAt(s, "NET-M12/resource/B")
	if !e.Admitted || op.Resource != a.ID || op.Owner != a.Owner || v3BindingAt(s, op.Binding).Live ||
		v3LiveBinding(s, b.ID).Slot != op.Slot || a.ReadProgress != 4 || a.Published != 4 || b.ReadProgress != 0 || b.Published != 0 ||
		v3MemoryAt(s, op.Operand).Written != 4 || v3MemoryAt(s, "NET-M12/memory/B").Written != 0 ||
		!v3OwnerAt(s, a.Owner).Live || !v3OwnerAt(s, b.Owner).Live {
		t.Fatal("M12 original completion/publication changed replacement identity or effects")
	}

	e = v3FindTransition(&m, "NET-M14", "acquire", "B", "")
	s = &e.After
	if s.Owners[0].Live || s.Owners[0].Closes != 1 || !s.Owners[1].Live || s.Owners[0].FD != s.Owners[1].FD ||
		s.Owners[0].ID == s.Owners[1].ID || s.Registrations[0].NativeHeld || s.Registrations[0].Drains != 1 ||
		!s.ReadyEvents[0].Detached || s.ReadyEvents[0].Settlements != 0 {
		t.Fatal("M14 did not release the original native owner before reusing its number")
	}
	for _, c := range m.Cases {
		last := c.Events[len(c.Events)-1].After
		for _, r := range last.Resources {
			if !r.AcceptedEffect || !r.Destroyed || r.Destructions != 1 {
				t.Fatalf("%s destroyed the accepted external effect or missed exact-once resource retirement", c.ID)
			}
		}
	}
}

func TestModelV3ExactTypedTrace(t *testing.T) {
	raw, _ := json.Marshal(produceModelV3())
	missing := bytes.Replace(raw, []byte(`"TargetLive":true,`), nil, 1)
	if bytes.Equal(missing, raw) {
		t.Fatal("test mutation did not find its typed field")
	}
	if _, err := validateModelV3(missing); err == nil {
		t.Fatal("missing typed field was silently defaulted")
	}
}

// This copies the exact reviewed source, alters only producer predicates in the
// copy, then executes the original independent validator. No receipt, historical
// source, or current producer is rewritten. The optional retained result is a
// development reproduction, never authoritative model qualification evidence.
func TestLegacyModelV2GuardRemovalReproduction(t *testing.T) {
	const revision = "51441f27fefc1b92aca82694b93d811118979075"
	const prefix = "docs/research/guest-networking-qualification/tool/"
	goBin := filepath.Join(runtime.GOROOT(), "bin", "go")
	if runtime.GOOS == "windows" {
		goBin += ".exe"
	}
	files := map[string][]byte{}
	hashes := map[string]string{}
	hash := func(raw []byte) string {
		sum := sha256.Sum256(raw)
		return hex.EncodeToString(sum[:])
	}
	for _, name := range []string{"go.mod", "model.go", "qualify.go", "native_semantics.go"} {
		command := exec.Command("git", "show", revision+":"+prefix+name)
		raw, err := command.Output()
		if err != nil {
			t.Fatalf("read exact legacy source %s: %v", name, err)
		}
		files[name], hashes[prefix+name] = raw, hash(raw)
	}
	const harness = `package main
import("encoding/json";"os";"testing")
func TestLegacyModelGapProbe(t *testing.T) {
 raw,err:=json.Marshal(produceModel());if err!=nil {t.Fatal(err)}
 count,err:=validateModel(raw);if err!=nil || count!=13 {t.Fatalf("legacy schedules=%d error=%v",count,err)}
 if err=os.WriteFile("trace.json",raw,0600);err!=nil {t.Fatal(err)}
 t.Logf("legacy independent validation accepted %d actual schedules",count)
}`
	type result struct {
		Name                  string            `json:"name"`
		SourceModelSHA256     string            `json:"source_model_sha256"`
		RemovedProducerGuards []string          `json:"removed_producer_guards"`
		Command               []string          `json:"command"`
		Environment           map[string]string `json:"environment_overrides"`
		TimeoutSeconds        int               `json:"timeout_seconds"`
		ExitCode              int               `json:"exit_code"`
		Stdout                string            `json:"stdout"`
		Stderr                string            `json:"stderr"`
		TraceSHA256           string            `json:"trace_sha256"`
		ValidatedSchedules    int               `json:"validated_schedules"`
	}
	report := struct {
		Schema         int               `json:"schema"`
		Scope          string            `json:"scope"`
		Revision       string            `json:"reviewed_revision"`
		SourceSHA256   map[string]string `json:"source_sha256"`
		Harness        string            `json:"harness_source"`
		HarnessSHA256  string            `json:"harness_sha256"`
		GoVersion      string            `json:"go_version"`
		GOOS           string            `json:"goos"`
		GOARCH         string            `json:"goarch"`
		BaselineTrace  string            `json:"baseline_actual_trace_json"`
		Results        []result          `json:"results"`
		Interpretation string            `json:"interpretation"`
	}{Schema: 1, Scope: "standalone-development-legacy-model-guard-removal", Revision: revision, SourceSHA256: hashes,
		Harness: harness, HarnessSHA256: hash([]byte(harness)), GoVersion: runtime.Version(), GOOS: runtime.GOOS, GOARCH: runtime.GOARCH,
		Interpretation: "These observed false passes establish the original schedule's narrower guard coverage; they do not rewrite or invalidate its original receipt identity and do not establish native behavior or concurrent correctness."}
	socket := " && s.EventBinding == s.CurrentBinding && s.EventOwner == s.CurrentOwner"
	registration := ` && s.EventRegistration == "registration:1"`
	cutoff := "e.Admission = s.ProcessOpen && s.RegistrationActive && s.NativeTerminal"
	for _, variant := range []struct {
		name    string
		remove  []string
		process bool
	}{
		{"baseline", nil, false},
		{"socket-guard-removed", []string{socket}, false},
		{"registration-guard-removed", []string{registration}, false},
		{"both-identity-guards-removed", []string{socket, registration}, false},
		{"notification-cutoff-guard-removed", nil, true},
	} {
		t.Run(variant.name, func(t *testing.T) {
			folder := t.TempDir()
			parts := strings.SplitN(string(files["model.go"]), "// Replay does not call", 2)
			if len(parts) != 2 {
				t.Fatal("legacy producer/validator boundary was not found")
			}
			for _, predicate := range variant.remove {
				if strings.Count(parts[0], predicate) != 1 {
					t.Fatalf("producer guard occurrence is not exactly one: %q", predicate)
				}
				parts[0] = strings.Replace(parts[0], predicate, "", 1)
			}
			removed := append([]string(nil), variant.remove...)
			if variant.process {
				if strings.Count(parts[0], cutoff) != 1 {
					t.Fatal("legacy completion cutoff guard occurrence is not exactly one")
				}
				parts[0] = strings.Replace(parts[0], cutoff, "e.Admission = s.RegistrationActive && s.NativeTerminal", 1)
				removed = append(removed, "notify ProcessOpen")
			}
			model := []byte(parts[0] + "// Replay does not call" + parts[1])
			for name, contents := range files {
				if name == "model.go" {
					contents = model
				}
				if err := os.WriteFile(filepath.Join(folder, name), contents, 0600); err != nil {
					t.Fatal(err)
				}
			}
			if err := os.WriteFile(filepath.Join(folder, "legacy_reproduction_test.go"), []byte(harness), 0600); err != nil {
				t.Fatal(err)
			}
			ctx, cancel := context.WithTimeout(context.Background(), 60*time.Second)
			defer cancel()
			argv := []string{goBin, "test", "-run", "^TestLegacyModelGapProbe$", "-count=1", "-v", "."}
			command := exec.CommandContext(ctx, argv[0], argv[1:]...)
			command.Dir = folder
			environment := map[string]string{"GOWORK": "off", "GOFLAGS": "", "CGO_ENABLED": "0", "GOTOOLCHAIN": "local"}
			command.Env = os.Environ()
			for key, value := range environment {
				command.Env = append(command.Env, key+"="+value)
			}
			var stdout, stderr bytes.Buffer
			command.Stdout, command.Stderr = &stdout, &stderr
			if err := command.Run(); err != nil {
				t.Fatalf("legacy reproduction execution: %v stdout=%s stderr=%s", err, stdout.String(), stderr.String())
			}
			raw, err := os.ReadFile(filepath.Join(folder, "trace.json"))
			if err != nil {
				t.Fatal(err)
			}
			if variant.name == "baseline" {
				report.BaselineTrace = string(raw)
			} else if report.BaselineTrace != string(raw) {
				t.Fatal("legacy removal changed the actual trace; expected reproduced dormant-guard coverage gap")
			}
			report.Results = append(report.Results, result{variant.name, hash(model), removed, argv, environment, 60, 0,
				stdout.String(), stderr.String(), hash(raw), 13})
			t.Logf("actual original validator accepted 13 schedules; trace sha256=%s", hash(raw))
		})
	}
	if len(report.Results) != 5 {
		t.Fatal("incomplete legacy reproduction inventory")
	}
	if output := os.Getenv("NET1A_MODEL_REPRO_OUTPUT"); output != "" {
		if !filepath.IsAbs(output) {
			t.Fatal("NET1A_MODEL_REPRO_OUTPUT must be absolute")
		}
		raw, err := json.MarshalIndent(report, "", "  ")
		if err != nil {
			t.Fatal(err)
		}
		if err = os.WriteFile(output, append(raw, '\n'), 0600); err != nil {
			t.Fatal(err)
		}
		t.Log(fmt.Sprintf("retained standalone reproduction at %s", output))
	}
}
