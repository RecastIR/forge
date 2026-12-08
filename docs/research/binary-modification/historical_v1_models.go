// Historical v1 replay semantics, frozen from producer b6b73f563a9b8921a256526b09217b259a3f64ba.
// This file deliberately does not call the current producer model helpers.
// The shared observation structs retain the original research-v1 wire schema.
// A future experiment profile must select a new replay version explicitly.

package main

import (
	"bytes"
	"encoding/binary"
	"encoding/hex"
)

func historicalV1CoherenceExperiments(original []byte) []CoherenceObservation {
	code := original[historicalV1TextOffset : historicalV1TextOffset+6]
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
		rows = append(rows, historicalV1ApplyCodePolicy(name, policy, code, requested, data, digest(code)))
	}
	return rows
}

// The policy observes bytes and identities, not the experiment's case name.
// "Compiled" is an immutable captured constant, not real emitted native code.
func historicalV1ApplyCodePolicy(name, policy string, original, requested []byte, data byte, compiledIdentity string) CoherenceObservation {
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

// A transaction has no filesystem side effects. The only public result is
// either the complete candidate or the immutable original. Production parsing,
// recovery, publication and BUILD dependency closure do not participate.
func historicalV1Compose(name string, original []byte, patches []Transformation) CompositionObservation {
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

func historicalV1CompositionExperiments(original []byte) []CompositionObservation {
	code := Transformation{ID: "constant-fix", Requires: []string{}, TargetOffset: historicalV1TextOffset, TargetBytes: "b828000000c3", WriteOffset: historicalV1TextOffset + 1, Before: "28", After: "2a", Effect: "code"}
	data := Transformation{ID: "data-fix", Requires: []string{}, TargetOffset: historicalV1DataOffset, TargetBytes: "01", WriteOffset: historicalV1DataOffset, Before: "01", After: "02", Effect: "guest-data"}
	overlap := code
	overlap.ID, overlap.Before, overlap.After, overlap.TargetBytes = "second-constant", "2a", "2b", "b82a000000c3"
	prerequisite := data
	prerequisite.Requires = []string{"absent-patch"}
	invalidated := Transformation{ID: "continuation-edit", Requires: []string{"constant-fix"}, TargetOffset: historicalV1TextOffset, TargetBytes: "b828000000c3", WriteOffset: historicalV1TextOffset + 5, Before: "c3", After: "90", Effect: "control-flow"}
	branch := Transformation{ID: "branch-target", Requires: []string{}, TargetOffset: historicalV1TextOffset + 0x10, TargetBytes: "eb04", WriteOffset: historicalV1TextOffset + 0x11, Before: "04", After: "02", Effect: "control-flow"}
	asset := Transformation{ID: "asset-option", Requires: []string{}, TargetOffset: 0, TargetBytes: "01", WriteOffset: 0, Before: "01", After: "02", Effect: "external-application-asset"}
	return []CompositionObservation{
		historicalV1Compose("independent", original, []Transformation{code, data}),
		historicalV1Compose("overlap", original, []Transformation{code, overlap}),
		historicalV1Compose("missing-prerequisite", original, []Transformation{prerequisite}),
		historicalV1Compose("invalidated-target", original, []Transformation{code, invalidated}),
		historicalV1Compose("control-flow-change", original, []Transformation{branch}),
		historicalV1Compose("application-asset", []byte{1, 10}, []Transformation{asset}),
	}
}
