# BUILD.0d.3 evidence-only checkpoint validation and limitations

December 10, 2026, Linux x86-64 Cloud workspace, Python 3.12. This is an
evidence/documentation review; no production code, workflow, selection,
watchdog, assertion, sanitizer setting or observation contract was changed.

| Check | Result |
| --- | --- |
| Exact commit ancestry and tested merge/tree comparison | Passed locally after fetching the actual tested merge object |
| `python3 -B docs/research/compilation-validation/build0d/verify-closure.py` | Passed; [retained audit](closure-audit.json), approximately 0.4 s wall time |
| `python3 -B tests/differential/qualification.py --structural-only` | Passed, exit 0, approximately 0.49 s; all eighteen active observation contracts unchanged. Historical/execution evidence is not replayed by structural-only mode. |
| Original baseline versus reviewed `tests/differential/native.py` | Identical; finding predates BUILD.0d |
| Reviewed implementation versus current production runtime/compiler/test/workflow trees | Identical; evidence-only applicability |
| `make format-check` | Not completed: CMake executable unavailable; make exit 2 |
| `make lint` | Not completed: lint preset unprovisioned; make exit 2 |
| Final-head ordinary CI | Not run; reserved until final changes and decisions |

The audit verifies both outer ZIP identities and exact member sets, all member
sizes/digests, CRC integrity, all seven earlier archive identities, ordinary
producer revision/run bindings, 79 successful CTests per role, 27 build/lift and
257 summary cases, 528 lift attempts per role, and retained aggregate acceptance
with thirteen required claims. It also checks three focused trial outcomes,
51 successful nested CTests, six closed-descriptor probes, direct-child and
group retirement, private-root retirement and sanitizer reconfiguration.

The original archives remain immutable. Native executables/full replay inputs
omitted by the original retention selections remain omitted; audit success is
not a fresh complete replay of native qualification. Original artifact digests
remain those in the source manifests, not newly manufactured producer identities.
The local audit script is a receipt check, not another qualification authority.

Initial audit development correctly stopped on a missing merge object, then
used an incorrect CTest XML shape and an older CTest summary-text expectation.
The merge was fetched, and checks were corrected to the actual retained JUnit
and CTest formats. These were local audit-development failures, not native
execution failures or new experimental observations. No native jobs were used.

Review of final scope must keep the ordinary and focused evidence in the final
PR, decisions pending until explicitly approved, historical failures failed,
and all original archive bytes unchanged. Owner correction and reviewed contract
successors remain blocking follow-up work in the existing BUILD slot.

This is the historical `b9b27c0` checkpoint. See [owner-correction.md](owner-correction.md) and [owner-validation.json](owner-validation.json) for subsequent correction validation; D01–D04 are now approved within their scopes.
