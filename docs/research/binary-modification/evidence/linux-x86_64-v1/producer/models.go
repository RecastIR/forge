package main

import (
	"bytes"
	"encoding/binary"
	"encoding/hex"
)

type CoherenceObservation struct {
	Case             string  `json:"case"`
	Policy           string  `json:"policy"`
	OriginalCode     string  `json:"original_code"`
	RequestedCode    string  `json:"requested_code"`
	PublishedCode    string  `json:"published_code"`
	CompiledIdentity string  `json:"compiled_guest_code_sha256"`
	CompiledReturn   uint32  `json:"compiled_return"`
	GuestReturn      uint32  `json:"requested_guest_return"`
	Dispatch         string  `json:"dispatch"`
	ObservedReturn   *uint32 `json:"observed_return"`
	DataBefore       byte    `json:"data_before"`
	DataAfter        byte    `json:"data_after"`
}

func coherenceExperiments(original []byte) []CoherenceObservation {
	code := original[textOffset : textOffset+6]
	changed := bytes.Clone(code)
	changed[1] = 42
	rows := make([]CoherenceObservation, 0, 5)
	for _, name := range []string{"unchanged", "data-write", "code-write-denied", "stale-compiled-model", "invalidated-dispatch"} {
		policy, requested, data := "immutable-admitted-code", code, byte(1)
		switch name {
		case "data-write":
			data = 2
		case "code-write-denied":
			requested = changed
		case "stale-compiled-model":
			policy, requested = "deliberately-unchecked-negative-model", changed
		case "invalidated-dispatch":
			policy, requested = "version-check-only-model-no-recompilation", changed
		}
		rows = append(rows, applyCodePolicy(name, policy, code, requested, data, digest(code)))
	}
	return rows
}

// The policy observes bytes and identities, not the experiment's case name.
// "Compiled" is an immutable captured constant, not real emitted native code.
func applyCodePolicy(name, policy string, original, requested []byte, data byte, compiledIdentity string) CoherenceObservation {
	if len(original) != 6 || len(requested) != 6 || original[0] != 0xb8 || original[5] != 0xc3 || requested[0] != 0xb8 || requested[5] != 0xc3 {
		return CoherenceObservation{Case: name, Policy: policy, Dispatch: "rejected-invalid-model-input"}
	}
	compiled := binary.LittleEndian.Uint32(original[1:])
	row := CoherenceObservation{Case: name, Policy: policy, OriginalCode: hex.EncodeToString(original), RequestedCode: hex.EncodeToString(requested), PublishedCode: hex.EncodeToString(original), CompiledIdentity: compiledIdentity, CompiledReturn: compiled, GuestReturn: binary.LittleEndian.Uint32(requested[1:]), Dispatch: "rejected-unknown-policy", DataBefore: 1, DataAfter: 1}
	if policy == "immutable-admitted-code" && !bytes.Equal(original, requested) {
		row.Dispatch = "rejected-write-before-publication"
		return row
	}
	if policy != "immutable-admitted-code" && policy != "version-check-only-model-no-recompilation" && policy != "deliberately-unchecked-negative-model" {
		return row
	}
	row.PublishedCode, row.DataAfter = hex.EncodeToString(requested), data
	if policy != "deliberately-unchecked-negative-model" && digest(requested) != compiledIdentity {
		row.Dispatch = "rejected-stale-version"
		return row
	}
	row.ObservedReturn, row.Dispatch = &compiled, "admitted"
	if digest(requested) != compiledIdentity {
		row.Dispatch = "stale-dispatch-demonstration"
	}
	return row
}

type Transformation struct {
	ID           string   `json:"id"`
	Requires     []string `json:"requires"`
	TargetOffset int      `json:"target_offset"`
	TargetBytes  string   `json:"target_bytes"`
	WriteOffset  int      `json:"write_offset"`
	Before       string   `json:"before"`
	After        string   `json:"after"`
	Effect       string   `json:"declared_effect"`
}

type StageObservation struct {
	ID           string `json:"id"`
	InputSHA     string `json:"input_sha256"`
	CandidateSHA string `json:"candidate_sha256"`
	Outcome      string `json:"outcome"`
}

type CompositionObservation struct {
	Case            string             `json:"case"`
	Original        string             `json:"original_hex"`
	Transformations []Transformation   `json:"transformations"`
	Stages          []StageObservation `json:"stages"`
	Published       string             `json:"published_hex"`
	Outcome         string             `json:"outcome"`
	Invalidates     []string           `json:"model_invalidation"`
}

