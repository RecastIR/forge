# TOOL.R7-Q3b-V.0b · Can Darwin preparation fit in 45 minutes?

**Refuse the transfer.** Private CTest has the most room on paper.
All preparation beyond the five BUILD windows **plus** CTest's own overhead
must fit in **175 seconds**. Neither has a supported upper bound.
Even pooling all three phases leaves at most 417 seconds before overhead.
Keep the [current refusal][refusal] and [phase limits][limits].

**Next action.** The campaign preparation owner should bound the first
unpriced interval, `A`. Start one external monotonic clock **at wall start**,
before admission and workspace setup, and read it at **verified bootstrap
handoff**, just before `-prepare-build`. Record both timestamps, uncertainty,
checkout, official toolchain, cache state, successful exit and artifact
identity, and show that no charged work preceded the clock. A separately
authorized observation can disprove a bound. One fast sample cannot prove it.

In whole seconds rounded up, `P = A + R` covers all preparation outside
the five windows. `R` is the balance after bootstrap. CTest alone requires
**`A ≤ 175 − R − H_T`**, where `H_T` is CTest overhead. Even with zero other
costs, reserving 176 s for `A` rules out every single donor. A smaller
`A` still requires evidence for `R` and overhead.

Decline missing bounds before dispatch. Test that one second over the
limit yields `insufficient time reserve` before `prepare`. The handoff
must preserve `605 + R` seconds. External timing needs its own record
and preserves the measured source. A callback inside BUILD would require
[new source bindings and review][binding]. Neither was tried.

## What the preparation clock covers

Count the [22 manifest entries][manifest] from one. The six outer operations
run serially. Each includes its children, shell utilities, compiler work
and handoff. **Every component of P lacks an enforced completion bound.**

| Rows and owner | Interval and work charged once |
| --- | --- |
| 1 · campaign caller, `bootstrap` | From wall start through admission, [physical and source checks][inputs], workspace and cache setup, vendored Go compilation of the bootstrap and verified handoff. This is `A`. |
| 2 · [`prepareBuild`][prep], children 3–7 | Entry through deferred [final inventory and receipt][finish]. Reserve 605 s for revision, tree, clean status, Go version and snapshot runner build, in order. Charge the surrounding work below to `R`. |
| 8 · caller, `runner-metadata` | From runner handoff through external `go version -m` and readback of runner identity, build manifest, receipt and snapshots. |
| 9 · [sealed bootstrap][sealed], children 10–13 | Entry through job and owner digest return. Check detached tree and platform, stage and compare private sources, verify and unpack the archive, check driver, run Go version, launcher list, build and metadata. Verify target, repeat source checks and lock the tree. |
| 14 · [session establishment][establish], children 15–21 | From [owner rehash and exec][exec] through cleanup and capability return. [Scan and authenticate][scan] sources including Git status and tree. Verify policy, launcher and [installed Go tree][compiler]. Run version, [discover][discovery] launcher and worker, compile worker, inspect and probe selection, rediscover both, rescan, publish lock and receipt. |
| 22 · campaign caller, `worker-metadata` | From capability handoff through external `go version -m`, [reopening][inputs] both closures, selections, linked identities and hashes, and final evidence checks before shared work. |

Inside row 2, count [initial saves and input snapshots][snapshot],
[tool resolution and hashing][tool], environment construction, stream setup,
input and output checks, [per-command saves and stream readback][capture],
runner and Go rechecks, internal build-info inspection and manifest rename.
Row 8 is a separate read. BUILD has a [signal context][context].
Establishment's timestamps omit wrapper and cleanup work. Its [compiler
calls][compiler] and selection probe wait for output without a timer.
Neither the [Linux R3 median][r3] nor the [35.732 s synthetic harness
run][sample] bounds Darwin preparation.

[BUILD][owner] passes 120 s of execution and one second of retirement,
without an enclosing deadline. [Admission][admit] follows input opening
and fixes the cutoff **before** Start. The [last primary sample][poll]
can cross cutoff. [Close][close] starts the one retirement clock and checks
elapsed time after settlement attempts, seal, wait, absence check and
release. Charge work outside those windows, including any uncovered
transition delay, to `R`. Overrun fails the command. These checks cannot
guarantee a 121 s return.

