# Cross-worker completion dependencies

[The earlier checks](delivery.md) require delivery of the shared fixture,
the driver, its completion and every consumer. A review of the mixed
order exposed a separate obligation. A consumer must wait for the
fixture's successful completion even if its product arrived earlier.
It must still name the correct shared product. This is a requirement
on both the plan and execution.

[These extra edges](precedence.json) are frozen before use. Rebuild
the [previous population](process-detail.md) at its commitment. Require
the same rows, append only the new predecessor to each affected request
and verify that removing just that edge restores the original request.
[The projection](precedence.py) moves prerequisites ahead of consumers
in the definition order, leaving unrelated workers free to interleave.

* Derive membership from the CMake fixture properties. Match each
  required fixture to the setup test, shared product and completion
  in that preset. There are 39 consumers per Dev and Sanitize, three
  in Release and one each in Xcode Debug and Release. The excerpt
  has three.
* Keep both reference lanes inside their Windows fixture job.
  Require completion of the selected Dev packages before the Release
  differential input stage. There are 86 additional dependencies per
  full subject including the 83 fixture consumers.
* Extract both `id:` and `- id:` entries in all 16 job definitions at
  the parent. The prior projection's list included only the former.
  Compare the original subset as well as the complete ID sequences.
  The Dev job binds the filter decision before native tests. The
  later `capture-selection` record confirms that decision for packaging.
  Upload and package inventories use logical delivery order. The
  projection does not attest to physical upload time.

Move a consumer ahead of fixture completion, a reference outside its
job and the differential input ahead of packaging. In each case
preserve the full inventory, recompute delivery hashes and require
`order.dependency` at the consumer naming the precise missing
predecessor. Retain the [earlier controls](negative-controls.json)
including the original missing producer and orphan consumer.
