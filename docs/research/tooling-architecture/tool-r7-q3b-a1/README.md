# TOOL.R7-Q3b-A.1 · Can one Mac qualify Q3b in 45 minutes?

| Decision | Containment | Timing | First decisive gap | Smallest next step |
| --- | --- | --- | --- | --- |
| **Bootstrap alone · hold** | No safe attempt established. | 176 s proposed. Handoff in time is unproved. | A Go child can change sessions. No demonstrated aggregate RSS cap or surviving launch veto. | Require proof of both before measuring. |
| **Full campaign · decline** | Same gaps plus writes under `/tmp`. | Current ceilings cannot fit 45 minutes. | 605 s plus overhead exceeds 600 s. No demonstrated donor. | Review the [conditional transfer](#one-budget-amendment) only with supported bounds. |

**One action for Tim.** Commission independent review of a native enforcer's
versioned interface and failure guarantees. Require proof of synchronous
charging and authority to block nested launches through owner or monitor
loss. Keep the [observation][obs] unissued. It could disprove single-phase
funding, but cannot resolve containment, price later work or rule out pooling.

## What an ordinary Mac can enforce

From before setup through custody, [stop new work][limits] at **1.5 GiB**
of either resource or if a prospective reserve reaches it. Each **2 GiB**
ceiling must hold between samples. In-flight work and shutdown must fit the
remaining 512 MiB. No candidate below has been proved on a bound host.

**Row 1.** In `$SRC/tools/compilation-units` the caller runs
`$GOROOT/bin/go build -mod=vendor -buildvcs=false -o $JOB/bootstrap .`.
One [descriptor][rows] can fan out into [parallel actions][parallel],
[compiler][compile], [assembler][asm] and [linker][link] processes.
Go 1.27.4 also [checks telemetry][gomain]. With local collection enabled
and a report due it can [start a child][sidecar] in a [new Darwin session][setsid]
that may outlive the driver. Account for [user configuration writes][telepath]
even with no uploads. This is a source trace only.

| Control | Enforcer and first uncovered failure | Later, separately authorized proof |
| --- | --- | --- |
| Combined RSS | Sum simultaneous RSS across all groups and sessions, including owner, compilers, observers, supervisor and custodian. Conservatively count shared pages once per reporting process. [Process limits][rlimit] miss concurrent peaks. In XNU 11417.101.15 [RSS aliases AS][alias] and limits [one VM map][as]. [Coalition footprint][coal] is a different metric. | On the bound kernel require charging before residency or worst-case reservations summing to ≤2 GiB. Challenge simultaneous short peaks, shared mappings, a new session and custody. Verify refusal before excess. |
| Incremental scratch | An [APFS quota][apfs] caps one volume. A file-size limit covers one file. Even a linked checkout can update external Git metadata. Charge both Git roots, checkout, archive, installed trees, snapshots, [Go temp][tmp], caches, telemetry, duplicate files, evidence and shutdown. | Physically bind all roots, deny other writes and prove summed quotas plus separate charges fit. Check outside writes, concurrent copies and quota exhaustion with capacity reserved for failure evidence. |
| Stop admission | A caller check before [Start][start] can go stale. [Endpoint Security][exec] can gate covered execs. [Fork notification][fork] cannot veto creation. An allow can cross the cutoff. A missed [deadline][esdeadline] can terminate the client. These APIs give no guarantee of denial after client loss. | Require a gate that atomically denies new work and prevents pending starts becoming runnable. Race a nested start with time, each alarm, owner loss and monitor loss separately. Verify denial across sessions. |
| Shutdown | Only the [direct owner][close] retires its child. A group stop misses a separate session. Owner loss leaves its wait unresolved. | Require a surviving enforcer and an already-running custodian with preopened bounded storage. Verify preservation of partial streams, identities, clocks, alarms and claims through owner loss without launches, competing waits or extra time. |

Endpoint Security requires [root][root], an [entitlement and Full Disk Access][esclient].
The checkout's 705,740,406 logical bytes (`git ls-tree -rl ee9d8903`, sum
blob sizes) cannot predict allocation. **Row 9**, the [sealed bootstrap][sealed], creates
`/tmp/forge-ctest.XXXXXXXXXX` regardless of `TMPDIR`, unpacks another Go tree
and adds its own cache and temp files. Before handoff its EXIT trap can
launch `rm` during shutdown or delete evidence. Require coverage from
creation through failure, including denial of that cleanup launch. A quota
alone cannot stop launches at 1.5 GiB or protect the shutdown reserve.