The [synthetic recorder][model] offers one second for other outer rows
but advances spent time only for split BUILD children. Its bootstrap
therefore consumes zero recorded seconds. It refuses the indivisible
605 s operation before launch even at `P = 0`. There is no split hook.
Four hypothetical windows cost 484 s, leaving at most 116 for the fifth.
Without a transfer, the plan needs `2,405 + P` s before the launch stop
and `2,705 + P` s including custody.

## Where could 5 + P seconds come from?

Join the [invocations and companions][cases] to [outer seconds][expect]
by key and [vectors][vectors] by occurrence and key. All 61 cases and
87 invocations match the [schedule][schedule] in order. Each `H` bounds
that phase's work outside the charged windows from setup through teardown.
**All three are unknown.** No phase can demonstrate even 5 s to transfer.

| Phase · cases → invocations | Ceiling − reserved seconds | Maximum P alone | First missing bound and remaining overhead |
| --- | --- | --- | --- |
| Shared · 24 → 32 | 480 − 396 = 84 | `79 − H_S` | Helper staging and [observer anchoring][observer], then barriers, birth and group checks, EOF, final absence, evidence and teardown. |
| BUILD parity · 17 → 27 | 480 − 322 = 158 | `153 − H_B` | [Fixture and capture staging][freeze], then observation, stream identity, repeated close, failed-capture and C17 conflict validation, retention and cleanup. |
| Private CTest · 20 → 28 | 600 − 420 = 180 | `175 − H_T` | Fixture roots and [Make handoff][make], then lock and claim continuity, observation, XML and partial bytes, [acknowledgement, wait and release decision][ack], teardown. [Synthetic outcomes][synthetic] cannot price these. |

- Shared reserves 1 s for each S01 `before`, `launch` and `pre-cancel`
  in both passes. Keep helper activity below 10 s and outer cases at
  15 s or earlier. Eight [writers][writers] stay inside their owners.
- [BUILD clocks][build] give ten zero-second timeouts including F1,
  five seconds for C13 and both C12 wait controls, and 20 s otherwise.
  Add one retirement second to each.
- The [22 Make occurrences][ops] include six [T02–T04 pairs][pairs] with
  one 15 s deadline per pair. Keep both charges, both independent T09
  companions, all watchdogs and the [single capped five seconds per child
  including listing drain][drain]. Both T10 repetitions stay simulated.

A transfer must total exactly `5 + P` s. Each contribution is limited by
its row's remainder minus its own `H`. All phases must fit. Pooling requires
`P + H_S + H_B + H_T ≤ 417`. At synthetic zero overhead, `P = 176` could use
180 from CTest and 1 from BUILD. That split requires proof of `H_T = 0`,
`H_B ≤ 157`, `H_S ≤ 84`, a complete P bound and approval of both
reduced ceilings in a newly signed manifest. No such evidence exists.

### Reproduce the arithmetic

Run with `python3 -I -B -S` on standard input. These are synthetic checks.
Fast commands and shared deadlines earn no credit.
Replay keeps 240 s. Custody keeps 300 s with no launches.
The constants carry those policies. The assertions test only totals and
per-phase limits.

```python
# Shared, BUILD, private CTest. Every input is in whole seconds.
limits = (480, 480, 600)
# Per-invocation outer seconds from expect.tsv. Paired CTest children keep
# both 15 s charges. The totals match the schedule's "seconds" field.
reserved = (26*15 + 6, 14*21 + 3*6 + 10, 28*15)
room = tuple(a-b for a, b in zip(limits, reserved))
window = 120 + 1
need = 5*window
zero = (0, 0, 0)

def fits(p, overhead, transfer):
    if len(overhead) != 3 or len(transfer) != 3:
        return False
    if any(type(x) is not int or x < 0 for x in (p, *overhead, *transfer)):
        return False
    return (600 + sum(transfer) == need + p
            and all(h+t <= r for h, t, r in zip(overhead, transfer, room)))

assert 600 + sum(limits) + 240 == 2400 == 2700 - 300
assert need == 605 and not fits(0, zero, zero)
assert 600 - 4*window == 116 < window
assert reserved == (396, 322, 420)
assert room == (84, 158, 180) and sum(room) - 5 == 417
assert fits(417, zero, room) and not fits(418, zero, room)
assert fits(79, zero, (84, 0, 0)) and fits(153, zero, (0, 158, 0))
assert fits(175, zero, (0, 0, 180))
assert not fits(176, zero, (0, 0, 181))
assert not fits(175, (0, 0, 1), (0, 0, 180))
assert not fits(0, (0, 0, None), (0, 0, 5))
assert not fits(None, zero, (0, 0, 5))
assert fits(176, zero, (0, 1, 180))
assert not fits(0, zero, (0, 0, 4))  # one second short
assert not fits(0, zero, (0, 5, 5))  # overfunded: the total must be exact
assert not fits(176, zero, (0, 0, 180))  # CTest alone cannot fund P = 176
```

