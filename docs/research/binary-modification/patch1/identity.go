package main

import (
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
)

const ContractVersion = "PATCH.1/model-v1"
const IdentityVersion = "PATCH.1/identity-v1"
const ModelProfile = "synthetic-pe32plus-amd64-mov32-v1"
const ModelGuest = "windows-amd64-pe32plus"

// The binary identity encoding has no maps or JSON dependency: unsigned values
// are eight-byte big endian, byte strings carry their eight-byte length, and
// optional addresses carry a one-byte 0/1 tag. Field order is the order below.
type identityEncoder struct{ bytes []byte }

func (e *identityEncoder) number(value uint64) {
	e.bytes = binary.BigEndian.AppendUint64(e.bytes, value)
}

func (e *identityEncoder) blob(value []byte) {
	e.number(uint64(len(value)))
	e.bytes = append(e.bytes, value...)
}

func (e *identityEncoder) text(value string) { e.blob([]byte(value)) }

func (e *identityEncoder) boolean(value bool) {
	if value {
		e.bytes = append(e.bytes, 1)
	} else {
		e.bytes = append(e.bytes, 0)
	}
}

func (e *identityEncoder) optional(value *uint64) {
	e.boolean(value != nil)
	if value != nil {
		e.number(*value)
	}
}

func newIdentity(domain string, payload []byte) string {
	var e identityEncoder
	e.text(IdentityVersion)
	e.text(domain)
	e.blob(payload)
	value := sha256.Sum256(e.bytes)
	return hex.EncodeToString(value[:])
}

type ContentIdentity struct {
	SHA256 string `json:"sha256"`
	Length uint64 `json:"length"`
}

func contentIdentity(value []byte) ContentIdentity {
	digest := sha256.Sum256(value)
	return ContentIdentity{SHA256: hex.EncodeToString(digest[:]), Length: uint64(len(value))}
}

type ImageIdentity struct {
	ID             string          `json:"id"`
	Content        ContentIdentity `json:"content"`
	Module         string          `json:"module"`
	Format         string          `json:"format"`
	Machine        uint64          `json:"machine"`
	Guest          string          `json:"guest"`
	Interpretation string          `json:"interpretation_contract"`
}

func imageIdentity(value []byte) ImageIdentity {
	return imageIdentityFromContent(contentIdentity(value))
}

func imageIdentityFromContent(content ContentIdentity) ImageIdentity {
	image := ImageIdentity{
		Content: content, Module: "main-executable", Format: "PE32+",
		Machine: 0x8664, Guest: ModelGuest, Interpretation: ModelProfile,
	}
	var e identityEncoder
	e.text(image.Content.SHA256)
	e.number(image.Content.Length)
	e.text(image.Module)
	e.text(image.Format)
	e.number(image.Machine)
	e.text(image.Guest)
	e.text(image.Interpretation)
	image.ID = newIdentity("image-interpretation", e.bytes)
	return image
}

func encodeLimits(e *identityEncoder, limits ResourceLimits) {
	e.number(limits.ImageBytes)
	e.number(limits.Operations)
	e.number(limits.TargetBytes)
	e.number(limits.TotalTargetBytes)
	e.number(limits.PlanBytes)
	e.number(limits.DiagnosticBytes)
}

func operationIdentity(op ResolvedOperation) string {
	var e identityEncoder
	e.text(ContractVersion)
	e.text(ModelProfile)
	e.text(ModelGuest)
	e.text(op.Input.ID)
	e.text(op.Kind)
	e.text(op.Locator.Domain)
	e.optional(op.Locator.FileOffset)
	e.optional(op.Locator.RVA)
	e.text(op.Region)
	e.number(op.Offset)
	e.number(op.RVA)
	e.blob(op.Expected)
	e.blob(op.Replacement)
	e.number(uint64(len(op.Prerequisites)))
	for _, prerequisite := range op.Prerequisites {
		e.number(prerequisite)
	}
	return newIdentity("operation", e.bytes)
}

func planEncoding(plan *ResolvedPlan) []byte {
	var e identityEncoder
	e.text(ContractVersion)
	e.text(ModelProfile)
	e.text(ModelGuest)
	e.text(plan.original.ID)
	encodeLimits(&e, plan.limits)
	e.number(uint64(len(plan.selection)))
	for _, selected := range plan.selection {
		e.boolean(selected.Optional)
		e.boolean(selected.Selected)
	}
	e.number(uint64(len(plan.operations)))
	for _, operation := range plan.operations {
		e.number(operation.InventoryIndex)
		e.text(operation.ID)
	}
	return e.bytes
}

func stageIdentity(stage StageReceipt) string {
	var e identityEncoder
	e.text(ContractVersion)
	e.text(stage.Input.ID)
	e.text(stage.OperationID)
	e.number(stage.Order)
	e.number(stage.InventoryIndex)
	e.text(stage.Output.ID)
	e.text(stage.Validation)
	return newIdentity("stage", e.bytes)
}

func receiptIdentity(receipt TransformationReceipt) string {
	var e identityEncoder
	e.text(receipt.Contract)
	e.text(receipt.Profile)
	e.text(receipt.Guest)
	e.text(receipt.Original.ID)
	e.text(receipt.PlanID)
	e.number(uint64(len(receipt.Selection)))
	for _, selected := range receipt.Selection {
		e.boolean(selected.Optional)
		e.boolean(selected.Selected)
	}
	e.number(uint64(len(receipt.Stages)))
	for _, stage := range receipt.Stages {
		e.text(stage.ID)
	}
	e.text(receipt.Final.ID)
	e.text(receipt.Outcome)
	return newIdentity("receipt", e.bytes)
}
