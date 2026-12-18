# References, provenance and calculations

[Summary](README.md) · [Criteria fixed first](protocol.md) ·
[Forge grounding](forge.md) · [rev.ng source trace](revng.md) ·
[Comparison](comparison.md)

Everything a reader needs to repeat a lookup or a sum in this study.
Nothing here was produced by running Forge, a guest or an upstream tool.

## Revisions examined

Heads were read on 2026-12-18, before the first commit and again before
publication. No upstream head moved between the two readings. One Forge
draft did: #153.

| Source | Revision examined | Committed | Head of its default branch on the check date |
| --- | --- | --- | --- |
| Forge evidence base, #150 | `31ee52a3ab5435cd0833cc8ba72d7efca48f7332`, tree `d1ea807f5152240c56dda8f72e56f3d846e6132a` | — | The same. It is the tip of `codex/qrencode-argv-lifetime`. |
| Forge `main` | `2c834e19d4447bebfe357259e9e3d32433e3f754` | — | The same |
| #151 | `521bf0f88e30a78f4af013bc8ef122d3cde7d6a5` | — | Open draft |
| #152 | `1269f9182dd6345993101a90b4e0402c195eb122` | — | Open draft |
| #153 | `52036818671fa82b6c3c03a4326e0f5254681882` | — | Open draft. Its branch gained `9d8e0d56` during the study, see [below](#work-that-appeared-during-the-study). |
| [rev.ng][revng] | `bb735a4cc038168918d2d478d3e75d258bc669e2` | 2026-12-11 | The same, on `develop`. No drift. |
| [x86recomp][x86] | `1c90fe3a5dad37d0cca551fc9c8ab66a106ede1e` | 2026-10-25 | The same, on `main`. No drift. |
| [N64Recomp][n64] | `598ce2080004a5672d604dceadbda436045307b7` | 2026-11-03 | The same, on `main`. No drift. |
| [ElevatorII][elev] | arXiv 2611.19577 v1 | 2026-11-14 | Only version listed |

The three drafts were read with `git show <revision>:<path>` and never
merged, rebased or checked out.

Two later revisions were read for the
[corrections](corrections.md) of 2026-12-18. Neither is a pin, and no
figure in the comparison comes from either.