**Stopped helper.** [S04][fixture] marks ready and stops itself. Its alarm
cannot resume it. The [owner][resume] observes the stop without consumption,
checks for no terminal status, resumes its own child on the normal path,
then seals, consumes once and verifies absence. No observer signal or wait.
If the owner disappears while stopped, no helper timer can replace containment.

**Unresolved retirement.** In [T10][amend] persistent membership after
the authorized stop exhausts the single capped five seconds. At the
[boundary][boundary] refuse further lifecycle calls including reap. Handle
and lock closure leave `.ctest-unsettled` and quarantine in force. Retain
heavy capacity too. Operational Q4 enforcement remains open. Refuse
successful [Make acknowledgement][ack], reuse and admission.
Both T10s stay simulated. **Any real unknown retirement ends the allocation
immediately.** Preserve partial evidence. No retry, second window or release.

**One fallback · macOS VM on Apple silicon.** With no shares, guest file
writes can be confined to [virtual disks][disk]. A host [forced stop][vmstop]
covers guest sessions but is asynchronous and destructive. It guarantees
neither cutoff timing nor evidence flush or settlement. [Guest RAM][ram]
cannot cap summed RSS with shared pages or include host controllers. Check
the [image minimum][minram] before assuming 2 GiB is configurable. Tim would
need to approve a virtual target, [entitlement][vment], [installation][install],
image and auxiliary storage costs, host overhead and fresh bindings. ARM64
guest evidence cannot qualify the [native Mac target][native].

## What the clock can decide

**Bootstrap only.** The campaign preparation owner first lacks a bound on
A, from before admission and workspace setup through verified handoff.
Use one independent monotonic clock that [advances through sleep][clock].
Bind attempt, boot, clock, endpoint errors and producer echo. Start S before any work
(`S.high ≤ first.low`). Require the [exact subject][amend], clean detached
linked checkout without overlays, official Darwin arm64 Go 1.27.4 archive,
tree and driver hashes, roots, initial cache state, environment, argv, streams,
zero exit and an independently reopened fresh artifact matching identity,
length and digest at H. End the single attempt there, before executing the
artifact or entering `-prepare-build`.

An independent gate must end activity by S + 176 s, allowing for decision
latency and clock error. End launch-free shutdown and custody by the earlier
of stop + 300 s and S + 476 s. Earlier alarms, cancellation, isolation drift
or missing proof stop the attempt. Keep partial evidence. An incomplete
handoff yields no completed measurement. A clock alone cannot enforce a stop.

Under the [handoff contract][contract], only
`max(0, H.low − S.high) > 175 s` on a completed observation eliminates every
single donor on A alone. Equality or uncertainty straddling 175 cannot.
Proving both this and completion by 176 s requires an elapsed interval
narrower than one second. A fast sample proves no upper bound.

**Full campaign.** At the dispatch decision D charge
`E = ceil((max(H.high, D.high) − S.low) / 1,000,000,000)` in seconds
from integer ns. Round once, including the handoff gap and uncertainty.
Use `P = E + R`, where R covers all remaining preparation outside five windows.
For a signed budget use reviewed upper bounds on E and R. If the phase
allows B seconds, the preparation owner must reach D by `B − 605 − R`
seconds from S. An independent gate must refuse late or uncertain fits,
reserve **one** `605 + R` operation and protect all subsequent phases.
This bounds the attempt only. No successful return time follows.

| [Rows][rows] and owner | Serial charge, counting nested work once |
| --- | --- |
| 1 · caller | E through the decision, including the bootstrap above. |
| 2 (3–7) · [BUILD][prep] | Revision, tree, clean status, Go version and runner build each reserve 120 + 1 s. No internal admission hook. R includes input snapshots, hashing, stream setup and readback, intermediate saves, metadata, manifest rename and [deferred inventory][finish]. |
| 8 · caller | Runner metadata command and receipt, binary and snapshot checks. |
| 9 (10–13) · [sealed bootstrap][sealed] | Verify checkout, copy sources, verify and extract archive, version, launcher list, build, metadata, recheck, lock and hand off. |
| 14 (15–21) · [establishment][establish] | Rehash and exec owner, authenticate source and tools, version, discover both closures, build worker, probe selection, rediscover both, rescan, publish and clean up. [Compiler calls][compiler] and selection probe wait for output without a timer. |
| 22 · caller | Worker metadata, [reopen both closures][binding], linked identities, selections and final evidence. |

