# Lifecycle reconciliation contract

These are the frozen expectations for the Q3b.1 amendment. They answer two findings from the renewed review of [#137](https://github.com/RecastIR/forge/pull/137).

- **F5.** The independent reader accepted contradictory lifecycle evidence.
- **F6.** The settlement regression test could pass without its admission guard.

This file and the [mutation catalogue](mutations.tsv) were committed before the reader or the test changed. Later evidence must not edit them. The [boundary contract](boundary.md), [expected observations](expected.tsv) and [windows](windows.tsv) remain frozen as before.

## F5 defect

At `d57e976`, [reader.py](reader.py) compared the ordered trace with the frozen tables. It never reconciled the trace with the platform calls the test kit records. It checked only the stop and absence counts, the three waits of `pending-wait`, and the absence of wait and absence calls after a boundary refusal. It therefore accepted the following contradictions:

| Mutation | What it contradicts |
| --- | --- |
| An `exit` inserted after launch in `R7-acquire-expiry` | An exit call issued after the boundary had passed |
| The only `wait` removed from `R7-cutoff` | Consumption with no consuming call |
| A `wait` inserted after `absence` in `R7-race` | A second wait after the leader's absence was confirmed |
| A `wait` inserted before `absence` in `R7-race` | A second wait with no recorded retry |

## Sources

The reader reconciles four independent sources for every launched row:

1. **Ordered trace.** The owner's steps, each with its own samples, members, errors and conflicts.
2. **Platform call log.** `Operations`, recorded by the [test kit](../../../../tools/internal/reservedwait/testkit/script.go) at the platform boundary.
3. **Counts.** Stops, consuming waits and absence probes, counted by the test kit.
4. **Clocks.** The cutoff, retirement start, budget and boundary offsets, and the frozen window rules.

The reader never invokes the owner. It models only the test kit's recording rules: recorded operations, the call cap and the fixture retries named below.

## Rules

1. **Envelope.** The calls of a launched row are `open start close`, then the lifecycle calls L, then `release`. Each of `open`, `start`, `close` and `release` occurs exactly once. L uses only `exit`, `members`, `stop`, `wait` and `absence`.
2. **Phase order.** L has the form `(exit | members | stop)* wait* absence?`. Nothing follows the absence probe except the release. No observation or stop follows the first wait.
3. **Call accounting.** L must parse step by step against the ordered trace. Each step consumes exactly its own calls:

   | Step | Calls when issued | Calls when refused |
   | --- | --- | --- |
   | observe | One or more `exit`. All but the last returned no sample or an interruption. | Zero or more `exit`. The refused poll is never issued. |
   | members, recheck, additional | One `members` | None |
   | authority, settlement_poll | One `exit` | None |
   | kill | One `stop` | None |
   | settle | See rule 4 | See rule 4 |
   | reap | One or more `wait`. Only the last may consume or fail. | None after an earlier boundary refusal |
   | absent | One `absence` | None |
   | seal, stop_expired | None | None |

4. **Settlement polling.** The settlement steps form one polling loop.
   - **Before a terminal is known.** While no earlier step carries an exit sample, a poll may return no sample. Such an iteration is a lone `exit`.
   - **Survivor iterations.** The first terminal poll with another group member is recorded as `settlement_poll` and `additional`. Later iterations before the final one are `exit members`, and they occur only after such a witnessed survivor.
   - **Final iteration, by what the settle step carries:**
     - members: `exit members`;
     - a terminal conflict: `exit`;
     - a refusal with an exit sample: `exit`;
     - a refusal without one: `exit` or nothing.
5. **Recording cap.** The test kit records the first five `exit` calls, the first five `members` calls and the first four `wait` calls of a row. Later calls of those kinds are issued but not recorded, and the parse consumes them invisibly. No other call kind is capped.
6. **Waits.** The recorded waits must match the fixture exactly:
   - `pending-wait`: three (one interruption, one pending, one consuming);
   - `C07-timeout`: four (the cap, all pending);
   - no reap, or a reap after an earlier boundary refusal: none;
   - every other row with a reap: one.
7. **Consumption.** `Consumed` is one exactly when the reap carries an exit sample, and then at least one wait is recorded. `Stops` and `Absence` equal the recorded `stop` and `absence` calls.
8. **Boundary refusal.** A step is boundary-refused when either of these holds:
   - its error reports the enclosing boundary;
   - it reports a deadline and the retirement window ends at the boundary (`Retiring + Budget = Boundary`).
9. **Monotonic boundary.** After the first boundary-refused step, every later lifecycle step must also be boundary-refused, and none issues a call.
10. **Boundary before the lifecycle.** If the boundary is at or before acquisition completed (`Boundary ≤ 0`), L is empty.

## Limits

Platform calls carry no timestamps. The reader can place a call relative to the trace steps, the cap and the clocks, but not on the clock itself. Exact timing against the boundary remains the fixture oracle: the test kit fails a test if any lifecycle call reaches the boundary. A refused poll loop may still have issued earlier polls before the boundary. Repeated identical polls are indistinguishable from one another. The reader does not pin poll counts, because they depend on the one-millisecond poll interval under review as F3.

## Negative controls

The [catalogue](mutations.tsv) fixes every required control.

- **Named controls.** The four named mutations above.
- **Families over all applicable rows of both consumers:**
  - lifecycle calls inserted late;
  - lifecycle calls inserted before a pre-start boundary;
  - the consuming wait dropped;
  - a wait after the absence probe;
  - an extra wait;
  - every single-call deletion.

Each catalogue selection names the rows a control applies to:

| Selection | Rows |
| --- | --- |
| A case name | That row only |
| `boundary-failure` | Rows whose frozen window lists failures |
| `pre-start` | Rows with `Boundary ≤ 0` |
| `consumed` | Rows with `Consumed = 1` |
| `absence` | Rows with an `absence` call |
| `waited` | Rows with a `wait` call |
| `launched` | Rows with a process |

Each `where` value names a position in the call log:
- `after:close`: immediately after `close`;
- `before:release`: immediately before `release`;
- `after:absence` and `before:absence`: next to the absence probe;
- `last:wait`: the last wait;
- `after:last:wait`: after the last wait;
- `each`: every position in turn.

Every control must be rejected, with one exception: a deletion that removes one of two adjacent identical `exit` or `members` polls is an indistinguishable history. Those deletions are counted separately and need not be rejected. All other negative controls of the reader remain.

## F6 settlement guard

The admission test must reach the settlement guard in [liveOutcome](../../../../tools/internal/cteststage/live.go) with nothing else stopping it earlier. Its fixture has:
- a successful Make outcome and CTest exit zero;
- a live, uncancelled context;
- a real configuration plan and a non-nil lock on its directory;
- unresolved retirement as the only reason for the early return.

Each case runs with the operation error preserved and with it suppressed. The live claim is deliberately absent. The lock verification after the guard therefore fails visibly with "missing live claim", and that diagnostic is the sentinel. No production hook is added.

| Control | Expected |
| --- | --- |
| Unresolved retirement with exit zero (`C05-persistent`, `C07-reuse`, `C07-timeout`) | Returns before the sentinel. Nonzero status, no oracle. |
| Unresolved retirement without an exit (`R7-acquire-expiry`, `R7-exhausted`, `R7-stalled`) | Returns before the sentinel |
| Settled twin (`normal`) | Reaches the sentinel |
| Settlement guard removed | The unresolved exit-zero fixture reaches the sentinel. The test fails with "unsettled admission". |

The masking regression is shown at `d57e976`: its test still passes with the guard removed. A valid report, inventory, products, executable and admission policy are not required. F6 establishes only that unresolved retirement prevents entry into downstream admission. End-to-end admission qualification remains a separate obligation.
