# A1.2 entry conditions and comparison

**Disposition: blocked.** The source, [case receipts](../../../../tests/differential/workloads/zlib-adler32/corpus.json), [driver contract](../../../../tests/differential/workloads/zlib-adler32/README.md), [two PE identities and roots](README.md), Build receipts and [owner tasks](capabilities.md) are frozen. The upstream commit and all retained blobs can be verified offline. Start with the common immediate multiply. Re-inventory each affected PE and bind any successor evidence to the actual changed implementation. No Windows x64 or Forge-generated ARM64 execution took place in A1.1.

| Producer | Required operation and retained evidence |
| --- | --- |
| Actual Windows x64 | Verify the full PE hash and architecture for each configuration. Execute that exact PE through its normal Windows entry, capture raw binary stdout and stderr, exit status, process/observer identity and confirmed process retirement. The Windows serializing code is outside the selected computation. Retain toolchain, OS/build, machine, command, deadlines, raw records and capture status. The expected oracle and translated Linux build tools cannot supply this reference. |
| Native macOS ARM64 | For each Debug and Release PE, recover root RVA `1530` from the same bytes. Realize and run the baseline and `default<O2>` native products on an approved ARM64 host. Record Forge/toolchain revision, PE and corpus digests, entry RVA, target/layout, optimization, native product hash, host profile and observer identity. Obtain 10 ordered records independently for each of the four native products. |
| Differential / CI | Join by exact PE, case ID, input identity and producer role. Validate Windows against its complete frozen input and observations, then compare each corresponding native capture to Windows. Preserve returned status, stored status, checksum, full payload and both guards as separate facts. Require success from observer, process and settlement. Retain input bytes or lossless reconstruction, raw captures, execution durations and memory/resource receipts. |

The linked reference workspace occupies RVA `8040` in both PEs and has 11,184 bytes. For a native invocation, use the selected module's writable backing and the correct bound guest VA, or qualify an explicit bounded mapping under the existing MEM/EXEC contract. The observer must both initialize that backing and prove readback sees precisely the bytes the lifted loads/stores used. Passing a host pointer as RDX would not establish the guest association. Seed the entire workspace for every case. Native scalar operations, runtime checked copies and any temporary attachment must share the same occurrence, permissions and lifetime. The two scalar arguments and return value alone cannot encode the observation.

The smallest missing integration is one selected-root result adapter under the existing differential owner, with MEM/EXEC evidence for the bounded workspace route. Use the current runtime's register/enter/read/write/leave/detach contracts where applicable. An outer activation owns its stack, and the module owns image storage that can persist across calls. The observer owns its host buffers, takes its independent snapshot while the mapping is valid, and releases borrowed state before backing destruction. Confirm successful detach/instance destruction and process-group retirement even after faults, timeouts or short writes. Reinitialize persistent module bytes or use a fresh occurrence. Existing binary-stream comparison can compare the 111,950 expected bytes. The Wine-specific capture protocol has its own producer identity. [Runtime entry ownership](../../../runtime-architecture.md#function-level-entry-ownership) · [Existing differential boundaries](../../../../tests/differential/README.md)

A1.2 must demonstrate independent rejections for each of the following:

| Control | Required rejection |
| --- | --- |
| Flip only checksum bit 16 | Full-width value mismatch with the low eight bits equal and process exit still zero |
| Change one input byte or unused payload byte | Exact payload mismatch, even if checksum/status is kept unchanged |
| Change a leading or trailing guard byte | Guard mismatch with a valid checksum |
| Drop, truncate, duplicate or reorder a case | Incomplete or conflicting record set, including missing status, return value or buffer observations |
| Supply the wrong PE, configuration, host, observer, corpus or product | Reject identity before crediting a comparison, including a matching stream copied from another producer |
| Return valid bytes but with unconfirmed cleanup | Incomplete settlement; retain timeout/cancellation/retirement evidence as its own failure |

The two long cases must agree on the final checksum across the whole and chunked schedules. That check supplements the independent reference for each case. Publish outcomes separately for the two PE configurations and both native optimization paths. No change to the approved CI.5 budgets or active selection follows from preparing this handoff.