// A transaction has no filesystem side effects. The only public result is
// either the complete candidate or the immutable original. Production parsing,
// recovery, publication and BUILD dependency closure do not participate.
func compose(name string, original []byte, patches []Transformation) CompositionObservation {
	result := CompositionObservation{Case: name, Original: hex.EncodeToString(original), Transformations: patches, Stages: []StageObservation{}, Published: hex.EncodeToString(original), Outcome: "rejected", Invalidates: []string{}}
	candidate := bytes.Clone(original)
	completed := map[string]bool{}
	claimed := map[int]bool{}
	effects := map[string]bool{}
	for _, patch := range patches {
		stage := StageObservation{ID: patch.ID, InputSHA: digest(candidate), Outcome: "prepared"}
		fail := func(reason string) CompositionObservation {
			stage.Outcome = reason
			result.Stages = append(result.Stages, stage)
			return result
		}
		if completed[patch.ID] {
			return fail("rejected-duplicate-identity")
		}
		for _, prerequisite := range patch.Requires {
			if !completed[prerequisite] {
				return fail("rejected-missing-prerequisite")
			}
		}
		target, targetError := hex.DecodeString(patch.TargetBytes)
		before, beforeError := hex.DecodeString(patch.Before)
		after, afterError := hex.DecodeString(patch.After)
		if targetError != nil || beforeError != nil || afterError != nil || len(before) == 0 || len(before) != len(after) || len(target) == 0 || patch.TargetOffset < 0 || patch.TargetOffset > len(candidate)-len(target) || patch.WriteOffset < 0 || patch.WriteOffset > len(candidate)-len(before) {
			return fail("rejected-input")
		}
		for offset := patch.WriteOffset; offset < patch.WriteOffset+len(before); offset++ {
			if claimed[offset] {
				return fail("rejected-overlap")
			}
		}
		if !bytes.Equal(candidate[patch.TargetOffset:patch.TargetOffset+len(target)], target) {
			return fail("rejected-invalidated-target")
		}
		if !bytes.Equal(candidate[patch.WriteOffset:patch.WriteOffset+len(before)], before) {
			return fail("rejected-original-bytes")
		}
		copy(candidate[patch.WriteOffset:], after)
		for offset := patch.WriteOffset; offset < patch.WriteOffset+len(before); offset++ {
			claimed[offset] = true
		}
		completed[patch.ID], effects[patch.Effect] = true, true
		stage.CandidateSHA = digest(candidate)
		result.Stages = append(result.Stages, stage)
	}
	result.Published, result.Outcome = hex.EncodeToString(candidate), "committed-model"
	if effects["code"] || effects["control-flow"] || effects["guest-data"] {
		result.Invalidates = []string{"derived-image", "loader", "recovery", "control-flow-proofs", "instruction-obligations", "memory-proofs", "all-compilation-units", "native-objects", "link", "modified-qualification"}
	} else if effects["external-application-asset"] {
		result.Invalidates = []string{"application-scenario-qualification"}
	}
	return result
}

func compositionExperiments(original []byte) []CompositionObservation {
	code := Transformation{ID: "constant-fix", Requires: []string{}, TargetOffset: textOffset, TargetBytes: "b828000000c3", WriteOffset: textOffset + 1, Before: "28", After: "2a", Effect: "code"}
	data := Transformation{ID: "data-fix", Requires: []string{}, TargetOffset: dataOffset, TargetBytes: "01", WriteOffset: dataOffset, Before: "01", After: "02", Effect: "guest-data"}
	overlap := code
	overlap.ID, overlap.Before, overlap.After, overlap.TargetBytes = "second-constant", "2a", "2b", "b82a000000c3"
	prerequisite := data
	prerequisite.Requires = []string{"absent-patch"}
	invalidated := Transformation{ID: "continuation-edit", Requires: []string{"constant-fix"}, TargetOffset: textOffset, TargetBytes: "b828000000c3", WriteOffset: textOffset + 5, Before: "c3", After: "90", Effect: "control-flow"}
	branch := Transformation{ID: "branch-target", Requires: []string{}, TargetOffset: textOffset + 0x10, TargetBytes: "eb04", WriteOffset: textOffset + 0x11, Before: "04", After: "02", Effect: "control-flow"}
	asset := Transformation{ID: "asset-option", Requires: []string{}, TargetOffset: 0, TargetBytes: "01", WriteOffset: 0, Before: "01", After: "02", Effect: "external-application-asset"}
	return []CompositionObservation{
		compose("independent", original, []Transformation{code, data}),
		compose("overlap", original, []Transformation{code, overlap}),
		compose("missing-prerequisite", original, []Transformation{prerequisite}),
		compose("invalidated-target", original, []Transformation{code, invalidated}),
		compose("control-flow-change", original, []Transformation{branch}),
		compose("application-asset", []byte{1, 10}, []Transformation{asset}),
	}
}