## L1 focused review

[CI.LOCAL.0][trial] on `codex/tool-r2-r3-base` at [9fb0316][base], tree
`6f5947d5e54182798347c6d4db8250cacdf8ce27`. The local tracking ref lagged at
`482f269`. Retrieved the missing merge object and confirmed the tree matches
[the #138 head][ci]. [#137 evidence][evidence] and [measured Q3b.1][subject]
remain separate Git inputs. The subject precedes the evidence. Both share
tools tree `420390d74adf0fa96dd39063a5c7e6bd32883368`. Their branch diverges
from the candidate at `482f269`. Q5a keeps that original base.

[L1 checks][recipe] covered 20 [frozen inputs][frozen], 43 V.0 and 48 V.0a
checksums, [five source maps][maps], nesting, ordered joins, clock windows,
a second calculation, pinned links, scope and whitespace. The memo and a
one-line pointer in CI.LOCAL.0 change the Git tree and fall outside
[application][app], [campaign][campaign], [research trigger][trigger] and
evidence inputs. The PR records the final
head, tree and check results. L1 tests the accounting only. No archived program,
harness, build, inventory, observer, native or hosted run.

**Separate holds.** [Reservation and host binding][authority], independent
family-wide containment and surviving authority to bar nested launches
remain unproven. Keep 2 GiB each for combined RSS and incremental scratch,
1.5 GiB alarms, and stop new work by 2,400 s. A real unresolved retirement
ends the allocation immediately. No retry, second window or implicit release.
Preserve [all holds][holds] and [exclusions][stops], both quarantines,
claims, markers, aliases, protected originals, copies and failures.
Settlement is **UNCONFIRMED**. CUST-01 covers only six missing temporary
originals. Keep [R1][r1], H2 and [polling-cost F3][f3]
separate. In H2 the [T06 before witness][h2] transcribes V.0's duration
check instead of running it. Independent TOOL and BUILD reviews,
maintainer signature and fresh execution authority remain required.

[refusal]: https://github.com/RecastIR/forge/blob/9dc48a0f94ab58269c339a4b346ae0425e78fedc/docs/research/tooling-architecture/tool-r7-q3b-v0a/allocation.md#L30-L51
[limits]: https://github.com/RecastIR/forge/blob/9dc48a0f94ab58269c339a4b346ae0425e78fedc/docs/research/tooling-architecture/tool-r7-q3b-v0/allocation.md#L10-L52
[binding]: https://github.com/RecastIR/forge/blob/9dc48a0f94ab58269c339a4b346ae0425e78fedc/docs/research/tooling-architecture/tool-r7-q3b1/platform-qualification.md#L5-L16
[manifest]: https://github.com/RecastIR/forge/blob/9dc48a0f94ab58269c339a4b346ae0425e78fedc/docs/research/tooling-architecture/tool-r7-q3b-v0/preparation.json
[inputs]: https://github.com/RecastIR/forge/blob/9dc48a0f94ab58269c339a4b346ae0425e78fedc/docs/research/tooling-architecture/tool-r7-q3b-v0/observers.md#L59-L81
[prep]: https://github.com/RecastIR/forge/blob/ee9d89036ab510ec8feef4126ee03a48e2023c45/tools/compilation-units/provenance.go#L138-L273
[finish]: https://github.com/RecastIR/forge/blob/ee9d89036ab510ec8feef4126ee03a48e2023c45/tools/compilation-units/capture.go#L501-L535
[sealed]: https://github.com/RecastIR/forge/blob/ee9d89036ab510ec8feef4126ee03a48e2023c45/tools/sealed-ctest.sh#L31-L132
[establish]: https://github.com/RecastIR/forge/blob/ee9d89036ab510ec8feef4126ee03a48e2023c45/tools/internal/ctestsession/establish.go#L56-L197
[exec]: https://github.com/RecastIR/forge/blob/ee9d89036ab510ec8feef4126ee03a48e2023c45/tools/sealed-ctest.sh#L18-L26
[scan]: https://github.com/RecastIR/forge/blob/ee9d89036ab510ec8feef4126ee03a48e2023c45/tools/internal/ctestsession/source.go#L104-L247
[compiler]: https://github.com/RecastIR/forge/blob/ee9d89036ab510ec8feef4126ee03a48e2023c45/tools/internal/ctestsession/compiler.go#L53-L120
[discovery]: https://github.com/RecastIR/forge/blob/ee9d89036ab510ec8feef4126ee03a48e2023c45/tools/internal/ctestsession/inputs.go#L66-L100
[snapshot]: https://github.com/RecastIR/forge/blob/ee9d89036ab510ec8feef4126ee03a48e2023c45/tools/compilation-units/capture.go#L114-L176
[tool]: https://github.com/RecastIR/forge/blob/ee9d89036ab510ec8feef4126ee03a48e2023c45/tools/compilation-units/capture.go#L461-L476
[capture]: https://github.com/RecastIR/forge/blob/ee9d89036ab510ec8feef4126ee03a48e2023c45/tools/compilation-units/capture.go#L266-L459
[context]: https://github.com/RecastIR/forge/blob/ee9d89036ab510ec8feef4126ee03a48e2023c45/tools/compilation-units/main.go#L251-L253
[r3]: https://github.com/RecastIR/forge/blob/9dc48a0f94ab58269c339a4b346ae0425e78fedc/docs/research/tooling-architecture/tool-r3/performance.md#L1-L18
[sample]: https://github.com/RecastIR/forge/blob/9dc48a0f94ab58269c339a4b346ae0425e78fedc/docs/research/tooling-architecture/tool-r7-q3b-v0a/verification.md#L58-L83
[owner]: https://github.com/RecastIR/forge/blob/ee9d89036ab510ec8feef4126ee03a48e2023c45/tools/compilation-units/owner.go#L17-L45
[admit]: https://github.com/RecastIR/forge/blob/ee9d89036ab510ec8feef4126ee03a48e2023c45/tools/internal/reservedwait/owner.go#L260-L339
[poll]: https://github.com/RecastIR/forge/blob/ee9d89036ab510ec8feef4126ee03a48e2023c45/tools/internal/reservedwait/owner.go#L341-L389
[close]: https://github.com/RecastIR/forge/blob/ee9d89036ab510ec8feef4126ee03a48e2023c45/tools/internal/reservedwait/owner.go#L531-L580
[model]: https://github.com/RecastIR/forge/blob/9dc48a0f94ab58269c339a4b346ae0425e78fedc/docs/research/tooling-architecture/tool-r7-q3b-v0/driver.py#L124-L152
[cases]: https://github.com/RecastIR/forge/blob/9dc48a0f94ab58269c339a4b346ae0425e78fedc/docs/research/tooling-architecture/tool-r7-q3b-v0/cases.tsv
[expect]: https://github.com/RecastIR/forge/blob/9dc48a0f94ab58269c339a4b346ae0425e78fedc/docs/research/tooling-architecture/tool-r7-q3b-v0/expect.tsv
[vectors]: https://github.com/RecastIR/forge/blob/9dc48a0f94ab58269c339a4b346ae0425e78fedc/docs/research/tooling-architecture/tool-r7-q3b-v0/vectors.json
[schedule]: https://github.com/RecastIR/forge/blob/9dc48a0f94ab58269c339a4b346ae0425e78fedc/docs/research/tooling-architecture/tool-r7-q3b-v0a/evidence/bundle/schedule.json
[observer]: https://github.com/RecastIR/forge/blob/9dc48a0f94ab58269c339a4b346ae0425e78fedc/docs/research/tooling-architecture/tool-r7-q3b-v0/observers.md#L103-L124
[freeze]: https://github.com/RecastIR/forge/blob/9dc48a0f94ab58269c339a4b346ae0425e78fedc/docs/research/tooling-architecture/tool-r7-q3b-v0/freeze.md
[build]: https://github.com/RecastIR/forge/blob/9dc48a0f94ab58269c339a4b346ae0425e78fedc/docs/research/tooling-architecture/tool-r7-q3b-v0a/evidence/bundle/BUILD.json
[make]: https://github.com/RecastIR/forge/blob/ee9d89036ab510ec8feef4126ee03a48e2023c45/tools/internal/cteststage/handoff.go#L138-L175
[ack]: https://github.com/RecastIR/forge/blob/ee9d89036ab510ec8feef4126ee03a48e2023c45/tools/internal/cteststage/live.go#L149-L198
[synthetic]: https://github.com/RecastIR/forge/blob/9dc48a0f94ab58269c339a4b346ae0425e78fedc/docs/research/tooling-architecture/tool-r7-q3b-v0a/continuity.md#L16-L45
[writers]: https://github.com/RecastIR/forge/blob/9dc48a0f94ab58269c339a4b346ae0425e78fedc/docs/research/tooling-architecture/tool-r7-q3b-v0/driver.py#L155-L182
[ops]: https://github.com/RecastIR/forge/blob/9dc48a0f94ab58269c339a4b346ae0425e78fedc/docs/research/tooling-architecture/tool-r7-q3b-v0a/evidence/bundle/operations.json
[pairs]: https://github.com/RecastIR/forge/blob/9dc48a0f94ab58269c339a4b346ae0425e78fedc/docs/research/tooling-architecture/tool-r7-q3b-v0a/contract.md#L50-L72
[drain]: https://github.com/RecastIR/forge/blob/ee9d89036ab510ec8feef4126ee03a48e2023c45/tools/internal/cteststage/retirement.go#L161-L209
[trial]: https://github.com/RecastIR/forge/blob/ff32140b8fa33c35d3f839b8f928518f4eca45c6/docs/research/ci-local/README.md#L22-L24
[recipe]: https://github.com/RecastIR/forge/blob/ff32140b8fa33c35d3f839b8f928518f4eca45c6/docs/research/ci-local/README.md#L65-L69
[base]: https://github.com/RecastIR/forge/commit/9fb031674779890494dae945bd7795f350d3ace8
[ci]: https://github.com/RecastIR/forge/commit/ff32140b8fa33c35d3f839b8f928518f4eca45c6
[evidence]: https://github.com/RecastIR/forge/commit/9dc48a0f94ab58269c339a4b346ae0425e78fedc
[subject]: https://github.com/RecastIR/forge/commit/ee9d89036ab510ec8feef4126ee03a48e2023c45
[frozen]: https://github.com/RecastIR/forge/blob/9dc48a0f94ab58269c339a4b346ae0425e78fedc/docs/research/tooling-architecture/tool-r7-q3b-v0/inputs.sha256
[maps]: https://github.com/RecastIR/forge/blob/9dc48a0f94ab58269c339a4b346ae0425e78fedc/docs/research/tooling-architecture/tool-r7-q3b-v0a/verification.md#L35-L42
[app]: https://github.com/RecastIR/forge/blob/9fb031674779890494dae945bd7795f350d3ace8/tools/internal/ctestsession/source.go#L24-L48
[campaign]: https://github.com/RecastIR/forge/blob/9fb031674779890494dae945bd7795f350d3ace8/tests/differential/campaign_evidence.py#L20-L46
[trigger]: https://github.com/RecastIR/forge/blob/9fb031674779890494dae945bd7795f350d3ace8/.github/actions/shared-scalar-qualification/action.yml#L8-L25
[authority]: https://github.com/RecastIR/forge/blob/9dc48a0f94ab58269c339a4b346ae0425e78fedc/docs/research/tooling-architecture/tool-r7-q3b-v0a/allocation.md#L9-L28
[holds]: https://github.com/RecastIR/forge/blob/9dc48a0f94ab58269c339a4b346ae0425e78fedc/docs/research/tooling-architecture/tool-r7-q3b-v0/allocation.md#L115-L124
[stops]: https://github.com/RecastIR/forge/blob/9dc48a0f94ab58269c339a4b346ae0425e78fedc/docs/research/tooling-architecture/tool-r7-q3b-v0a/allocation.md#L46-L69
[r1]: https://github.com/RecastIR/forge/blob/9dc48a0f94ab58269c339a4b346ae0425e78fedc/docs/research/tooling-architecture/tool-r7-q3b-v0a/continuity.md#L188-L202
[h2]: https://github.com/RecastIR/forge/blob/9dc48a0f94ab58269c339a4b346ae0425e78fedc/docs/research/tooling-architecture/tool-r7-q3b-v0a/adverse.py#L249-L266
[f3]: https://github.com/RecastIR/forge/blob/9dc48a0f94ab58269c339a4b346ae0425e78fedc/docs/research/tooling-architecture/tool-r7-q3b-v0/observers.md#L126-L138
