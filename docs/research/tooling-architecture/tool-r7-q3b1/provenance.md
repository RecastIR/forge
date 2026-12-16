# Q3b.1 independently bound producers

The [Q3b method](../tool-r7-q3b/provenance.md) is unchanged. [impact.py](impact.py) imports the original [reconstruction](../tool-r7-q3b/impact.py) as a module, without changing it:
- it restores the 28 Q2a maps, verifies the Q2a.1 deltas and adds Q4a's package files and guarded directory;
- it requires all 28 hashes, the prospective map and the Q4a tools tree to match the integrated base before it considers the candidate.

The Q3b.1 audit adds:
- a clean `.github` precondition;
- an exact `.github` delta, which must be the native workflow alone;
- a committed preimage and replacement check for the workflow in each selection that already held it.

No live worker, archived executable or hosted job is used as a verifier.

## BUILD

The producer and trusted reader select the same 34 inputs as in Q3b. The selection rules are unchanged. Three of those inputs changed bytes in Q3b.1:

| Input | What changed |
| --- | --- |
| `internal/reservedwait/owner.go` | Admission and the hard boundary |
| `internal/reservedwait/owner_test.go` | New admission and boundary tests |
| `internal/reservedwait/testkit/script.go` | New boundary scripts |

The independent selector hashes the Git tree and compares the result with [the actual Go snapshot](evidence/snapshot.json):
- **BUILD digest:** `f0e3b08109125dc361218bbd06ce70da8bf20df61920e3d4e8eb419b10884031`;
- **superseded Q3b digest:** `f38abef4a3a186b4ff3ba3091547c85fda7cb302fecd79ca130ef6e6110f1dc5`.

The BUILD trace is byte-identical to Q3b's because BUILD supplies no enclosing boundary. Its source identity still changes, and a producer cannot reuse the superseded identity. The F5 and F6 amendment changed no BUILD input, so this digest equals the replaced run's.

For both ARM64 targets, the offline dependency listing still selects 15 project files: one platform observer and no test support.

## R7

The [guarded checkout](../../../../tools/internal/ctestsession/source.go) and application projection are unchanged in method.
- **Application SHA-256:** `2aedeb0d441e1ff7a87cc3ac2f0c1b19af1b964cd0f9db68de3903930fe489f9`. The superseded Q3b value was `3aa41fcc…`, and the replaced Q3b.1 run's was `542a1df0…`.
- **Projection contents:** it now includes the native workflow change, `cteststage/boundary_test.go` and the amended `retirement_test.go`.

Worker inputs keep the same membership on all four targets. The bytes of these inputs change:
- `reservedwait/owner.go`;
- `cteststage/live.go`;
- `cteststage/live_process.go`;
- `cteststage/retirement.go`.

No new non-test file was added to `reservedwait`, so the worker selector's rule still holds: `observe.go`, the target's observer and `owner.go`. The launcher and bootstrap selections equal Q3b's.

Rebuilding changes the expected producer identities. No binary identity or distribution qualification is inferred from source evidence.

## Source mutations

[Source mutations](evidence/impact.json) remove and replace each shared input and add an unapproved file to each map. All 61 recomputed proposals fail the independent comparison.

## Generation boundaries

The [original history.py](../tool-r7-q3b/history.py) reopened the three frozen archives without extracting or executing members. Its [result](evidence/history.json) is byte-identical to the superseded one.

These checks validate immutable data only. A Q3b.1 producer cannot adopt an older pin merely by matching its schema.
