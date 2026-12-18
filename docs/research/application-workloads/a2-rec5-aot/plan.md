# A2.REC.5 investigation plan

Can the guest choose a destination at run time while Forge guarantees execution with ahead-of-time (AOT) code alone? Give maintainers separate answers for the two frozen calls and for the compiler architecture. Record the tests of each argument before comparing results.

## In scope

1. Pin Forge [#150](https://github.com/RecastIR/forge/commit/31ee52a3ab5435cd0833cc8ba72d7efca48f7332). Check drift. Read #151, #152 and #153 separately. Reconstruct where each build stops, including what an earlier success would expose downstream.
2. Follow a call in [rev.ng](https://github.com/revng/revng/tree/bb735a4cc038168918d2d478d3e75d258bc669e2) from guest semantics to discovery, isolation, dispatch, return and failure. Trace the actual build path, dependencies and tests. Check it against the papers and artifact descriptions.
3. Give current Forge, shared analysis, a guard, function lookup, block dispatch, broader translation and meaningful combinations the same incoming states and observations. Check x64, a link register guest and a further decode or sequencing complication.
4. Price viable choices against both inventories. Report limitations, the strongest contrary case, a reversal test and **one** proposed application checkpoint with a stop rule. Verify source references and the published draft.

## Criteria fixed before comparison

| Test, in order | Evidence needed | Disqualifies the claim |
| --- | --- | --- |
| Scope and admission | Identify the allowed histories, destinations and entry states. Explain how the build accounts for every legal continuation, including later predecessors. | A list of discovered addresses, a profile or a clean first traversal stands in for closure. A narrower contract is called equivalent. |
| Transfer and return | Locate the first observable difference for unchanged A, legal replacement B, caller-specific B, missing B, invalid address, faulting load, import, interior entry and newly reachable edge. | A legal transfer gains a trap, a miss masquerades as a guest exception, a host pointer comes from untrusted guest bits, or state, ordered effects, fault or protected continuation changes. |
| Cost | Separate compiler work and peak live storage from emitted bytes, hot-path cost, lost optimization and uncommon paths. Use comparable denominators and state assumptions. | A timing from a different machine, input, phase or baseline decides the winner. Unknown cost stays unknown. |
| Portability and fit | Assign decode, state, memory, ABI, service, format and host obligations to owners. Account for migration and reversibility. | A hidden x64, ELF or host unwinding dependency is counted as reusable. A missing port is counted as demonstrated. |

A correct build refusal can still fail to advance the application. Report both judgments. Preserve measured, published, inferred and unknown quantities separately. Record any change of method and what prompted it here.

## Open questions for the evidence

- Which facts about a target must hold before publishing code, which can the transfer check, and which merely improve generated code?
- Can each candidate preserve a legal pointer replacement and all effects that follow it? Which independent blockers remain?
- Which observation would overturn each recommendation?

## Deferred to maintainers

All architectural decisions, policy changes, experiments, qualification and implementation. Use one read-only research effort on existing evidence. Keep Windows x64 to native macOS ARM64 AOT as the sole production path. Preserve admission, budgets, holds and quarantines. No new execution or hosted work.

## Evidence that changed the investigation

The [initial plan](https://github.com/RecastIR/forge/blob/07778ccae56454aa462f8351611a9d32e3ad3c6e/docs/research/application-workloads/a2-rec5/plan.md?plain=1#L1-L31) preceded the ranking. No disqualifier changed. The following findings changed how I applied the tests.

1. The two Debug studies stop at different boundaries. I separated the observed demand, frame query, main-only projection and PE-entry projection. I also counted a prefix crossing a caller separately from a proof of that callee's returning effects.
2. The 2019 paper describes an exception on a function-dispatch miss and a check on return. Reading the emitted switches required separate root, isolated, helper and external cases. The [diagram](dispatch.md) follows the actual defaults. A bare unreachable and a call to the abort helper do not have the same consequences.
3. A row in a translation table and eligibility to use that row can differ. I made the condition explicit as a [relation on destination and incoming state](comparison.md). I priced shared lookup storage separately from per-site membership, variants and the cost of validating callers.
4. The [later #153 scope](forge.md#subsequent-evidence-on-153) records the maintainer’s yes to a narrow Debug exception. I kept the supplied snapshot and assessed the change separately. Its Debug experiment also uses the name A2.REC.5. The [Release check](README.md#one-proposed-follow-up) proposed here is outside that scope. Neither experiment ran in this study.

## Pins and drift

Checked on 18 December 2026 against GitHub PR metadata, the latest PR listing and local Git objects. Each row links to its own immutable source. All four PRs were open drafts. The later #153 commit directly follows the requested one.

| Evidence | Commit | Tree | Relationship |
| --- | --- | --- | --- |
| [#150](https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/docs/research/application-workloads/qrencode-argv/README.md) | `31ee52a3ab5435cd0833cc8ba72d7efca48f7332` | `d1ea807f5152240c56dda8f72e56f3d846e6132a` | Only parent of this investigation, head of `codex/qrencode-argv-lifetime` |
| [#151](https://github.com/RecastIR/forge/blob/521bf0f88e30a78f4af013bc8ef122d3cde7d6a5/docs/research/application-workloads/a2-rec4/README.md) | `521bf0f88e30a78f4af013bc8ef122d3cde7d6a5` | `4b513f413627f21de801f9bacad32c948a2d8e0c` | On #150 |
| [#152](https://github.com/RecastIR/forge/blob/1269f9182dd6345993101a90b4e0402c195eb122/docs/research/application-workloads/a2-rec4-guard/README.md) | `1269f9182dd6345993101a90b4e0402c195eb122` | `e5802d5976ceaf2ecffd3c3b6d1fb522d489069d` | On #151 |
| [#153 as supplied](https://github.com/RecastIR/forge/blob/52036818671fa82b6c3c03a4326e0f5254681882/docs/research/application-workloads/a2-rec4-independent/README.md) | `52036818671fa82b6c3c03a4326e0f5254681882` | `8d046bddb7b5e1327a3a1b24f956b006298382ea` | Independently on #150 |
| [#153 subsequent scope](https://github.com/RecastIR/forge/blob/9d8e0d56012e747710d8d4a0a5078494d270cb84/docs/research/application-workloads/a2-rec4-independent/rec5-scope.md) | `9d8e0d56012e747710d8d4a0a5078494d270cb84` | `75423ac92d1f88d6a49e18e19c0e2787502476d5` | Same research branch |

`git log -1 --format='%H %T %s'` with each revision verifies the objects. `git diff --name-only` on each adjacent pair above within its branch confines the three studies to their own research directories and the index. No cherry-pick or change of baseline. `git diff --exit-code 5cce8b13 31ee52a3 -- compiler runtime tests` was empty. The repository default branch was `2c834e19d4447bebfe357259e9e3d32433e3f754`. The applicable [AGENTS.md](https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/AGENTS.md) was the sole tracked one at the base, blob `b2e603ae8b8a3104b42fd1a39f41f1f44410f7f0`.

The [rev.ng trace](discovery.md#source-boundary) records the independent dependency pins and upstream check. For [the other implementations](alternatives.md#function-lookup-in-two-working-designs) I used Awis13/x86recomp `1c90fe3a5dad37d0cca551fc9c8ab66a106ede1e`, N64Recomp/N64Recomp `598ce2080004a5672d604dceadbda436045307b7` and N64Recomp/N64ModernRuntime `e4342ae030a9d94aa97a81aafd3368ed7daa74df`. GitHub's Git tree for the last commit gives mode 160000, type commit and the stated recompiler SHA for `N64Recomp`. No claim about another runtime or branch. The [publications](literature.md) and web documentation are readings as of this review.

## Checking the counts

From the #150 tree. [Provenance](https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/docs/research/application-workloads/a2-1/evidence/provenance.json#L1-L18) identifies unchanged libqrencode v4.1.1 at `715e29fd4cd71b6e452ae0f4e36d917b43122ce8`. `shasum -a 256 tests/differential/workloads/qrencode/images.json` matches its recorded descriptor hash. The [recorded image identities](https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/tests/differential/workloads/qrencode/images.json#L1-L10) are Debug `5fba75f735ad237dea9bfe3f68b1fb71a32420fc852203d53d65e6bf8b77a4d5` (578,027 bytes) and Release `3eb8645c604d237ea41fe2b674798933a2b6ad5c599e8ac3cf2df648601365ca` (483,138 bytes). These identify the evidence. No private PE was opened or rehashed.

In `docs/research/application-workloads/a2-1/evidence`, `shasum -a 256 -c SHA256SUMS` passed for all four public files. Read the archive by named member only. Compare `tar -xOf receipts.tar.xz ./SHA256SUMS` to `tar -xOf receipts.tar.xz ./analysis/Debug/inventory.tsv | shasum -a 256`. Repeat for Release and for both `inspect.out` members. All four matched. The inventory digests were `31a5b84c40020e93aea8286e38e6fd50175dc004827c97b674e1add454d22201` and `4cb6ac8ada07b8b4b3c63ee108c41ff42a7c743acb0fe15f9ab06510df5e8fbb`.

To reproduce the [cost denominators](performance.md), pipe the same unmodified inventory stream for each configuration into each filter separately.

| Filter or field selection | Result, Debug / Release |
| --- | --- |
| `sed '1d' \| cut -f1 \| sort -u \| wc -l` | 28,239 / 24,556 distinct RVAs |
| `cut -f4 \| grep -E '^CALL' \| sort \| uniq -c` | 112 / 32 register, 22 / 94 memory and 1,312 / 1,232 relative |
| `grep -E '[[:space:]](CALL64r\|CALL64m)[[:space:]]' \| cut -f4,10 \| sort \| uniq -c` | 99 + 18 / 27 + 77 true candidate bits |
| `cut -f8,9 \| grep -E '^(direct\|initial-)' \| cut -f2 \| tr ',' '\n' \| sort -u \| wc -l` | 3,269 / 2,981 distinct listed targets. Narrow the edge filter to direct only for 3,108 / 2,829. |
| Assembly in column 7, before the annotation beginning with a space and `#` | Search RIP operands for hexadecimal or decimal numbers in the eight-byte cell RVA or preferred VA interval. Zero Debug matches, one Release displacement. Check the full row with `grep -E '^0x2880[[:space:]]'` on Release. |

I compared the 134 / 126 indirect rows to [#153's original sites](https://github.com/RecastIR/forge/blob/52036818671fa82b6c3c03a4326e0f5254681882/docs/research/application-workloads/a2-rec4-independent/sites.tsv?plain=1#L1-L261) by image, RVA, opcode and candidate bit. All agreed. Count non-dash targets, split comma lists and count again with and without duplicates. For [obligations](https://github.com/RecastIR/forge/blob/52036818671fa82b6c3c03a4326e0f5254681882/docs/research/application-workloads/a2-rec4-independent/obligations.tsv?plain=1#L1-L76), select column 13 true and sum columns 9 and 10 per build. For [the reloads](https://github.com/RecastIR/forge/blob/52036818671fa82b6c3c03a4326e0f5254681882/docs/research/application-workloads/a2-rec4-independent/reloads.tsv?plain=1#L1-L14), match site and load to the reversed column order in [#152](https://github.com/RecastIR/forge/blob/1269f9182dd6345993101a90b4e0402c195eb122/docs/research/application-workloads/a2-rec4-guard/audit.txt#L28-L44) and each site to a Release register CALL. All thirteen match. The crossed count plus three agrees with each reported saved-state count and sums to 663. The additional arithmetic is in the corresponding cost tables.

These checks reproduce selected counts and expose differences in definitions. They do not replay the authors' solvers, validate missing bytes or independently establish the graph. Rebased switch values, observer events, timings and synthetic outcomes are attributed to their sources.

## Verification and limits

- **Source self-review.** Rechecked the TCG exit flags, helper path, emitted switch defaults, opaque return store, split and invalidation behavior, catch and signal paths, QA filters and link commands at the stated pins. Rechecked both Forge proof boundaries, service ownership, lowering order and return marks. Inspected the later #153 changes separately.
- **Review of [`3370380f`](https://github.com/RecastIR/forge/commit/3370380fda8fe507f763b44b91a337b24d389d75).** Traced [a tagged aborting stub and a switch miss](dispatch.md#t-has-no-translated-guest-body) separately, compared the [indirect tail fixture](dispatch.md#an-indirect-tail-jump) with the 2019 trace, followed block deletion into LLVM and checked [load budgets on shared values](discovery.md#load-limits-on-shared-values). The Debug recommendation distinguishes the approved mismatch fault from equivalence on histories with a legal replacement. These are source and evidence checks only.
- **References.** Checked the local Markdown destinations and headings, the single new index link, GitHub paths and line ranges against the pinned file contents, table column counts and code fences. Rendered all ten study files with `pandoc --from=gfm --to=html5 --wrap=none --fail-if-warnings` and checked the resulting links, tables and code blocks. Opened the web references. These checks cover source locations and document structure. They cannot verify the behavior of a compiled artifact. The [historical cost calculation](performance.md#a-measured-compiler-tradeoff-on-the-same-inputs) uses the recorded observations only.
- **Scope and whitespace.** `git diff --cached --name-status 31ee52a3` showed ten research Markdown files and the index. `git diff --cached --check 31ee52a3` and `git diff --cached --check` passed. Checked the workflow triggers and used `[skip ci]`. The publication checks on the actual PR, head and tree necessarily follow the final commit.
- **Not run.** No replay of the studies’ scripts or benchmarks, toolchain preparation, format or lint target, build, test suite, guest or reference execution, sanitizer, hosted job or native qualification. The task is restricted to Markdown, read-only source inspection and existing evidence. No instruction form, observer, expectation or qualification baseline changes.
