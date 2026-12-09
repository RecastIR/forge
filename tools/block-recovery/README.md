# REC.1 / REC.1a structural recovery experiment

This opt-in Go command tests bounded Windows x64 code-recovery representations.
It does not link into Forge, emit LLVM IR, execute guest bytes or change CPU
qualification. The [research report](../../docs/research/block-oriented-code-recovery.md)
owns the architectural recommendations; the
[experiment ledger](../../docs/research/block-recovery/README.md) owns recorded
outcomes and their limitations.

Use the existing `tools` module, **Go 1.27.4**, and its standard library. Fresh
reference capture uses **Linux amd64** and **GNU objdump (GNU Binutils for Debian)
2.44**. Historical verification reads retained disassembly and recorded Git
objects; it does not need to execute objdump. No dependency download is needed.

For the checked-in capture, first import the original producer Git objects using
the [offline bundle instructions](../../docs/research/block-recovery/README.md#4-reproducing-the-pilot).
The published review commit and the recorded experiment producers may have
different histories. Missing producer objects are incomplete evidence, not a
successful historical verification.

The current fixture/build/capture contract is v2. The v1 reader remains explicit:
historical `-verify` of the original capture succeeds, while current
`-reproduce` rejects its superseded producer inputs. Use
`docs/research/block-recovery/evidence/linux-amd64-v2` for the current capture.
The new producer commit is retained directly in the published branch history.

From the repository root:

```sh
export GOTOOLCHAIN=local
export GOPROXY=off
export GOSUMDB=off
go -C tools test ./block-recovery -count=1
go -C tools vet ./block-recovery
```

Capture only after committing the producer, controlled expectations and selected
PE input. Choose fresh output paths; existing directories are rejected.

```sh
go -C tools/block-recovery run . -root ../.. \
  -prepare-build build/tmp/rec1-producer
build/tmp/rec1-producer/rec1-pilot -root . \
  -build-manifest build/tmp/rec1-producer/build.json \
  -objdump /usr/bin/objdump -out build/tmp/rec1-capture
go -C tools/block-recovery run . -root ../.. \
  -verify build/tmp/rec1-capture
go -C tools/block-recovery run . -root ../.. \
  -reproduce build/tmp/rec1-capture
```

`-verify` checks historical source/fixture identities, the original PE-to-fragment
binding, complete expected case coverage, report invariants and retained
independent disassembly. `-reproduce` additionally checks current source
applicability and reruns the current structural engine against the retained
reports. It does not rerun the independent disassembler; use a fresh capture for
that. Neither operation attests to historical tool execution against a maliciously
forged receipt or supplies guest semantic qualification.

`-development` permits an uncommitted temporary producer for development; retained
historical verification refuses its captures. Required missing objects, malformed
records and unsupported profiles fail explicitly. The versioned reader must be
preserved when future experiments change their producer or capture contracts.

The decoder recognizes only the explicitly enumerated forms in `decode.go`, in
one immutable fragment of at most 1 MiB under `x86_64/long64`. Unknown forms have
no invented instruction length. New roots rerun the graph; stable instruction
identities demonstrate identity behavior, not incremental work reuse. The actual
production rejection is reproduced separately by the
[specimen producer](../../docs/research/block-recovery/specimen.md).

REC.1a permits externally supplied candidate inventories for reached indirect
instructions. Each candidate retains independent provenance and a destination
classification; the unresolved indirect edge remains present. Inventory
completeness is always `unestablished`, including when an exhaustive assertion is
supplied. The input bounds are 64 inventories, 256 candidate records, 1,024
provenance records and 1,024 UTF-8 bytes per provenance field. Each evidence ID
names one source/target assertion within the input. Repeated evidence for that
assertion is canonicalized without losing independent origins. This is supplied
recovery knowledge, not target discovery, completeness proof or execution policy.
The [REC.1a record](../../docs/research/block-recovery/rec1a.md) describes the
independent scenarios and negative verification controls.
