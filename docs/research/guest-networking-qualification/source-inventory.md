# NET.1a Go source and capture-driver contract

The strengthened contract is `net1a-explicit-go-v1`. Its one compilation
inventory is [go-inputs.json](go-inputs.json). The selected toolchain is Go
1.26.5; the module retains its Go 1.23 language declaration and standard-library
dependencies only. This is a bounded contract for this research package, not a
general build-input provenance mechanism.

## Reproduced admission gap

At reviewed revision `51441f27fefc1b92aca82694b93d811118979075`, the capture driver
recorded four paths: `tool/go.mod`, `tool/qualify.go`, `tool/model.go`, and
`tool/native_semantics.go`. Both `go run .` and the later `go build .` selected
the package's eligible Go files independently of that list.

The [isolated reproduction](development/net1a-source-gap/reproduction.json)
added a benign ordinary Go file. Its initializer appended only its executable
path to an explicitly selected temporary marker file. It neither performed
networking nor changed the model. The actual markers show execution by both
the capture driver and its separately built model executable.

| Case | Recorded producer | Actual original admission |
| --- | --- | --- |
| Additional uncommitted eligible source | `51441f27fefc1b92aca82694b93d811118979075` | Capture reported `passed`; the additional source participated in both executables and was absent from `sources`. |
| Same addition committed in the isolated checkout | `e6aa9aae581bed81f57bf222cf138220c3e157b8` | Capture again reported `passed` and omitted the additional eligible file from `sources`. |

These are **development reproductions of capture admission**, not authoritative
registered evidence. Their actual commands, outputs, model receipts, benign
source, executable markers and isolated producer bundle are retained under
[development/net1a-source-gap](development/net1a-source-gap/README.md). No
original receipt or producer was modified.

## Selected mechanism

Explicit file compilation is used for the capture driver and model. The
launcher and verifier additionally reject unexpected eligible files in the
committed and working package trees. The second check makes a silent change in
the package's potential inventory visible even though named-file compilation
would exclude the extra source.

Continuing `go build .` with a qualified package inventory could also close the
gap, but would retain more implicit package selection behavior. The current
six-source, standard-library-only tool has a small concrete inventory, so named
files make the actual compilation command directly reviewable.

| Role | Admitted inputs and independent record |
| --- | --- |
| Bootstrap | The canonical invocation names only `bootstrap/launch.go`. It reads the manifest, checks the exact producer and source trees, and builds the driver before executing it. |
| Capture driver | A separate `driver-build` command names the manifest's six Go files. Its raw command, environment, exit/timeout, stdout/stderr, toolchain version and executable digest enter `driver_build`. The running driver verifies its own executable bytes and build metadata against that record. |
| Model executable | The receipt's separate `build` command compiles the same admitted source inventory into its model executable. This command and its resulting binary digest remain distinct from the driver build record. Deterministic binaries may have equal hashes; unequal hashes are not required merely because the roles differ. |
| Historical validator | It selects the registered original or strengthened producer contract explicitly and reads source identities from that exact committed producer. It does not substitute the current working tree for historical inputs. |

The strengthened receipt uses schema 2, `producer_contract`,
`go_source_inventory`, and `driver_build`. The source inventory records its
schema, exact producer, GOOS/GOARCH, all compiled Go-file hashes, and separate
hashes for `go.mod`, the manifest and launcher. The audited producer registry
binds those values. Unknown contract versions and attempts to promote schema-1
receipts into this scope are rejected.

## Canonical authoritative invocation

From the repository root, using Go 1.26.5 on the admitted Linux x86-64 host:

```sh
NET1A_PRODUCER=$(git rev-parse HEAD)
env GOOS=linux GOARCH=amd64 CGO_ENABLED=0 \
  GOENV=off GOTOOLCHAIN=local GOWORK=off GOFLAGS= GO111MODULE=on GOROOT= \
  GOPROXY=off GOSUMDB=off GOEXPERIMENT= GOCACHEPROG= \
  GOAMD64=v1 GOARM64=v8.0 \
  go run docs/research/guest-networking-qualification/bootstrap/launch.go \
    --producer "$NET1A_PRODUCER" \
    --output /absolute/fresh/model-capture \
    --build-dir /absolute/separate/fresh/driver-build
```

Both output directories must be new. The driver build and its manifest live
outside the requested capture output because capture admission creates that
output itself. The launcher retains `driver-build.json` before driver execution
and `driver-execution.json` afterward. The driver receives the manifest through
`capture --profile model-go --output ... --driver-build ...`; the root capture
path checks its workspace and source association before admitting evidence.

Darwin ARM64 and Windows x64 target identities are explicitly understood by the
source selector. A future authoritative capture on either uses its matching
GOOS/GOARCH in the same contract; this does not assert that an additional native
or model capture has been performed. The new required model capture is separate
from the preserved native networking receipts.

The launcher itself must be invoked by the reviewed executor using the named
file and environment above. Invoking `go run .` in `tool/` is useful for ordinary
development commands but is **not** the authoritative capture-driver invocation.
A running driver recording its own source hashes cannot replace the external
launcher build record.

## Bounded build and selection policy

Both explicit builds use:

```text
go build -trimpath -buildvcs=false -mod=readonly -o BINARY SORTED_NAMED_GO_FILES
```

The build environment fixes GOOS/GOARCH, disables cgo, clears GOROOT, GOFLAGS and
GOEXPERIMENT, disables GOWORK and persistent GOENV settings, and selects the
local toolchain. GOPROXY and GOSUMDB are off; GOCACHEPROG is empty. The existing
exact module contains no requirements, replacements or toolchain overrides.
An eligible source's imports must resolve inside the Go standard library;
`C` and `embed` are excluded. No dependency is downloaded to qualify source
selection.

