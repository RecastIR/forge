# Readiness against application milestones

[INT.3](../../architecture-integration/int3/README.md) is the accepted planning baseline. No open A2 PR supplied a more specific application at sampling. Treat the following as readiness analysis. It makes no A2 assignment or dependency.

## What changes after A1

[A1](../../application-workloads/a1-2/README.md) demonstrates ten fixed-buffer cases for two original PE builds and two Darwin variants. The 40 native comparisons are selected-root observations. The [first campaign](../../application-workloads/a1-2/attempt-1/README.md) completed Debug and rejected a zero-duration Windows receipt before building Release. Another translated host would have left that admission problem intact. A1 already used supplemental Linux workspace observations.

A2 calls for a named CRT-dependent CLI when startup or argument handling is the practical demand. A naked function harness omits much of that boundary.

| A2 question | Earlier evidence available | Evidence that must remain native or independent |
|---|---|---|
| Does the frozen PE reach an admitted root with supported imports and defined arguments? | Linux inspect/recovery where built, core lift, negative catalog and ABI checks | Actual execution of the selected PE and applicable reference services |
| Are argv, environment and initial CRT state correct? | Deterministic parameter layout, encoding rejection, allocation-failure and initialization-order fixtures | Frozen Windows observations and real Darwin startup under the same input contract |
| Are heap, TLS, guest memory and partial effects sound? | Runtime-only model replay, origin and checked-transfer controls, managed supplemental comparisons where applicable | Actual native backing, store visibility and settlement. An unexercised path stays open. |
| Are stdout, stderr and errors faithful? | Captured byte expectations, independent models for known cases, Linux pipe and signal controls | Real host stream policies, Windows original bytes and Darwin descriptors. [E2](evidence/E2.txt) shows why environment identity matters. |
| Is termination complete on success and error? | Full-width tagged result and synthetic cleanup controls | Native startup exit rendering, resource owners, thread/group settlement, timeout behavior and unmodified application observations |

The [ordinary matrix](coverage.md) already lists eight startup fixtures with reference-only coverage. Determine their relevance to the selected workload before proposing a new host. Expanding an existing bounded observation can solve a comparison gap that another platform simply repeats.

## Later demands

- **A3, read-only file utility.** New demand for share semantics, cursor, EOF and error precedence strengthens the case for independent Windows recording and deterministic file models. Linux filesystem behavior is useful as an adversarial variation. It cannot define Windows semantics.
- **A4, first composition.** A real EXE/provider pair may expose archive identity, ABI and retirement assumptions. Revisit a resolved harness if repeated bugs depend on actual target calls or provider composition. Do not create a parallel provider model.
- **A5, graphical workload.** Windowing, event ordering and resource ownership increase native dependencies. A function harness would still cover only the computation isolated from those services.

HOST.1 is sufficiently explicit for target rejection, cross-object inspection and bounded experiments. Its only production configuration and Darwin-specific object verification are deliberate narrow points. The debt from waiting is chiefly the risk of implicit assumptions in new runtime calls. Review the actual ABI and mechanism owner with each application change, keep target-C probes current and retain negative controls. Preemptive ELF publication and a universal host interface would duplicate immature startup and service decisions.

**Revisit after a frozen A2 success/error matrix and measured failure history**, or sooner for a reproducible critical correctness gap. Apply the [review thresholds](roadmap.md). A2 proceeds independently regardless of the SHV decision.

## Separate A2.1 branch observation

The publication-time refresh found [qrencode 4.1.1 research](https://github.com/RecastIR/forge/blob/5d932c09d6a0e2c9675148f1423659b0fa461d4c/docs/research/application-workloads/a2-1/README.md) on `research/a2-1-upstream-crt-cli`. This unmerged candidate postdates the initial sample. INT.3 remains the accepted baseline.

The candidate's original diagnostic records for [Debug](https://github.com/RecastIR/forge/blob/5d932c09d6a0e2c9675148f1423659b0fa461d4c/docs/research/application-workloads/a2-1/evidence/Debug.jsonl) and [Release](https://github.com/RecastIR/forge/blob/5d932c09d6a0e2c9675148f1423659b0fa461d4c/docs/research/application-workloads/a2-1/evidence/Release.jsonl) both report `LIFT_UNSUPPORTED_CONTROL_FLOW`. The [readiness analysis](https://github.com/RecastIR/forge/blob/5d932c09d6a0e2c9675148f1423659b0fa461d4c/docs/research/application-workloads/a2-1/readiness.md) places the option dispatch at RVAs `0x3beb` and `0x17478`. The first block is in guest recovery, before any Linux execution could help. Portable proof and rejection tests can address that question on the existing architecture. Static TLS, handler and import observations are downstream demands, with no completed translated application reported.

The branch records nine scenarios × two builds on the existing Wine reference route. Those 18 observations could inform later comparisons of exact stream bytes, including spaces, CRLF and errors. They do not establish Windows-native or Darwin results. SHV inspected the records only. No candidate PE was acquired or run, and no A2 task was changed.
