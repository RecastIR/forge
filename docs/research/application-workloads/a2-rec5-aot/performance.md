# What the two inventories let us price

[Findings](README.md) · [Published measurements and baselines](literature.md) · [Alternatives](alternatives.md) · [Checks](plan.md)

Labels matter. **Record** means a committed observation or a count of its rows. **Model** means reasoning over the reported graph, including potential paths. **Estimate** is arithmetic under stated assumptions. **Unknown** includes all native costs for the proposed Forge alternatives. Neither build has an admitted end-to-end baseline. A quick refusal is not the compile time of a working translator.

## Count the same thing

**Record.** Start with the [A2.1 layout and ledger](https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/docs/research/application-workloads/a2-1/inventory.md?plain=1#L7-L34) and [counting rules](https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/docs/research/application-workloads/a2-1/inventory.md?plain=1#L110-L146). Count every `CALL64r` or `CALL64m` once by RVA, including non-candidates. No tail jumps, direct calls through thunks, callback registrations, branch-only switches or repetitions at runtime. Keep the table's initial contents distinct from a claim about execution.

| Input | Debug | Release |
| --- | ---: | ---: |
| Virtual `.text` bytes T from RVA `1000` | 106,952 | 94,120 |
| Linear prefix bytes before constructor data | 106,912 | 94,080 |
| Distinct instruction row starts R | 28,239 | 24,556 |
| Direct calls, excluded | 1,312 | 1,232 |
| Indirect register + memory = all | 112 + 22 = **134** | 32 + 94 = **126** |
| Of those, old candidate bit set | 99 + 18 = 117 | 27 + 77 = 104 |
| Old unknown CALL rows, all / candidate | 16 / 11 | 32 / 27 |
| Initial relative switch slots / distinct target RVAs across 18 sites | 546 / 164 | 545 / 157 |
| Distinct direct transfer destinations, branches included | 3,108 | 2,829 |
| Union of direct and all initial guest target lists | 3,269 | 2,981 |

The last two rows count **addresses** for cost estimates. They cannot predict a basic-block count or rev.ng output. In particular they exclude implicit fallthroughs and do not add call continuations, model entries or every possible run-time target. LOCK can occupy its own MC row. Dead bytes and alignment code remain.

**Modeled classification, checked against both partitions.** [#151](https://github.com/RecastIR/forge/blob/521bf0f88e30a78f4af013bc8ef122d3cde7d6a5/docs/research/application-workloads/a2-rec4/application.md?plain=1#L7-L52) and [#153](https://github.com/RecastIR/forge/blob/52036818671fa82b6c3c03a4326e0f5254681882/docs/research/application-workloads/a2-rec4-independent/application.md?plain=1#L12-L44) group a few rows differently. [#153's reachable column](https://github.com/RecastIR/forge/blob/52036818671fa82b6c3c03a4326e0f5254681882/docs/research/application-workloads/a2-rec4-independent/census.py#L116-L130) copies the old static candidate bit. Its [service calculation](https://github.com/RecastIR/forge/blob/52036818671fa82b6c3c03a4326e0f5254681882/docs/research/application-workloads/a2-rec4-independent/obligations.py#L424-L448) instead uses owner membership in a modeled call closure. Neither is a hotness measure.

| Source of candidate | Debug sites | Release sites | Different evidence needed |
| --- | ---: | ---: | --- |
| Ordinary IAT | 84 | 65 | Adjacent / held / memory = 55 / 8 / 21 and 0 / 9 / 56. The latter nine include `174dd`. Validate binding independently. |
| Writable stream cell | 37 | 35 | One initial guest target in each. Release has 33 memory reads and two uses of one R13 load at `2c74`. The extra `1852` tail makes 36 transfers. |
| Saved import | 0 | 13 | Repeats one of the 17 IAT identities. |
| Table, reverse constructor + indexed | 1 + 4 | 1 + 4 | Five sites use 25 slots with repeats, only 13 distinct initial targets. |
| Remaining register calls | 8 | 8 | One stored math-error callback, four pointer chains or walks, three service results. No target derived by that census. |

Of 260 sites, 212 had specific ledger labels and 32 of the remaining 48 gained candidates. **126 / 118** sites have some candidate. The 244 candidates include unverified hypotheses. Expand [the per-site target column](https://github.com/RecastIR/forge/blob/52036818671fa82b6c3c03a4326e0f5254681882/docs/research/application-workloads/a2-rec4-independent/sites.tsv?plain=1#L1-L261) by commas, omitting dashes. Replacing five single counts with `8+8+4+4+1` gives **146 / 138** site–destination pairs. Deduplicate separately in each image to get **31** identities, comprising 17 import names, one stream helper and 13 guest table entries. The three names `WideCharToMultiByte`, `IsDBCSLeadByteEx` and `MultiByteToWideChar` account for four of these sites in each build and are missing from the [catalogue](https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/runtime/include/forge/service_signature.h#L639-L689). [Debug rows](https://github.com/RecastIR/forge/blob/52036818671fa82b6c3c03a4326e0f5254681882/docs/research/application-workloads/a2-rec4-independent/sites.tsv?plain=1#L132-L135) · [Release rows](https://github.com/RecastIR/forge/blob/52036818671fa82b6c3c03a4326e0f5254681882/docs/research/application-workloads/a2-rec4-independent/sites.tsv?plain=1#L221-L224)

There is a second, easily confused set. [#153's broader seeds](https://github.com/RecastIR/forge/blob/52036818671fa82b6c3c03a4326e0f5254681882/docs/research/application-workloads/a2-rec4-independent/sets.tsv?plain=1#L1-L35) comprise 25 known distinct relocated code values, four executable LEA values and three PE/TLS entries. Their union has **32 guest addresses**, 31 recorded starts. Here 31 counts guest addresses only. Of 99 / 98 DIR64 fields, 32 more have known data values and 42 / 41 lack a recorded value. At most **74 / 73** addresses result if every unknown contributes a distinct new code address. This is an upper bound on **this seed source only**. Arithmetic, application input, callback results and mid-instruction entry can escape it. Add up to 69 function imports separately, conditional on support. Do not sum overlapping inventories.

## Lookup storage

**Estimate.** One image, one base, one state contract per key, 64-bit host. Compare a packed sorted array of (8-byte guest VA, 8-byte trusted entry reference) with a dense vector of 8-byte references per **possible offset**. Null entries or a separate invalid handler are required for holes. Exclude container overhead, code, page rounding, relocations, jump veneers, service implementations, lifetime checks and per-site eligibility rules. These are explicit layouts for comparison. LLVM switches need not be arrays.

| Population | Entries Debug / Release | Sorted bytes Debug / Release |
| --- | ---: | ---: |
| Single stream target, or single saved service identity where applicable | 1 / 1 | 16 / 16 |
| Classified site–destination pairs without sharing | 146 / 138 | 2,336 / 2,208 |
| Same destinations shared, excluding site membership | 31 / 31 | 496 / 496 |
| Broader named seeds + all potential function slots | 101 / 101 | 1,616 / 1,616 |
| Same with every unknown contributing | 143 / 142 | 2,288 / 2,272 |
| All recorded function starts | 321 / 250 | 5,136 / 4,000 |
| Direct and initial destination union | 3,269 / 2,981 | 52,304 / 47,696 |
| All linear row starts | 28,239 / 24,556 | 451,824 / 392,896 |

- A direct constant guard can need **zero separate lookup data**. A stored 64-bit expected value per classified pair would take 1,168 / 1,104 bytes. The shared 496-byte array still needs per-site exclusions or proof that every entry accepts every corresponding state. For example, 31 choices fit one 32-bit mask per classified site, another 504 / 472 bytes before selecting the mask. A service token with a different lifetime needs its own resolution.
- The [x86recomp-like dense layout](https://github.com/Awis13/x86recomp/blob/1c90fe3a5dad37d0cca551fc9c8ab66a106ede1e/src/runtime/dispatch.cpp#L36-L60) needs `8T = 855,616 / 752,960` bytes even if only the recorded functions are present. Occupancy then is 0.30% / 0.27%. A checked 32-bit relative reference uses 427,808 / 376,480 bytes if reach, sentinel and relocation rules permit it. A dense vector beats a sorted 16-byte pair array on this storage measure above T/2 populated offsets. Sparse two-level pages trade a second read and directory for skipping empty ranges. A hash map needs a stated load factor, bucket and allocator layout before claiming a byte advantage.
- Dense indexing is constant work after validation. A balanced binary search of 321 or 250 entries needs at most 9 or 8 key probes, compared with at most 12 on either expanded branch population. Counts omit prediction and cache cost. A table indexed by absolute guest VA across sparse reservations is unnecessary. Never truncate the input to get these sizes.

## What the compiler has to do

**Record and model.** The compiler's staged steps and actual refusal points are [here](forge.md). Today's bounded Debug walk stops after 24/23. The following projections price different work. They must not be added to the observed counts.

- [Intra-function walks](https://github.com/RecastIR/forge/blob/521bf0f88e30a78f4af013bc8ef122d3cde7d6a5/docs/research/application-workloads/a2-rec4/comparison.md?plain=1#L65-L85) total 6,070/6,920 positions/edges for 37 Debug cell calls, 6,801/7,899 for 35 Release calls. 18 / 22 sites exceed at least one cap. [Through PE entry](https://github.com/RecastIR/forge/blob/52036818671fa82b6c3c03a4326e0f5254681882/docs/research/application-workloads/a2-rec4-independent/obligations.tsv?plain=1#L1-L76), filter to `reaches_entry=true`. All 37 / 36 stream transfers exceed **both** limits. The second population includes the tail. Summed prefix positions/edges are 21,872/24,732 and 18,575/21,263. The respective minima for positions and edges are 452/510 and 410/468. Distinct positions fall to [1,218 / 1,037](https://github.com/RecastIR/forge/blob/52036818671fa82b6c3c03a4326e0f5254681882/docs/research/application-workloads/a2-rec4-independent/summary.tsv?plain=1#L20-L73). This is potential overlap across unchecked demands. Neither multiplying caps nor treating one alias proof as universally reusable follows.
- Release demand k = 1…13 crosses [6 + 7(k−1) instructions](https://github.com/RecastIR/forge/blob/52036818671fa82b6c3c03a4326e0f5254681882/docs/research/application-workloads/a2-rec4-independent/reloads.tsv?plain=1#L1-L14) between save and reload. Add the producer, save and load to get 9…93 positions. Sum `13×(9+93)/2 = 663`. Counting edges between these positions gives 650. [F1](https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/docs/research/application-workloads/a2-rec2b1/application.md?plain=1#L35-L71) starts at the call and charges one incoming edge per demand state, giving [663 edges](https://github.com/RecastIR/forge/blob/1269f9182dd6345993101a90b4e0402c195eb122/docs/research/application-workloads/a2-rec4-guard/audit.txt#L28-L44). Same chain, different origin. The independent frame and switch work remains.
- [#151's reuse experiment](https://github.com/RecastIR/forge/blob/521bf0f88e30a78f4af013bc8ef122d3cde7d6a5/docs/research/application-workloads/a2-rec4/comparison.md?plain=1#L88-L105) cuts Debug raw visits from 1,263 to 973 while closing zero demands. A doubled fixed saved chain drops from 2,626 to 394 visits. Growing then rechecking costs 1,510 visits with sharing, invalidates 663 records and peaks at 93 live facts. [Charging construction and retirement](https://github.com/RecastIR/forge/blob/521bf0f88e30a78f4af013bc8ef122d3cde7d6a5/docs/research/application-workloads/a2-rec4/comparison.md?plain=1#L145-L185) instead gives 1,263 → 2,124 Debug units, 2,626 → 766 fixed, 2,626 → 3,022 growing. Retaining only the latest answer costs 446 fixed and 1,562 growing. These weights are sensitivity tests. Python timings and traced allocations cannot substitute for compiler wall time and RSS.

### A measured compiler tradeoff on the same inputs

**Historical record.** [#129's three revisions](https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/docs/research/application-workloads/a2-rec2b1/follow-up/README.md?plain=1#L13-L21) and [host](https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/docs/research/application-workloads/a2-rec2b1/follow-up/reproduce.md?plain=1#L11-L16) differ from #150's evidence context. This was a Dev group-construction comparison on an Apple M2 Max, macOS 26.7.3, Apple Clang 21 and LLVM 23.1.5. The [measurement boundary](https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/docs/research/application-workloads/a2-rec2b1/follow-up/README.md?plain=1#L88-L119) includes unwinding on refusal. Parsing, lowering, native execution and the separate trace probes are outside. I checked the image digests and recalculated medians from the [Debug](https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/docs/research/application-workloads/a2-rec2b1/follow-up/cost.json#L3196-L3549) and [Release](https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/docs/research/application-workloads/a2-rec2b1/follow-up/cost.json#L3550-L3903) samples.

| Preferred base | Integrated | Eager depth tracking | Depth on demand |
| --- | ---: | ---: | ---: |
| Debug recovery wall ms | 46.224 | 54.715 | 46.405 |
| Debug process high-water bytes | 11,698,176 | 11,845,632 | 11,812,864 |
| Release recovery wall ms | 15.204 | 26.024 | 22.471 |
| Release process high-water bytes | 7,258,112 | 8,118,272 | 8,126,464 |

For each arm and base use the 30 `samples` rows, excluding `warmup`. Sort each field and average ranks 15 and 16. Divide the first field by 1,000 for ms. The third field is lifetime peak RSS measured at recovery end. For paired savings, first subtract on-demand from eager by index. Median wall savings were 8.46 / 8.22 ms Debug and 3.50 / 3.37 ms Release at the preferred / alternate bases. All Debug arms stopped at `3c5d` on `atoi` in the earlier compiler. Release integrated stopped at `17901`, both other arms at `175d2`. Only the latter two did comparable extra work. Eager → on demand saved time on those refusals without a consistent RSS win. No end-to-end price follows.

The [largest Release saved walk](https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/docs/research/application-workloads/a2-rec2b1/follow-up/README.md?plain=1#L130-L144) retained 4,720 + 144 logical bytes, distinct from RSS. A [phase-sensitive reconstruction](https://github.com/RecastIR/forge/blob/521bf0f88e30a78f4af013bc8ef122d3cde7d6a5/docs/research/application-workloads/a2-rec4/comparison.md?plain=1#L129-L143) splits 93 PC pairs into 105 distinct transitions across analysis phases. Even free reuse at that granularity shrinks 1,326 visits to 210 while the independent 426 + 557 depth work stays. Equal unit weights give `(1326+983)/(210+983) ≈ 1.94` on those two terms. Changing the transfer algorithm could change both terms.

### Estimates for broader designs

Start from the same T and R.

| Approach | Build work and peak storage drivers | Emitted code drivers |
| --- | --- | --- |
| Singleton or bounded table | Existing demands, validation, caller propagation and replays. The proposed guard saves the prefix only for qualifying sites and still needs the writer/address scan. | One expected-value path, or a target arm per alternative plus checked bounds and shared bodies. LLVM can combine switches but no such lowering is assumed. |
| Shared analysis | Worklist updates times transfer and join cost, with per-revision object, byte, effect and origin facts. A larger may-set can trigger more body and image analysis. | Same as fresh analysis for identical answers. Better precision can shrink live alternatives or expose more code. |
| Function map | For example, the aligned `.data` + `.rdata` scan alone examines (496+19,360)/8 = 2,482 or (384+19,456)/8 = 2,480 windows at x64 width. Add metadata, weak entries, repeated CFG discovery and entry validation. | A table does not duplicate bodies by itself. Multiple calling contexts can need adapters or copies. Include unpredicted callees and import bridges. |
| Registered root plus isolated functions | Unknown number of harvested starts. Repeated value analysis, split and purge, temporary IR clone and per-function modules can coexist. Peak depends on simultaneous graphs and optimization scratch. | For R translated rows and one extra copy of fraction f, model R(1+f) row instances before lowering and simplification. At f = 1, 56,478 / 49,112 instances. Inlining or overlapping functions can exceed that scenario. |
| One attempt per text byte | T decode attempts, 3.79 / 3.83 per listed row. At most 15T = 1,604,280 / 1,411,800 byte examinations for one bounded x64 decode pass, ignoring reuse. IR creation, qualification and optimization are extra. | For valid supported fraction v and average b native bytes per standalone entry, use vTb plus chains, exits, padding and lookup. At v = 1 and b = 32, about 3.26 / 2.87 MiB. Doubling b doubles this term. These scenarios illustrate scale. |

The [later #153 proposal](https://github.com/RecastIR/forge/blob/9d8e0d56012e747710d8d4a0a5078494d270cb84/docs/research/application-workloads/a2-rec4-independent/rec5-scope.md?plain=1#L48-L78) makes a different one-time cost visible. For a raw four-byte displacement ending zero, one, two or four bytes before an instruction end, testing every in-section window entails at most `(T−3)+(T−4)+(T−5)+(T−7) = 4T−19` offset and suffix pairs, **427,789 / 376,461**. That assumes a single interval, no straddles, no pruning and one pass. Classification, literals, relocations and any fallback proof cost extra. One cached verdict for the shared Debug cell could serve 37 demands. The Release count illustrates the same geometry only. Those operand forms are outside the proposal. These cheap integer tests cannot be compared one for one with predecessor visits or weighed against a behavioral change.

T covers the virtual section including 40 bytes beyond the ledger in each case. Confirm actual executable extents, page tails, legal overlaps and loader writes before treating that as an exhaustive domain. For L simultaneously live translations costing m bytes apiece, the bodies alone occupy Lm. Batching can reduce L but retain global indices and reanalysis. A larger executable need not imply the same increase in peak compiler or runtime resident memory.

Do not reflexively attach every possible body to every call site for analysis. Crossing 134 / 126 sites with 321 / 250 functions gives 43,014 / 31,500 hypothetical relations. Crossing with T offsets gives 14,331,568 / 11,859,120. Even one 4-byte index per pair costs 57,326,272 / 47,436,480 bytes for the latter. A common entry invariant can avoid that materialization at the price of weaker caller facts. A fast lookup structure alone does not solve that compiler problem.

## Hot calls, rare paths and lost optimizations

The runtime comparison needs **executed transfers per site**. A static census cannot supply those weights. A startup-only lookup and a loop invoking a small callback millions of times merit different code. Actual counts, target distributions and branch correlations here are unknown.

- An exact target keeps the original access and guard, but can expose a direct edge, inlining, constant propagation, dead flag elimination, narrower spills and better alias information. An import can still dominate in string reads and bridge work. A specialized service may be faster than indirect lookup even when only one lookup is needed. A wrong guard policy cannot be priced as a successful fast path.
- A small switch can retain direct arms. More targets increase code and the union of modified state, and shrink the intersection of guaranteed outputs. A function map adds lookup, indirect prediction and a common calling convention. As a scale reference [the current managed record](https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/runtime/include/forge/process.h#L67-L84) has 16×8 register bytes, 16×8 mark bytes and 6+1 flag bytes. Writing and rereading all of those once is 526 logical bytes per crossing. This excludes stack, PC, status and other metadata. It is neither mandatory traffic nor a cache measurement. State can already be in place or stay in registers when proven unobservable.
- A root loop can avoid host recursion and keep internal branches direct. A dispatch join can introduce more predecessors, force state materialization and obscure constants. Isolation can recover optimizations and native call/return prediction, but exits may need spills, status tests and possibly stack work proportional to escaped depth. An explicit continuation stack trades that for lifetime management and memory traffic. Neither route can discard a live effect.
- A byte grid buys cold entry points and can chain common paths. It also stresses compilation, instruction cache, TLB, register pressure and indirect return prediction. The [published comparisons](literature.md) show sizable gains from isolation or layout under their own conditions. Multiplying the qrencode PE size by an ELF benchmark ratio would confound instruction mixes, libraries, ABI, host, checks and the reference denominator.

**Break-even model.** Subtract common guest work. Let H be the cost of checking the preferred route, D the residual direct cost, G the cost of a general compatible route without prediction, M the extra cost of missing the prediction, and p the fraction taking that general route. Then

```text
general cost per transfer    G
predicted cost               H + (1−p)D + p(G+M)
prediction wins when         p < (G−D−H)/(G+M−D)    if G+M>D
```

For illustration only, H=2, D=1, G=9 and M=12 arbitrary cost units give a 30% threshold. Costs at 1%, 10% and 50% are 3.2, 5 and 13. If the slow route requires much more state, M=92 moves the threshold to 6%. If H+D already exceeds G and the denominator is positive, no mix pays. A missing translation has **no** acceptable frequency. Only transitions to another correct AOT implementation count in p.

## How to resolve the consequential unknown

The uncertain crossover is the frequency and cost of leaving a specialized region **with enough state to resume correctly**. This is a measurement specification for evaluating any future eligible implementation. It supplies no authorization.

Require identical admitted workloads and an independent guest oracle first. Compare a direct or finite baseline where applicable, the same qualified entries behind general selection, and those entries with guarded specialization. Separate a wider-coverage result when the baseline cannot run. Hold the PE digests, load bases, input set, services, CPU features, native machine, toolchains, optimization options and resource limits fixed. Include repeated A, alternating A/B, a legal rare B, a new predecessor and failure cases. Keep training inputs apart from evaluation.

- Compare ordered guest observations before timing, including target, return, state and origin masks, memory effects, first failure, service effects and terminal result. Any divergence, unclassified miss or unobserved required effect disqualifies a performance claim.
- Attribute build wall and CPU time by recovery, proofs, IR, optimization, emission and link. Count unique and repeated work, invalidations, live facts and peak RSS separately. Report native text, cold code, tables, relocations and total file size, then peak resident and active pages separately.
- In a counted run record dynamic calls by site and target, path, miss cause, bytes materialized, depth and return. Use separate uninstrumented paired runs in interleaved order, cold and warm. Report distributions and uncertainty, cycles per transfer and per workload, branch and cache counters where available. Include setup, recovery of execution state and any profile collection separately. A benchmark timing without evidence that the intended path ran cannot resolve the crossover.
