package main

import (
	"encoding/hex"
	"encoding/json"
	"math"
	"reflect"
	"testing"
)

func engineInput(t *testing.T, bytes string, offsets ...uint64) Input {
	t.Helper()
	raw, err := hex.DecodeString(bytes)
	if err != nil {
		t.Fatal(err)
	}
	input := Input{ImageID: "original-test-image", Architecture: "x86_64", Mode: "long64", BaseRVA: 0x1000, Bytes: raw}
	for _, offset := range offsets {
		input.Entries = append(input.Entries, Entry{0x1000 + offset, "fixture-entry", "hand-authored test layout"})
	}
	return input
}

func engineRecover(t *testing.T, input Input) Report {
	t.Helper()
	report, err := Recover(input)
	if err != nil {
		t.Fatal(err)
	}
	if report.CPUQualification != "not-established" || report.ExecutionEligibility != "not-established" {
		t.Fatal("structural recovery must never certify instruction semantics or execution")
	}
	return report
}

func TestSharedTailHasOneInstructionAndBothIncomingProvenances(t *testing.T) {
	// The two short jumps encode +6 and +2 from next-PC 2 and 6. Both
	// select offset 8. Padding is not a discovery seed.
	input := engineInput(t, "eb06cccceb02ccccc3", 0, 4)
	report := engineRecover(t, input)
	if len(report.Instructions) != 3 || len(report.Blocks) != 3 || len(report.Edges) != 3 || report.DecodeAttempts != 3 {
		t.Fatalf("shared tail must decode once: %+v", report)
	}
	tail := report.Instructions[2]
	if tail.RVA != 0x1008 || len(tail.Provenance) != 2 || report.RepeatedRequests != 1 {
		t.Fatalf("shared target lost identity or evidence: %+v", tail)
	}
	if report.Coverage != "closed-static" || len(report.Conflicts) != 0 || len(report.Unclaimed) != 2 {
		t.Fatalf("incorrect static closure or padding recovery: %+v", report)
	}
}

func TestAdditionalEntrySplitsBlockAndInvalidatesOnlyRecoveryContext(t *testing.T) {
	input := engineInput(t, "9090c3", 0)
	before := engineRecover(t, input)
	input.Entries = append(input.Entries, Entry{0x1001, "annotation", "new independently evidenced entry"})
	after := engineRecover(t, input)
	if len(before.Blocks) != 1 || len(after.Blocks) != 2 || before.Blocks[0].ID == after.Blocks[0].ID {
		t.Fatalf("entry growth must replace the old block segmentation: %v %v", before.Blocks, after.Blocks)
	}
	for index, instruction := range before.Instructions {
		if instruction.ID != after.Instructions[index].ID {
			t.Fatal("block splitting renamed an unchanged instruction")
		}
	}
	if before.SourceKey != after.SourceKey || before.RecoveryKey == after.RecoveryKey || EvidenceApplicable(before, input) {
		t.Fatal("stable instruction identities must not authorize stale incoming-edge proofs")
	}
}

func TestOverlappingInterpretationsRemainVisibleAndBlocked(t *testing.T) {
	// MOV consumes [0,5); the independently seeded stream at 1 decodes four
	// NOPs before the common RET at 5. Neither stream wins by queue order.
	report := engineRecover(t, engineInput(t, "b890909090c3", 0, 1))
	if len(report.Instructions) != 6 || len(report.Conflicts) != 4 || report.LocalValidity != "ambiguous" || report.TranslationEligibility != "blocked-ambiguous" {
		t.Fatalf("overlap was discarded or accepted: %+v", report)
	}
	for index, conflict := range report.Conflicts {
		if conflict.FirstRVA != 0x1000 || conflict.SecondRVA != uint64(0x1001+index) || conflict.EndRVA-conflict.StartRVA != 1 {
			t.Fatalf("incorrect overlap extent: %+v", conflict)
		}
	}
}

func TestIndirectDestinationDoesNotBecomeRecoveryClosure(t *testing.T) {
	report := engineRecover(t, engineInput(t, "7402ffe0c3", 0))
	if len(report.Edges) != 4 || report.LocalValidity != "valid" || report.Coverage != "open" || report.UnresolvedDestinations != 1 || report.TranslationEligibility != "blocked-unresolved-control-flow" {
		t.Fatalf("indirect obligation lost: %+v", report)
	}
	if report.Edges[2].Kind != "indirect-jump" || report.Edges[2].TargetRVA != nil || report.Edges[2].TargetStatus != "unresolved" {
		t.Fatal("an indirect target was invented")
	}
}