Rows 8–22 are in R. [BUILD][owner] supplies no enclosing deadline. Its
[signal context][ctx] requests cancellation. Admission fixes cutoff before
launch, the [last primary sample][poll] can return late and [retirement][close]
checks overrun after cleanup. Include any uncovered transition and return
delays in R. A watchdog can fail a command without bounding completion.

| Phase | Cases → invocations | Ceiling and reserve (s) | Costs without supported completion bounds |
| --- | ---: | --- | --- |
| Preparation | 6 outer + 16 nested descriptors | 600 vs 5 × 121 = 605 | E and R |
| Shared | 24 → 32 | 480 − 396 = 84 | H_S · staging, [observer anchoring][witness], barriers, EOF, absence and teardown |
| BUILD parity | 17 → 27 | 480 − 322 = 158 | H_B · staging, stream identity, repeated close, failed capture and conflict checks |
| Private CTest | 20 → 28 | 600 − 420 = 180 | H_T · [Make handoff and wait][make], lock, claim, polling cost, XML, partial bytes and acknowledgement |
| Independent replay | — | 240 intact | Second path, both readers, byte checks and retention |
| Custody | — | 300 intact, no launches | Outside review, sealing and disposition |

These [ceilings][limits] are proposed. No phase has a qualifying Darwin
measurement or supported completion bound here. Keep shared and CTest
helpers under 10 s with outer cases at 15 s or earlier. Preserve BUILD's
0/5/20 s executions plus one second and all CTest watchdogs.
Six [T02–T04 pairs][pairs] retain both charges under one 15 s
deadline per pair. Reserve five seconds before each CTest start or refuse.
Cancellation ends the primary wait without shortening
authorized retirement. [Drain][drain] shares that single allowance capped
at the original enclosing deadline.
Keep two independent T09 companions. The [ledger][schedule]
has 61 cases, 87 invocations and 117 platform rows including 22 Make owners
and eight writers. No extra windows or credit for overlap.

## One budget amendment

Without redistribution the reservations need `2,405 + P` s before the
2,400 s launch stop and `2,705 + P` s against the 2,700 s wall. Neither
deadline moves. **If the bounds become defensible, ask Tim to approve**
a signed schedule raising preparation to `605 + P` and reducing the fewest
other phase ceilings by exactly `5 + P` in total.

For shared, BUILD and CTest respectively, subtract reviewed whole-second
overheads from (84, 158, 180). Reject missing or negative bounds, negative
remainders and unproved replay or custody fit. Take up to each remainder
in descending order until funded, breaking ties CTest, BUILD, shared.
The largest k remainders give the most any k phases can contribute.
Subtract each transfer from its own ceiling. CTest alone requires
`P + H_T ≤ 175`. Pooling requires
`P + H_S + H_B + H_T ≤ 417` **and** every individual phase to fit.
An independent gate must enforce the signed phase ends and earlier case,
resource and wall stops on all launches. No such gate or transfer is approved.

Reproduce from the #137 root with `python3 -I -B -S` on stdin.
Zero overhead below tests arithmetic only. [V.0d’s 170 s transfer and
150 s example][v0d] remain synthetic.

```python
import csv, json
from pathlib import Path

root = Path("docs/research/tooling-architecture")
v = root / "tool-r7-q3b-v0"
s = json.loads((root / "tool-r7-q3b-v0a/evidence/bundle/schedule.json").read_bytes())

def table(name):
    rows = (v / name).read_text().splitlines()
    return list(csv.DictReader((r for r in rows if not r.startswith("#")), delimiter="\t"))

cases = table("cases.tsv")
seconds = {r["key"]: int(r["outer_s"]) for r in table("expect.tsv")}
rows = [(c["id"] + "/" + k, c["phase"], seconds[k]) for c in cases
        for k in (c["invocations"] + " " + c["companion"]).split() if k != "-"]
phases = ("shared", "build", "ctest")
assert len(cases) == 61 and len(rows) == 87 and len(s["platform"]) == 117
assert rows == [(r["id"], r["role"], r["limit"]) for r in s["platform"] if r["role"] in phases]
assert len(s["prepare"]) == 22 and s["prepare"] == json.loads((v / "preparation.json").read_bytes())
need = sum(r["parent"] == "prepare" for r in s["prepare"]) * 121
reserved = tuple(sum(t for _, role, t in rows if role == p) for p in phases)
assert reserved == (26*15 + 6, 14*21 + 3*6 + 10, 28*15) == (396, 322, 420)
assert need == 605 and reserved == tuple(s["seconds"][p] for p in phases)
room = tuple(a-b for a, b in zip((480, 480, 600), reserved))
assert need + sum(reserved) + 240 + 417 == 2400 == 2700 - 300
assert 5 + 175 == max(room) < 5 + 176 and 5 + 417 == sum(room) < 5 + 418
ns = 10**9
assert [-(-t // ns) for t in (175*ns, 175*ns+1)] == [175, 176]
```

