# TOOL.R1 · A Go-owned operation with independent verification

**Architecture accepted on December 12, 2026.** [R1.1–R1.7 and the migration roadmap](decisions.md) record the conditions on the reviewed research. Implementation and qualification require separate authorization. Python remains authoritative. Keep [#112](https://github.com/RecastIR/forge/pull/112) suspended and [#114](https://github.com/RecastIR/forge/pull/114) unmerged pending final review of the acceptance records.

## Findings

- **The current protection path consumes most of the time before Go sees a report.** On the Release filter alone the exact same #112 binary took 2.10 ms bare and 78.15 ms protected. The incumbent Python command took 46.05 ms. Instrumentation attributes 47.71 ms to startup through verifier loading, 13.49 ms to hashing the compiler driver and 7.54 ms to Git. Keep independent checks of worker bytes and lifetime.
- **The original parser is a real second bottleneck.** The standard decoder’s RawToken accounted for 93% of sampled Dev CPU. The narrow standard-library experiment yielded little. The reviewed xmltext experiment processed full ordered stream facts in 1.62 ms versus 10.79 ms for the extended reader. Late malformed input took 13.85 ms with the diagnostic fallback.
- **Compare equivalent report checks.** Replaying the exact 54 cases reproduced all 38 standalone #112 discrepancies. Four research gate variants each matched Python on the three accepted and 51 rejected inputs including status, stdout, stderr and summary. Independent omission controls detected 16 deliberately broken binaries. Neither a gate nor a corpus match qualifies a producer.
- **A session changes the economics.** On the same Dev inputs the Python CLI took 66.19 ms, the protected extended reader 29.02 ms and the protected xmltext operation 17.78 ms. Fifty operations in one xmltext launch took 236 ms versus 3.18 s for 50 Python launches. The Go experiment also incurred 10.44 s cold or 2.46 s cached construction. Warm Python took 12.26 ms per in-process operation. Starting a Go child for each Python projection remains unattractive.
- **Choose typed packages with Go orchestration by owner.** Move compilation proof to the build boundary and preserve an independent launcher for sealed jobs. The selected parser candidate is the strict xmltext API at 5b6beafd8ca94efda9d0e4961792d42877fc7c71. No new production dependency is authorized. Migrate active project Python by responsibility. Separate Conan hooks, Unicorn integration and historical replay from executable count targets.

These findings apply to supplemental Linux amd64 runs. Sealed-session consumption changes D14 assumptions. The batch is an offline workload. Complete host orchestration, source-size savings after retirement, native macOS behavior and hosted savings are unproven.

## Review order

| Question | Evidence |
|---|---|
| What is expensive, and how repeatable is it? | [Attribution](performance.md), [observation tables](observations.md), [raw measurements](results) |
| Which checks move and which remain independent? | [Provisioning matrix](trust.md), [session launcher](session/main.go), [private builder](build.py), [raw exec traces](results/images.json) |
| Which XML implementation warrants further work? | [Screen, parser profiles, decision and limits](xml/README.md) |
| How would the whole architecture work? | [Design and admission boundaries](architecture.md), [Go overlay](gate), [current outcomes](results/parity.json), [omission and lifetime controls](results/controls.json) |
| Can active Python retire? | [Inventory and residual dependencies](retirement.md), [accepted decisions and roadmap](decisions.md) |
| How do I independently check these results? | [Reproduction, unsuccessful observations and validation](validation.md) |

## Source ledger

| Scope | Immutable source |
|---|---|
| Integrated authority | [8ad875fa00ec1c9030191f0a828325993e09a683](https://github.com/RecastIR/forge/commit/8ad875fa00ec1c9030191f0a828325993e09a683) |
| Candidate, accepted 2b.1 verifier and current controls | [3e7fca9a113c5dadccb4b7405dcc48244a5f7440](https://github.com/RecastIR/forge/tree/3e7fca9a113c5dadccb4b7405dcc48244a5f7440/docs/research/tooling-architecture/junit-integration) |
| Historical 54-name comparison | [00e7906d8ec7bc1a27661a16a4cc4ddbbdb7e6ec](https://github.com/RecastIR/forge/commit/00e7906d8ec7bc1a27661a16a4cc4ddbbdb7e6ec) |
| Authenticated producer | [4229677841f8036888e3594e48a7541e592ee59c](https://github.com/RecastIR/forge/commit/4229677841f8036888e3594e48a7541e592ee59c), tree 41d735b66dd9d28c2e242dfd32341422ffd52e62 |
| Historical inputs | [CI.6c.3 split archive](../../compilation-validation/ci6c3/archive.json), [second attempt closure](../../compilation-validation/ci6c3/attempt-2/closure.json), [exact current cases and hashes](https://github.com/RecastIR/forge/blob/3e7fca9a113c5dadccb4b7405dcc48244a5f7440/docs/research/tooling-architecture/junit-integration/current.json) |

Run 48956426210 attempt 1 produced the native files. Attempt 2 reused those products after failed Wine and aggregate observations. Nothing here reissues evidence or attributes those historical results to this checkout.
