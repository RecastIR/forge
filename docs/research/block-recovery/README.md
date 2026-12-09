# REC.1 experimental evidence ledger

**Scope:** bounded structural recovery research. The
[architectural report](../block-oriented-code-recovery.md) recommends a hybrid
representation and records D1–D11, whose direction is accepted for REC.1a. These results establish neither new
production support nor semantic equivalence of translated execution.

**REC.1a:** [the qualification correction](rec1a.md) adds partially resolved
indirect inventories and one structured production-observation validator. The
original results below remain historical observations. The current pilot uses a
v2 contract; its fresh capture and the separate production revalidation event
must not be attributed to the original producers. D1–D11 remain unchanged.

The fresh [v2 pilot receipt](evidence/linux-amd64-v2/receipt.json) records **20
scenarios, 26 phases and 74 independent instruction observations**, all matching
their authored contract. The separate
[production verification event](specimens/rec1a-observation-verification.json)
passes all four structured observation contracts without native execution.
Both use committed producer `5ad89c63714025b054042e09585ee26e2800fd91`.
See the [REC.1a outcomes](rec1a.md#recorded-rec1a-qualification) and
[new check record](checks/rec1a-verification.json) for identities, negative controls,
replay results and limits.

## 1. Original REC.1 evidence identities and claims

| Record | Identity and scope |
| --- | --- |
| Production baseline | `9860bc2bac5a7536ffa863abd8b00b4685ccf24b` |
| Pilot producer | `3cc14d0178d79b58b12e62d47bca02a5c0b1c0bd` |
| Accepted production-probe producer | `d82e9b4ee58310348c8a45172f9d40174c8fc782`; corrects fixture metadata selection and makes an unsigned mask explicit |
| Pilot source-input digest | `87cfb257ad1e70d2c89974f8ffb199a6d59788675e0949be060ee4ee06d116b5` |
| Pilot capture | [Linux amd64 receipt](evidence/linux-amd64/receipt.json), SHA-256 `081907758b7317d6910d4308cd0f485782ed4e917f2cf8fed582531a57b9d5d1` |
| Pilot executable | SHA-256 `d1d28687d6e17e053287b117cd3ac954990503d4dc9906ef45c18ede93e92916`; rebuilt through the retained source-bound build request, not distributed as a runtime |
| Exact rejected PE | [shared-forward.exe](specimens/inputs/shared-forward.exe), SHA-256 `d6916c8c5bf9e138390ceb6bf77a7f8e73bf3dd15c9a204168244ee37a78666b` |
| Accepted production capture | [Corrected production receipt](specimens/evidence-linux-qualified/receipt.json), SHA-256 `752306ca51cbcb28c161e2d06e37b2099a3e8cd55b91b519cf674d3ccf9a9909` |
| Source assessment | [50 baseline file identities and four primary design references](sources.json); inspection, not execution qualification |

The pilot capture contains **16 phases across R01–R12 and S01**, with **47 raw
independent disassembly observations** and complete structural reports. The
capture's 80 retained files include a 43,151-byte receipt. SHA-256 identities bind
the recorded bytes; they do not attest to historical execution against a malicious
producer. The command and fixture contracts, source-bound producer, independent
observations and review supply the stated bounded evidence.

Every scenario has `cpu_qualification=not-established` and
`execution_eligibility=not-established`. A passing negative scenario means that
the specified rejection or unresolved state was observed. It never means that
the input became eligible for production translation.

## 2. Original REC.1 scenario outcomes

Expected structure is independently specified in the
[fixture manifest](fixtures/manifest.json) and
[derivations](fixtures/README.md). Counts below are instructions / blocks /
instruction-level edges. Edge counts include sequential edges and symbolic
return obligations; they are not directly comparable with production's count of
intraprocedural block successors.

| Case / phase | Expected and observed structure | Recovery result | Translation result / limit |
| --- | --- | --- | --- |
| R01 conventional | 6 / 3 / 7; both conditional alternatives retained | Valid, closed static graph | Not established: no CPU/EXEC proof |
| R02 multiple entries | 3 / 2 / 3; both supplied entries preserved | Valid, closed static graph | Not established |
| R03 shared block | 3 / 3 / 3; two jumps share one RET | Valid; no conflicting interpretation | Not established; incoming state and return authority remain open |
| R04 cross-label transfer | 3 / 2 / 3; direct jump crosses documentary function labels | Valid, closed static graph | No guest tail-contract or native `musttail` proof |
| R05 unknown function boundary | 2 / 1 / 2; MOV/RET discovered from an evidenced entry | Valid without a function extent | Not established |
| R06 completely unresolved indirect transfer | 3 / 3 / 4; one unresolved indirect destination, with no known candidate inventory | Valid local facts, open graph | Blocked by unresolved control flow; partial target inventory was not yet demonstrated |
| R07 initial | 3 / 1 / 3 | Valid, closed static graph | Not established |
| R07 additional entry | 3 / 2 / 3; unchanged instruction identities, changed recovery key and block partition | Valid, closed static graph | Old incoming-edge/effect evidence is not reusable |
| R08 overlapping streams | 6 / 3 / 6; four exact overlap conflicts; three affected destination obligations | Ambiguous, open graph | Blocked as ambiguous; neither stream wins |
| R09 embedded/unvisited bytes | 2 / 2 / 2; skipped interval stays unclaimed | Valid for selected roots | Unclaimed bytes are not proved globally unreachable or data |
| R10 unsupported semantics | 3 / 1 / 3; CPUID extent decoded and unsupported status retained | Structurally valid and closed | Blocked by unsupported instruction semantics |
| R11 outside region | 1 / 1 / 1; exact target outside the five-byte window retained | Valid local instruction, open graph | Blocked by unresolved/outside-region control flow |
| R12 initial | 2 / 1 / 2 | Valid, closed static graph | Not established |
| R12 changed bytes | 2 / 1 / 2; source and dependent instruction identities change | Prior source evidence inapplicable | Not established |
| R12 changed annotation | 2 / 1 / 2; instruction identities retained, recovery identity changes | Prior recovery evidence inapplicable | Annotation cannot qualify execution |
| S01 actual rejected PE | 3 / 3 / 3 at RVAs `0x4000`, `0x4004`, `0x4008`; one repeated discovery request deduplicated | Valid shared source structure | No original-caller state analysis or executable eligibility |

**All 16 phases matched their independent expectations.** S01 is extracted from
the retained rejected full PE, not a synthetic fragment with a substituted
address. The runner checks its whole-image identity, x86-64 PE header, image base,
executable `.probe` section, file offset `0xa00`, RVA `0x4000` and exact nine bytes.
The [specimen analysis](specimen.md) relates this projection to the production
caller's two leaf calls and exact rejection.

`closed-static` describes the selected roots and known direct graph within the
bounded decoder. Return/exception mechanisms remain explicit obligations.
Recovery does not claim whole-image discovery, CPU qualification, an available
provider, a valid protected return or a resumable context.

## 3. Preliminary measurements

These are **single-sample Linux structural measurements**, captured with Go
1.27.4. The scale fixture consists of independent, original `NOP; RET` pairs,
with an entry at each pair. It exercises graph construction and serialization
accounting; it is not a substitute for a large executable corpus.

| Blocks | Instructions | Instruction edges | Recovery time | Go allocated bytes | Compact report bytes |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 16 | 32 | 32 | 0.216711 ms | 72,424 | 17,128 |
| 128 | 256 | 256 | 1.550927 ms | 579,400 | 132,601 |
| 512 | 1,024 | 1,024 | 3.843483 ms | 2,524,552 | 528,506 |

Each sample has zero unresolved static destinations and zero repeated decoding
of an already decoded instruction. A repeated worklist request is a separate
metric; S01 has one such request, which is correctly deduplicated.

The pilot process's cumulative peak RSS was **12,578,816 bytes**. This is
`RUSAGE_SELF`, includes the Go runtime and retained reference buffers, and
**excludes child objdump processes**. It is not a per-case peak. Allocation is
the `runtime.MemStats.TotalAlloc` delta across `Recover`, not live-heap size or
peak memory. Compact report size is `json.Marshal(Report)` length, not the size
of the receipt, raw reference files or total capture directory.

The production probe times parsing, function analysis and group recovery
together, and a rejection exits before completing the successful control's work.
It retains no comparable peak-RSS metric. Therefore no production/pilot speedup,
memory ratio or production performance target is established.

The sample shows metadata cost clearly: 1,024 input bytes produce a
roughly 516 KiB compact report because each instruction, edge and provenance
record carries inspectable identities. That format is useful evidence storage,
not a proposed in-memory production layout. No projection of this ratio to a
game is justified. Current growth concerns are per-byte ownership indexing,
unclaimed-range scanning, full reruns after new roots, sorting and repeated
provenance canonicalization at high-indegree joins. A future larger corpus must
measure those costs before selecting representation or cache optimizations.

## 4. Reproducing the pilot

Prerequisites are **Go 1.27.4**, **Linux amd64**, and **GNU objdump (GNU Binutils
for Debian) 2.44** for fresh reference capture. Use the existing tools module;
the runner requires no additional dependencies. The exact reference executable
digest is retained. Historical replay uses retained output and Git objects, so
it does not require executing the original objdump binary.

From a clean producer checkout at the recorded revision:

```sh
export GOTOOLCHAIN=local
export GOPROXY=off
export GOSUMDB=off

go -C tools run ./block-recovery -root .. \
  -prepare-build build/tmp/rec1-producer
build/tmp/rec1-producer/rec1-pilot -root . \
  -build-manifest build/tmp/rec1-producer/build.json \
  -objdump /usr/bin/objdump -out build/tmp/rec1-capture
go -C tools run ./block-recovery -root .. \
  -verify build/tmp/rec1-capture
go -C tools run ./block-recovery -root .. \
  -reproduce build/tmp/rec1-capture
```

The original checked-in capture was generated using fresh paths
`build/tmp/rec1-producer-final` and
`docs/research/block-recovery/evidence/linux-amd64`. Every action exited 0.
Preparation embeds source-input identity and revision into the executable;
capture checks that executable against its build record and current input
digests. An old executable cannot acquire fresh provenance by hashing a new
working tree. Source changes during preparation reject the build.

Before replaying the retained capture from a published checkout, import the
original producer objects from [producer.bundle](producer.bundle). Publication
may create a different commit history; the bundle preserves the exact two
producer revisions without changing either capture. The baseline commit above
must already be present. Obtain that exact history first if the checkout is
shallow; the verifier reports unavailable history as incomplete and never fetches
it implicitly.

From the repository root:

```sh
git bundle verify docs/research/block-recovery/producer.bundle
git fetch "$PWD/docs/research/block-recovery/producer.bundle" \
  refs/research/rec1-pilot-producer:refs/research/rec1-pilot-producer \
  refs/research/rec1-production-producer:refs/research/rec1-production-producer
```

The bundle's SHA-256 is
`574646fb6ae8ab2f05936fab697ffe4adf225d19d5962db3e9deb0889fd73769`.
It retains pilot producer `3cc14d0178d79b58b12e62d47bca02a5c0b1c0bd` and
corrected production-probe producer `d82e9b4ee58310348c8a45172f9d40174c8fc782`,
with baseline `9860bc2bac5a7536ffa863abd8b00b4685ccf24b` as its only
prerequisite. It contains producer source history, not the subsequent capture
commit. These are local Git transfers; historical verification itself performs
no fetch. [The producer-history check](checks/producer-history.json) records a
replay using an isolated Git store containing only the baseline and these
imported producer objects.

To verify the original retained capture after this import:

```sh
go -C tools run ./block-recovery -root .. \
  -verify docs/research/block-recovery/evidence/linux-amd64
```

The current reader retains the original v1 contract. Asking the current producer
to reuse that capture must fail explicitly because the producer and fixture
contract are superseded; the old observation remains historically valid:

```sh
# Expected nonzero exit: current reuse requires fresh v2 qualification.
go -C tools run ./block-recovery -root .. \
  -reproduce docs/research/block-recovery/evidence/linux-amd64
```

The REC.1a producer is retained directly in the published branch's history.
With that complete local history and the unchanged old bundle imported, replay
the new evidence separately:

```sh
go -C tools run ./block-recovery -root .. \
  -verify docs/research/block-recovery/evidence/linux-amd64-v2
go -C tools run ./block-recovery -root .. \
  -reproduce docs/research/block-recovery/evidence/linux-amd64-v2
```

The [REC.1a independent-history check](checks/rec1a-independent-replay.json)
records these checks from a new GitHub clone. New v2 verification passed with
its producer in normal ancestry; the original capture required importing the
unchanged bundle before historical verification could pass. The separate
production-observation replay also passed with offline Go settings.

`-verify` reads the recorded revision's producer and fixture identities through
Git objects. It validates case coverage, PE extraction, canonical identities,
provenance conservation, overlap/block/edge classifications, independent
disassembly bytes/targets and the captured command profile. It does not use
current fixture files as historical authority. A missing Git object is reported
as incomplete evidence; contradictory retained bytes are rejected.

`-reproduce` adds current source applicability and a fresh engine comparison.
It parses the retained independent reference; it does **not** rerun objdump.
Fresh reference execution requires a new capture. Changed current inputs do not
invalidate historical observations, but they do invalidate this current-reuse
check. Future capture/decoder revisions must retain a versioned reader or report
their historical schema explicitly unsupported.

## 5. Original REC.1 verification and review

This table records checks at the original REC.1 producer, before the REC.1a
source change. The [correction record](rec1a.md) records the new checks and the
required rejection of current reuse of the superseded v1 capture.

| Check | Outcome and scope |
| --- | --- |
| `go -C tools test ./block-recovery -count=1 -v` with Go 1.27.4, offline environment | Passed: 28 top-level tests, including independent fixture projections, identity/conflict/edge rules, malformed inputs and historical-replay mutation controls |
| `go -C tools vet ./block-recovery` | Passed |
| Fresh committed-producer capture | Passed: 16 phases and 47 actual GNU objdump observations |
| Historical `-verify` | Passed against the original producer Git objects and retained reference outputs |
| Original current-source `-reproduce` | Passed at REC.1 completion with unchanged consumed producer/fixture inputs and fresh engine reports |
| Corrected committed production probe | Passed: both required rejection observations and both disjoint controls; 42 commands succeeded, 79 source identities match the recorded producer Git objects, and regenerated fixtures match the frozen inputs |
| `make format-check` with existing CMake binary and LLVM 23.1.5 explicitly selected | Passed; the first plain invocation had no `cmake` on PATH, then the existing runtime binary supplied it |
| Pinned `clang-format --style=file --dry-run --Werror` on the research C++ driver | Passed separately; repository native source inventory does not include this research directory |
| `make lint` | Blocked before analysis: the normal lint preset was not provisioned in this Linux workspace |
| Supplemental LLVM 23.1.5 `clang-tidy` on `specimens/recover.cpp` with the repository configuration and explicit compile arguments | Completed, exit 0; three reviewed maintainability advisories remain as explained below |
| `git diff --check` and 50 source-inventory hashes against baseline Git objects | Passed |
| Full macOS ARM64 CTest, Windows execution, translated native execution and sanitizers | Not run here; this research adds no production execution behavior and makes no native qualification claim |

The [verification record](checks/verification.json) lists the exact local check
commands and scope; [test output](checks/go-test.log) and
[supplementary C++ analysis](checks/clang-tidy.log) retain their detailed results.

Historical verification tests deliberately rewrite report content **and its
declared hash** to ensure a merely self-consistent receipt does not suffice.
They reject an omitted source dependency, changed reference command/version,
lost shared-tail provenance, fabricated overlap extent, omitted ambiguous
blocks, hidden unsupported instruction status, dropped edge and false unresolved
count. Another test changes current source while retaining successful historical
verification and rejecting current applicability.

The supplementary C++ check identified an implicit signed mask operand; the
producer correction makes that mask explicitly unsigned (`255U`). Remaining
advisories are nesting depth in `recover`/`main` and cognitive complexity 46 in
the four-case fixture orchestrator. They were reviewed and retained because the
short nested loops directly enumerate functions/blocks and shared/disjoint plus
forward/reverse cases, while the explicit compound predicates validate the
observed diagnostic. Splitting those checks solely to meet a metric would obscure
the fixture's source correspondence. No warning was suppressed and no repository
threshold changed. Baseline header diagnostics are outside this change; the
supplementary invocation is not presented as a passing full `make lint` run.

The architectural/engine work and the fixture/observer work were reviewed
independently. Review corrections included exact provenance unions, conflict
payloads, ambiguous block membership and unsupported semantic status checks.
Handwritten expected graphs and real independent disassembly remain separate
from the pilot. These checks establish the declared structural observations;
they do not make the harness an independent CPU-semantics reference.

## 6. Production observation and history

The production-side evidence and exact acquisition/build commands are described
in [the specimen record](specimen.md). The immutable inputs come from an existing
Forge integration regression. An isolated C++ probe links unchanged compiler
sources and invokes their real recovery API, then a separate Go producer checks
the serialized observations and regenerated full-image hashes.

Initial [development attempts](specimens/development-attempts.json) are retained
as development history only. The absent libxml2 linker name and the research
observer's borrowed error-string bug are explicitly excluded from accepted
results. Their original records were not rewritten into successes.

The first committed production capture also exposed a harness setup distinction:
`FunctionAnalysis` deliberately does not enrich the export table. The fixture's
caller selection therefore needs the `Inspection` metadata policy, as the
original integration test's separate inspection does. Candidate recovery uses
`FunctionAnalysis`, matching the CLI. Both policies use their own canonical
captured image; the fixture editor never reopens a path behind mapped offsets.
The failed receipt is retained in
[the initial committed attempt](specimens/evidence-linux-final/receipt.json).
The [corrected capture](specimens/evidence-linux-qualified/receipt.json) from
`d82e9b4ee58310348c8a45172f9d40174c8fc782` passed all four observations. The
production source baseline remains unchanged. At REC.1 completion, the pilot's
consumed source and PE inputs also remained unchanged, and both its historical
and current checks passed. REC.1a subsequently changes the pilot and qualifies
it through fresh v2 evidence; it revalidates this original production output
as a separate event without rebuilding the native probe or changing its scope.

| Production input | Observed result | Parse + analyze + recover time |
| --- | --- | ---: |
| `shared-forward.exe` | `LIFT_UNSUPPORTED_CONTROL_FLOW`; RET at `0x4008` overlaps the leaf owned at `0x4000`; source CALL `0x100c` | 0.296279 ms |
| `shared-reverse.exe` | Same rejection and shared RET; source CALL changes to `0x1007` | 0.200477 ms |
| `disjoint-forward.exe` | Recovered 3 functions, 4 blocks, 9 instructions | 0.382487 ms |
| `disjoint-reverse.exe` | Recovered the same counts | 0.163933 ms |

These are single sequential samples in one process and include parser/analysis
work. Rejected groups have no successful final graph to count. Production
duplicate-decode work and comparable peak memory were not instrumented. The
[raw observations](specimens/evidence-linux-qualified/production-recovery.stdout)
and [full-PE disassembly](specimens/evidence-linux-qualified/independent-disassembly.stdout)
retain the exact diagnostics and bytes. Source, output and raw-stream checks
were repeated independently after the producer completed.

The accepted command used Go 1.27.4 with the offline environment above:

```sh
go run docs/research/block-recovery/specimens/reproduce.go \
  -root . \
  -llvm-bin /workspace/scratch/bd13824c319e/llvm23/bin \
  -xml-library /usr/lib/x86_64-linux-gnu/libxml2.so.2 \
  -out docs/research/block-recovery/specimens/evidence-linux-qualified
```

This is the original command at the original producer. The current shared
validator requires the additional Go files listed in the
[specimen reproduction instructions](specimen.md#reproduction-and-evidence-contract).
Its old native baseline guard rejects the integrated current-main compiler;
REC.1a uses the separate retained-validation path instead. The retained native
command ledger records every compiler, assembler, linker and probe invocation,
its exit status and exact streams. It is a research build of the pinned compiler,
not an ordinary macOS preset run or execution of generated guest code.

## 7. Remaining qualification boundary and REC.2

The evidence supports shared-block **representation** without complete function
ownership. It leaves shared-tail incoming state, flag definedness, opaque
register origins, activation-specific protected returns, memory/fault effects,
provider transitions and native lowering unqualified. The pilot is a finite
`x86_64/long64` decoder over one fragment of at most 1 MiB; it does not establish
general decoding or large-image discovery.

REC.2 should first reconcile image-scoped source identity with BUILD's proposed
body-scoped records and define a bounded shared-tail state/continuation contract.
Its execution observations must be specified independently, including variants
that expose lost flags, wrong incoming state, changed return authority and stale
discovery evidence. Native cloning and a shared qualified native body remain
alternatives. The D1–D11 direction is accepted for this correction; REC.2 and
production implementation remain unstarted.
