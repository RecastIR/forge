# Evidence and control matrix

[Public checks archive](evidence/checks.tar.gz) contains the observations
below. Its paths are relative to the extracted scratch directory.
[Reproduction](reproduction.md) gives the commands. Test outcomes describe
local controls on the [measured revision](README.md#pinned-sources).
The original [Q2 matrix](../tool-r7-q2/controls.md) remains separate.

## F1

| ID | Control | Observation |
| --- | --- | --- |
| C01 | checks/witness.json, original negative project layout | Preserved scratch and product both admitted by each independent guard. |
| C02–03 | test_quarantine, selected_and_mandatory and [graph.py](graph.py) | Real negative setup puts per-test scratch and projects under the same reservation before use. Independent publication and reuse refused even during borrowed access. |
| C04 | test_retirement, unsettled_products_stay_in_place | Injected compilation uncertainty keeps input and intermediate products. No reusable project is returned. |
| C05–07 | retained_after_return, parallel_stop_and_restart and observations.json | Scratch, evidence and claim survive return. Independent invocation, ancestor reset and publication refuse the affected tree. |
| C08 | intermediate_transfer_after_peer_refusal | Peer closes admission just before transfer. Intermediate retained, no final native tree or cache admission. |
| C09 | lost_claim_before_launch, replaced_reservation and foreign_nested_claims_and_acquisition | Missing, replaced and failed-to-sync claims fail closed. No failed acquisition enters the body. |
| C10 | selected_and_mandatory, graph.json and descriptors | Original owner removes completed scratch and releases its claim. Repeated successful and failed launches leave descriptor count unchanged. |
| C11 | parallel_stop_and_restart and stop_during_construction | Two concurrent workers stop, queued launches stay closed and restart is refused. |
| C12 | foreign_nested_claims_and_acquisition, test_build_guard and test_qualify_native_ctest | Existing managed, unsettled and guest markers survive. Ordinary callers cannot adopt them. |

## F2

The [baseline witness](witness.py) calls the reviewed reader for all seven
changes. Each positive or negative reconstruction in
[test_invocation.py](../../../../tests/differential/test_invocation.py)
that edits a case reseals the ordered history. Where the expected plan is
being tested, the synthetic acquisition hashes are regenerated as well.

| ID | Control | Observation |
| --- | --- | --- |
| C01 | Binding.setUp, positive shared, workspace and startup controls | Complete matching receipts admitted. |
| C02–04 | case, variant, acquired and run | Foreign fixture, baseline at O2, previous attempt with identical command and transferred producer history refused. |
| C05 | acquired_argv and expected_argv | A different acquisition digest and a coherently rebound wrong signature both fail. |
| C06 | role and startup helper exchange | Relabeling and same-success helper substitution fail. |
| C07–08 | occurrence and resealed mutations | A repeated ordinal fails even with a distinct descriptor and matching acquisition. |
| C09 | shared and checks/graph.json | One ordinary worker configuration authorizes the next case. Real negative project code with synthetic command completion produces one configuration and four builds across two tests. |
| C10–11 | configuration, graph and graph.json | Missing configuration, empty ledger, wrong configuration digest and duplicate configure rejected. |
| C12 | completeness | Missing last execution and extra valid execution refused. |
| C13 | negative | A test identifier changed before synthetic acquisition fails its scheduled test. The coverage unit fixture uses a two-test inventory with a real four-probe plan and a zero-launch control. Production uses the complete 26-test inventory. |
| C14 | workspace | Exchange of valid alignment rejections across variants fails even with the corresponding sidecar summary. |
| C15 | campaign and publication_requires_history_and_generation | Reordered stdin, changed batch offset, baseline/O2 mismatch and switched startup helpers rejected. |
| C16 | diagnostic, campaign BatchAccounting and observations.json | A planned non-launch is readable as a diagnostic only. Interruption and confirmed-exit plus denied final observation cannot qualify. |
| C17 | generation, generation_and_history and publication checks | Old trace, case, startup and unsupported histories rejected for fresh use. |
| C18 | verify.sh and checks/history.json | Pinned Q2 v2 replay retains the same results. Five historical ordinary archives, the spent diagnostic and prior workspace evidence retain their identities. |

## Omission sensitivity

[omissions.py](omissions.py) ran 25 intact and 25 altered subprocesses.
The first 11 preserve the original Q2 omissions in order. The other 14
exercise scratch placement, ownership verification, refusal durability,
artifact handoff, acquisition identity, expected and acquired argv, case,
variant, producer, occurrence, configuration correspondence, completeness
and generation. Each intact control passed. Every alteration produced one
intended assertion. The case and graph predicates have isolated tests so
a later rejection of argv or build inputs cannot mask what changed. No
syntax failures, unexpected unittest errors, skips or deadline failures count.
Each child replaces code in memory and intercepts process creation, signals
and consuming waits. The exact commands, effective source hashes, expected
fragments and assertion text are in `checks/omissions.json`.

## Owner and resource evidence

Q2-C01–C24 retain the original retirement predicates. The new trace format
changes the acquisition fields. See `checks/test_retirement.log`,
`checks/test_differential.log`, `checks/observations.json`,
`checks/authority.json`, `checks/history.json` and the pinned replay.
The Darwin ARM64 controls used harmless owned children and injected failures.
Six representative traces covered normal, nonzero, signal, overflow, timeout
and a descendant retaining a writer. Recorded primary-to-release intervals
ranged from 0.103 to 15.367 ms. These are control observations only.
Descriptors were 4 before and 4 after. The dedicated test also ran eight
success and failed-exec pairs. A real successful child with an injected
denied final probe preserved output, blocked comparison and O2, and left a
durable refusal. That control supplies no new evidence about the historical
incident.

The initiating context owns the directory descriptor, marker and registry.
Workers and nested test scopes borrow them. Project slots lend intermediate
files until an admitted transfer. The registry tracks construction and
cancellation. Only the original child owner consumes status and releases
streams and registration. Exit failures retain the original diagnostic.
No PID reuse experiment, unrelated process inspection, host Linux membership
scan or sanitizer workload was performed. No C++ ownership or guest ABI
change was made. Private, cooperative jobs and group-contained descendants
remain necessary. Adversarial concurrent directory replacement, power-loss
recovery and processes outside the managed group remain outside the claim.

## Local validation

| Scope | Observation |
| --- | --- |
| Darwin Python | 101 differential tests including 27 retirement tests, 17 binding, 5 quarantine, 34 campaign, 12 workspace, 2 workspace reference and 30 reference runner passed. |
| Boundaries | 9 build guard, 17 process inventory, 30 qualification orchestration, 23 trial and 18 style passed. The focused reference lifecycle run passed 25 with 5 Windows-only skips. |
| Linux ARM64 | Private Docker fixture namespace passed 112 with 5 Windows-only skips. The injected pass cleared 86. No production enumeration provider. |
| Sealed regressions | 128 bare and protected results matched, including two expected summary failures. All 35 stage comparisons matched. 43 competing calls refused without mutation. 97 lifecycle observations retained. |
| Quality | Offline Go build, vet, gofmt, tests and race for 12 packages, two native build policy tests, format-check, cached lint provisioning, 157-unit lint, actionlint, shellcheck, shell syntax and whitespace checks passed. Existing C++ warnings remain in quality.log. |
| History | 168 lines of before and after integrity output matched. Original Q2 checksums and pinned replay passed. Structural and historical validation report no validation failures. The historical pilot validator checked retained evidence. |

## Source and regression attribution

[Bindings](evidence/bindings.json) and [full membership](evidence/membership.json.gz)
rebuild the 28 source selections. [Review](evidence/review.json) adds the
separate research controls and reruns the direct and form projections.
[Prospective](evidence/prospective.json) and [qualification](evidence/qualification.json)
preserve exact path differences and per-observation candidate digests.

| Selection | Measured Q2 | Q2a | Added or changed |
| --- | ---: | ---: | ---: |
| Reviewed | 1,937 | 1,941 | 27 |
| Guarded files | 1,818 | 1,822 | 27 |
| Guard directories | 264 | 264 | 0 |
| Application | 1,816 | 1,820 | 27 |
| Ordinary applicability | 1,034 | 1,038 | 25 |
| Pilot | 849 | 853 | 23 |
| Worker compilation per target | 54 | 54 | 0 |
| Prospective common map | 330 | 338 | 26 |
| Stale active contracts | 29 | 29 | 29 direct deltas |
| Dependent form links | 36 | 36 | 0 activated |

Four new differential files cover invocation planning, the negative plan
and two test modules. The conservative inventories also see 23 in-place
edits. The prospective map adds the four new files and the two campaign
modules and their two research producers. Application source identity changes
from `dceb5b85956ce839b2d864c935c50db0fd2215863e68608e6df044fb9e04467a`
to `20ff620c74220914ce840cf8a6a72b545069ba470724ddc8c0f889bc016004ef`.
The launcher embeds its revision. Its input lists and standard library hashes
match. All four worker targets have identical inputs. The measured native
worker remains `9343dd030b35b89672c36c01c235e1afd2b1f4aae03461d13cc032f692ed0f0e`.

The direct union covers 134 paths. Ten managed contracts each change five
direct inputs covering workflow, coverage reader and tests, workspace and
shell orchestration. Nineteen ordinary contracts each change those five plus
the action, diagnostic helpers, differential runner, supervisor, process
owner, startup and negative suite. Each has 13 direct changes. All 459 catalog
records remain intact. None of the prospective identities is active.

[Regression](evidence/regression.json) compares method order, expression,
assertion result, complete normalized diagnostics and exit code. Baseline
and corrected logs match one another and the earlier comparison record.
Normalization removes checkout prefixes and elapsed time and accounts for
the same four-line Q2 fixture shift against the older integration ledger.
Both producers have nine inherited failures in 59 coverage tests and four
in 66 qualification-evidence tests. All 78 qualification tests passed.
A first sandboxed comparator attempt terminated with status 132. The
completed native reruns supply the retained evidence. Main is a separate
comparator and passed those suites.

The separate A1.2 evidence is `checks/adler.base.log` and
`checks/preflight.json`. The reviewed synthetic test failed once in 12
tests. Automatic review declined the corrected module invocation because of
the workload exclusion. [Static comparison](preflight.py) independently
reads both Git trees, the ordered binding table and the exact assertion.
It reproduces the first mismatch at `.github/actions/native-test/action.yml`
before the expected missing Release check. The case, expression, expected
hash, actual hash and normalized diagnostic match. There is no fresh
corrected-module execution claim. This separate failure is excluded from
the 13 and no A1.2 workload was run.
