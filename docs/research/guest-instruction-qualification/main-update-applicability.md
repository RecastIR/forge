# Concurrent main update: bounded applicability audit

## Revisions and scope

The CPU.3a instruction audit remains pinned to **`34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f`**. During the hosted pilot retry, main advanced to **`b2a44e51a89b0093dcbe1584e7ca401eb0993846`**, the merge of MEM.2a.3, PR #59. This addendum examines that exact delta. It does not advance the historical audit or any inherited comparative research baseline, and it establishes no instruction qualification.

The [source inventory](../guest-instruction-qualification-sources.json) keeps the original 82 revision/path identities at `34ce8ca` and adds a separately scoped project entry containing all 25 changed paths at `b2a44e5`. Each entry records its Git blob, SHA-256, byte count and line count. There are 107 revision/path identities, covering 104 distinct paths. The added entry identifies this source audit; it is not an execution receipt. Actual producer revisions and execution outcomes remain in [captures.json](captures.json).

## Intersection with the original audit

The exact main delta contains 25 changed paths, including two added files. There are no changes under `compiler/`, `runtime/include/`, `tests/fixtures/`, `tests/differential/fixtures/` or `.github/`. The original differential manifest and expected observations also remain unchanged.

| Original scope | Intersection with the main delta | Consequence |
| --- | --- | --- |
| 39 files in [support-inventory.json](support-inventory.json) | **0 changed; 39 identical** | The 49 source-selected categories and their decoder, validation, recovery, proof, lowering and fixture associations remain a truthful bounded source inventory at `b2a44e5`. |
| 82 identities in the original research source inventory | **3 changed; 79 identical** | Preserve the historical identities. Apply the new memory ownership description and additive runtime test registration below when discussing `b2a44e5`. |
| Production instruction implementation and original instruction fixtures | No changed paths | No added instruction form, changed encoding selector, new flag rule or new instruction evidence follows from this merge. |
| Runtime memory implementation | Changes outside the original 39-file support scope | Source equality of instruction selectors does not establish equality of all execution-context behavior. Runtime effects require the separate analysis below. |

The three overlapping paths have these exact Git blob identities; full SHA-256 values and sizes are in the source inventory:

| Path | Blob at the historical baseline | Blob at `b2a44e5` | Change |
| --- | --- | --- | --- |
| `docs/design-guide.md` | `7dd1bcb8e529f5f729a0ec3d481ef29d7d7fb7dd` | `2de50e82c0f2327d47eb4d80add1f859b1611aa1` | Extends core address-space ownership to page-state runs and backing-relative realization; requires prepared transactions. |
| `docs/guest-memory-architecture.md` | `4ca74e4a7060fb4c67734c32a37533d255685398` | `8a8f1f0d3f5b2ee065b88f9103787fa1cab71bb7` | Records implemented MEM.2a.3, its alias contract change and remaining failure-precedence gap. |
| `tests/CMakeLists.txt` | `64c6e29091a6979e37c1b4d3383f2045ff8ff93b` | `6be96597d12c5e12183e223a96e28b156e7de90a` | Adds the query instrumentation object and page-state source to `runtime_contract`. Existing test names and regression gates are unchanged. |