| Source | Revision read | Used for |
| --- | --- | --- |
| #153, its later commit | `9d8e0d56012e747710d8d4a0a5078494d270cb84` | [`rec5-scope.md`][s153-scope]: what was approved, and what was left out |
| [#156](https://github.com/RecastIR/forge/pull/156) | `c906f759b32bd573fe02e5bc39a8bbdb063e5d12` | Its [report][s156], its list of changed files and its change to the cell contract: what exists as code and what has run |

### rev.ng's dependencies

The rev.ng tree pins none of them. It has no submodule file and its build
finds an installed copy
([`CMakeLists.txt` L229–L235](https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/CMakeLists.txt#L229-L235)).
The revisions below are the heads of each `develop` branch on the check
date. They are the nearest available identity, not a pinned one.

| Dependency | Head examined | Committed | Used for |
| --- | --- | --- | --- |
| [`revng/qemu`](https://github.com/revng/qemu/tree/71227211d08af04a909e7aeae069720e2ca39cdc) | `71227211d08af04a909e7aeae069720e2ca39cdc` | 2026-11-13 | The x86 translation of an indirect call and the library that exports it. Reports version 8.2.1. |
| [`revng/llvm-project`](https://github.com/revng/llvm-project/tree/42e31c52c2b09f6665133df158007e6be5f1a0db) | `42e31c52c2b09f6665133df158007e6be5f1a0db` | 2026-11-16 | Provenance only. No file was read. |
| [`revng/orchestra`](https://github.com/revng/orchestra/tree/57e52f36522136b75bbd2f31e11febb4be6e1503) | `57e52f36522136b75bbd2f31e11febb4be6e1503` | 2026-12-01 | Provenance only |
| [`revng/revng-qa`](https://github.com/revng/revng-qa/tree/b5d1fb0163805750902dbe10d5b5e09ac82f62ce) | `b5d1fb0163805750902dbe10d5b5e09ac82f62ce` | 2026-11-24 | The list of programs the end-to-end translation test runs |

rev.ng is distributed under GPLv2 as a whole because it links QEMU. Its
own source files are MIT. Its source was read from a temporary clone
outside the repository. None was copied. Passages are described in this
study's own words and cited by file and line.

## Publications

Each was read from the authors' copy. The hash is of the file read.

| Short name | Citation | Read from | SHA-256 of the file |
| --- | --- | --- | --- |
| 2016 | A. Di Federico and G. Agosta. *A jump-target identification method for multi-architecture static binary translation.* CASES 2016. [doi:10.1145/2968455.2968514](https://doi.org/10.1145/2968455.2968514) | `rev.ng/downloads/cases-2016-paper.pdf` | `39d8d2059c25b2cd9252f4673c9db31bd6fe66fde3d8e97855b4312d1c57fa93` |
| 2017 | A. Di Federico, M. Payer and G. Agosta. *REV.NG: A Unified Binary Analysis Framework to Recover CFGs and Function Boundaries.* CC 2017. The copy read prints no DOI. | `rev.ng/downloads/cc-2017-paper.pdf` | `b04db53a8ec6959b2ee4d91ed2e71a661b49fd22b42789c15789ef3c5cbeb76b` |
| 2019 | A. Gussoni, A. Di Federico, P. Fezzardi and G. Agosta. *Performance, Correctness, Exceptions: Pick Three.* BAR 2019. [doi:10.14722/bar.2019.23093](https://dx.doi.org/10.14722/bar.2019.23093) | `rev.ng/downloads/bar-2019-paper.pdf` | `49b85754a23a2f8107ad1121e820e3610656637a9b91cf42af26f40c5d9a2de7` |
| ElevatorII | Chen, McGowan and Franz, UC Irvine. arXiv 2611.19577 v1, 2026-11-14. | [arxiv.org/abs/2611.19577v1][elev] and its HTML rendering | Not hashed. The HTML was read. |

The 2019 paper was read as a PDF, and for the corrections also as text
converted from the same file. The 2016 and 2017 papers were converted to
text with the `pdftotext` already installed on the machine and read as
text. The ElevatorII paper is a preprint.

As published, this note said two sentences of ElevatorII's prose do not
match its own table. That was wrong
*([corrected, C2](corrections.md#c-published-baselines))*:

* **"80% ahead of QEMU" and "5× faster" are one result.** The table's
  totals are 8,816 s with the profile and 45,108 s for QEMU-user.
  1 − 8,816 ÷ 45,108 = 80.5% less time, and 45,108 ÷ 8,816 = 5.12 times.
* **"2-3% hot code" is the abstract's wording.** The body gives 1.8% for
  code on confirmed paths and 1.3% for candidate landing sites, and says
  the remaining 96.9% is never reached. The paper does not derive the
  abstract's range from those two figures. This study uses the body's
  figures. That is a difference of precision inside the paper, not a
  table against prose.

Three things the paper does not state, each of which the
[comparison](comparison.md#cost) would otherwise need: the ratio of its
output to the x86-64 input, its translation time and memory, and the
width of an address-table entry.

## Other documents

| Document | Where | Read |
| --- | --- | --- |
| x86recomp `ARCHITECTURE.md` | [At its pin][x86] | Whole file |
| N64Recomp `README.md` | [At its pin][n64] | Whole file |
| rev.ng artifact reference | <https://docs.rev.ng/references/artifacts/> | 2026-12-18. Not versioned. |
| rev.ng introduction | <https://docs.rev.ng/what-is-revng/> | 2026-12-18. Not versioned. |

Statements about AArch64, ARM and MIPS in the
[comparison](comparison.md#other-guest-instruction-sets) come from those
architectures' public definitions. They were not re-read for this study
and no source is pinned for them.

## Forge evidence used

All at `31ee52a3` unless a draft is named.

| Evidence | File |
| --- | --- |
| Section sizes, image sizes, function records, relocation counts, instruction rows | [`a2-1/inventory.md`](../a2-1/inventory.md) L17, L28–L29, L122 |
| Call lowering | [`lift.cpp` L764–L894](../../../../compiler/src/lift/lift.cpp#L764-L894) |
| Cell proof and its caller rule | [`local_call.cpp`](../../../../compiler/src/lift/local_call.cpp) |
| Context layout and body call | [`execution_context.cpp` L40–L67](../../../../compiler/src/lift/execution_context.cpp#L40-L67) |
| Admission contracts | [`program-architecture.md`](../../../program-architecture.md) |
| Recovery decisions | [`block-oriented-code-recovery.md`](../../block-oriented-code-recovery.md) |
| Guest CPU ownership | [`guest-cpu-architecture.md`](../../guest-cpu-architecture.md), [`guest-architecture.md`](../../../guest-architecture.md) |
| Census, cells, target sets, model summary, harness timings | #153: [`census.tsv`][s153-census], [`cells.tsv`][s153-cells], [`sets.tsv`][s153-sets], [`targets.tsv`][s153-targets], [`summary.tsv`][s153-summary], [`timing-observed.tsv`][s153-timing] |
| Measured stops and the per-site verdicts | #151: [`README.md`][s151] |
| The local stack proof and its three counts | #152: [`README.md`][s152] |

## Calculations

Every estimate in the [comparison](comparison.md#cost). Inputs are in the
first table and are observed.

| Input | Debug | Release | Source |
| --- | --- | --- | --- |
| `.text` bytes | 106,952 | 94,120 | `a2-1/inventory.md` L17 |
| Function records | 321 | 250 | `a2-1/inventory.md` L28 |
| Instruction rows, linear disassembly | 28,239 | 24,556 | `a2-1/inventory.md` L122 |
| Indirect call sites | 134 | 126 | #153 `census.tsv` |
| Of those, through an import slot | 84 | 65 | #153 `census.tsv`: the three `iat-` shapes |
| Function imports | 69 | 69 | #153 `sets.tsv` |
| Addresses named by the image-closed rule | 32 | 32 | #153 `sets.tsv`: 25 in relocated cells, 4 formed by LEA, 3 for the PE entry and TLS callbacks |
| Of those, function entries | 31 | 31 | #153 `sets.tsv`. The other is `__CTOR_LIST__`, one of the 25, named by the [count](../a2-rec5-callers/README.md#the-image-closed-set-member-by-member). |
| Cells with no recorded value | 42 | 41 | #153 `sets.tsv` |
| #153's upper bound on named addresses | 74 | 73 | #153 `sets.tsv`: 32 + 42 and 32 + 41 |

| Figure | Arithmetic | Result |
| --- | --- | --- |
| Sites not through an import slot | 134 − 84 and 126 − 65 | 50 and 61 |
| Function entries at the upper bound | 31 + 42 and 31 + 41 | 73 and 72 |
| Sparse table, image-closed set | 31 × 16 B | 496 B. As published: 32 × 16 B = 512 B, which counted `__CTOR_LIST__`. |
| The same at its upper bound | 73 × 16 B and 72 × 16 B | 1,168 B and 1,152 B. As published: 1,184 B and 1,168 B. |
| Sparse table, every function record | 321 × 16 B and 250 × 16 B | 5,136 B and 4,000 B |
| Import addresses | 69 × 16 B | 1,104 B |
| Dense table, one entry per text byte | 106,952 × 8 B and 94,120 × 8 B | 855,616 B and 752,960 B, or 835.6 KiB and 735.3 KiB |
| Block starts | 28,239 ÷ 4.22 and 24,556 ÷ 4.22 | 6,692 and 5,819 |
| Table over block starts | 6,692 × 16 B and 5,819 × 16 B | 107,072 B and 93,104 B |
| Table over every instruction row | 28,239 × 16 B and 24,556 × 16 B | 451,824 B and 392,896 B |
| Probes in a balanced binary search | ⌊log₂ n⌋ + 1 for n = 31, 73, 72, 69, 321, 250, 6,692, 5,819, 28,239, 24,556 | 5, 7, 7, 7, 9, 8, 13, 13, 15, 15. As published the formula was ⌈log₂ n⌉, which gives 5 for n = 32 where a membership search needs 6. For the sizes now used the two agree. |
| Case arms if every such site listed all 31 entries | 50 × 31 and 61 × 31 | 1,550 and 1,891 |
| The same at the upper bound | 50 × 73 and 61 × 72 | 3,650 and 4,392. As published: 3,700 and 4,453. |
| Arms at the cell sites for the members that are register-compatible by reading | 37 × 9 and 35 × 7 | 333 and 245 |
| Superset code | **Withdrawn.** As published: `.text` bytes × 51, × 43 and × 57, giving 5.20 MiB for Debug and 4.58 MiB for Release. | None. ElevatorII's ratio divides its output by natively compiled AArch64 code for the same benchmark, not by the x86-64 input. No native ARM64 build of `qrencode` is in the evidence, so there is nothing to multiply *([corrected, C1](corrections.md#c-published-baselines))*. |
| Decode starts per archived instruction row | 106,952 ÷ 28,239 and 94,120 ÷ 24,556 | 3.79 and 3.83 |

Assumptions, each a choice of this study:

* A sparse entry is a 64-bit guest address and a 64-bit reference to a
  body. A dense entry is 8 bytes. Neither width is taken from a source.
  ElevatorII does not state its entry width.
* Storage prices one shared table. Forge emits a per-site switch and has
  no such table, so the arm counts are the nearer measure of what Forge
  would emit.
* A probe is one three-way comparison of a full-width address. Which
  form LLVM gives a switch over these values is not known.
* The upper bound on the set assumes that every cell with no recorded
  value holds a distinct new function entry, that every LEA that forms a
  code address is in the archived disassembly, and that no code address
  is formed by arithmetic.
* No per-site filter is applied to any count, because none is defined.
* 4.22 instructions per block is the 2016 paper's figure for x86-64
  coreutils built with GCC 4.9.2 and musl. It is applied to two MinGW
  builds of another program.
* 51× over the suite and 43× to 57× by benchmark are ElevatorII's ratios
  of its output to natively compiled AArch64 code, over eleven SPEC
  benchmarks. This study quotes them and applies them to nothing.
* No figure is a measurement of Forge's compiler or of a translated
  program.

## Predictions

Written in the [protocol](protocol.md#predictions) before any pinned
source was read.

| | Prediction | Result | Where |
| --- | --- | --- | --- |
| P1 | rev.ng answers a miss with a failing default and no completeness proof | **Held for `root`.** Too generous for isolated code, where three exits are a bare `unreachable` and an indirect tail jump is an unchecked host return. | [Trace](revng.md#what-the-trace-establishes) |
| P2 | Isolated functions are a fast path over a dispatcher that keeps all CPU state in memory | **Held** | [Trace](revng.md#what-the-trace-establishes) |
| P3 | Leaving the fast path depends on host unwinding in an ELF-specific way | **Held in part.** The exit uses the host unwinder and a C++ personality routine. At this revision only classified exits raise. A miss at an indirect call in isolated code does not unwind at all. | [Trace](revng.md#what-the-trace-establishes) |
| P4 | Identity at both anchors leaves TLS, startup, switch and service obligations open | **Held** | [Comparison](comparison.md#application-effect) |
| P5 | The largest performance unknown is the caller-independent entry, not the lookup | **Held, in a changed form.** The lookup is cheap. The entry's cost in Forge was expected to be lost proofs, not time. It is still unknown. The follow-up read the register side for one helper and measured nothing, and a per-site set keeps callers enumerated, so the question itself is narrower than first put. | [Comparison](comparison.md#the-most-consequential-unknown) |
| P6 | On a link-register guest the design generalizes only if returns are checked continuations | **Held by argument only.** The published figure first cited in support is not specific to returns. No source measures an AArch64 guest, and rev.ng's own test never translates one. | [Comparison](comparison.md#the-same-call-and-return-on-two-guests) |

No prediction failed outright. P1 and P3 were each wrong about isolated
code in the direction of expecting more than the source provides.

## One census table that does not sum

#153's data files give 134 Debug and 126 Release call sites. The shape
table in its README sums to 134 and 127.

| Shape, as #153's README prints it | Debug | Release |
| --- | --- | --- |
| Import slot | 84 | 65 |
| Saved import reloaded from the stack | 0 | 13 |
| Writable cell, adjacent load | 37 | 0 |
| The same cell from memory, a held register or a tail jump | 0 | 36 |
| Constructor list | 1 | 1 |
| Pointer table by index | 4 | 4 |
| Cursor walks, mutable callback cell, service result | 8 | 8 |
| **Sum** | **134** | **127** |

The fourth row counts uses of the cell `18170`, not calls. `census.tsv` and
`cells.tsv` at the pin give 35 call sites on that cell: 33 calls from
memory and 2 through a held register. #153's later commit lists the
operands that name the cell as 33 memory calls, one memory jump and one
load. The load feeds the two held-register calls. The jump is the
thirty-sixth use, and a census of calls does not hold it.

This study counts call sites: 35 for the fourth shape and 126 in all. The
tail jump is a transfer of another kind. It would need the tail-call frame
contract as well as a target rule.

## Work that appeared during the study

The pins were verified before the first commit. #153's branch then gained
one commit. It was found by the link check before publication and read in
full.

| | |
| --- | --- |
| Commit | `9d8e0d56012e747710d8d4a0a5078494d270cb84`, 2026-12-18T12:54:58Z, on top of the pin `52036818` |
| What it reports | That the maintainer answered **yes** to #153's question on 2026-12-18, in a working session, to a short form of the question. It says the answer is "not yet recorded on a pull request". |
| What it adds | A scope note for an implementation, under the name A2.REC.5: admit a "load-only" cell on its checked initial target, prove the rule on fixtures and measure it once on Debug. Nothing in it is implemented. |
| New evidence in it | Three columns in the cell table. No operand starts within 63 bytes below either relocated cell. Neither address appears as a literal in code. The ledger decodes the code section except its last 40 bytes. |
| A correction it makes to #153 | Step 4 still has to confirm on the settled graph that no edge reaches the call around its load. |

How this study treats it:

* **The pin stays `52036818`.** That is the revision the assignment names.
  Every link to #153's evidence in this study is to that revision. Links
  to the scope note are to `9d8e0d56`, where it first exists.
* **The answer is stated as the note records it.** As published, this
  study did not rely on the reported answer and wrote every decision as
  open. That left its Debug recommendation behind the record. It is
  corrected: the yes is reported with the limits the note gives it, as
  an answer that allows one experiment and not as production acceptance,
  the durable record is reported as owed, and the
  [reserved decisions](README.md#decisions-reserved-for-the-maintainer)
  are split into what was answered and what was not
  *([corrected, A1 and A2](corrections.md#a-decision-record))*. This study
  still changes no execution policy and relies on the answer for no
  figure.
* **The two do not disagree on mechanism.** The scope note's list of what
  a yes waives and keeps matches what [Forge grounding](forge.md#153s-guard-against-a-legitimate-replacement)
  found independently from the pin. Both state the same residual: a store
  through a computed pointer makes the translation fault where Windows
  would call the new target.
* **They did disagree on scope, and this study was the broader one.** It
  proposed one rule "keyed on the checked live value" that would also
  cover the Release operand forms. The rule the note scopes is keyed on
  the adjacent producer, and the note leaves those forms out by name. The
  session answer does not authorize them. That proposal is withdrawn
  *([corrected, A4](corrections.md#a-decision-record))*.
* **One point in it improves on this study's reading.** The condition is
  made a function of the image and the cell alone, by reading every
  executable byte and every relocation (L1 to L4). That removes the
  dependence on discovery order that the
  [comparison](comparison.md#vetoes) notes under V8.
* **One point is in neither.** The fault that a replaced pointer raises
  carries its class and no location. This study had said it names the
  call site and the live value, which was wrong. The scope note says
  emission does not change. Run-time attribution is therefore an open
  item that the note does not list
  *([corrected, A5](corrections.md#a-decision-record))*.
* **The name collides.** That note calls its implementation assignment
  A2.REC.5. This study is the research assignment of the same name. The
  follow-up proposed here is therefore left unnumbered.

### A second study of the same assignment

After this study was pushed, the list of open pull requests showed one
that did not exist when the pins were verified.

| | |
| --- | --- |
| Pull request | [#154](https://github.com/RecastIR/forge/pull/154), a draft with this assignment's title, opened 2026-12-18T13:32:06Z |
| Branch and head | `codex/a2-rec5-aot-coverage` at `3370380fda8fe507f763b44b91a337b24d389d75`, on the same base `31ee52a3`. It later moved to `e3fa4bd400601db29e8722de4f0bbe2d9884d64d`, committed 2026-12-18T14:06:24Z, which was its head when the follow-up count was added. |
| Where it writes | `docs/research/application-workloads/a2-rec5-aot/` and one entry in `docs/README.md` |

* **It was not read.** Only its metadata, its file list and the position
  of its index entry were examined. That holds for its later
  commits too. Nothing in this study comes from it,
  so where the two agree or disagree, that is independent evidence.
* **The two do not collide in the tree.** They write to different
  directories. Their index entries are at different places in
  `docs/README.md`, and a trial merge of the two heads with
  `git merge-tree` produced a tree with no conflict. The trial was
  repeated against its later head after the follow-up was added.
* **Neither is merged or changed by the other.**

### An implementation draft opened after the count

The list of open pull requests was read again before the amendments were
pushed. It showed one more.

| | |
| --- | --- |
| Pull request | [#156](https://github.com/RecastIR/forge/pull/156), a draft titled as the implementation of A2.REC.5, opened 2026-12-18T14:39:12Z |
| Branch and head | `claude/a2-rec5-load-only-cells` at `c906f759b32bd573fe02e5bc39a8bbdb063e5d12`, based on #153's branch at `9d8e0d56` |
| Where it writes | Four files in `compiler/src/lift/`, two test files, four guides, `docs/research/application-workloads/a2-rec5-load-only/` and one entry in `docs/README.md` |

* **It was not read when this record was first written.** Only its
  metadata and file list were examined then. Nothing in the study as
  published, or in the count, comes from it.
* **It was read on 2026-12-18 for the corrections**, at `c906f759`: its
  report, its list of changed files and its change to the cell contract.
  It is described as
  [later experimental evidence](forge.md#156-experimental-evidence-that-came-later)
  and kept apart from the evidence base. Its own first line is "Synthetic
  evidence only. The application checkpoint has not run, and nothing here
  is supported."
* **It is the implementation that #153's later commit scoped**, by its
  title, base and report. What it implements is the experiment the scope
  note records. This study no longer writes that instance as unanswered,
  and does not write it as accepted
  *([corrected, A1](corrections.md#a-decision-record))*.
* **Its branch has moved since.** On 2026-12-18 its head was `d7280ead`,
  three commits after `c906f759`, and its title had changed from "Admit
  load-only writable cells on a checked target" to "Evaluate guarded
  initial targets for writable cells". Every observation above is as of
  `c906f759`. The later report was read for one
  [dated note](forge.md#a-later-revision-of-156) and for nothing else.
* **It changes two files the count cites by line**, `local_call.cpp` and
  `recovery.cpp`. The count's line ranges are for `31ee52a3`, the base of
  this branch, where they hold.
* **The trees do not collide.** A trial merge of the two heads with
  `git merge-tree` produced a tree with no conflict.

### Three drafts opened while the corrections were written

Found on 2026-12-18 when the open pull requests were listed again. Only
the metadata below was read. No file, description or comment of any of
the three was opened, and nothing in this study comes from them.

| Pull request | Branch and head | Base | Opened | Files, by directory |
| --- | --- | --- | --- | --- |
| [#157](https://github.com/RecastIR/forge/pull/157), "A2.REC.5-Release — Revalidate 13 saved imports across three switches" | `codex/a2-rec5-release` at `554f38bb` | `codex/a2-rec4-release-guard` | 16:20:06Z | 33: compiler, tests, `docs` and a new `a2-rec5-release` directory |
| [#158](https://github.com/RecastIR/forge/pull/158), "Explain the Release memory call at 0x1749c and its writable pointer" | `codex/release-call-1749c-study` at `65b2edda` | `codex/a2-rec5-release` | 17:34:11Z | 10: `docs` and a new `release-call-1749c` directory |
| [#159](https://github.com/RecastIR/forge/pull/159), "A2.REC.6 · Can guest-selected calls stay entirely ahead of time?" | `codex/a2-rec6-aot-call-coverage` at `3cab1da3` | `codex/qrencode-argv-lifetime` | 19:12:54Z | 25: a new `a2-rec6` directory |

* **By their titles, two bear on this study's subject.** #157 names the
  thirteen stack reloads and #158 a Release memory call. Either may hold
  evidence on a row this study leaves at "retain" or "insufficient
  evidence". They were left unread because this assignment forbids work
  on other pull requests and fixes its evidence base, not because they
  were judged irrelevant.
* **A2.REC.6 is not begun here.** #159 carries that name. This study
  proposes no follow-up of its own and takes nothing from it.
* **None touches this study's two directories**, by the directory
  listing above. A trial merge of this branch with each of the three
  heads, and with the heads of #154 and #156, produced a tree with no
  conflict. `git merge-tree` reports that without any file being read.
* **A fourth appeared later.** #160, "A2.REC.6a · Derive the sealed
  eight-way call bound and test late arrivals", was open with base
  `codex/a2-rec6-aot-call-coverage` when the list was read for the
  editorial pass. Only that line of metadata was seen. Its files were not
  listed, and it is outside this study.

## Repeating the checks

Each command is read-only.

```bash
git rev-parse 31ee52a3^{tree}
```

```bash
git ls-remote origin refs/heads/codex/qrencode-argv-lifetime refs/heads/main
```

```bash
gh api repos/revng/revng/commits/develop --jq '.sha + " " + .commit.committer.date'
```

```bash
git show 52036818671fa82b6c3c03a4326e0f5254681882:docs/research/application-workloads/a2-rec4-independent/sets.tsv
```

The third command was run for each upstream repository in the tables
above, with that repository's default branch.

Added for the corrections. The first prints `2 30`: commits only on
`main`, then commits only on the evidence base. The second prints the
merge base, `827e96d7`.

```bash
git rev-list --left-right --count 2c834e19...31ee52a3
```

```bash
git merge-base 2c834e19 31ee52a3
```

The helper's transfers were read from the archive after extracting it
into an empty directory. Its `edge` column is the eighth, and the label
`initial-iob` marks 37 rows in `analysis/Debug/inventory.tsv` and 34 in
`analysis/Release/inventory.tsv`.

```bash
tar -xJf docs/research/application-workloads/a2-1/evidence/receipts.tar.xz -C "$EMPTY_DIRECTORY"
```

```bash
awk -F'\t' '$8 == "initial-iob"' "$EMPTY_DIRECTORY/analysis/Release/inventory.tsv" | wc -l
```

No script was added to the repository. The other counts in the
[follow-up](../a2-rec5-callers/README.md#the-transfers-that-enter-the-helper)
were made by reading those rows with throwaway queries of the same kind.

[revng]: https://github.com/revng/revng/tree/bb735a4cc038168918d2d478d3e75d258bc669e2
[x86]: https://github.com/Awis13/x86recomp/blob/1c90fe3a5dad37d0cca551fc9c8ab66a106ede1e/ARCHITECTURE.md
[n64]: https://github.com/N64Recomp/N64Recomp/blob/598ce2080004a5672d604dceadbda436045307b7/README.md
[elev]: https://arxiv.org/abs/2611.19577v1
[s151]: https://github.com/RecastIR/forge/blob/521bf0f88e30a78f4af013bc8ef122d3cde7d6a5/docs/research/application-workloads/a2-rec4/README.md
[s152]: https://github.com/RecastIR/forge/blob/1269f9182dd6345993101a90b4e0402c195eb122/docs/research/application-workloads/a2-rec4-guard/README.md
[s153-census]: https://github.com/RecastIR/forge/blob/52036818671fa82b6c3c03a4326e0f5254681882/docs/research/application-workloads/a2-rec4-independent/census.tsv
[s153-cells]: https://github.com/RecastIR/forge/blob/52036818671fa82b6c3c03a4326e0f5254681882/docs/research/application-workloads/a2-rec4-independent/cells.tsv
[s153-sets]: https://github.com/RecastIR/forge/blob/52036818671fa82b6c3c03a4326e0f5254681882/docs/research/application-workloads/a2-rec4-independent/sets.tsv
[s153-targets]: https://github.com/RecastIR/forge/blob/52036818671fa82b6c3c03a4326e0f5254681882/docs/research/application-workloads/a2-rec4-independent/targets.tsv
[s153-summary]: https://github.com/RecastIR/forge/blob/52036818671fa82b6c3c03a4326e0f5254681882/docs/research/application-workloads/a2-rec4-independent/summary.tsv
[s153-timing]: https://github.com/RecastIR/forge/blob/52036818671fa82b6c3c03a4326e0f5254681882/docs/research/application-workloads/a2-rec4-independent/timing-observed.tsv
[s153-scope]: https://github.com/RecastIR/forge/blob/9d8e0d56012e747710d8d4a0a5078494d270cb84/docs/research/application-workloads/a2-rec4-independent/rec5-scope.md
[s156]: https://github.com/RecastIR/forge/blob/c906f759b32bd573fe02e5bc39a8bbdb063e5d12/docs/research/application-workloads/a2-rec5-load-only/README.md
