# Production observation validation (REC.1a F2)

The production specimen evidence has one independently specified observation
contract, [expected-observations.json](expected-observations.json), and one
acceptance function, `validateProductionObservations` in
[observations.go](observations.go). Both a fresh native capture and a separate
historical revalidation call that function. The contract describes the four
existing specimen variants; it is not generated from their captured result JSON.

The original qualified native capture remains unchanged in
[evidence-linux-qualified](evidence-linux-qualified). Its producer is
`d82e9b4ee58310348c8a45172f9d40174c8fc782`, and its production source baseline is
`9860bc2bac5a7536ffa863abd8b00b4685ccf24b`. The unchanged
[recover.cpp](recover.cpp) collected those observations. REC.1a adds validation
of that historical execution, with its own producer identity and evidence event.
It does not reexecute the native probe or qualify the production sources after
current-main integration.

## Independent expected observations

The contract pins eight source identities: the original integration test,
fixture generator, caller assembly, CFG implementation, leaf recovery,
function recovery, diagnostic definitions, and the historical native observer.
The first seven are read from the baseline's Git objects; the observer is read
from the original producer's object. Their SHA-256 identities are part of the
contract and are verified before a retained event is accepted.

The four frozen PE images are independently checked against their full image
hashes and against their executable `.probe` mapping: image base `0x140000000`,
RVA `0x4000`, file offset `0xa00`, and the selected nine bytes. The caller starts
at `0x1001`. Decoding the two `E8` displacement fields directly from the PE checks
the call-target order independently of the captured diagnostic.

| Specimen | Call targets at `0x1007`, `0x100c` | `.probe` bytes | Required outcome |
| --- | --- | --- | --- |
| `disjoint-forward.exe` | `0x4000`, `0x4004` | `eb06ccccc3ccccccc3` | Recovered, counts below |
| `disjoint-reverse.exe` | `0x4004`, `0x4000` | `eb06ccccc3ccccccc3` | Recovered, same counts |
| `shared-forward.exe` | `0x4000`, `0x4004` | `eb06cccceb02ccccc3` | Exact shared-tail overlap rejection |
| `shared-reverse.exe` | `0x4004`, `0x4000` | `eb06cccceb02ccccc3` | Exact shared-tail overlap rejection |

### Disjoint counts

The expected counts follow from the frozen caller assembly and fragment, and
from what the original observer counts. They are not values copied from the
successful observation and then accepted solely because a receipt repeats them.

| Recovered function | Instructions | Blocks | Intraprocedural successor edges |
| --- | --- | --- | --- |
| Caller `0x1001`: `SUB`, `MOV`, two `CALL`s, `ADD`, `RET` | 6 | 1 | 0 |
| Leaf `0x4000`: `JMP 0x4008`, `RET` | 2 | 2 | 1 |
| Leaf `0x4004`: `RET` | 1 | 1 | 0 |
| Total: **3 functions** | **9** | **4** | **1** |

The caller's direct calls are ordinary instructions for this CFG successor
count. The one edge is the jump from the first leaf's entry block to its return
block. Thus `intraprocedural_edges=1` is a required observation for both controls.

### Shared-tail rejection and field provenance

Both shared variants must report `LIFT_UNSUPPORTED_CONTROL_FLOW` while recovering
leaf `0x4004`, with the nested rejected instruction `RET64 [c3]` at `0x4008` and
overlap owner `0x4000`. Reversing the two calls changes their source sites, but the
baseline's ordered leaf recovery still attempts the leaf at `0x4004` after the
leaf at `0x4000`.

| Fact | Forward | Reverse | Legacy observation carrying it |
| --- | --- | --- | --- |
| Caller | `0x1001` | `0x1001` | `entry_rva`, checked against frozen caller/CALL bytes |
| Rejected leaf | `0x4004` | `0x4004` | `branch_target` and exact nested message |
| Source call site | `0x100c` | `0x1007` | Outer `instruction_rva` |
| Source opcode | `CALL64pcrel32` | `CALL64pcrel32` | Outer `opcode` |
| Source bytes | `e8f32f0000` | `e8f82f0000` | Outer `bytes` and frozen PE |
| Rejected instruction | `0x4008`, `RET64`, `c3`, size 1 | Same | Exact nested message; bytes/extent also checked in PE |
| Overlap owner | `0x4000` | `0x4000` | Exact nested message |
| Owner source call site | `0x1007` | `0x100c` | Exact nested message and frozen call order |
| Category/stage | `unsupported` / `lifting` | Same | Pinned `diagnostics.def` mapping for the exact observed code |

The legacy wrapper exposes the outer CALL in `instruction_rva`, `opcode`, and
`bytes`. It has no separate structured `category`, `stage`, `caller_rva`, or
`call_site_rva` fields for these failures. The verification event records those
four absences and labels the derivations above explicitly. If a supplied row
contains any of those optional fields, it must agree with the independent
contract. Present-but-null fields are rejected.

