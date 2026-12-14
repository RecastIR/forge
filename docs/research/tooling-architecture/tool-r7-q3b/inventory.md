# Before extraction

Frozen at `482f269d84f4a676a0ca1b2a531c671f6e13fdec`, tree `0164e528dd20a82d5212a804039b65fee9badde2`.
[Accepted merge](https://github.com/RecastIR/forge/pull/136#issuecomment-7712805048).
[Blob IDs and archive SHA-256](baseline.txt) include adjacent test and launcher inputs.
[Q4a.1 selections](../tool-r7-q4a/evidence/impact.json) freeze all 28 map hashes, 459 direct contracts, 346 shared prospective inputs and 36 links to 29 active contracts.

| Boundary | BUILD | R7 |
| --- | --- | --- |
| Caller | capture.runBound, including runner preparation | sealed ctest-junit, RunLive → liveStage → operation.run → preflight / execute → invoke |
| Acquisition | Check cancellation and SIGCHLD, null input, StartProcess with Setsid, sole goroutine. Parent close failure after acquisition requires retirement. | Check CTest executable and environment. CommandContext starts and Wait consumes each listing or execution. Make owns a separate command and waiter. |
| Time | 120 s preparation commands, 20 s probe commands, one 1 s retirement | Signal context and loss of Make cancel the direct command. No standalone retirement timer or job deadline in the envelope. Keep matched 900 s CTest argument and per-test watchdogs. |
| Observation | WNOWAIT, reserved group, authorization, terminal poll, seal, wait, absence, release | Direct exit or negative signal and completion time. No reserved group evidence. A surviving inventory writer can delay Wait. |
| Streams | Exclusive files. Partial on uncertainty. Unexpected members defeat eligibility, even if subsequently retired. | Null stdin. Listing stdout collected up to 16 MiB. Execution stdout and all stderr inherited from the worker. 1 MiB passed/failed CTest output settings and 256 MiB report limit. |
| Disposition | Keep primary even on cleanup failure. Inhibit the next command on uncertain evidence. | Bind registration bytes, products, graph and XML. Acknowledge Python then finish Make. Preserve external, inspection, oracle and publication statuses. Only intact registration or eligible fixture success may release. |
| Provenance | 30 inputs including tests, both platforms, module and four LLVM files. 14 compiled project inputs per ARM64 target. v5/v3 producer metadata. | Revision, physical managed claims, original flock via SCM_RIGHTS, session capability, source and product digests. Launcher stages 14 files and selects eight. Worker selects 54 on each of four targets. |

The second consumer includes the full Release listing, selected listing and execution. Make is outside the extraction. Its socket, Python ownership of configure/build, managed directory lock and acknowledgement must survive. Session retirement cannot prove child settlement. Keep [Q1/Q1a, Q2 and BUILD authority](../tool-r7-q3/authorities.md), [private Q4a](../tool-r7-q4a/README.md) and Python semantic verification separate.

## Frozen witnesses

- [V.1](../../compilation-units/retirement/README.md) covers construction before/after acquisition, interruptions, denied observation, loss, surviving writers, resource stability, stopped and immediate children. Preserve the pre-fix consumed-wait defect and eight omissions.
- [V.1a](../../compilation-units/retirement-f1/README.md) C01–C17 includes the timeout → authority zero → settlement seven witness. The old owner confirmed retirement. The corrected record requires conflicts on settle and reap, partial files and retained timeout. Preserve the 25 rejection controls and eight additional omissions.
- [V.2](../../compilation-units/integration/README.md) binds the combined module and source digest `98cb2a8b64747b68969cc94348445b393648cd223dcab7876f8f146705519032`. V.1, V.1a and V.2 native captures remain blocked, preparation not_run. No archived executable is a fixture.
- [R7 controls](../tool-r7/validation.md) preserve 89 native registrations, 88 full Release and seven selected, CTest 8 / Make 2, cancellation 130, diagnostic 0/3/4, late owner loss and publication failure. Full application settlement remains unverified.

[Expected results](expected.tsv) are independent inputs. Each row is a named injected scenario, primary classification, primary signed result (dash means unavailable), retirement, and number of stop, consumed wait and absence operations. Stream-only and family controls keep the process and wider operation verdicts separate. Synthetic scripts cannot qualify the kernel.
