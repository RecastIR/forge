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
