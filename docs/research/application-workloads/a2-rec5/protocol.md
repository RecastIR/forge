# A2.REC.5 · Criteria fixed before the comparison

**Question.** When can Forge let the guest compute a call destination at run
time and still guarantee correct execution using only code compiled ahead of
time? Which facts must be established before execution, which can be checked
at the transfer, and which are needed only to optimize?

This file was committed before any pinned upstream source was read beyond
its file listing and before any candidate was ranked. The criteria,
disqualifying outcomes, candidates and table rows below are not tuned
afterwards. Every later change is listed under
[Departures](#departures-recorded-after-this-commit) with its reason.

This is architecture research. It authorizes no implementation, adoption or
change to execution policy. Windows x64 to native macOS ARM64 AOT stays the
sole production path.

## Pins

All were checked against their remotes on 2026-12-18.

| Source | Revision | Note |
| --- | --- | --- |
| Forge evidence base, [#150](https://github.com/RecastIR/forge/pull/150) | `31ee52a3ab5435cd0833cc8ba72d7efca48f7332`, tree `d1ea807f5152240c56dda8f72e56f3d846e6132a` | Tip of `codex/qrencode-argv-lifetime`. 80 commits ahead of `main` at `2c834e19`, none behind. |
| [#151](https://github.com/RecastIR/forge/pull/151) | `521bf0f88e30a78f4af013bc8ef122d3cde7d6a5` | Open draft on #150. Read-only source. |
| [#152](https://github.com/RecastIR/forge/pull/152) | `1269f9182dd6345993101a90b4e0402c195eb122` | Open draft on #151. Read-only source. |
| [#153](https://github.com/RecastIR/forge/pull/153) | `52036818671fa82b6c3c03a4326e0f5254681882` | Open draft on #150. Read-only source. |
| rev.ng | [`bb735a4cc038168918d2d478d3e75d258bc669e2`](https://github.com/revng/revng/tree/bb735a4cc038168918d2d478d3e75d258bc669e2) | Committed 2026-12-11. Identical to the head of upstream `develop` on the check date. GPL-2.0. |
| x86recomp | [`1c90fe3a5dad37d0cca551fc9c8ab66a106ede1e`](https://github.com/Awis13/x86recomp/blob/1c90fe3a5dad37d0cca551fc9c8ab66a106ede1e/ARCHITECTURE.md) | MIT. Upstream `main` has moved since. |
| N64Recomp | [`598ce2080004a5672d604dceadbda436045307b7`](https://github.com/N64Recomp/N64Recomp/blob/598ce2080004a5672d604dceadbda436045307b7/README.md) | MIT. Head of upstream `main` on the check date. |
| ElevatorII | [arXiv 2611.19577](https://arxiv.org/abs/2611.19577) v1, 2026-11-14 | Only version listed. |

`AGENTS.md` is byte-identical at the evidence base and at `main`. No pull
request newer than #153 existed on the check date.
[#112](https://github.com/RecastIR/forge/pull/112),
[#129](https://github.com/RecastIR/forge/pull/129),
[#132](https://github.com/RecastIR/forge/pull/132) and
[#133](https://github.com/RecastIR/forge/pull/133) were open drafts and are
not touched.

## Prior exposure

Before writing these criteria the author had read:

* the three draft READMEs and the first part of #153's protocol;
* Forge's [admission contracts](../../../program-architecture.md#statically-resolved-register-calls),
  [REC.1 §5–§6 and D1–D11](../../block-oriented-code-recovery.md#5-control-flow-and-incomplete-knowledge)
  and the [call lowering](../../../../compiler/src/lift/lift.cpp) at the
  evidence base;
* the file names and sizes of the rev.ng tree at its pin, and nothing inside
  those files;
* a summary of the ElevatorII abstract: superset disassembly of x86 into
  AArch64, 2.5× native run time on eleven SPEC integer benchmarks, 51× code
  size.

The author also had general background on rev.ng's published design, which
is what the [predictions](#predictions) are written from. The x86recomp and
N64Recomp documents, the three rev.ng papers and the ElevatorII body had not
been read at their pins.

## Terms

* **Legal destination.** A guest address that the unmodified image could
  transfer to at this instruction on some execution in scope. The scope is one
  managed process, immutable image code and catalogued imports. Code generated
  or loaded at run time is outside it.
* **Coverage.** Every legal destination in scope has a translation compiled
  ahead of time, and the entry that translation exposes accepts the state the
  transfer delivers. Coverage says nothing about which destination is taken.
* **Identity.** The compiler knows the destination, or a finite set that
  contains it, at one call site.
* **Entry contract.** What a translated entry requires of the incoming
  registers, flags, stack, return slot and any hidden operand.
* **Miss.** The live value has no translation, or has one whose entry
  contract the incoming state does not meet.

## Fact classes

Each candidate is decomposed into the same three classes. A candidate that
needs a class-O fact for correctness is recorded as needing it in class E.

| Class | Meaning | Examples |
| --- | --- | --- |
| **E** | Must be established before execution | Instruction boundaries, code immutability, which guest addresses own a translation, each translation's entry contract |
| **T** | Can be checked at the transfer | Full-width membership of the live address, import precedence, entry-contract compatibility, checked load and frame order |
| **O** | Needed only to optimize | Exact target identity, caller-specialized callee facts such as modified non-volatile registers, may-return, register and flag definedness, hidden operands, inlining |

## Candidates

| Id | Candidate | Primary source |
| --- | --- | --- |
| K0 | Forge's existing identity proofs and bounded tables | Evidence base |
| K1 | Stronger shared static analysis: the same premises, reused or summarized | #151, #153 |
| K2 | #153's guarded initial target for a never-stored cell | #153 |
| K3 | Function-level AOT lookup | x86recomp, N64Recomp |
| K4 | Block dispatch with isolated functions | rev.ng |
| K5 | Superset coverage of every byte offset | ElevatorII |

A combination is listed only when it changes at least one row of the outcome
table or one application refusal.

A veto applies to a candidate as its source implements it. When one named
change would remove the veto, the changed design is ranked as a separate
candidate and the change is charged to it.

## Disqualifying outcomes

Correctness is a prerequisite. Any one of these removes a candidate from
ranking.

| # | Outcome |
| --- | --- |
| V1 | Execution continues in a native body that is not the translation of the guest's actual full 64-bit destination, or in one whose entry contract the incoming state does not satisfy. |
| V2 | A raw guest address is used as a trusted host pointer or host branch target. |
| V3 | A miss is undefined, silent or resolved by guessing. The only admissible outcomes are refusing the build, reporting missing coverage, or raising one defined and attributed guest fault. |
| V4 | A legal call that now faults is reported as preserved behavior or counted as coverage. |
| V5 | The order of pointer load, load fault, target check, return-slot write and frame change is altered, or import precedence or the protected return is weakened. |
| V6 | Correctness depends on a JIT or an interpreter at run time. |
| V7 | Ghidra output, a manifest, symbols or a profile is the sole basis of a completeness claim. Each may propose candidates, refute a claim or guide optimization under a live check. |
| V8 | The answer depends on discovery order, or uses a fact that depends on the edge under review. |

A legal call lost to a new fault is a behavior change. It does not disqualify
a candidate that reports it as one. Whether it is acceptable is a maintainer
decision.

## Comparative criteria

Applied only to candidates that survive the vetoes.

| # | Criterion | What is recorded |
| --- | --- | --- |
| C1 | Coverage argument | What establishes coverage, what it trusts, and the scope it covers: recorded function entries, recovered instruction starts, or every byte of executable sections. |
| C2 | Entry universality | Which entries accept an unknown caller's state, and which class-O facts Forge's lowering consumes today that such an entry must give up or re-derive. |
| C3 | Miss behavior | The class of every row in the outcome table. |
| C4 | Application effect | Which refusal at Debug `0x3c88` and at Release `0x17901` and its twelve successors disappears, and where each remaining obligation moves: TLS callbacks, startup, switches, services. No execution is claimed. |
| C5 | Cost | Lookup work per indirect call, lookup storage, code growth, lost LLVM optimization, state transfers and fallback frequency at run time. Discovery work, build time and peak memory at build time. Reported separately. |
| C6 | Guest portability | What is reusable for a link-register guest and under one stress case, and what stays guest-specific: decode, state, ABI, faults, memory ordering. Executable format, platform services and host code generation are kept apart. |
| C7 | Fit and policy | Conflicts with REC D1–D11, the admission contracts and runtime ownership, and the exact decision a maintainer would have to make. |

Every figure carries one label: **observed** (in committed Forge evidence or
by reading pinned source), **published** (with the paper's hardware, workload
and baseline), **estimate** (with its inputs and arithmetic) or **unknown**.
Reading source establishes what code says. Nothing here was executed, so no
upstream behavior is claimed as measured.

Storage bounds use `entries × entry width` with both factors stated. No
estimate is reported as a compiler or run-time measurement.

## Common outcome table

Each candidate fills the same rows.

| Row | Scenario at one indirect call |
| --- | --- |
| R1 | The cell still names the initial target A. |
| R2 | The program legally replaced A with B. B has a translation with a caller-independent entry. |
| R3 | As R2, but the only translation of B was specialized for a different caller. |
| R4 | B is valid guest code with no translation. |
| R5 | The value is not a valid code address. |
| R6 | The pointer load itself faults. |
| R7 | The value is an import's published address. |
| R8 | The value is the interior of a translated function. |
| R9 | A predecessor discovered late reaches the call with a different value. |

Columns: first observable difference from the original program, whether the
full 64-bit guest address decides the outcome, checked access order, import
precedence, guest frame at the outcome, protected return, effects already
committed, and one class: **refuse build**, **missing coverage reported**,
**guest fault** or **execution preserved**.

## Call shapes

Verdicts are given per shape. The shapes are the seven rows of
[#153's census table](https://github.com/RecastIR/forge/blob/52036818671fa82b6c3c03a4326e0f5254681882/docs/research/application-workloads/a2-rec4-independent/README.md#decision-by-call-shape),
with [#151's rows](https://github.com/RecastIR/forge/blob/521bf0f88e30a78f4af013bc8ef122d3cde7d6a5/docs/research/application-workloads/a2-rec4/README.md#what-changes-the-decision)
mapped onto them. Both censuses count 134 Debug and 126 Release sites.

## Predictions

Each can fail. A failed prediction is reported as failed.

1. **P1.** rev.ng's recompiled output answers a miss with a failing default
   path. No completeness proof stands behind its dispatcher.
2. **P2.** Isolated functions are a fast path over a root dispatcher that
   keeps the whole guest CPU state in memory, so any translated block accepts
   any incoming state.
3. **P3.** Leaving that fast path on unexpected control flow depends on host
   unwinding in a way specific to ELF.
4. **P4.** Granting target identity at both anchor sites leaves TLS, startup,
   switch and service obligations open in both builds.
5. **P5.** The largest performance unknown is the cost of a caller-independent
   entry, not the cost of the lookup.
6. **P6.** On a link-register guest a lookup design generalizes only if
   returns are checked continuations. If every return is a lookup, the cost
   model changes.

## Verdicts

One verdict per call shape and a separate verdict on the broader
architecture.

* **Retain** — the current design matches the useful evidence, or every
  alternative fails a veto or adds nothing on C1 to C4.
* **Revise, conditional on** a named maintainer decision — an alternative
  survives the vetoes, removes a refusal without a new application-specific
  premise, and its costs under C5 to C7 are stated.
* **Insufficient evidence** — the committed evidence and pinned sources
  cannot separate the explanations.

Each verdict states its decisive evidence, its strongest objection and a
counterexample or reversal condition. The report ends with one follow-up, a
measurable application checkpoint and a stopping condition. The follow-up is
not begun.

## Limits of this study

One serial work stream. Read-only upstream access and committed Forge
evidence only. No prototype, script, source import, dependency change, build,
guest execution, private binary, provisioning, hosted job or native
qualification. Upstream source is read from temporary clones outside the
repository and cited by file, symbol and line at the pinned revision.

## Departures recorded after this commit

No criterion, veto, candidate, row or prediction was reworded. The
following were recorded as the evidence required them.

### How the results are laid out

1. **The outcome table is three tables.** The
   [comparison](comparison.md#outcome-tables) reports the class of each row,
   then the columns that do not vary by row, then the first difference, frame
   and effects for each kind of stop. Nine rows, eight columns and nine
   designs repeated the same cells many times. No row or column was dropped.
2. **K3 and K4 are each reported in more than one form.** The vetoes differ
   by form. K3 is x86recomp for a 32-bit guest, its x64 mode marked in
   progress, and N64Recomp. K4 is `root` alone and `root` with isolated
   functions, which are two branches of the same pipeline.
3. **The surviving ideas are ranked as combinations.** K4 is removed by its
   vetoes. K5 and x64-mode K3 could not be cleared from documents alone. The
   rule above ranks a changed design separately when *one* named change
   removes a veto. Here more than one was needed: checked guest memory, an
   attributed miss and no native jump. The combinations K0+K3, K0+K4 and
   K0+K5 take Forge's existing mechanisms for all three and are charged for
   what remains.

### Corrections to statements in this file

4. **rev.ng's license.** The project is GPLv2 as a whole because it links
   QEMU. Its own files are MIT. "GPL-2.0" in the pin table is incomplete.
5. **x86recomp had not moved.** On 2026-12-18 the head of its `main` was the
   pinned commit. "Upstream `main` has moved since" is wrong.
6. **One census table sums to 127.** Both drafts' data files count 134 Debug
   and 126 Release call sites. The shape table in #153's README sums to 127
   for Release. Its fourth row counts 36 uses of the cell `18170`: 35 calls
   and one tail jump, which a census of calls does not hold. This study
   counts call sites and uses 35 for the fourth shape.
   [Reconciliation](references.md#one-census-table-that-does-not-sum)

### Corrections to the plan that preceded this file

7. **Where the Debug walk stops.** The plan said the walk stops inside
   `getopt_long`. It stops at the call *to* `getopt_long` at `42a3` in
   `main` and never enters it. [Forge grounding](forge.md#the-stop) states
   it correctly.

### Work that appeared during the study

8. **#153 moved after its pin was verified.** The assignment names #153 at
   `52036818`, and every citation here uses that revision. At
   2026-12-18T12:54:58Z its branch gained `9d8e0d56`, which reports that the
   maintainer answered yes to #153's question in a working session and
   scopes an implementation under the name A2.REC.5. That commit was read
   as subsequent work. This study does not rely on the reported answer,
   and no verdict here was changed to agree with it. One fact from it is
   used: the tail jump in item 6.
   [What it says and what it changes here](references.md#work-that-appeared-during-the-study)

9. **A second draft of this assignment appeared.** #154 was opened at
   2026-12-18T13:32:06Z from another branch. It was found after this study
   was pushed and was not read.
   [Record](references.md#a-second-study-of-the-same-assignment)

10. **The follow-up was run after publication.** The count this study
    proposes was authorized on 2026-12-18 and added to the same pull
    request as [a separate note](../a2-rec5-callers/README.md). It keeps
    the constraints of this protocol: read-only, Markdown only, nothing
    built or executed. This study's text was first changed only to point
    at it. #154 gained commits in the meantime and was still not read.

### Amendments after the follow-up

11. **The count's amendments were applied on 2026-12-18.** Each amended
    passage carries a marker that links here. No verdict or
    recommendation changed. No criterion, veto, table row or prediction
    in this file was reworded.

| Where | As published | Now |
| --- | --- | --- |
| Comparison, the entry contract | Every member has an unknown caller from the start, which keeps discovery monotone (V8) | A member is entered with what its own body reads. Forge's independent entry would refuse at least 20 of 31. V8 is open for the filter. |
| Comparison, the per-site filter | A part of K0+K3 | Shown to be needed and new. Three members leave RAX undefined, and the table analysis meets every target. |
| Comparison, the set | #153's tables do not say which member is not a recorded entry | It is `__CTOR_LIST__`, which is data. 31 remain. |
| Comparison, the most consequential unknown | Three groups of caller-derived facts, their number recorded nowhere | Seven rules. No admitted fact lost per call site gained at the two cell targets. Address facts and each site's upper bound not counted. |
| Comparison, the fit with REC D6 and the ranking | The cost in proofs is unknown | None at the two cell targets. Still not ranked on cost. |
| Summary, what is left open and unresolved evidence 1 and 2 | The cost is unmeasured and decides between a guarded target and a set | Counted in part. The filter and the policy for a replaced pointer separate the two. |
| Summary, the reversal condition and decision 5 | Whether to authorize the follow-up | The condition fixed in advance was met, so the set is put to the maintainer |
| Summary, the last row of the recommendation table | Its cost in Forge is unmeasured | Counted on the register side only |
| References, P5 | The entry's cost is unmeasured | None at the two cell targets |

12. **An implementation draft appeared.** #156 was opened at
    2026-12-18T14:39:12Z on top of #153's branch. It was found before the
    amendments were pushed and was not read.
    [Record](references.md#an-implementation-draft-opened-after-the-count)

### Corrections after independent review

13. **An independent review was answered on 2026-12-18.** It is three
    comments on the pull request: sections A to D, an addendum on the
    caller count and a note on the updated head. Every item was checked
    against a primary source. Each corrected passage carries a marker
    that links to its entry in the [dispositions](corrections.md). No
    criterion, veto, candidate, table row, prediction or pin above the
    departures heading was reworded. That text is byte-identical to the
    published revision.

14. **The evidence base's ancestry was misstated in the pin table.** It
    says the base is "80 commits ahead of `main` at `2c834e19`, none
    behind". Against `main` at `2c834e19` the base is **30 commits ahead
    and 2 behind**, with merge base `827e96d7`. The two commits it lacks
    are `837e2765` and the merge `2c834e19` itself. The printed figure
    holds only against an older `main`, `b06c66cd`, which is an ancestor
    of both. The pinned commit and tree are correct and unchanged. No
    finding depends on the count
    ([commands](references.md#repeating-the-checks)).

15. **"Identity" has two senses, and the summaries used the narrower.**
    The term above means the destination "or a finite set that contains
    it". The study's headline, "yes for identity and no for coverage",
    meant only which single destination is taken. The definition stands
    as written. The results now say **exact target** for the one
    destination and **target set** for the list, and the headline reads
    "yes for the exact target and no for the target set". P4 uses "target
    identity" in the narrower sense, and its result is unaffected.

16. **V3 does not say which attribution it asks for.** It admits "one
    defined and attributed guest fault". Forge's control fault is defined
    and records its class. It records a call site only for a bounded
    table, and never the live value. The veto is not reworded. The
    comparison marks K2 as clearing V3 only if attribution to a class is
    enough, and leaves that reading with the maintainer. The same holds
    for the check K0 retains.

17. **Later revisions were read, as subsequent work.** #153's scope note
    at `9d8e0d56` and #156 at `c906f759` were read for the decision
    record. Neither is a pin, and no figure comes from either. Items 8
    and 12 above say this study did not rely on the first and had not
    read the second. Both statements were true when written and are
    superseded for the decision record only.

18. **Three more drafts appeared: #157, #158 and #159.** They were found
    when the open pull requests were listed again before the corrections
    were pushed. None was read.
    [Record](references.md#three-drafts-opened-while-the-corrections-were-written)

19. **Four entries in the table under item 11 are superseded.** That
    table is kept as written. Its "now" column says that no admitted fact
    is lost per call site gained, that the cost in proofs is none at the
    two cell targets, in two rows, and that the reversal condition was
    met. Each is a statement about admissions that never occurred,
    because both builds stop in recovery. The table below replaces them.
    Item 11 also says "No verdict or recommendation changed". That was
    true of the amendments it describes. It is not true of these
    corrections.

| Where | As published | Now |
| --- | --- | --- |
| Summary, the Debug cell shape | Revise, conditional on an open decision | Revise. Approved narrowly for a load-only cell per #153's scope note. Durable record owed. #156 synthetic only. |
| Summary, the Release cell forms | Revise on the same condition, as one rule keyed on the checked live value | **Insufficient evidence.** Outside the approval, without lowering or ordering evidence, with no measured refusal. |
| Summary, the headline | Yes for identity and no for coverage | Yes for the exact target and no for the target set |
| Summary, the reversal condition for a set of entries | Met, so the set is put to the maintainer | **Not met as defined.** No admitted fact could be counted. The set stays at insufficient evidence. |
| Summary and comparison, what a set costs | A table and a per-site filter, not proofs | Not established. Storage is bounded. Address facts, per-site eligibility, discovery order, code growth and run-time cost are open. |
| Summary, K0+K3 | The only design studied that preserves a legally replaced pointer | One of three combinations that do. The other two have no consumer in these builds. |
| Forge grounding and comparison, caller knowledge | A function reached through a lookup has an unknown caller | Withdrawn for a per-site set, which adds enumerated edges. Kept for an independent entry and a process-wide lookup. |
| Follow-up, its result | 0 admitted facts lost per call site gained; 49 and 47 entering sites | A static inference for one helper; 49 and 48 transfers, with the Release tail jump |
| Comparison, the K2 outcome column | Reported missing coverage | A guest fault attributed to its class only |
| Comparison, the cost tables | 32 entries, 512 B, at most 74 and 73 | 31 entries, 496 B, at most 73 and 72, under stated assumptions |
| Comparison and references, superset code size | 5.20 MiB and 4.58 MiB for the two builds | Withdrawn. The published ratio is to natively compiled code, not to the input. |
| Trace, rev.ng's isolated path | The return address is not written; two defaults are `unreachable`; indirect calls are left alone | The slot is unspecified in the emitted IR; three exits are `unreachable`; an indirect tail jump is an unchecked host return; discovery covers indirect calls |
| Trace and comparison, rev.ng's entry contract | Its published price is 3.20× against 2.25× | Not published. The paper credits LLVM's optimizations. |
| References, P6 | Held by argument, with one published figure in support | Held by argument only |

No verdict on the architecture changed. Two recommendations and one
reversal condition did, as the first, second and fourth rows say.

### Editorial pass

20. **An editorial pass was made on 2026-12-18, from `cdc5846d`.** It
    reopened no item and reworded nothing above this line. The
    follow-up's lead now agrees with the summary: the figure the
    follow-up was defined to report was not measured. The answer recorded
    in #153's scope note is described as a yes to one experiment. It is
    not production acceptance and does not reach the Release forms.
    "Approved narrowly", in the first row of the table above, is to be
    read in that sense. Observations of #156 are marked as of `c906f759`,
    and one dated note links its later revision `d7280ead`. #160 had
    appeared and was not read.
    [Record](corrections.md#editorial-pass)

Prediction results are in [References](references.md#predictions).
