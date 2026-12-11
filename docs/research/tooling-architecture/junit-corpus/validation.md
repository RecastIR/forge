# TOOL.2a local validation and resource record

Baseline: `cc558b9006bb65249f23e8e842377638cc35475d`, Linux x86-64,
Python 3.12. The checkout was clean before the dedicated task branch. TOOL.1
commit `603c2f3eabc6cda8c52c3e2d79e8d2894f404bdd` was not on main. No
native runner, application build or hosted allocation was used.

| Check | Result |
| --- | --- |
| Pinned source and selected archive/member SHA-256 validation | Passed inside replay, 27 source/policy paths, two original archives and five selected members. |
| `python3 -B docs/research/tooling-architecture/junit-corpus/replay.py --check-raw --self-test` | 39/39 complete, zero failed/unexecuted. Both deliberately wrong expectation and omitted required case rejected. |
| `python3 -B tests/integration/test_qualify_native_ctest.py` | 5 tests passed. |
| `python3 -B tests/differential/test_coverage.py` | 58 tests passed. |
| Relative Markdown links in corpus README | All resolved locally. |
| Python syntax | `python3 -m py_compile` passed. Its disposable bytecode was removed. |

Representative CI.5 local Dev XML is 682,309 bytes with 81 testcases; its
configured inventory is 94,312 bytes. The historical hosted Dev XML is
643,380 bytes with 79 testcases; the specialized Release XML is 347,369 bytes
with seven testcases. The current Dev report's selected deterministic streams
are included in the original archive, not duplicated as separate corpus files.

On this Linux host, 100 repeated in-process calls against the current Dev
input measured approximately 3.63 ms per ElementTree parse and testcase
discovery, 2.76 ms per full projection, and 3.23 ms per producer validation.
These were separate loops in one process, with warm filesystem cache and
uncontrolled background load; the faster projection loop does not establish a
parser speedup. The combined process maximum RSS was 111,428 KiB, including
archive loading and Python imports, so it is not isolated parser memory.
One separate full 39-case replay took 1.600 s wall, 1.132 s user CPU and
0.466 s system CPU, with 21,352 KiB peak child RSS. That includes 34 CLI
interpreter starts, XML parsing, lift validation, archive reads and harness
comparisons. It is not a native qualification timing or Go comparison.

The corpus files are under `docs/research/tooling-architecture`, outside the
three dynamic Go source inventory directories named in TOOL.1. No active
reader, host evidence, CTest, CI, lift inventory, qualification registry or
baseline file changed. The existing direct bindings remain 18/18 for both
`native_oracles.py` and `host_evidence.py`; a future replacement would need
reviewed successors and applicable producer evidence. This documentation and
test-only addition makes no such successor claim.

## A1.CPU.1 published branch applicability (December 11)

PR #104 head `ba5ef219f5344266fa62675b62f8e6370e04f00a` was published
as an open draft against main `cc558b9006bb65249f23e8e842377638cc35475d`.
GitHub did not report it merged when this supplement was checked. Its branch
does not change `native_oracles.py`, `host_evidence.py`, `lift_inventory.py` or
`lift-inventory.json`. It does change five frozen indirect or policy paths:

| Path | Original SHA-256 → A1 branch SHA-256 |
| --- | --- |
| `.github/workflows/ci.yml` | `5b76ccfeebe1f69659384d2a5b137e2bf41babf191b834bf6cd8947d326beb33` → `bb3c9b7dcfc1026f1c458a6b73305c6fab634f3928888e82f8c298e84b5ce25c` |
| `tests/CMakeLists.txt` | `156de11a9b0fc6d4a763192c9424b80202819943cd96dccc0b9221c99bc0b0d3` → `3cdd09c906a315f3d749311d05e7c27fd1fde97a79f2f116b9914750a921a50b` |
| `tests/differential/coverage_report.py` | `dfe2ccd36b35ec718abd10bac0a0195a768c987c74cbf61a3f527c3c01798aa9` → `b574aa81439a57de5e1df0b0505f21549d539dc8ed4178fe6d666ee5d3a3664a` |
| `tests/differential/qualification-associations.json` | `020a97b8db8ca2bf445bb1820277240c49235127b96f7f4383684a7712807817` → `6686bd61367f118fc3833ed2cb252bcbc42c7f21db23527030b82962e909ddb2` |
| `tests/differential/qualification-baseline.json` | `569d29566b445f6c7ccb9b9cb93f97aa343a7ff90a086ab864aa7018743dc116` → `b64cc255d564e1076e7ac25c3c2919e99f7ac8c0592b5cf3a71a0f29b69ade5d` |

The changed CMake configuration registers `imul_contract`, `imul_reference`
and `imul_observations`. The 81-case CI.5 local input remains an authentic
frozen baseline; it cannot be asserted to be the complete configured inventory
of a future A1 producer. The replay intentionally rejects PR #104's source
closure rather than silently substituting it. After A1 integration and its
applicable native receipt, add a **supplemental** current-configuration case
with exact report, inventory and source identities. Preserve all 39 original
cases and the historical 79-case receipt. No active qualification definition
or expected result was rewritten for the draft A1 branch.

TOOL.1 PR #103 was also open and unmerged at this check. Its updated head
`c9402d3d08b2e9d44e6dd66a5faae5cc337dd8d6` changed none of the 27
frozen corpus source/policy paths. Its eventual integration remains a distinct
baseline and publication dependency.
