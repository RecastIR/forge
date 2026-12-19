# A2.REC.8 offline check — predictions, replay and observations

[Decision](README.md) · [Results](results.txt) · [Fixture](shared-ret.s) ·
[Shared-tail fixture](shared-tail.s) · [Driver](probe.cpp) · [Cases](cases.py)

## Question and predictions

When two callers with different live state share a helper and its single RET, what
in the helper's emitted body depends on who calls it?

These predictions were committed with the probe sources before the first run.
"Helper body" means the `forge_guest_<rva>` LLVM function printed by the probe.

| ID | Prediction | What a failure would mean |
| --- | --- | --- |
| P1 | The helper's block holding its RET is the same text in `ret-A`, `ret-B`, `ret-AB` and `ret-BA`. Each caller's own body carries its expected return VA and RSP. | Return authority is specialised inside the callee. The case for keeping the existing return path weakens. |
| P2 | Coupling control. `ret-A` passes a constant zero, so the helper loses the not-taken edge of its `JE`. `ret-AB` keeps both edges. | The comparison cannot detect a caller-derived fact. P1 and P3 would then show nothing. |
| P3 | With the same helper bytes and the same helper CFG, the body is byte-identical in `ret-B`, `ret-AB` and `ret-BA`. In the pointer family the store through a caller-supplied pointer may select a different memory route. No other difference appears. | Each extra difference is one more caller-derived fact a caller-independent entry must replace. Enough of them moves the choice toward a clean block lowering. |
| P4 | `undef-A` lifts. `undef-B` and `undef-AB` are refused at translation time for an undefined incoming R8. | Definedness would not be the admission rule the documents describe. |
| P5 | `tail-04` and `tail-40` are refused during recovery with "overlaps decoded function". `tail-0` and `tail-own` lift. | The shared-tail limit would lie somewhere other than exclusive ownership. |

Outcome mapping fixed in advance:

- P1 to P5 hold. Caller coupling is confined to proof inputs that can be listed.
  A caller-independent entry over the existing bodies is a bounded change.
- P3 fails. List each additional coupling and price it against a block lowering.
- P1 fails. Prefer a RET that reads its continuation from guest state.
- Blocked on an interface. Publish the minimal reproducer and keep the baseline.

## Replay

Observations are added below once the probe has run.