func TestUnsupportedInstructionPreservesFollowingStructure(t *testing.T) {
	report := engineRecover(t, engineInput(t, "900fa2c3", 0))
	if len(report.Instructions) != 3 || report.Instructions[1].SemanticStatus != "unsupported-in-pilot" || report.LocalValidity != "valid" || report.Coverage != "closed-static" || report.TranslationEligibility != "blocked-unsupported-instruction" {
		t.Fatalf("unsupported semantics were conflated with decoding: %+v", report)
	}
}

func TestUnknownAndTruncatedFormsHaveNoInventedInstructionExtent(t *testing.T) {
	for _, bytes := range []string{"9001c3", "90e9ff", "900f"} {
		t.Run(bytes, func(t *testing.T) {
			report := engineRecover(t, engineInput(t, bytes, 0))
			if len(report.Instructions) != 1 || len(report.Failures) != 1 || report.Failures[0].RVA != 0x1001 || report.LocalValidity != "partial" || report.Coverage != "open" || report.TranslationEligibility != "blocked-incomplete" {
				t.Fatalf("unknown form became a successful or fabricated instruction: %+v", report)
			}
			if len(report.Failures[0].Provenance) != 1 || report.Edges[0].TargetStatus != "decode-unavailable" {
				t.Fatal("failure lost its decoded source edge")
			}
		})
	}
}

func TestDirectOutsideAndFallOffEdgesRemainExplicit(t *testing.T) {
	for _, bytes := range []string{"e9fb0f0000", "90"} {
		report := engineRecover(t, engineInput(t, bytes, 0))
		if len(report.Edges) != 1 || report.Edges[0].TargetStatus != "outside-region" || report.Coverage != "open" || report.TranslationEligibility != "blocked-unresolved-control-flow" {
			t.Fatalf("outside target silently accepted: %+v", report)
		}
	}
}

func TestCallsPreserveUnprovenContinuationAndCallee(t *testing.T) {
	// CALL at 0 selects offset 6; RET at 5 is only a candidate continuation.
	report := engineRecover(t, engineInput(t, "e801000000c3c3", 0))
	if len(report.Instructions) != 3 || len(report.Edges) != 4 || report.Coverage != "open" || report.UnresolvedDestinations != 1 {
		t.Fatalf("call recovery lost an obligation: %+v", report)
	}
	if report.Edges[0].Kind != "direct-call" || *report.Edges[0].TargetRVA != 0x1006 || report.Edges[1].Kind != "return-continuation" || *report.Edges[1].TargetRVA != 0x1005 || report.Edges[1].TargetStatus != "return-unproven" {
		t.Fatal("decode of the candidate continuation was treated as proof of a return")
	}
}

func TestIndirectCallRetainsBothUnknownTargetAndCandidateContinuation(t *testing.T) {
	report := engineRecover(t, engineInput(t, "ffd0c3", 0))
	if len(report.Edges) != 3 || report.UnresolvedDestinations != 2 || report.Coverage != "open" {
		t.Fatalf("indirect call obligations were collapsed: %+v", report)
	}
}

func TestUnclaimedBytesAreNotScannedOrAssertedToBeData(t *testing.T) {
	report := engineRecover(t, engineInput(t, "eb04deadbeefc3", 0))
	if len(report.Instructions) != 2 || len(report.Failures) != 0 || !reflect.DeepEqual(report.Unclaimed, []UnclaimedRange{{0x1002, 0x1006}}) {
		t.Fatalf("unclaimed bytes were decoded or lost: %+v", report)
	}
}

func TestReturnAndTerminalInstructionsRetainExecutionObligations(t *testing.T) {
	for _, item := range []struct{ bytes, kind, status string }{
		{"c3", "return", "continuation-required"},
		{"0f0b", "exception", "exception-mechanism-required"},
		{"cc", "exception", "exception-mechanism-required"},
	} {
		report := engineRecover(t, engineInput(t, item.bytes, 0))
		if len(report.Edges) != 1 || report.Edges[0].Kind != item.kind || report.Edges[0].TargetStatus != item.status || report.Edges[0].TargetRVA != nil || report.Coverage != "closed-static" || report.TranslationEligibility != "not-established" {
			t.Fatalf("terminal obligation incorrectly qualified: %+v", report)
		}
	}
}

func TestBackwardLoopDecodesOnceWithoutAssumingTermination(t *testing.T) {
	report := engineRecover(t, engineInput(t, "ebfe", 0))
	if len(report.Instructions) != 1 || report.DecodeAttempts != 1 || report.RepeatedRequests != 1 || *report.Edges[0].TargetRVA != 0x1000 || report.Coverage != "closed-static" {
		t.Fatalf("loop traversal did not converge structurally: %+v", report)
	}
}

