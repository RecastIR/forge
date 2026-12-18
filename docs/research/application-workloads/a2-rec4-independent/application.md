# What the two qrencode builds require

[Decision](README.md) · [Strategy comparison](comparison.md) ·
[Criteria fixed first](protocol.md) · [Replay](replay.md)

Every number here comes from the committed
[A2.1 ledgers](../a2-1/inventory.md#reading-the-instruction-and-transfer-ledgers)
through the scripts in this directory. RVAs are hexadecimal. *Measured*
means an earlier compiler run recorded it. *Modelled* means a script here
derived it from the recorded graph. No compiler ran for this study.

## Where the 260 indirect calls get their targets

The [census](census.py) classifies each `CALL64r` and `CALL64m` by the
definitions that reach its operand along recorded paths. It agrees with the
reviewed A2.1 edge label on the 212 rows where that label is specific. A2.1
labels the other 48 unknown. On 32 of those the candidate is this study's
own. It assumes callees preserve non-volatile registers, which is the
calling convention and not a ledger fact.
[Shape table](census.tsv) · [Every site](sites.tsv)

| Shape | Debug | Release | Target known from the image | Existing contract |
| --- | ---: | ---: | --- | --- |
| Import slot, called from memory, an adjacent load or a held register | 84 | 65 | All. The loader publishes the address. | [Imported call recovery](../../../program-architecture.md#imported-call-recovery) |
| Writable local cell, adjacent load then register call | 37 | 0 | All 37, one cell | [Writable local pointer cells](../../../program-architecture.md#writable-local-pointer-cells) |
| Writable local cell, called from memory | 0 | 33 | All 33, the same cell | None |
| Writable local cell, held in a register across code | 1 | 3 | 2 of 4 | None |
| Stack slot reloaded before each call | 0 | 13 | All 13, one saved import | None at this pin |
| Constructor list, walked from memory | 1 | 1 | Both | [Bounded tables](../../../program-architecture.md#bounded-indirect-calls-through-pointer-tables) |
| Pointer table read by index | 4 | 4 | All 8 | None documented |
| Walk through a cursor, a list node or a second pointer | 4 | 4 | Not derived by this census | Three resemble documented forms: the guarded pointer chain at `124a`, the persistent cursor and the forward walk. Not tested here. |
| Value returned by a service | 3 | 3 | Not derived | None. Unreachable from the PE entry. |
| **All** | **134** | **126** | **126 and 118** | |

Release also tail-jumps through the cell once, at `1852`.

One cell carries the writable-cell rows: Debug `1c1e0` and Release `18170`,
linker symbol `__imp___acrt_iob_func`, initial value `1aa50` and `16cc0`. It
is how MinGW code obtains the standard streams. 37 of 134 Debug calls and 35
of 126 Release calls go through it. The other cell, `stUserMathErr`, is a
real mutable callback. `__mingw_setusermatherr` stores its argument there at
`cc70` and `8ee0`. No decoded RIP-relative store in either image overlaps
the first cell, and no instruction forms its address. [Cell
table](cells.tsv)

## Debug `3c88`

The load at `3c81` reads `[1c1e0, 1c1e8)` and `3c88` calls through RAX.

### What recovery can establish before it admits the edge

The compiler reads these from the PE and the decoded load. The
[contract](../../../program-architecture.md#writable-local-pointer-cells)
already checks them in its first two steps. This study has no image
bytes. It takes the same facts from the A2.1 ledger, section and symbol
records.

* The eight bytes are not an import slot. The import path keeps precedence.
* They are private, readable, writable, non-executable, file-backed `.data`.
* Exactly one DIR64 relocation covers them.
* The relocated initial value is `1aa50`, a recorded function entry.
* Every edge into the call passes through the one full-width load.

### What it must prove, and cannot

Step 3 asks that the eight bytes still hold that value at every execution
of `3c81`. That is a statement about every instruction that can run first.
The [obligation ledger](obligations.py) follows the production walk without
its checks or budgets and tags what it meets. [Per-call table](anchors.tsv)

| Part of the prefix | Positions | Discharged today | Open |
| --- | ---: | --- | --- |
| Walked in `mainCRTStartup`, `__tmainCRTStartup`, `main`, calls included | 450 | 44 disjoint or frame stores | 10 stores through computed pointers |
| Of those, calls crossed | 38 | 18: `atoi` × 4, `_stricmp` × 14 | 10 catalogued services without a declared effect, 9 guest calls, 1 call at `124a` whose candidate the census does not derive |
| `getopt_long` at `42a3`: 7 functions | 703 | 74 stores | 4 pointer stores, 11 + 2 service calls, 17 guest calls |
| `color_set` at `41a2` and `41f0`: 49 functions | 8,536 | 522 stores | 293 pointer stores, 92 + 72 service calls, 215 guest calls, 50 stores outside the walk's forms |
| `_pei386_runtime_relocator` at `124c`: 8 functions | 437 | 9 stores | 12 pointer stores, 8 service calls, 17 guest calls |
| `__main` at `1383` and `3b90`: 5 functions | 50 | 1 store | 1 service call, 1 table call |

The cones overlap. Counted once, the site needs 317 distinct stores through
computed pointers or of unknown extent shown harmless. Each is a bound on
this program's data: where a pointer into `argv`, a scan buffer or a
big-number digit array can point. Three studies went into this one prefix:
[REC.3](../a2-rec3/README.md), [CRT.4](../a2-crt4/README.md) and the [argv
lifetime study](../qrencode-argv/README.md). Together they hold 3,885 lines
of Markdown and 2,878 lines of Python. They cover `getopt_long` and the
argument vector it permutes. The edge is still refused. `color_set` is next
in the same loop with 293 more such stores, inside MinGW's `sscanf`.

**The first missing evidence is still `42a3`.** The model stops there with
24 positions and 23 edges, the measured figures. With a summary for
`getopt_long` the model stops next at `color_set`, `41a2`. The position
budget runs out before the walk leaves `main`.

### Three independent reasons the site is refused

| Reason | Kind | Evidence |
| --- | --- | --- |
| Unproved returning call effects at `42a3` | Measured | [CRT.4](../a2-crt4/README.md#measured-recovery). Reproduced by the model at 24 / 23. |
| Position and edge budgets | Modelled | The settled walk through `main` alone needs 282 positions and 318 edges against 256 and 256. With startup it needs 453 and 511. |
| Pre-entry TLS callbacks | Modelled from the contract | Both images list two callbacks. The walk rejects at the PE entry whenever any exist. |

Removing one leaves the other two. In the model, all 37 Debug and all 36
Release uses of the cell reach the PE entry and exceed 256 positions, and
none is admitted. Only `3c88` has a measured refusal. The Release uses
have no rule to be refused by. [Per-site table](obligations.tsv) · [Totals](summary.tsv)

### Reconciling the entry measurements

| Recorded | This study |
| --- | --- |
| `strchr` staged five calls per image and admitted no edge | The refusal is the guest call at `42a3`. The walk asks whether that call preserves image data and never looks at the callee's imports. Binding `strchr` gives its five call sites a return and nothing else. It has no effect declaration. Only `atoi` and `_stricmp` do. [Services](services.tsv) |
| Frame proof at `42a8`: 226 positions and 439 edges, 343 and 695 on the settled graph | [Recorded](../a2-rec3/frame-stores.md#returns-charged-work-and-graph-growth) against separate limits of 1,024 and 4,096. Neither was reached, so frame cost does not explain the refusal. The model here accepts frame stores the rule accepts and does not charge that budget. Nine Debug sites first meet a frame whose base comes from `MOV RBP, RSP`, which the rule does not accept. |
| 24 positions, 23 edges at the Debug refusal | Reproduced exactly, with the sequential predecessor first. |
| 282 positions, 318 edges through settled `main` | Reproduced exactly. 314 distinct edges. |
| 16 of 31 join predecessors at the proof | All 31 are predecessors of `4283` on the settled graph. The proof runs when a site is first staged. `main` then held 359 of its final 552 steps. The 16 were the loop entry, the fourteen format exits and `4277`. The other 15 arms end in returns that were not yet known, nine of them from `getopt_long` itself. That reading fits the record. It was not checked against the compiler. The contract repeats the proof on the settled graph for this reason. The refusal did not depend on the missing arms: both graphs reach `42a3` after 24 positions. |
| 18 of 22 call sites with both effect bits | The 22 sites are 4 `atoi`, 14 `_stricmp`, `__main`, `color_set` twice and `getopt_long`. The first 18 have a declared read-only effect. |

## Release `17901` and the twelve later reloads

`174d1` loads the `_stricmp` import slot into RAX. `174d8` saves RAX to
`[rsp+38]`. `174dd` calls it. Each of the thirteen later sites reloads
`[rsp+38]` and calls RAX. [Reload table](reloads.tsv)

| Fact | Finding |
| --- | --- |
| Stores that reach each reload | One: the full-width save at `174d8`, on every recorded path, for all 13. |
| Saved value | The `_stricmp` import slot `253b0`, loaded at `174d1`. |
| Crossed between save and reload *k* | 6 + 7(*k* − 1) positions. No store of any kind. No stack-pointer write. |
| Calls crossed | *k*: the `_stricmp` call at `174dd` and the *k* − 1 earlier reloads. |
| Paths from the function entry that miss the save | None recorded. |

**What is unknown at `17901`.** Nothing about the reload itself. This pin
has no rule that recognises one, so recovery cannot ask the question. The
premises are structural or already declared: one reaching definition, a
frame slot in the current activation, a read-only service in between, the
ordinary import binding and a live comparison with the loader-published
address before the frame changes.

One premise is borrowed, and it can be bounded. "Every recorded path"
assumes the recorded graph of `main` is complete. `main` has three
computed jumps. [Table of all 36 in both builds](switches.tsv)

| Jump | Guard | Bound | Recorded entries | Destinations |
| --- | --- | ---: | ---: | ---: |
| `17478` | `cmp eax` at `17466`, base held in a register | 118 | 119 | 20 |
| `175d2` | `cmp al` at `175b9`, index zero-extended from AL | 41 | 42 | 5 |
| `178e9` | `cmp` of an image dword at `178c8`, reloaded at `178d5` | 13 | 14 | 12 |

Each list has exactly one entry per value its guard admits. Each guard
reaches its jump along a single path. At `178e9` the compare and the
reload read the same address with only the conditional jump between
them, so the index can exceed the bound only if something writes that
dword between two adjacent instructions.

So the recorded graph is complete if the three guards are accepted. The
first is the documented held-base form. I found no
[documented form](../../../program-architecture.md#bounded-indirect-branches)
for the byte compare or for the compare of image memory. Until a rule
accepts them, recovery cannot certify those edges and nothing in `main`
can publish, the reloads included. That is a missing rule, not an unknown
about the program. [#152](https://github.com/RecastIR/forge/pull/152)
audits the third guard.

**The same reasoning covers the other twelve, by induction.** Reload *k*
crosses only earlier reloads. Admitting them in order uses each site's
result once and never its own continuation. No pointer store, guest call or
uncatalogued service appears. The cost grows by seven positions per site.
The induction is acyclic on the recorded graph and inherits the borrowed
premise above.

This is the opposite of Debug. The stack slot is redefined inside the
activation, so nothing before the save matters. The image cell is never
redefined, so everything since process start matters.

A caution from the frozen
[#129](https://github.com/RecastIR/forge/pull/129): the other
[REC.4 draft](https://github.com/RecastIR/forge/pull/151) reports that its
experiment reached 13 provisional bindings and finalized none. Staging is
not publication. This study adds no evidence on that gap.

## The stack probe at `c929`

`c929` in `_pei386_runtime_relocator` calls `___chkstk_ms` at `d490`. The
[startup trace](../qrencode-argv/startup.md#the-relocator-probe) records
two separate problems.

| Problem | Owner | What it blocks |
| --- | --- | --- |
| `[d490, d4c2)` has no exception record and begins with a PUSH. Inferred-leaf recovery rejects stack instructions. | MEM.4, unwind coverage and leaf recovery | Recovering the helper's body, and with it a complete relocator. |
| `d4bb` ORs zero into `[0x70000b60, 0x70000b68)`. A modify needs all eight bytes concrete. A fresh stack has none. | MEM.3, strict stack initialization | Executing the probe. |

**Neither affects the current refusal.** The measured walk stops in `main`
after 24 positions and never reaches startup. In the model with the budget
lifted, the call at `124c` is one of nine guest calls the walk must cross.
Any guest call is refused today, with or without a body for `d490`. The
relocator's cone holds 12 pointer stores and 8 undeclared services of its
own.

Both stay open under every strategy compared here. They block executing
startup, not identifying a target. No follow-up to the
[handoff](../qrencode-argv/README.md#handoff) had been published when this
was written. The probe study stays separate.

## What still blocks the application

Granting every target identity would not finish either build.

| Blocker | Evidence |
| --- | --- |
| Services outside the catalogue | 30 names called from 160 Debug and 155 Release sites in entry-reachable code. `memset`, `fputc`, `fputs` and `realloc` lead. No new service is in scope. [Services](services.tsv) |
| What follows a cell call | After 32 of 37 Debug cell calls the next call is the guest's own `fprintf`: 49 functions and 31 call sites of services outside the catalogue. [Totals](summary.tsv) |
| Deferred site errors already recorded | 114 Debug and 28 Release [after return discovery](../a2-crt4/README.md#measured-recovery). |
| The stack probe | Above. |
| Pre-entry TLS callbacks | Two per image. Their run-time dispatch is a separate contract. |
| Indexed table calls | `maskMakers` and its micro-QR twin: four sites per build with reviewed initial targets. The documented table rules are walks. The [switch rule](../../../program-architecture.md#bounded-indirect-branches) lists calls through tables as unsupported. The index bounds were not examined. |
| Two Release switch guards in `main` | The byte compare at `175b9` and the image-memory compare at `178c8` match no documented form. Their edge lists equal their bounds. [Switches](switches.tsv) |

No guest executed. No edge was published. Progress here means a changed
first refusal, measured by the existing observers in a later assignment.

## How far two builds carry

Both builds are one program, one compiler family and one C runtime. The 72
cell uses are one linker idiom. They show that one idiom can dominate an
application's indirect calls, and that proving it clean means proving the
program's whole prefix memory-safe. They do not show how often other
toolchains produce writable cells, real mutable callbacks or virtual
dispatch. The Release reloads are thirteen copies of one spill. The
controls in the [comparison](comparison.md#controls) are synthetic and
cover the mechanisms, not their frequency.
