package main

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"os"
	"reflect"
	"testing"
)

// The only historical-source instrumentation appends len(value) at entry to
// contentIdentity. The original hash implementation and callers are unchanged.
var legacyContentHashExtents []uint64

func TestHistoricalF2OversizedRejectionHashesInput(t *testing.T) {
	request, err := DefaultRequest(SyntheticImage())
	if err != nil { t.Fatal(err) }
	input := make([]byte, int(request.Limits.ImageBytes)+1)
	legacyContentHashExtents = nil
	plan, observed, err := ResolvePlan(input, request)
	if FailureCode(err) != "resource-limit-image" || plan != nil || observed.SuccessReceipt {
		t.Fatal("historical rejection precondition changed")
	}
	if !reflect.DeepEqual(legacyContentHashExtents, []uint64{0, uint64(len(input))}) {
		t.Fatalf("historical failure path hash calls changed: %v", legacyContentHashExtents)
	}
	digest := sha256.Sum256(input)
	if observed.OriginalAfter.SHA256 != hex.EncodeToString(digest[:]) || observed.OriginalAfter.Length != uint64(len(input)) {
		t.Fatal("failure observation did not retain the complete rejected-input digest")
	}
	record := map[string]any{
		"schema": "PATCH.1a/reproduction-f2-v1",
		"source_revision": "9a3a1a770b0b8c5a5fa6fd0235464c1737d0fc67",
		"case": "F2.legacy-v1-oversized-rejection",
		"applicable_limits": request.Limits,
		"observed_input_bytes": len(input),
		"failure": FailureCode(err),
		"content_hash_extents": legacyContentHashExtents,
		"content_hash_operations": len(legacyContentHashExtents),
		"content_hash_bytes": len(input),
		"original_after": observed.OriginalAfter,
		"candidate_observation": observed.Candidate,
		"successful_receipt": observed.SuccessReceipt,
		"derived_published": false,
		"weakness_reproduced": true,
		"scope": "Historical Go model with entry-only content-hash length instrumentation; no native execution.",
	}
	raw, err := json.MarshalIndent(record, "", "  ")
	if err != nil { t.Fatal(err) }
	if err := os.WriteFile("../reproduction.json", append(raw, '\n'), 0o600); err != nil { t.Fatal(err) }
}