The nested diagnostic string is compared exactly with a message assembled from
the contract's separate instruction, leaf, owner, and source-site facts. This is
an isolated check of the pinned historical observer format. It is not a new
production dependency on parsing diagnostic prose. The `unsupported` category
does not mean the RET instruction was unsupported: its byte and opcode are
required, and the diagnostic must identify the decoded-range ownership conflict.

## What acceptance rejects

The shared validator requires exactly four distinct expected specimen identities.
Each result must have the expected status, entry, probe mapping, original test
name, and a present nonnegative integer timing. Successful rows require all four
exact counts; rejected rows require the exact outer diagnostic fields and nested
message. Unexpected keys and mixed success/failure payloads are rejected.

JSON parsing rejects duplicate keys, noncanonical case aliases, missing required
observation values, null required values, extra JSON values, and inappropriate
numeric types. Retained command records require an explicit exit status and
duration; a missing exit cannot silently become zero. Every recorded command
must have exited successfully, and `repository-head` must contain the expected
`git rev-parse HEAD` invocation and agree with the claimed original producer.

Retained verification additionally compares raw stdout/stderr with the copies in
the original receipt; verifies the original source inventory against its producer
and production baseline Git objects; verifies retained output identities; checks
all four PE images against the independent contract; and checks that the recorded
recovery invocation names the recorded linked probe. The original executable is
not retained. Its recorded digest is preserved without claiming a fresh binary
comparison or execution.

[observations_test.go](observations_test.go) includes negative controls for every
required observation field, every disjoint count, shared diagnostics and source
sites, nested RET/owner facts, inventories, duplicate keys, and contradictory
payloads. Additional controls change both raw output and its receipt copy to
agree on a wrong count, replace a PE byte and rehash the receipt entry, omit a
historical source, omit command fields, contradict the recorded repository head,
and alter fresh-validation/build metadata. These temporary test artifacts are
never written into the retained capture.

## Replay

Run from the repository root with Go `1.27.4`, using an explicit Go executable
path if it is not on `PATH`. There is no module download or native compiler step.
The original baseline and producer Git objects must be available; the unchanged
historical [producer bundle](../producer.bundle) retains the original objects;
the [research README](../README.md) gives its verification and import commands.

```sh
GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off go test \
  docs/research/block-recovery/specimens/reproduce.go \
  docs/research/block-recovery/specimens/observations.go \
  docs/research/block-recovery/specimens/verify_observations.go \
  docs/research/block-recovery/specimens/observations_test.go -count=1

GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off go vet \
  docs/research/block-recovery/specimens/reproduce.go \
  docs/research/block-recovery/specimens/observations.go \
  docs/research/block-recovery/specimens/verify_observations.go \
  docs/research/block-recovery/specimens/observations_test.go
```

For a separate retained verification event, the three Go source files and
`expected-observations.json` must equal their committed Git objects. Select an
output path that does not already exist; the verifier creates it with exclusive
creation and never rewrites the original receipt:

```sh
GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off go run \
  docs/research/block-recovery/specimens/reproduce.go \
  docs/research/block-recovery/specimens/observations.go \
  docs/research/block-recovery/specimens/verify_observations.go \
  -root . \
  -verify-observations docs/research/block-recovery/specimens/evidence-linux-qualified \
  -verification-out build/tmp/rec1-production-observations-verification.json
```

This entry point first builds a small Go validator under `build/tmp`, with its
actual committed revision and aggregate source digest embedded in the executable.
The child checks those embedded values against its source identities, exact build
arguments/environment, Go tool digest, and executing binary digest. The event
contains the new validator build record, unchanged capture input identities,
validated observations, and the original producer/baseline. Its
`production_executed` and `native_probe_rebuilt` values are explicitly `false`.
The recorded source set includes the expected-contract JSON as well as every
compiled Go source file.

The fresh native capture entry point remains available in `reproduce.go` and
uses the same validator. It records the validator sources and contract digest in
new receipts. Its existing baseline guard still rejects production sources that
differ from `9860bc2bac5a7536ffa863abd8b00b4685ccf24b`; the integrated current-main
tree does not qualify for that old build recipe. REC.1a therefore uses the
retained-validation path above and makes no current-main native execution claim.

## Recorded validation event

The accepted [REC.1a event](rec1a-observation-verification.json) was produced by
the actual prepared validator from commit
`5ad89c63714025b054042e09585ee26e2800fd91`. Its SHA-256 is
`eb7264bc646b0479fed77f3977f91a0275237eb084e1929f0cc05981a637e66b`.
It passes all four contracts, verifies 79 historical source identities and binds
nine retained capture inputs. The original native receipt is unchanged.
The [correction record](../rec1a.md#recorded-rec1a-qualification) and
[command record](../checks/rec1a-verification.json) distinguish this new
validation from the original native execution and retain the actual build and
verification outcomes.
