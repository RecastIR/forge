# A falsifiable first-launch investigation

[Overview](README.md) · [Capacity thresholds](budgets.md) · [Scheduling](scheduling.md)

**Proposal only. Zero new launches.** The spent #132 allocation supplies
no permission for any block below. Each block needs a distinct decision,
compatible host, fresh root and recorded ceiling.

## Observation and inference

The [retained timing rows](https://github.com/RecastIR/forge/blob/398bf64ac5d9f8dd2902647c8c1329d9bebeaa15/docs/research/application-workloads/a2-rec2b1c/timings.csv)
cover 44 #129 and four main launches. Recomputing elapsed times from
the two Sanitize traces gives the following within-deployment result.
The third row computes each pair's difference before aggregation.

| Milliseconds on Sanitize | n | Minimum | Median | Maximum |
| --- | ---: | ---: | ---: | ---: |
| First required launch | 20 | 413.707 | 423.951 | 434.829 |
| Second required launch | 20 | 20.251 | 21.696 | 23.725 |
| First minus second | 20 | 389.981 | 401.912 | 413.691 |

For the ten detailed Sanitize first launches, the [raw-event replay](integration.md#offline-replay)
matches the [original #132 probe breakdown](https://github.com/RecastIR/forge/blob/398bf64ac5d9f8dd2902647c8c1329d9bebeaa15/docs/research/application-workloads/a2-rec2b1c/attribution.md#what-the-clock-sees).
Each median uses per-launch differences, including silent calls.

| Parent-observed interval | CSV field | Median |
| --- | --- | ---: |
| Request to exec-pipe handoff | `handoff` | 2.637 ms |
| Request to process constructor completion | `constructor` | 2.708 ms |
| Constructor completion to first observed pipe activity (data or EOF) | `to_read` | 421.314 ms |

The first two intervals share a start. The handoff occurs within
construction. Only two of the ten launches emitted data. A parent read
can observe EOF on a silent pipe. Neither event dates guest entry,
validation completion or actual kernel terminal time. Wait status is
also a parent observation. Child CPU and parent wall have different
boundaries. Observer cost remains relevant. The publication hypothesis
is still unproven and no particular host service has been identified.

## Frozen unit and instrumentation

Use the [pinned standalone test](https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/tests/integration/test_executable.py)
as the unit. One pass has return, call, data, fault and last-error, each
with the contract and optimized CLI paths in original order. Regenerate
each image independently. Preserve readiness and import checks, PE
removal, private deployment by replacement, Mach-O and dylib checks,
two required executions and exact terminal comparison. Keep absolute
invocation, deployment-relative cwd, empty PATH, both symbolizers at
`/usr/bin/atos`, stream mapping, descriptor inheritance, signal state,
limits, tools, runtime, signing policy, filesystem, host profile and 30 s
helper behavior equivalent. The fault returns 125 with precisely
`forge: guest memory fault address=0x1 access=1 reason=2` and LF on stderr.
The others return 42. All stdout and other stderr must be empty.

Record source, tree, application and launcher builds, flags, link inputs,
actual program hashes and file identities per deployment, host incarnation,
pressure and task/grant identity. Check continuity around both invocations.
Use symmetric metadata observations and post-use hashing on both arms.
Any extra prelaunch read can itself change the treatment. Require equivalent
code, dependencies and security properties. Explain any nonsemantic
per-publication byte variation independently or reject the pair. Never give
one launcher the other's already executed product, hard link or clone.
New file identity does not guarantee a cold host cache.

Use one monotonic clock per job. Retain raw stamps for queue, link start,
final close and publication, inspection, launch request, first acquired
identity, exec-pipe handoff where observable, constructor return, first
data and EOF per stream, terminal visibility, collection, settlement and
evidence close. Obtain terminal
facts from the existing sole owner. Observers may neither read a pipe nor
wait or signal. Record parent and child CPU, scheduling delay if available,
I/O and memory pressure separately. Use approved operation-scoped traces
only. Missing landmarks remain unknown. Preserve SIP, Gatekeeper, signing,
quarantine attributes, sanitizer checks and all other host controls.

## Bounded blocks

Every block below has a **proposed** 1,800 s all-inclusive cap, up to four
complete passes of ten fresh deployments with two required launches each
(40 deployments, 80 target executions). Count all preparation, build and
helper invocations separately in the frozen plan. If they cannot be bounded
inside the cap, do not start. No replacement slots. Do not chain blocks
automatically. Begin with L1. Request a subsequent block only for a specific
unresolved distinction. No guest qrencode runs.

| Block | Controlled comparison and prediction | Confounders and rejection |
| --- | --- | --- |
| L1 · Launch mechanism | Sanitize passes in Python, Go, Go, Python order. Keep the same Python semantic driver and producer path. Use the external Python and Go owners with matched request transport and ownership controls. Only the direct launcher changes. Compare aligned image, variant and ordinal within each adjacent opposite-order pair. | Fix effective argv including argv[0], env bytes, cwd, fds, sessions, stdin, timeout origin, collection and observation. Separate IPC and service startup. A difference only before construction-end supports a parent cost. A persistent first-use gap in both arms weakens a launcher-only explanation. If parity is impossible report an end-to-end stack contrast only. |
| L2 · Publication and validation | Same launcher, normal immediate use versus a fixed 500 ms **additional** gap after final deployment, ABBA. No intervening execution. Verify actual age and compare publication-to-completion as well as request-to-read. | A reduction bounded by the wait could shift asynchronous work earlier with zero net saving. A stable penalty weakens an age-only explanation. Record authorized per-file activity and validation timestamps where available. File caching, metadata reads, host work and signing remain entangled without direct evidence. |
| L3 · Runtime and sanitizer | Same input recipe and launcher, Dev, Sanitize, Sanitize, Dev. Keep both presets intact. Compare first/second differences and CPU per matched input. Use approved existing runtime or loader landmarks only if independently observable. | A common gap weakens a sanitizer-only explanation. A preset contrast includes different code, linked libraries and build flags. No claim of initializer causality without phase evidence. Never disable the sanitizer in its required arm. |
| L4 · Observation and scheduling | Minimal, detailed, detailed, minimal Sanitize passes, same launcher. Capture per-command timing and available scoped scheduling or loader events in detailed passes. Compare fault data versus silent EOF separately. | Changes confined to detailed observation indicate perturbation. Runnable delay can support contention. Blocked wall without landmarks cannot separate a filesystem, validation, runtime or scheduling wait. Fault and silent programs perform different work. Never add guest output to time them. |

For L1 preflight both launchers on identical **synthetic records** before
requesting native time. Use the same two passes per launcher and ten
matched products per pass. Report all paired differences for each ordinal,
median, range, order effects and per-pass totals. Treat ten observations
inside a pass as clustered. The two opposite-order comparisons provide a diagnostic.
Reliable tail estimates require separate evidence. Compare the effect including
dispatch, readback and retirement with the required savings in
[budgets](budgets.md). A constructor-only reduction on the observed scale
has no demonstrated path to those margins.

## From diagnosis to a suite-level test

Any suite experiment is another allocation. Preserve the
[original six-pair plan](https://github.com/RecastIR/forge/blob/398bf64ac5d9f8dd2902647c8c1329d9bebeaa15/docs/research/application-workloads/a2-rec2b1c/experiments.md)
as a comparison design, with exact frozen #129 versus its separately
approved two-parent treatment, Dev with image and stack, Sanitize with
console, BC/BC/CB/CB/BC/BC alternating targets. No bare rerun of an unsafe
baseline. First establish independent safety coverage for **both** arms
without altering one arm's measured semantics. If a common protective
change changes the baseline, require a new design and a new named producer.
Never present that contrast as the original #129 comparison.

A useful capacity check follows from the old reservations. Six pairs
reserve `3 × (2 × 180 + 120) + 3 × (2 × 300 + 120) = 3,600 s` even
before additional costs beyond the minimum allowances. The previous
3,600 s ceiling cannot promise all pairs plus focused diagnostics or
extra builds. Freeze a separate costed request after evidence review,
reserve both arms before each pair and stop if they do not fit. No
automatic budget increase. One pair is insufficient for readiness.

For any block, stop on the first watchdog, canceled grant, owner uncertainty,
changed workload, missing evidence, uncontrolled overlap, unsupported
instrumentation, identity drift, incorrect bytes or insufficient remaining
reserve. Preserve primary failure, all partial evidence and quarantine
as applicable. No warmups, retries, replacement samples or selective
discarding. Reject a scheduling claim if targets, companion safety,
original deadlines, full job limits or independent observations regress.
No diagnostic block supplies a qualification receipt.