Source admission requires the installed Go **1.26.5** executable on PATH for
both capture and validation. Once per inspected inventory, the launcher and
driver independently run `go env -json GOROOT GOVERSION` with the same bounded
Go environment and a ten-second timeout. They require the exact version and a
clean absolute local SDK root. Standard-library lookup then uses an explicit
`go/build.Context` with that root, no GOPATH, and no vendor or module fallback.
The source selectors do not depend on a GOROOT embedded in their executables.
The local root is resolved anew during historical validation; an old producer's
absolute installation path need not exist on the verifier's machine. This is
a prerequisite on the locally selected toolchain, not proof of the original
compiler's or standard library's integrity.

The first strengthened launcher attempt at
`9b12d6a164404687d0150ed7fbbcfacb30792610` exposed this distinction. Its explicit
driver build succeeded, but the actual `-trimpath` executable rejected the
standard-library import `bytes` during source admission. Go 1.26.5 deliberately
omits the embedded runtime GOROOT for a trimpath build, so the previous
`build.Default.Import` call had no SDK root. The failed attempt, raw receipt,
and separate driver records are preserved under
[development/net1a-driver-attempt-9b12d6a](development/net1a-driver-attempt-9b12d6a/README.md).
It remains an unsupported incomplete source-admission failure outside the
registered qualification count. It is not a successful strengthened capture,
and its original environment and receipt have not been rewritten.

Selection uses fixed Go release tags through `go1.26`, no user build tags,
and the admitted baseline architecture feature tag (`amd64.v1` or
`arm64.v8.0`). `goexperiment.*` and `boringcrypto` build constraints are outside
this contract and rejected. The release-tag selection therefore does not change
merely because a later verifier was compiled with another Go release. The
ordinary sources remain subject to Go's GOOS/GOARCH filename and build-
constraint rules; changing those rules so the eligible inventory differs is
rejected before compilation. Source syntax requiring a newer parser is not
implicitly admitted.

The checks reject cgo, assembly and object side inputs, dependency sums, and
eligible source directives for generation, embedding or linkname. Generated
or embedded data is not silently inferred from a file hash. A future consumer
requiring those mechanisms needs an explicit revised contract. Test-only Go
files and ordinary files excluded by the selected build conditions may be
present without entering the admitted compilation inventory.
Manifest filenames beginning with `-` are rejected before constructing argv;
a source-shaped name must not become a Go command option such as a linker flag.

Inputs are checked before driver compilation and checked again afterward. The
capture path similarly checks the selected source inventory around its work.
This detects ordinary edits during the bounded capture. The contract assumes a
controlled checkout and reviewed executor; it does not claim resistance to a
hostile actor replacing files and restoring them between observations. The Go
distribution and host executable machinery remain trusted inputs. Hashes and
build metadata do not cryptographically authenticate the compiler, standard
library, launcher process or absence of every external toolchain interference.

## Historical compatibility

Committed package-tree inspection covers original producers
`f4cfc249ea77f25c4431c8571d36a0ea489fad23`,
`1bb869aef76ee64ef7f4260243d65ec5bba1a964`, and
`4c8fdb42c71f4bb07a7f857620c34bd5ce498108`, plus reviewed head
`51441f27fefc1b92aca82694b93d811118979075`. Each contains precisely
`qualify.go`, `model.go`, and `native_semantics.go` as ordinary eligible Go
sources under the recorded Linux x86-64, Windows x64 and Darwin ARM64 targets.
Their remaining Go file is test-only. Their ordinary sources have no build,
embed or generation directives, and their existing module is standard-library
only. Exact historical hashes remain in the original producer contracts.

`validateHistoricalGoInventory` checks that narrower committed-tree fact while
preserving the original package-build commands, source fields and receipt
bytes. It also prevents a new schema-1 producer with an additional committed
eligible file from inheriting the old manually enumerated scope. It cannot
reconstruct uncommitted files that might have existed in a past workspace, or
supply the missing independent build record for a historical capture driver.
The new strengthened-model gate cannot be satisfied by those original records.

## Focused controls

`goSourceControls` uses a disposable real Git tree and retains each result and
its intended rejection reason in the normal qualification report. It does not
register its synthetic build-association records as executed captures.

| Control | Intended layer |
| --- | --- |
| NET1a-N19 | Reject additional uncommitted eligible source during working-inventory admission. |
| NET1a-N20 | Reject additional committed eligible source absent from the manifest. |
| NET1a-N21 | Independently reject a changed build constraint and a target change that selects an otherwise excluded file. |
| NET1a-N22 | Reject disconnected capture-driver and model source identities. |
| NET1a-N23 | Reject an unknown strengthened producer contract. |
| NET1a-N24 | Reject promotion of a schema-1 receipt into the strengthened qualification scope. |
| Positive controls | Admit a test-only file, an ordinary target-excluded file, and the original historical contract representation. |

Focused tests additionally challenge module replacements and requirements,
nonstandard imports, cgo, embed/generation/linkname directives, native side
inputs, manifest ambiguity, fixed release tags, clean absolute driver paths,
and exact explicit-file build commands. An integration regression builds the
actual six-source driver with `-trimpath`, verifies its build metadata, removes
GOROOT from the child's environment, and invokes its real `self-check` command.
It failed at standard-library admission before the SDK-root correction and
passes afterward, including the independent source corruption controls. A
separate test rejects a nonstandard import supplied through an ambient GOROOT
or GOPATH while still admitting the qualified SDK's `bytes` package. These
tests are development verification; they do not create or register a capture.
Historical inspection is exercised
against all four named revisions and all three recorded target identities.

None of these source controls executes networking, expands native qualification,
or substitutes for the model's causal and ownership predicates.
