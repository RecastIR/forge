# Decision · Hold the first Darwin observation

**Unissued draft for the campaign preparation owner.** First obtain
evidence that a reservation authority can supply an authoritative record
or approved read-only interface. [Neither is available](../tool-r7-q3b-v0a/allocation.md#inventory-unavailable).
Leave the authority, individual operator, machine, roots, clock readings,
physical identities and approvals unbound. Do not inspect a host.

## Separate request for review only

Propose one serial attempt on a separately bound native Darwin ARM64
host, using the [measured subject](../tool-r7-q3b1/platform-qualification.md#revision-binding)
and independently verified official Go 1.27.4 distribution. The campaign
preparation owner would perform admission, workspace setup and **row 1
only** of the [preparation manifest](../tool-r7-q3b-v0/preparation.json).
Stop at verified bootstrap handoff, before invoking the output or
`-prepare-build`. No other preparation, platform case or retry.

- **Time.** Propose at most 176 s of activity from the original external
  wall start, then at most 300 s of launch-free shutdown and custody.
  Hard wall 476 s from that same start. Earlier alarms and deadlines win.
  This is a separate smaller request. The blocked campaign retains its
  2,400 s stop and 2,700 s wall. No phase transfer or custody borrowing.
- **Resources.** Stop new work at 1.5 GiB of either combined RSS or
  incremental scratch. Enforce independent hard ceilings of 2 GiB each
  over all groups and sessions, supervisor, compiler, caches, checkout,
  toolchain, temporary copies, evidence and custody. Require a surviving
  independent enforcer able to bar nested launches even on owner loss.
  Keep a single exclusive heavy allocation and no overlap if separately
  authorized. Nothing is reserved here.
- **Clock and evidence.** An independent custodian starts one monotonic
  clock before admission or setup. Retain original attempt, boot and clock
  identities, start, first charged event, verified handoff and uncertainties,
  including proof that no charged work preceded the start. Preserve the
  separate producer echo, source pins, clean detached linked checkout,
  physical root mapping, initial private cache state, distribution hashes,
  environment, exact cwd and argv, exit, streams, fresh artifact identity,
  size and digest independently reopened at handoff, resource trace and
  custody receipts. Keep identifying data private. The [offline reader](README.md#check-a-record-offline)
  accepts the timing projection without a dispatch reading.
- **Stop.** Decline on missing evidence, isolation or ownership ambiguity,
  time or resource margin loss, failed exit, conflicting identity or lost
  enforcement. End immediately on unresolved retirement. Preserve partial
  bytes, alarms, claims, markers and exclusions for independent disposition.
  No competing wait, second window, retry, implicit release or extension.
  An incomplete handoff yields no completed A measurement.

A completed observation whose **lower** elapsed bound exceeds 175 s
rules out every single donor under [#139](https://github.com/RecastIR/forge/blob/39388b1875256cec0b189fb386a855e2a3ea24eb/docs/research/tooling-architecture/tool-r7-q3b-v0b/README.md#L9-L27),
even before charging R or donor overhead. The proposed 176 s stop allows
one whole second past that threshold. A fast observation cannot prove an
upper bound, establish remaining costs or authorize BUILD.

Keep reservation, host binding, independent containment, TOOL and BUILD
reviews, maintainer signature and fresh execution authority separate.
Preserve the [time and custody rules](../tool-r7-q3b-v0/allocation.md#time-and-containment),
both quarantines, protected originals and copies, aliases, former scratch
locations and all prior failures. Keep #129 and #133 frozen and #132
**UNCONFIRMED**. CUST-01 covers only six missing temporary originals.
