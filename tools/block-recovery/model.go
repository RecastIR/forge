// The block-recovery command is an isolated REC.1 structural experiment.
// It never admits instructions to the production compiler or executes guest code.
package main

const decoderVersion = "rec1-bounded-x86_64-v1"

// Input borrows one caller-owned, immutable executable fragment for Recover's
// synchronous duration. ImageID identifies the supplying image; Bytes is not a
// second executable-memory map. The pilot supports one bounded fragment only.
type Input struct {
	ImageID          string  `json:"image_id"`
	Architecture     string  `json:"architecture"`
	Mode             string  `json:"mode"`
	BaseRVA          uint64  `json:"base_rva"`
	Bytes            []byte  `json:"bytes"`
	Entries          []Entry `json:"entries"`
	AnnotationDigest string  `json:"annotation_digest"`
}

// Entry records discovery evidence, not authorization to translate or execute.
// Decoded edges carry the source instruction RVA and its evidence identifier.
type Entry struct {
	RVA    uint64 `json:"rva"`
	Kind   string `json:"kind"`
	Source string `json:"source"`
}

type Instruction struct {
	ID             string  `json:"id"`
	RVA            uint64  `json:"rva"`
	Size           uint64  `json:"size"`
	BytesHex       string  `json:"bytes_hex"`
	Mnemonic       string  `json:"mnemonic"`
	Flow           string  `json:"flow"`
	Provenance     []Entry `json:"provenance"`
	SemanticStatus string  `json:"semantic_status"`
}

// A block's identity is derived from its current instruction sequence and
// boundaries. Adding an entry can split a block without renaming instructions.
type Block struct {
	ID                     string   `json:"id"`
	StartRVA               uint64   `json:"start_rva"`
	EndRVA                 uint64   `json:"end_rva"`
	InstructionRVAs        []uint64 `json:"instruction_rvas"`
	LocalValidity          string   `json:"local_validity"`
	TranslationEligibility string   `json:"translation_eligibility"`
}

type Edge struct {
	SourceRVA    uint64  `json:"source_rva"`
	Kind         string  `json:"kind"`
	TargetRVA    *uint64 `json:"target_rva"`
	TargetStatus string  `json:"target_status"`
}

type Conflict struct {
	FirstRVA  uint64 `json:"first_rva"`
	SecondRVA uint64 `json:"second_rva"`
	StartRVA  uint64 `json:"start_rva"`
	EndRVA    uint64 `json:"end_rva"`
	Reason    string `json:"reason"`
}

type DecodeFailure struct {
	RVA        uint64  `json:"rva"`
	Reason     string  `json:"reason"`
	Provenance []Entry `json:"provenance"`
}

type UnclaimedRange struct {
	StartRVA uint64 `json:"start_rva"`
	EndRVA   uint64 `json:"end_rva"`
}

type Report struct {
	DecoderVersion         string           `json:"decoder_version"`
	SourceKey              string           `json:"source_key"`
	RecoveryKey            string           `json:"recovery_key"`
	FragmentSHA256         string           `json:"fragment_sha256"`
	Entries                []Entry          `json:"entries"`
	Instructions           []Instruction    `json:"instructions"`
	Blocks                 []Block          `json:"blocks"`
	Edges                  []Edge           `json:"edges"`
	Conflicts              []Conflict       `json:"conflicts"`
	Failures               []DecodeFailure  `json:"failures"`
	Unclaimed              []UnclaimedRange `json:"unclaimed"`
	LocalValidity          string           `json:"local_validity"`
	Coverage               string           `json:"coverage"`
	CPUQualification       string           `json:"cpu_qualification"`
	TranslationEligibility string           `json:"translation_eligibility"`
	ExecutionEligibility   string           `json:"execution_eligibility"`
	DecodeAttempts         int              `json:"decode_attempts"`
	RepeatedRequests       int              `json:"repeated_requests"`
	UnresolvedDestinations int              `json:"unresolved_destinations"`
}