## Evidence and authority

| Role | Commit | Tree |
| --- | --- | --- |
| [#137 evidence][pr] | `82c70bbc9dd01ae93ec6a4933ea3de7b5d9081e4` | `9102166dbce7e187330999d1db17ba54ebb451c6` |
| [Accepted offline subject][accepted] | `ee9d89036ab510ec8feef4126ee03a48e2023c45` | `41050eff2967d2501e2a7b92a266f37505d287bb` |
| [Separate #139 timing analysis][budget] | `39388b1875256cec0b189fb386a855e2a3ea24eb` | `a84b678697b3a6e697a24b8e18159497eec1ca4a` |
| [Tooling candidate after #142][candidate] | `0cbb2308752bc47d16fb8e8064fba884aad13e32` | `75dc139992decbcb2124ea747d2a91e4c905c011` |

The local integration ref lagged at `9fb0316`. The [remote comparison][diff]
forks at `482f269d84f4a676a0ca1b2a531c671f6e13fdec`. Candidate-side
changes are documentation and research. Subject and evidence share tools
`420390d74adf0fa96dd39063a5c7e6bd32883368`. No combined qualification.
The [accepted lifecycle][boundary] and offline recording results stand.
A transfer needs renewed timing, containment and signed manifest evidence.
Changing the enclosing contract requires new lifecycle review, witnesses
and binding. Re-review and rebind any new subject even with identical tools.

[Inventory was unavailable][inventory]. No authoritative record or approved
interface was supplied. Operator coordination can avoid competing jobs only.
Host, operator, slots, roots and enforcement remain unbound. No exclusive
Forge use for this review. Require it only for a separately authorized heavy
attempt through custody, after fresh operator and host checks, independent
containment, TOOL and BUILD reviews, maintainer signature on the exact bound
manifest and fresh execution approval.

Preserve [all holds and failures][holds], both quarantines, claims, markers,
aliases, former scratch and protected originals and copies. Keep #129 and
#133 frozen, #132 failed and settlement **UNCONFIRMED**. CUST-01 covers
only six missing temporary originals. Keep [R1][r1], [T06 witness limitation H2][h2]
and [polling-cost F3][f3] open.

No host inspection, workload, CI, policy change, activation, integration or merge.

[obs]: https://github.com/RecastIR/forge/blob/82c70bbc9dd01ae93ec6a4933ea3de7b5d9081e4/docs/research/tooling-architecture/tool-r7-q3b-v0d/observation.md
[limits]: https://github.com/RecastIR/forge/blob/82c70bbc9dd01ae93ec6a4933ea3de7b5d9081e4/docs/research/tooling-architecture/tool-r7-q3b-v0/allocation.md#time-and-containment
[rows]: https://github.com/RecastIR/forge/blob/82c70bbc9dd01ae93ec6a4933ea3de7b5d9081e4/docs/research/tooling-architecture/tool-r7-q3b-v0/preparation.json
[parallel]: https://github.com/golang/go/blob/go1.27.4/src/cmd/go/internal/work/exec.go#L204-L228
[compile]: https://github.com/golang/go/blob/go1.27.4/src/cmd/go/internal/work/gc.go#L122-L129
[asm]: https://github.com/golang/go/blob/go1.27.4/src/cmd/go/internal/work/gc.go#L312
[link]: https://github.com/golang/go/blob/go1.27.4/src/cmd/go/internal/work/gc.go#L638
[gomain]: https://github.com/golang/go/blob/go1.27.4/src/cmd/go/main.go#L94-L104
[sidecar]: https://github.com/golang/go/blob/go1.27.4/src/cmd/vendor/golang.org/x/telemetry/start.go#L138-L229
[setsid]: https://github.com/golang/go/blob/go1.27.4/src/cmd/vendor/golang.org/x/telemetry/start_posix.go#L4-L21
[rlimit]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/getrlimit.2.html
[alias]: https://github.com/apple-oss-distributions/xnu/blob/xnu-11417.101.15/bsd/sys/resource.h#L481-L490
[as]: https://github.com/apple-oss-distributions/xnu/blob/xnu-11417.101.15/bsd/kern/kern_resource.c#L1345-L1352
[coal]: https://github.com/apple-oss-distributions/xnu/blob/xnu-11417.101.15/osfmk/kern/coalition.c#L2346-L2385
[apfs]: https://support.apple.com/guide/disk-utility/add-delete-or-erase-apfs-volumes-dskua9e6a110/mac
[tmp]: https://github.com/golang/go/blob/go1.27.4/src/cmd/go/internal/work/action.go#L275
[start]: https://github.com/RecastIR/forge/blob/ee9d89036ab510ec8feef4126ee03a48e2023c45/tools/internal/reservedwait/owner.go#L260-L339
[exec]: https://developer.apple.com/documentation/endpointsecurity/es_event_type_auth_exec
[fork]: https://developer.apple.com/documentation/endpointsecurity/es_event_type_notify_fork
[esdeadline]: https://developer.apple.com/documentation/endpointsecurity/es_message_t/deadline
[close]: https://github.com/RecastIR/forge/blob/ee9d89036ab510ec8feef4126ee03a48e2023c45/tools/internal/reservedwait/owner.go#L531-L580
[root]: https://developer.apple.com/documentation/endpointsecurity/es_new_client_result_err_not_privileged
[esclient]: https://developer.apple.com/documentation/endpointsecurity/es_new_client(_:_:)
[sealed]: https://github.com/RecastIR/forge/blob/ee9d89036ab510ec8feef4126ee03a48e2023c45/tools/sealed-ctest.sh#L31-L132
[fixture]: https://github.com/RecastIR/forge/blob/82c70bbc9dd01ae93ec6a4933ea3de7b5d9081e4/docs/research/tooling-architecture/tool-r7-q3b-v0/fixture.py#L69-L86
[resume]: https://github.com/RecastIR/forge/blob/ee9d89036ab510ec8feef4126ee03a48e2023c45/tools/internal/reservedwait/observe_wait_test.go#L154-L179
[amend]: https://github.com/RecastIR/forge/blob/82c70bbc9dd01ae93ec6a4933ea3de7b5d9081e4/docs/research/tooling-architecture/tool-r7-q3b1/platform-qualification.md
[boundary]: https://github.com/RecastIR/forge/blob/82c70bbc9dd01ae93ec6a4933ea3de7b5d9081e4/docs/research/tooling-architecture/tool-r7-q3b1/boundary.md#rules
[ack]: https://github.com/RecastIR/forge/blob/ee9d89036ab510ec8feef4126ee03a48e2023c45/tools/internal/cteststage/live.go#L149-L208
[disk]: https://developer.apple.com/documentation/virtualization/vzdiskimagestoragedeviceattachment
[vmstop]: https://developer.apple.com/documentation/virtualization/vzvirtualmachine/stop(completionhandler:)
[ram]: https://developer.apple.com/documentation/virtualization/vzvirtualmachineconfiguration/memorysize
[minram]: https://developer.apple.com/documentation/virtualization/vzmacosconfigurationrequirements/minimumsupportedmemorysize
[vment]: https://developer.apple.com/documentation/bundleresources/entitlements/com.apple.security.virtualization
[install]: https://developer.apple.com/documentation/virtualization/installing-macos-on-a-virtual-machine
[native]: https://github.com/RecastIR/forge/blob/82c70bbc9dd01ae93ec6a4933ea3de7b5d9081e4/docs/research/tooling-architecture/tool-r7-q3b/platform-qualification.md#freeze-before-requesting-an-allocation
[clock]: https://github.com/apple-oss-distributions/xnu/blob/xnu-11417.101.15/osfmk/mach/mach_time.h#L58-L63
[contract]: https://github.com/RecastIR/forge/blob/82c70bbc9dd01ae93ec6a4933ea3de7b5d9081e4/docs/research/tooling-architecture/tool-r7-q3b-v0d/contract.md#independent-inputs
[prep]: https://github.com/RecastIR/forge/blob/ee9d89036ab510ec8feef4126ee03a48e2023c45/tools/compilation-units/provenance.go#L138-L273
[finish]: https://github.com/RecastIR/forge/blob/ee9d89036ab510ec8feef4126ee03a48e2023c45/tools/compilation-units/capture.go#L501-L535
[establish]: https://github.com/RecastIR/forge/blob/ee9d89036ab510ec8feef4126ee03a48e2023c45/tools/internal/ctestsession/establish.go#L56-L197
[compiler]: https://github.com/RecastIR/forge/blob/ee9d89036ab510ec8feef4126ee03a48e2023c45/tools/internal/ctestsession/compiler.go#L113-L120
[binding]: https://github.com/RecastIR/forge/blob/82c70bbc9dd01ae93ec6a4933ea3de7b5d9081e4/docs/research/tooling-architecture/tool-r7-q3b-v0/observers.md#L59-L70
[owner]: https://github.com/RecastIR/forge/blob/ee9d89036ab510ec8feef4126ee03a48e2023c45/tools/compilation-units/owner.go#L17-L45
[ctx]: https://github.com/RecastIR/forge/blob/ee9d89036ab510ec8feef4126ee03a48e2023c45/tools/compilation-units/main.go#L251-L253
[poll]: https://github.com/RecastIR/forge/blob/ee9d89036ab510ec8feef4126ee03a48e2023c45/tools/internal/reservedwait/owner.go#L341-L389
[witness]: https://github.com/RecastIR/forge/blob/82c70bbc9dd01ae93ec6a4933ea3de7b5d9081e4/docs/research/tooling-architecture/tool-r7-q3b-v0/observers.md#clocks-and-intervention
[make]: https://github.com/RecastIR/forge/blob/ee9d89036ab510ec8feef4126ee03a48e2023c45/tools/internal/cteststage/handoff.go#L138-L175
[pairs]: https://github.com/RecastIR/forge/blob/82c70bbc9dd01ae93ec6a4933ea3de7b5d9081e4/docs/research/tooling-architecture/tool-r7-q3b-v0a/contract.md#L50-L72
[drain]: https://github.com/RecastIR/forge/blob/ee9d89036ab510ec8feef4126ee03a48e2023c45/tools/internal/cteststage/retirement.go#L161-L209
[schedule]: https://github.com/RecastIR/forge/blob/82c70bbc9dd01ae93ec6a4933ea3de7b5d9081e4/docs/research/tooling-architecture/tool-r7-q3b-v0a/evidence/bundle/schedule.json
[v0d]: https://github.com/RecastIR/forge/blob/82c70bbc9dd01ae93ec6a4933ea3de7b5d9081e4/docs/research/tooling-architecture/tool-r7-q3b-v0d/README.md#recording-boundary
[pr]: https://github.com/RecastIR/forge/pull/137
[accepted]: https://github.com/RecastIR/forge/blob/82c70bbc9dd01ae93ec6a4933ea3de7b5d9081e4/docs/research/tooling-architecture/tool-r7-q3b1/decisions.md#maintainer-acceptance
[budget]: https://github.com/RecastIR/forge/blob/39388b1875256cec0b189fb386a855e2a3ea24eb/docs/research/tooling-architecture/tool-r7-q3b-v0b/README.md#L71-L101
[candidate]: https://github.com/RecastIR/forge/commit/0cbb2308752bc47d16fb8e8064fba884aad13e32
[diff]: https://github.com/RecastIR/forge/compare/82c70bbc9dd01ae93ec6a4933ea3de7b5d9081e4...0cbb2308752bc47d16fb8e8064fba884aad13e32
[inventory]: https://github.com/RecastIR/forge/blob/82c70bbc9dd01ae93ec6a4933ea3de7b5d9081e4/docs/research/tooling-architecture/tool-r7-q3b-v0a/allocation.md#inventory-unavailable
[holds]: https://github.com/RecastIR/forge/blob/82c70bbc9dd01ae93ec6a4933ea3de7b5d9081e4/docs/research/tooling-architecture/tool-r7-q3b-v0a/allocation.md#what-remains
[telepath]: https://github.com/golang/go/blob/go1.27.4/src/cmd/vendor/golang.org/x/telemetry/internal/telemetry/dir.go#L36-L51
[r1]: https://github.com/RecastIR/forge/blob/82c70bbc9dd01ae93ec6a4933ea3de7b5d9081e4/docs/research/tooling-architecture/tool-r7-q3b-v0a/continuity.md#L188-L202
[h2]: https://github.com/RecastIR/forge/blob/82c70bbc9dd01ae93ec6a4933ea3de7b5d9081e4/docs/research/tooling-architecture/tool-r7-q3b-v0a/adverse.py#L249-L266
[f3]: https://github.com/RecastIR/forge/blob/82c70bbc9dd01ae93ec6a4933ea3de7b5d9081e4/docs/research/tooling-architecture/tool-r7-q3b-v0/observers.md#L126-L138
