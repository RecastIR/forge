# Frozen research baseline

On 12 December 2026 UTC the GitHub provider and remote Git ref both selected [accepted main](https://github.com/RecastIR/forge/commit/1cc33fb916ac36853261f6abcadfb2fb3136cd81), tree `fa27dc5e517ab4aa758a74282820f1de572e12fe`. A new clean checkout of RecastIR/forge was placed on `research/shv-0-secondary-host-verification`. All unqualified repository paths and line references here use this revision. Historical inputs keep their original execution, review and publication revisions.

## Authority at sampling

- [HOST.1 and HOST-D01–12](../../../host-architecture.md) govern target admission. Darwin ARM64 is the only implemented product. Windows x64 remains first additional production host. Cross-generation may precede a Windows build host.
- [ARCH](../../../guest-architecture.md), [INT.2](../../architecture-integration/int2/integration-readiness.md) and [INT.3](../../architecture-integration/int3/README.md) separate guest admission from native resolution and select application milestones. A1 is complete only for the bounded selected root. Use INT.3 for A2. No open A2 PR was observed. The later branch observation is recorded below.
- [CPU-D9](../../../instruction-qualification.md), [MEM](../../../guest-memory-architecture.md), [EXEC and runtime](../../../runtime-architecture.md), [BUILD](../../../building.md) and [CI](../../../testing.md) remain in force. See [coverage](coverage.md) for the installed test owners and evidence producers. A historical document saying a PR was draft reflects its capture date.
- [TOOL.R1](../../tooling-architecture/tool-r1/decisions.md) was merged through #114 at the base. The sole open PR at sampling was [#112](https://github.com/RecastIR/forge/pull/112), draft head `3e7fca9a113c5dadccb4b7405dcc48244a5f7440`. It proposes integrated tooling reconciliation. Its Go cutover is suspended. Python retains qualification authority. No proposed PR behavior was used as accepted behavior. SHV uses one research branch alongside the A2 workstream. It creates no follow-up workstream.

## Local inputs

Debian 13 Linux x86-64, kernel 6.18.64, CPU quota 4, affinity 0–4, cgroup memory 16 GiB, 32 GiB filesystem. GCC/G++ 14.2.0, CPython 3.12.14, isolated CMake 4.5.1, Ninja 1.13.2 and Unicorn 2.1.4. The host's `/usr/bin/go` is unrelated. Used official [Go 1.27.4](../../tooling-architecture/tool-r1/validation.md) Linux amd64, SHA-256 `7226736c2339719cda28fbf3a54d71aa63bcefe376e98cef00034268dab24840`. LLVM, Clang, opt, llc, MC and LLD are from [LLVM 23.1.5 Linux X64](https://github.com/llvm/llvm-project/releases/tag/llvmorg-23.1.5), SHA-256 `c3107384835f788768f614db610e87fba7077f125ca950eb02a78bab0a308065`, checked against [A1.CPU.2 resources](../../application-workloads/a1-cpu2/evidence/resources.json). Both archive digests verified before use. [E4](evidence/E4.txt) records individual LLVM hashes. No Apple SDK, Windows environment or native Linux ARM64 execution was used.

## Publication guard

At this baseline the eight files under [workflows](../../../../.github/workflows) define the following events.

| Workflow stem | Automatic branches | Manual dispatch |
|---|---|---|
| ci | Push to main, PR targeting main | No |
| bench-native | None | Yes |
| entry-lifecycle-research | research/ci-4c-dispatch | Yes |
| reference-reliability | research/ci-4-reference-process-reliability | Yes |
| backing-storage-native | research/mem1b2-native-qualification | Yes |
| compilation-units-native | research/build-1-compilation-units | Yes |
| compilation-lifetimes-native | research/build-1a1-native-qualification | Yes |
| compilation-scalability-native | research/build-0-compilation-scalability | Yes |

Some research pushes are further path-restricted. None matches the SHV branch. The [ordinary workflow](../../../../.github/workflows/ci.yml#L3) has no draft or docs exemption. Opening a draft against main would request CI, including native assignments. Publish the branch only while these triggers hold. No merge, skip directive, manual dispatch or gate modification is part of this research.

## Publication-time refresh

The main SHA and #112 head remained unchanged. Additional work appeared after the initial sample. These observations are **outside accepted main** and excluded from all coverage, economic and experiment denominators.

- [A2.1 branch](https://github.com/RecastIR/forge/tree/5d932c09d6a0e2c9675148f1423659b0fa461d4c/docs/research/application-workloads/a2-1) at `5d932c09d6a0e2c9675148f1423659b0fa461d4c` proposes qrencode 4.1.1. See [application readiness](application-readiness.md). No A2 PR was listed in the refresh.
- [#115](https://github.com/RecastIR/forge/pull/115), draft head `492e245234e0793cd0d406c2fb86c5c48cc62f0a`, proposes sealed Go provisioning and job-local executable lifetime. [#116](https://github.com/RecastIR/forge/pull/116), draft head `d9d34680da8c74ba06130c940926340472c2a4ad`, proposes a strict XML reader with fuller CTest stream observations. Both target a common tooling candidate at `5dd4d5718283af9f5621ff8b6ad5a69cc523ca77`. These are independent-review proposals. Neither establishes current qualification behavior or measured savings for the ordinary workflow. Their base differs from the main branch targeted by a normal SHV PR.