The [updated design rule](https://github.com/RecastIR/forge/blob/b2a44e51a89b0093dcbe1584e7ca401eb0993846/docs/design-guide.md#L51-L59) and [runtime test registration](https://github.com/RecastIR/forge/blob/b2a44e51a89b0093dcbe1584e7ca401eb0993846/tests/CMakeLists.txt#L1-L30) support these classifications. All 49 categories retain `admission_status: restricted`, `admission_basis: source_audit` and whole-category `qualification_status: unknown`. The encoding denominator and unknown remainder remain unchanged. Passing an inventory check does not promote a category.

## Memory and execution claims affected

**Authority moves within core.** `AddressSpace` now owns sparse `PageRun` records for commitment and permissions, `RealizedRange` records keyed by backing identity and offsets, and `OmittedRealization` records keyed by allocation identity. `ProcessImage` lends immutable `ImagePageFacts`; its mutable `PageProtections` overlays are removed. Effective access intersects a view's ceiling with committed page-state permissions. Stack marks remain separate execution-safety metadata. This updates the runtime memory authority behind the inventory's `MEM` restriction, without changing instruction selectors. [Records and ownership](https://github.com/RecastIR/forge/blob/b2a44e51a89b0093dcbe1584e7ca401eb0993846/runtime/src/core/address_space.h#L223-L371) · [Process facts](https://github.com/RecastIR/forge/blob/b2a44e51a89b0093dcbe1584e7ca401eb0993846/runtime/src/core/process_image.h#L44-L56)

**Access and publication become explicit transactions.** Initial runs partition each allocation, with `Unknown`, `Reserved` and `Committed` distinguished. A row contradicting reserved source bytes is rejected before publication. Checked transfers validate every requested byte before staging realization, reserve the needed capacity, then publish realization and transfer bytes. Reads as well as writes consult page runs. Removal erases the corresponding runs and realization before backing release. These are changed mechanisms that a future managed-memory qualification case must identify; they are not new general VM operations. [Initial runs](https://github.com/RecastIR/forge/blob/b2a44e51a89b0093dcbe1584e7ca401eb0993846/runtime/src/core/address_space.cpp#L286-L344) · [Removal and access checks](https://github.com/RecastIR/forge/blob/b2a44e51a89b0093dcbe1584e7ca401eb0993846/runtime/src/core/address_space.cpp#L610-L723) · [Checked transfer](https://github.com/RecastIR/forge/blob/b2a44e51a89b0093dcbe1584e7ca401eb0993846/runtime/src/core/guest_memory.cpp#L149-L297)

**The scalar boundary remains restricted.** The process scalar resolver still accepts at most eight bytes, requires one non-stack native segment with appropriate permissions, and classifies a fully accessible cross-row scalar as unsupported. A write resolution publishes logical realization before returning a pointer. That effect can remain even if the generated store or a later atomic alignment check does not complete. Realization therefore cannot stand in for an observed changed memory range or a committed machine store in CPU.3a's comparison model. The `MEM` and `ATOMIC` restrictions remain necessary; this merge does not qualify general unaligned atomics, cross-row scalar execution or fault resumption. [Resolver and boundary report](https://github.com/RecastIR/forge/blob/b2a44e51a89b0093dcbe1584e7ca401eb0993846/runtime/src/core/guest_memory.cpp#L414-L516)

**Writable aliases have a deliberate observable change.** Realization now follows backing bytes. A writable view of bytes realized through another view can report `PAGE_READWRITE`, where the previous guest-VA overlay reported `PAGE_WRITECOPY`; this also changes the old protection returned by an applicable `VirtualProtect`. Read-only permissions remain read-only. The upstream contract states that emitted PE artifacts do not place a backing's same bytes at different guest VAs, and identifies the affected descriptor-alias scenarios separately. These API observations belong to the MEM/Win32 profile, not an arithmetic definedness mask. [Alias contract and before/after observations](https://github.com/RecastIR/forge/blob/b2a44e51a89b0093dcbe1584e7ca401eb0993846/docs/guest-memory-architecture.md#L1590-L1618) · [Alias regression source](https://github.com/RecastIR/forge/blob/b2a44e51a89b0093dcbe1584e7ca401eb0993846/tests/unit/runtime_page_protection.cpp#L198-L287)

**Resource-failure precedence has a documented remaining gap.** Some `VirtualQuery` target descriptions and `VirtualProtect` previous-protection results depend on staged realization. If staging cannot allocate, `FORGE_RT_RESOURCE_EXHAUSTED` can replace the earlier unsupported outcome. A result-byte guest fault ordered after the target description can be displaced similarly. Neither outcome publishes effects. CPU.3a must preserve this distinction in outcome evidence, not normalize the outcomes together or infer equivalence from selector equality. The accepted MEM follow-up owns the allocation-free precedence question. [Transaction ordering and remaining gap](https://github.com/RecastIR/forge/blob/b2a44e51a89b0093dcbe1584e7ca401eb0993846/docs/guest-memory-architecture.md#L1527-L1563) · [Service ordering](https://github.com/RecastIR/forge/blob/b2a44e51a89b0093dcbe1584e7ca401eb0993846/runtime/src/compat/win32/virtual_query.cpp#L38-L140)

## Changed-path accounting and evidence limits

| Changed source group | Paths at `b2a44e5` | CPU.3a applicability |
| --- | --- | --- |
| Core memory authority: 8 | `runtime/src/core/address_space.{h,cpp}`, `guest_memory.cpp`, `image_query.cpp`, `page_protection.{h,cpp}`, `process.cpp`, `process_image.h` | Runtime page-state, access, realization, transaction and query behavior above; no new architectural register snapshot. |
| Compatibility adapters: 4 | `runtime/src/compat/crt/crt_parameters.cpp`; `runtime/src/compat/win32/{startup_info,virtual_protect,virtual_query}.cpp` | Multi-output preparation and service-specific ordering now use the address-space transactions. |
| Tests and test support: 8 | `tests/CMakeLists.txt`, `tests/support/address_space_test_access.h`, `tests/unit/{runtime,runtime_address_space,runtime_memory_query,runtime_page_protection,runtime_page_state,runtime_process_admission}.cpp` | Added source evidence for partitions, alias realization, sparse queries, retirement and allocation failures. No test execution is claimed by this addendum. |
| Documentation and quality ownership: 5 | `docs/{design-guide,guest-memory-architecture,runtime-architecture}.md`, `runtime/README.md`, `cmake/analysis-owners.json` | Documents the same boundary and registers the new test/query instrumentation for analysis. |

The new [page-state suite](https://github.com/RecastIR/forge/blob/b2a44e51a89b0093dcbe1584e7ca401eb0993846/tests/unit/runtime_page_state.cpp#L808-L829) and [failure-precedence tests](https://github.com/RecastIR/forge/blob/b2a44e51a89b0093dcbe1584e7ca401eb0993846/tests/unit/runtime_process_admission.cpp#L854-L1131) are relevant reusable test sources. They do not retrospectively turn the original CPU.3a categories into qualified forms. The target pilot's source-bound receipt must independently state whether its actual producer includes this merge, and its baseline and O2 observations must remain separate. Historical failed DLL captures remain failures at their original producer revisions.

MEM continues to own memory authority, alias realization and resource accounting; CPU.4 owns instruction memory-event qualification; CPU.2/EXEC own execution-state and transition observations. This addendum chooses no memory-ordering policy, changes no execution-state ABI and adds no architectural-state authority. It also does not establish any performance result from sparse source structures.

## Reproduction

From the repository root, with both commits present:

```sh
git diff --name-status 34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f b2a44e51a89b0093dcbe1584e7ca401eb0993846
python3 docs/research/guest-instruction-qualification/inventory.py --target b2a44e51a89b0093dcbe1584e7ca401eb0993846
python3 docs/research/guest-instruction-qualification/validate_sources.py
```

The support check verifies the 39 historical identities and their equality at the named target; the source check verifies both independently pinned project entries and their citations. Neither command runs a guest instruction or assesses complete semantic applicability. The 39/82 intersections are obtained by intersecting each original inventory's paths with the first command's changed paths. Actual pilot execution and current producer-source applicability use the separate [evidence validator](validate_evidence.py).
