# Cost of adding coverage

## A model a reviewer can recompute

Use each isolated, instrumented F1 suite as one reference point. For one
exclusive category with observed cost C and growth g, project
`T(g) = observed CTest seconds + g × C`. Hold everything else fixed.
[Replay](verify.py) derives the [table](summary.json) from the original
commands. The two subjects have different mixes. These are **projections
in seconds**, with no assumed improvement, overlap, additional contention
or nonlinear cache effect. Each row is a separate scenario.

| Work that grows | Current s within suite | +10% | +25% | +50% |
|---|---:|---:|---:|---:|
| Dev console, first-launch proxy | 123.961 | 192.042 | 210.636 | 241.626 |
| All Dev console native commands | 124.610 | 192.107 | 210.798 | 241.951 |
| Dev lift | 39.070 | 183.553 | 189.413 | 199.181 |
| Dev contract | 12.529 | 180.899 | 182.778 | 185.911 |
| Dev native + lift + contract | 176.209 | 197.267 | 223.698 | 267.751 |
| Sanitize executable, first-launch proxy | 106.066 | 171.717 | 187.627 | 214.143 |
| All Sanitize executable native commands | 106.595 | 171.769 | 187.759 | 214.407 |
| Sanitize lift | 31.543 | 164.264 | 168.996 | 176.881 |
| Sanitize contract | 12.755 | 162.386 | 164.299 | 167.488 |
| Sanitize native + lift + contract | 150.893 | 176.199 | 198.833 | 236.556 |
| Sanitize saved method alone | 39.642 | 165.074 | 171.020 | 180.931 |

The first-launch proxy is inside native. The saved row includes part of
every major category. Use the unrounded inventory for calculations.
Native accounts for 69.4% and 66.2% of these two observed suites.
The first-command proxy accounts for 99.48% and 99.50% of native time.
Just 0.284% growth in Dev native time would use the retained margin.
For Sanitize the corresponding figure is 17.72%. The failed cohort
has no finite observed completion time to use as a second model point.

### Count the work induced by a change

* An independent PE can add generator work outside the suite and private
  assembly, publication, inspection, linking and one or more first calls
  inside. A new input to an existing invocation has a different cost.
  The historical first-call means are about 406 and 453 ms versus 7.5
  and 21.2 ms for subsequent calls. These are mix averages.
* Load bases and optimization variants multiply independent emissions.
  A saved-style positive mode at two bases and two variants implies four
  fresh native runs plus its upstream work. A separate corrupted path
  brings its own links and exact fault observations. Forty new first calls
  at the Sanitize mean would cost about 18.1 s before upstream costs.
* New services add stream, redirection, fault, lifecycle and reference
  combinations. One Console vfprintf method cost 26.698 s. One saved
  method cost 39.642 s. A negative case failing before emission can be
  cheaper while still testing an irreplaceable publication guarantee.
  Cost each whole path and count a shared producer once.
* Both targets are missed even with fixed inventory. With all else held
  constant, hitting 144 s solely via first-call savings would need 116.9 ms
  per Dev first call and 73.1 ms per Sanitize first call (28.8% and 16.1%).
  These are planning gaps. No measured correction supplies them.

## Alternatives

| Intervention | What it could affect | Evidence and consequence |
|---|---|---|
| Maintain ordinary workers, coordinate launch-heavy tests | Simultaneous fresh publications and link activity | The three eligible consumers timed out together on a cleared host. CPU samples do not establish saturation. A shared lock or stronger reservation might help, but queueing can shift a failure to another suite or job. Test the full schedules and owner release independently. |
| Separate build, fixture and test pressure | Avoid competing work | The fresh fixture finished before all three scripts. No overlapping build was needed to see the failure. Existing processor reservations do not measure launch pressure. Cleaner scheduling alone cannot be credited with restoring the isolated 144 s target. |
| Attribute sanitizer cost | Instrumented runtime, compilation and linking | The two threatened suites do different work. Both show a first-use pattern. The original sanitizer, runtime and symbolizer obligations must remain. There is no matched sanitizer-off experiment. |
| Reduce discovery or immutable metadata reads | Parent and helper work | FixtureMetadata already limits immutable reuse. Retain mutated-copy invalidation, missing-tool and altered-environment controls. Historical residuals of 1.087 and 0.592 s include more than discovery. No large avoidable component was identified. |
| Consolidate repeated lifts or contracts | Preparation | Later keyed lifts and contracts total 1.805 + 1.711 s on Dev and 0.478 + 5.040 s on Sanitize. Even granting those times back leaves 176.130 and 155.592 s. The keys omit flags, output, ownership and failure intent. The immediate branch-proof duplicate accounts for 0.127 s and couples diagnosis to execution if removed. |
| Share synthetic preparation | Repeated assembly and PE creation | Only 0.540 s on Sanitize, of which 0.491 s is saved dispatch. The two DLL import libraries are already shared within that method. Preserve fresh mode-specific inputs and independent failure paths. |
| Remove subprocess boundaries, warm programs or reuse outcomes | First-launch cost | Warmup still pays for the first run. A long-lived worker or shared result would lose fresh startup, standalone packaging, process effects, signal, cleanup or exact failure observations. Neither the existing verifier nor this study admits such substitutions. |
| Partition by semantic family | Attribution, bounded work and explicit receipt coverage | A split adds setup and receipts. It cannot itself recover elapsed time. [Budget analysis](architecture.md) shows why a fixed total, resource admission and independent equivalence review must come first. |

The [retained repeated-command analysis](https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/docs/research/application-workloads/a2-rec2b1/watchdog-investigation/suites.md)
documents the distinct cases behind the keyed totals. There is no
justified small performance patch. Keep the 20% engineering reserve for
review. The data are insufficient to estimate a reliable tail percentile
or set a replacement target.
