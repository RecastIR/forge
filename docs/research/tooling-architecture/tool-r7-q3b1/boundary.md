# Enclosing boundary contract

These are the frozen expectations for the Q3b.1 correction of F1 in the [Q3b review](https://github.com/RecastIR/forge/pull/137). This file and [expected observations](expected.tsv) and [boundary windows](windows.tsv) were committed before any implementation change. Later evidence must not edit them.

## Defect

At `e522ad4`, R7 used the caller's context deadline as both the end of execution and the cap on retirement. When the deadline arrived with CTest still running, the primary wait ended exactly at the boundary. The capped retirement window was then empty. `membersBefore` refused immediately. `stopIfNeeded` returned before the authority check and the stop. `settle` and the reap ran past their deadline. The owner then released the handle with the private group unstopped and unreaped. Production contexts have no deadline today, so the defect was latent.

## Clocks

The shared owner keeps four instants distinct.

| Instant | Meaning |
| --- | --- |
| Execution cutoff | End of the primary wait. With `Execution`, it is admission plus that duration. With an enclosing boundary and no `Execution`, it is the boundary less the caller's retirement allowance. |
| Cancellation request | A latched stop request from the context. It ends the primary wait. It never ends or shortens authorized retirement. |
| Retirement deadline | The retirement start plus the caller's allowance, capped at the enclosing boundary. The clock starts once. A later start request is a no-op. |
| Enclosing boundary | Hard completion boundary for the whole lifecycle. Supplied explicitly. R7 takes it from its context deadline. BUILD supplies none. |

## Rules

1. **Reservation.** Admission sets the cutoff no later than the boundary less the allowance.
2. **Refusal.** Admission refuses before `Start` when the required execution window and the allowance cannot both fit. The input descriptor and any child-only writer still close.
3. **Transition.** With a boundary, reaching the cutoff starts retirement before the final primary observation. That observation is charged to retirement, as the final observation after a latched stop already is.
4. **Hard boundary.** No exit sample, membership query, stop, reap or absence probe is issued at or after the boundary. A primary sample refused at the boundary is a timeout.
5. **Unresolved retirement.** If the boundary arrives before settlement, the trace records the refused phases and retirement stays unconfirmed. The adapter keeps the `.ctest-unsettled` marker, quarantines the build root and refuses reuse. It refuses a successful Make acknowledgement and qualification admission. A future Q4 operational integration must also keep the corresponding heavy-capacity obligation. That integration is not part of Q3b.
6. **Local cleanup.** Closing local descriptors and releasing the process handle still run on every exit through the existing bounded path. Neither one retires the process or permits reuse.
7. **No added authority.** There is no grace period, second waiter or background reaper. No authority for cleanup after a deadline is ever inferred. A separately bounded cleanup after a cancellation deadline needs an explicit enclosing allocation, and none exists here.
8. **Unchanged policies.** BUILD keeps its one-second retirement and execution timers, and its trace must stay byte-identical. R7 keeps its experimental five-second allowance. CTest watchdogs, Make's ownership and acknowledgement wait, and the configuration-lock closure are unchanged.

## Deterministic controls

Each synthetic script fails the test if any lifecycle operation is issued at or after its boundary. The boundary is 5.002 seconds after the clock origin unless the table says otherwise. That puts the cutoff 2 ms after the origin. Each recorded operation advances the clock by 10 µs.

| Case | Script | Expected |
| --- | --- | --- |
| R7-no-room | Boundary 2 ms ahead | Refused before `Start`. Only the input opens and closes. |
| R7-cutoff | Child runs until stopped. Polling lands exactly on the cutoff. | Timeout. Full five-second window. One stop, one reap, absence confirmed. Retired. |
| R7-early-cancel | Boundary one hour ahead. Cancel at the first poll. | Cancelled. Full five-second window. Retired. |
| R7-delayed | The first exit sample returns 3 ms after the cutoff | Timeout. The window is capped at the boundary. Retired. |
| R7-race | A natural zero exit becomes visible at the cutoff | Exited 0 with timeout set. No stop. Retired. Not eligible. |
| R7-acquire | `Start` returns 1 ms after the cutoff | Timeout. Capped window. Retired. |
| R7-acquire-expiry | `Start` returns 1 ms after the boundary | No lifecycle operation after `Start`. Handle released. Unresolved. |
| R7-exhausted | A second group member survives the stop | One stop. Settlement polls until the boundary. The reap is refused. Handle released. Unresolved. |
| R7-stalled | The first post-stop exit sample returns 1 ms after the boundary | One stop. Settlement and reap refused. Handle released. Unresolved. |

In [windows.tsv](windows.tsv), `full` means the budget equals the allowance and `capped` means a positive budget below it that ends exactly at the boundary. `expired` means a nonpositive budget. Every acquired boundary case must also satisfy two inequalities: cutoff plus allowance is at most the boundary, and retirement start plus budget is at most the boundary. `failures` lists the trace phases that must carry an error.

The settlement controls run the unresolved records and `C05-persistent`, an unresolved zero exit without a boundary, through the R7 release and acknowledgement decisions. Each record shows exactly one handle release. Only the settled `normal` record may lift the claim or acknowledge success. Those decisions are checked again with the operation error suppressed. The `R7-cutoff` witness must fail at the original `e522ad4` implementation and pass after the correction.
