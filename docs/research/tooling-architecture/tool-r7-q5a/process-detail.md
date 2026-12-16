# Process detail · version 2

This proposed revision of the simulated process data builds on
[the primary projection](contract.md), [companions](supplement.md)
and [lift details](lift-detail.md). First derive and check every
previous commitment. [The new projection](process_detail.py) then
preserves every occurrence, disposition, predecessor, batch, argument
role, method digest, case, result line and required file path. Commit
[the new hashes and six challenges](process-detail.json) before
using the revised data in the verifier. The two populations stay at
38,499 and 38,459 occurrences. The excerpt stays at 729.

## Corrections

* The original placeholder transcript used zero-based batch IDs as
  execution numbers. The pinned process test checks one-based
  executions. Keep batch IDs, independently number the inputs and
  require one matching terminal per input per consuming product.
  Bind each consumer to its own variant and executable digest.
* A placeholder method summary cannot stand for the owner's published
  artifact. Keep the summary and also require the actual publication
  type, digest and JUnit marker for each group.
* The original name-derived synthetic export addresses cannot all fit
  inside one disjoint text section for the managed field checks. Assign
  nonoverlapping offsets in the controlled text window. Check the old
  and new address for every affected lift and guest header, rehash
  the request and require identical arguments and case results
  elsewhere. No change to real export addresses or comparison policy.

## Ordinary

[Retirement definitions](retirement_cases.py) project the nine pinned
scenarios, each for baseline and optimized IR with and without tracing.
Require the 36 v3 records, 196 executions, 1,132 events, 18 paired final
observations, and the exact 165-file manifest plus the manifest itself
in each of Dev, Sanitize and Release. Verify the source identities,
producer and tool products. Validate entry and result streams, unique
invocations per command, sequence and depth, effects, last error, REP
progress and windows, declared contracts and instrumented returns.
A traced observer must leave the raw final observations intact.

[Controlled IR inputs](retirement-inputs.json) come from the pinned
Python test examples. [Reconstruction](retirement_samples.py) belongs
to focused tests only. The graph uses the committed inputs. The
evidence rules cover scenario output and the existing owner comparison.
They do not establish actual code generation, observer reliability,
native process settlement, correct PE bytes or Windows equivalence.

## Managed

Use the [production tree IDs](process-sources.json) for compiler and
runtime under each subject. The complete non-documentation delta
between parent and successor leaves the process sources identical.
[Field views](managed_fields.py) supply the section values, selected
instruction windows, data initialization and export facts to the
independent Python formulas. No PE signatures, linked guest, executable
image or usable object. The four Mach-O header fields follow the
owner's synthetic structural tests. The emitted platform, tool and
emulator labels belong only to the simulated schemas.

[Managed definitions](managed_cases.py) require ten families and 29
groups, 31 independent reference cases and five mutations per Dev
and Sanitize. Require all 266 captured commands, including five shared
preparations, a translation and two four-stage chains per group. Match
the original or abutting section view, observed and unobserved IR,
baseline and O2 products, argument pairs, complete streams and all
file handoffs. The outer inventory separately records provenance,
reference and metadata operations. The original Python checks decide
reference consistency and each preparation, group and variant result.
Native source applicability to a fresh target, actual independent
execution, elapsed costs and hosted admission stay unassessed.

The new controls require rejection of an execution numbered zero,
a repeated case replacing another at constant count, a different
variant's product, a wrong independent result, a missing trace module
and missing managed observer IR. Keep the existing intact twin,
resealing, occurrence and first-rule requirements.
