# TOOL.R7-Q2a.1 · Retained negative-suite evidence

**Recommendation for independent review — ACCEPT the bounded correction.** F1 remains accepted. Disposition D remains in force.

[Reproduction](reproduction.md) · [Checksums](SHA256SUMS) · [Q2a evidence](../tool-r7-q2a/README.md)

## Finding and correction

The reviewed reader accepted all eight synthetic contradictions or omissions below. Each fixture passed both readers before alteration. Every alteration preserved the acquisition and retirement receipts in the enclosing test history. The corrected reader rejects all eight at the intended boundary.

| Witness | Corrected rejection |
| --- | --- |
| Invocation names digest A, variant and executable agree on B | Invocation executable identity |
| Invocation and variant agree, executable bytes differ | Retained executable identity |
| Invocation and executable agree, variant names B | Invocation executable identity |
| Baseline and O2 executables exchanged | Retained executable identity |
| Required executable removed | Required artifact presence |
| Modified build input bytes changed | Build input identity |
| Required case result removed | Required result presence |
| Required nested suite removed | Required suite presence |

[Witness observations](evidence/witnesses.json) · [Witness driver](witness.py)

The reader derives the required paths and outcomes from the scheduled occurrences. It checks nested case histories against their exact parent test slices, ties each variant to its own build and execution, and hashes regular retained files under the evidence root. A repeated single-case run replaces the suite index. Each earlier case result and its products still belong to their own occurrence.

| Reviewed observation | Required evidence and applicability |
| --- | --- |
| Changed return, truncated right operand, byte stride, unsigned word | Retained case and suite records, canonical IR, modified inputs for the planned variants, optimized O2 IR, and both executable products. The affected variants report stdout mismatch. |
| Invalid IR and missing wrapper | Retained case and suite records, canonical IR, and modified build inputs for both variants. Both builds fail before execution. The missing-wrapper O2 link control also retains the optimized intermediate and verifies its expected marker. The failed build record has no compiler-output digest for that intermediate. |
| Closed loop and invalid operands | Retained case and suite records and both built executables, including the executable whose launch times out or exits unsuccessfully. The closed-loop baseline uses modified IR. The timeout receipt records settled retirement and the original timeout disposition. |
| Conventional startup rejection | Sixteen startup v3 result records at their scheduled config and fixture paths, each with its original translation rejection and exact command slice. The startup probes and their temporary products remain transient. |
| Stale PE | Required case and suite records enumerate pre-execution reference rejection with empty history. Native products and IR are inapplicable. |
| Repeatability, instrumented linking, suite link isolation, probe cases and diagnostic-only controls | The invocation and retirement evidence survives. Where launches reuse the same temporary executable, their acquired identities must agree. The private products, temporary nested results, and diagnostic-only work directories are transient. |

Local mandatory recording and workflow admission use the same reader as coverage reconstruction and aggregate qualification. The action now retains direct baseline and O2 variant IR inputs alongside the executables, canonical and optimized IR, and JSON that it already selected. Local mandatory recording emits the same startup rejection JSON as publication. A fixture assembled from the action globs passed from a different directory and failed aggregate reconstruction when its modified IR was omitted. The archive can be verified using its own paths and bytes. The trusted producer still attests to transient bytes and to the build's transformation from the recorded source to optimized IR.

## Verification

On Darwin ARM64, the 24 focused controls and nine new omissions passed. Eleven affected Q2/Q2a omission controls were replayed in intact and altered modes. Both historical bundles retain all 25 prior controls and pass their checksums and pinned receipt replay.

| Requirement | Focused control |
| --- | --- |
| C01–C07 | Consistent, contradictory, swapped, missing, and modified artifact witnesses |
| C08–C12 | Compile and link failure, settled timeout, harness exit, signal probes, transient reuse, and required-product presence |
| C13–C16 | Required case and suite, foreign file and substituted history, replaced suite index, startup generation and completeness, and stale non-launch |
| C17–C18 | Same acquired receipt across artifact contradictions, action-selected download and aggregate refusal |
| C19–C20 | Historical checksum and receipt replay, live reservation and unconfirmed retirement refusal |

[New omissions](evidence/omissions.json) · [Affected prior omissions](evidence/retained-omissions.jsonl) · [Check results](evidence/checks.json)

The measured Q2a producer is `6aa3e561faf259dd6cd56a8614bec52921e1a957`. The correction producer is `8605686101f33480c2cfcef4ef530fef8f260eca`. The reviewed head is `9cd7c5de181c1791d5a5c73319f3993c93f08023`. The consolidated candidate stays at `d2b5e9850d423aacb5df9c34719a29a76c9d3e6c` and the main reference at `827e96d753a96bbbc25a75735c802431c7b38947`.

| Selection | Q2a | Q2a.1 |
| --- | ---: | ---: |
| Reviewed files | 1,941 | 1,942 |
| Guarded files | 1,822 | 1,823 |
| Guard directories | 264 | 264 |
| Application | 1,820 | 1,821 |
| Ordinary applicability | 1,038 | 1,039 |
| Pilot | 853 | 854 |
| Worker compilation inputs per target | 54 | 54 |
| Prospective common source map | 338 | 339 |
| Stale active observation contracts | 29 | 29 |
| Dependent form links | 36 | 36 |

The nine inherited coverage failures and four inherited qualification-evidence failures match the pinned baseline and archived normalized logs, including the exact assertion expressions and results. The separate A1.2 mismatch matches the previously observed assertion and diagnostic in the static Git-object comparison. The A1.2 attribution remains static. The offline sealed tooling replay renewed the launcher identity and reproduced the same native worker identity.

[Source selections](evidence/sources.json) · [Prospective identities](evidence/prospective.json) · [Regression attribution](evidence/regression.json) · [A1.2 static attribution](evidence/preflight.json)

## Decision register

| Decision | Disposition |
| --- | --- |
| D-H | Historical cause remains unresolved. |
| D-I | Recommend acceptance for independent review of the focused reader correction. F1 remains closed. |
| D-F | Withhold qualification pending explicit maintainer acceptance and separate future authorization. Disposition D remains in force. |

The recorded validation covers synthetic evidence, focused readers, offline tooling and source checks. The full negative suite, qualification campaigns, and supplementary Linux workload checks remain outside this evidence. The existing wire generations, ownership boundaries, all seven BUILD1-NATIVE obligations, and both BUILD1-INTEGRATION obligations retain their prior dispositions.
