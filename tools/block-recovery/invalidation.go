package main

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"sort"
)

func digestBytes(value []byte) string {
	hash := sha256.Sum256(value)
	return hex.EncodeToString(hash[:])
}

// identity uses JSON tuples rather than delimiter concatenation, so arbitrary
// image and provenance strings cannot alias different structured identities.
func identity(parts ...any) string {
	encoded, err := json.Marshal(parts)
	if err != nil {
		panic(err) // Only concrete JSON-compatible values are used below.
	}
	return digestBytes(encoded)
}

func canonicalEntries(entries []Entry) []Entry {
	result := append([]Entry(nil), entries...)
	sort.Slice(result, func(i, j int) bool {
		if result[i].RVA != result[j].RVA {
			return result[i].RVA < result[j].RVA
		}
		if result[i].Kind != result[j].Kind {
			return result[i].Kind < result[j].Kind
		}
		return result[i].Source < result[j].Source
	})
	unique := result[:0]
	for _, entry := range result {
		if len(unique) == 0 || unique[len(unique)-1] != entry {
			unique = append(unique, entry)
		}
	}
	return unique
}

func inputKeys(input Input) (source, recovery, fragment string) {
	fragment = digestBytes(input.Bytes)
	source = identity("rec1-source-v1", input.ImageID, input.Architecture,
		input.Mode, input.BaseRVA, len(input.Bytes), fragment, decoderVersion)
	recovery = identity("rec1-recovery-v1", source, input.AnnotationDigest,
		canonicalEntries(input.Entries))
	if len(input.IndirectEvidence) > 0 {
		recovery = identity("rec1-recovery-v2", source, input.AnnotationDigest,
			canonicalEntries(input.Entries), canonicalIndirectEvidence(input.IndirectEvidence))
	}
	return
}

// EvidenceApplicable compares both source and discovery context. Stable
// instruction IDs after a new entry never make old incoming-edge or effect
// proofs reusable: the recovery key changes. This function checks applicability
// of this structural result, not CPU or EXEC qualification.
func EvidenceApplicable(previous Report, input Input) bool {
	if err := validateInput(input); err != nil {
		return false
	}
	source, recovery, _ := inputKeys(input)
	return previous.DecoderVersion == decoderVersion &&
		previous.SourceKey == source && previous.RecoveryKey == recovery
}