func TestConditionalEdgeMultiplicityIsNotCollapsed(t *testing.T) {
	// Both encoded alternatives select the same RET, but each conditional edge
	// remains independently observable for future PHI/effect obligations.
	report := engineRecover(t, engineInput(t, "7400c3", 0))
	if len(report.Edges) != 3 || report.Edges[0].Kind == report.Edges[1].Kind ||
		*report.Edges[0].TargetRVA != 0x1002 || *report.Edges[1].TargetRVA != 0x1002 ||
		len(report.Instructions[1].Provenance) != 2 || report.DecodeAttempts != 2 {
		t.Fatalf("coincident branch edges were collapsed: %+v", report)
	}
}

func TestEvidenceInvalidationIncludesContentContextAndDiscovery(t *testing.T) {
	base := engineInput(t, "b801000000c3", 0)
	report := engineRecover(t, base)
	changes := map[string]func(*Input){
		"bytes":      func(input *Input) { input.Bytes = []byte{0xb8, 2, 0, 0, 0, 0xc3} },
		"image":      func(input *Input) { input.ImageID = "another-image" },
		"mode":       func(input *Input) { input.Mode = "compat32" },
		"arch":       func(input *Input) { input.Architecture = "arm64" },
		"address":    func(input *Input) { input.BaseRVA++ },
		"annotation": func(input *Input) { input.AnnotationDigest = "new-reviewed-annotations" },
		"entry": func(input *Input) {
			input.Entries = append(append([]Entry(nil), input.Entries...), Entry{0x1005, "annotation", "independent second entry"})
		},
	}
	if !EvidenceApplicable(report, base) {
		t.Fatal("unchanged evidence rejected")
	}
	for name, change := range changes {
		t.Run(name, func(t *testing.T) {
			modified := base
			change(&modified)
			if EvidenceApplicable(report, modified) {
				t.Fatal("changed source or knowledge reused stale evidence")
			}
		})
	}
}

func TestEntryOrderAndRepeatedIdenticalSeedsDoNotChangeResults(t *testing.T) {
	input := engineInput(t, "eb06cccceb02ccccc3", 0, 4)
	before := engineRecover(t, input)
	input.Entries = []Entry{input.Entries[1], input.Entries[0], input.Entries[1]}
	after := engineRecover(t, input)
	left, _ := json.Marshal(before)
	right, _ := json.Marshal(after)
	if string(left) != string(right) || !EvidenceApplicable(before, input) {
		t.Fatal("entry ordering or duplicate metadata changed structural identity")
	}
}

func TestRejectMissingProvenanceAndInvalidInputDomain(t *testing.T) {
	base := engineInput(t, "c3", 0)
	changes := []func(*Input){
		func(input *Input) { input.ImageID = "" },
		func(input *Input) { input.ImageID = string([]byte{0xff}) },
		func(input *Input) { input.Entries = nil },
		func(input *Input) { input.Entries = []Entry{{RVA: 0x1000}} },
		func(input *Input) { input.Mode = "unknown" },
		func(input *Input) { input.Bytes = nil },
		func(input *Input) { input.BaseRVA = math.MaxUint64 },
	}
	for index, change := range changes {
		input := base
		change(&input)
		if _, err := Recover(input); err == nil {
			t.Fatalf("invalid input %d accepted", index)
		}
	}
}

func TestOutOfRegionEntryAndRepeatedFailureRetainProvenance(t *testing.T) {
	input := engineInput(t, "01", 0)
	input.Entries = append(input.Entries, Entry{0x1000, "annotation", "second source"}, Entry{0x2000, "annotation", "outside source"})
	report := engineRecover(t, input)
	if len(report.Failures) != 2 || len(report.Failures[0].Provenance) != 2 || len(report.Failures[1].Provenance) != 1 || report.TranslationEligibility != "blocked-incomplete" {
		t.Fatalf("failed discovery lost evidence: %+v", report)
	}
}

func TestRelativeTargetArithmeticCannotWrapIntoFragment(t *testing.T) {
	for _, item := range []struct {
		next uint64
		disp int64
	}{{0, -1}, {math.MaxUint64, 1}} {
		if _, err := relativeTarget(item.next, item.disp); err == nil {
			t.Fatal("relative target arithmetic wrapped")
		}
	}
	if target, err := relativeTarget(1<<63, math.MinInt64); err != nil || *target != 0 {
		t.Fatal("minimum displacement arithmetic is not exact")
	}
	input := engineInput(t, "ebfc", 0)
	input.BaseRVA, input.Entries[0].RVA = 0, 0
	report := engineRecover(t, input)
	if len(report.Instructions) != 0 || len(report.Failures) != 1 || report.TranslationEligibility != "blocked-incomplete" {
		t.Fatal("underflowing branch was given a valid destination")
	}
}
