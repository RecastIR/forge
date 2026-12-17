# A2.REC.2b.1c · Native-suite scalability and qualification reliability

**B — ARCHITECTURAL CHANGE REQUIRED**

The existing organization has too little demonstrated capacity for the
mandatory work. An independent review of scheduling, interruption and
cumulative budgets is warranted. No safe narrow correction was established.
This is a research-only infrastructure publication. **F2 stays open,
fresh local qualification stays on hold and A2.REC.2c stays blocked.**

| Exact #129 subject | Retained isolated time / margin to 180 s | Gap to 144 s | New representative diagnostic |
|---|---:|---:|---|
| Dev native_console | 179.646 / 0.354 s | 35.646 s | Timed out at 180.104 s with 25 of 53 method successes visible |
| Sanitize native_executable | 161.110 / 18.890 s | 17.110 s | Stopped before scheduling |

The retained profiles use F1 products with unchanged production sources
at #129. Native commands consumed about two thirds of each profile.
On 20 newly deployed Sanitize programs, each one's first required call
took 390–414 ms longer than its second. Most of the time elapsed after
Popen construction and before pipe data or EOF. The responsible host or
runtime mechanism remains unresolved. Second calls cannot replace fresh
execution, publication checks or independent expected results.

The first three-worker cohort also exhausted the guest_stack and
guest_image watchdogs. **Stop remains in effect.** CTest exited 8.
Descendant retirement is unconfirmed. Keep the private root and active
reservation intact. The investigation used 540.422 s through stop
confirmation, 44 application and four secondary main focused launches,
one unpaired suite attempt and zero treatment observations. No
implementation, comparison pair, improvement estimate or repeatability
claim follows. The stop was triggered by the watchdog with time left.

A shared budget and complete receipt reconciliation need review before
any partition. At the observed mix, just 10% more native command work
projects to 192.107 s for Dev console. A higher number of independent
timers cannot recover that cost. The next task is to review owner
settlement, resource scheduling and workload admission together.

## Evidence map

* [Inventory and authorities](inventory.md) · [Method and command data](inventory.json.gz)
* [Timing attribution](attribution.md) · [Individual timings](timings.csv) · [Distributions](summary.json)
* [Frozen design and execution record](experiments.md) · [Plan](plan.json) · [Raw observations](evidence/)
* [Growth and alternatives](scalability.md) · [Proposed architecture](architecture.md)
* [Decisions](decisions.md) · [Integration and identities](integration.md)
* [Offline verification and remaining qualification](qualification.md) · [Checksums](SHA256SUMS)
