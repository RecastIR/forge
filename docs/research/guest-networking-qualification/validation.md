# NET.1 validation record

## Audited baseline and scope

The production audit is `20b0d8d984ec8a35e253c034d59194d252bf93bb`.
All changes are research fixtures, validators, documentation and temporary
capture wiring. Production APIs, runtime owners and public ABI are unchanged.
Native producer revisions, receipts and final publication are recorded separately.

## Qualification status

Native Windows x64 and Darwin ARM64 release/ASan+UBSan captures are being
collected. Until their registered receipts pass the authoritative ledger gate,
they are **not qualified**. Local Linux execution is portability evidence only.
The source audit, native APIs, logical model and production Forge regression
gate remain four distinct forms of evidence.

## Initial local checks

- Go model/validator tests and `go vet` passed with Go 1.26.5, Linux x86_64.
- The model self-check rejects 17 semantic corruptions and accepts its unchanged
  trace. Native and receipt corruption-control results are recorded with the
  retained validation output after capture.
- `make format-check` could not select a full LLVM 23 installation in this
  environment. The repository's supported runtime-only quality entry point and
  separately installed clang-format 23.1.5 are used to check the same owned
  source inventory; the isolated specimen is checked explicitly.
- Full local `make lint` needs the provisioned LLVM/preset compilation database;
  its unavailable status must not be relabeled as a pass.

## Review

An independent architecture/source review checked the proposed profile,
upstream contracts, existing resource/output path and authority boundaries.
Corrections preserve already queued WSAAsyncSelect message ownership, distinguish
kernel transport activity from Forge-owned borrower drain, bound first TCP
shutdown to SD_SEND, defer connected UDP, state the documented concurrent-close
restriction and avoid prohibiting legitimate MEM-authorized synchronous access.
No source audit or native execution was inferred from those review conclusions.

## Final hosted gate

Pending the dedicated research PR and exact final-head Forge CI. Missing,
failed, canceled or skipped hosted jobs cannot satisfy acceptance. Existing
unrelated failures remain identified separately; no gate is disabled here.
