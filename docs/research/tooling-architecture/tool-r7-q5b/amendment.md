# Q5b.1 amendment before implementation

The [machine-readable freeze](amendment.json) supplements the five immutable
files at 03046439a0b041c718ba04105a21599c006f083f. It commits the **expected**
controls separately. Preserve the [reviewed manifest](https://github.com/RecastIR/forge/blob/67992e1bc7dfe146bea7d250a66bdbc04f9c04f3/docs/research/tooling-architecture/tool-r7-q5b/evidence/SHA256SUMS),
[dispatch](https://github.com/RecastIR/forge/blob/67992e1bc7dfe146bea7d250a66bdbc04f9c04f3/docs/research/tooling-architecture/tool-r7-q5b/evidence/dispatch.gz)
and [original policy](../tool-r7-q3/settlement.md). The verified candidate,
Q5a.2, measured reader and Q4a inputs retain their [bindings](sources.json).

## Observed before correction

Read the reviewed Git blobs directly. Check the manifest digest, every member
and both dispatch hashes. Select exactly the 37 IDs from [cases](cases.json)
once each among 113 lines. Ignore twins and challenge names. Use the original
launcher at the start of message and the applicable 180 s suite window or
the command launch plus 30 s. Subtract that deadline from the single queue
stop. All units below are ns.

| Case | Required | Recorded | Excess |
| --- | ---: | ---: | ---: |
| command-watchdog | 266999000000 | 267099000000 | 100000000 |
| command-late | 266999000000 | 267099000001 | 100000001 |
| companion-late | 280000000000 | 280101000000 | 101000000 |
| publication-late | 280000000000 | 280999000000 | 999000000 |

Of 36 traces with handoff, nine include driver_cleanup. The other 27 are
listed by original settlement in the amendment. Of these, 18 confirmed
and five held without a launch, three confirmed after one launch, and
child-open held after two. The overflow trace has no driver. In
grant-minus-ms the driver began at 100000000000. Grant refused at
237001000000 with no launches. Only companion_cleanup ran, ending at
237101000000. The confirmed Q4a non-start leaves driver retirement unproved.

## Proposed correction and expected controls

Use checked integer ns. The first effective failure closes admission and
cancels queued and granted work at once. A stop beats a simultaneous grant
or start. Break simultaneous watchdog ties by original plan order. Retain
later observations and lateness independently. Never transfer a Q4a right
to a waiter. A shared stop leaves each active owner responsible for settlement.
Keep the original exact-fit admission and strict primary and retirement rules.

Record the original driver separately. Anchor its one second at the earlier
of completion, original deadline and applicable stop. Begin observed cleanup
after any bounded child retirement or in-flight publication. Use the frozen
100 ms observation unless a control specifies another value. Never fabricate
an observation from the reserve. Leave the driver open for an outstanding
child. A failure of driver confirmation closes dispatch even on an otherwise
successful path. Require all applicable confirmations before aggregate
settlement. Never grant clearance. Expect 35 timely driver intervals, one
open and one unstarted in the original catalogue. Count observed exclusive
intervals once per owner for job and allocation. Merge overlaps for elapsed
time and retain separate worker demand. Do not add an enclosing duration
to its children. Unknown remainder stays unknown.

The added cases specify ID, base case, synthetic overlay, expected stop,
occurrence and driver disposition. These are isolated dispatch variations.
Freeze a third Dev driver with an elapsed prefix through image #1472,
its original 180 s window and the link through first use #1473–1474.
Require 62 s protected, another 31 s for #1475 and 1 s in-driver suffix,
plus the original job and allocation reserves. Check the shared fixture,
slot availability and queue eligibility at 266 s. The waiter requests only
a place in the operation FIFO. Its owner has no second Q4a grant. Cancel it
at 266.999 s and observe its own 100 ms cleanup. Keep the active child
through 267.099 s, then the console driver through 267.199 s.

Keep both original finish orders. Start stack earlier only in the indicated
overlap controls, after fixture close. Preserve its first expiry through late
publication and simultaneous grant or start. For the 899 ms late publication,
100999999, 101000000 and 101000001 ns of cleanup test the strict boundary.
The extra adverse rows specify mutation, intact source, semantic diagnostic
and occurrence. Verify intact evidence before changing one premise, calculate
all dependent accounts and seals anew, then demand that precise rejection.
Preserve all old decisions, challenges, graphs, witnesses, history and holds.
