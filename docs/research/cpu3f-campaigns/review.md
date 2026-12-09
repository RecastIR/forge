# CPU.3f independent implementation review

The qualification-scaling work stream independently inspected the campaign
generator, execution/accounting path, three test-only templates, artifact replay,
and compact carry-chain reduction. The campaign implementation work stream fixed
the findings below before retaining its final captures. This review did not
change production semantics or widen instruction admission.

| Finding | Implemented correction |
| --- | --- |
| A non-Unicorn record with no batches and only unattempted inputs could assert completed status. | Derive interrupted status from missing observations and require complete per-configuration accounting before reporting required execution complete. |
| Hashing only listed artifacts allowed required payloads to be omitted; supplied specimen bytes were not bound to the retained executable. | Require the common payload inventory, exact committed assembly source, PE/DLL function extents and bytes, retained instruction order, and input/output artifact identities for each compilation stage. |
| Target and supplemental batches needed stronger executable/configuration binding. | Bind actual command transcripts to the retained executable and its specimen/variant; validate independent baseline/O2 stages and require native or historical producer provenance when those executions exist. |
| Historical provenance was conditional on the field being supplied, and supplemental ELF body equivalence was checked only during capture. | Require provenance whenever historical batches exist and revalidate original producer receipts and specimen bytes; replay retained ELF symbol/text extraction and compare every selected ELF body with the PE body. |
| Reduction replay trusted metadata not essential to executing the final mutant. | Reconstruct the generating campaign and original index/input; check source, initial state, exact original and mutated bytes, original and reduced observed results, budget and the same nonempty mismatch category. |
| Final storage failure could remove the progress checkpoint before successful validation. | Keep the incomplete checkpoint until the capture has been retained and validated. |
| Packed result/flag projections could misstate zero-result diversity; an explicit count of zero selected the default. | Extract semantic result bits for diversity and reject explicit invalid counts. |
| A changed recorded Unicorn identity could survive capture rehashing. | Require the pinned package/core/model and fresh-instance ownership identity for attempted reference configurations; add a direct rejection control. |

The three new bounded templates consume defined architectural state. The carry
chain initializes both high halves before ADD establishes CF for ADC. The SUB
template captures its result and defined flags before subsequent instructions
clobber them. The alias template defines the full parent before partial writes
and full-width consumption. The original seven bodies continue to use their
existing independent expectation owner. No mutable emulator instance reuse was
introduced.

The failure-reduction demonstration remains specifically the executed test-only
carry-chain mutation. It is not a general reducer for arbitrary target crashes
or newly generated instruction streams. Historical Linux target replays remain
supplemental and cannot replace required current macOS baseline/O2 or native
Windows reference cells.

## Historical preservation audit

`python -B docs/research/cpu3f-campaigns/audit_preservation.py` completed against
merged CPU.3e.1 baseline `7fce6b2d246a72bc553bd00d5039f58a62e62135` and wrote
[`preservation.json`](preservation.json). It compared actual Git blob bytes with
the working files, rather than relying only on an unchanged filename inventory.

The audit preserved all 117 existing CPU.3a–CPU.3e.1 research/report/evidence files
and 448 production, fixture, reference, integration/support and build-definition
files in its explicit scopes. It records the intentionally changed shared
history owner and its tests separately. All 138 original contract objects and
all prior transition records remain equal. The only active replacements are the
five declared managed v4→v5 successors; after substituting those identities, all
26 original claim definitions, their 139 obligations and associations are equal.
There remain 18 active contracts.

All 18 named hosted requirements are equal and ordered identically. Every
existing hosted job identity remains, all non-quality job blocks are byte-equal,
and the workflow delta consists only of the two bounded control commands and
their comment within the existing Linux quality step. Thus the macOS allocations,
Dev/Sanitize responsibilities and combined acceptance gate remain unchanged.

The CPU.3e report is byte-equal, still failed and explicitly nonqualifying. Its
four original failed REP experiments retain their zero-count expectation,
baseline `guard 3` outcomes, O2 outcomes, and full experiment identities. The
historical archives and fixed-choice diagnostic records are unchanged. This
audit is preservation evidence; it does not claim a fresh native execution or
resolve the opaque incoming-RDI discrepancy.
