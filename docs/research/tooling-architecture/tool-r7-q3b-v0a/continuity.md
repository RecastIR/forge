# V.0a amendment · claim scope and continuity (frozen)

This amendment follows review of the V.0a publication at
1f32a7765b160dfcaf0bb3b16dded524c77a6fd4. It corrects V.0a in place.
The [original expectations](contract.md) and [catalogue](mutations.tsv)
stay byte-identical to a59ca7c. The run published at 1f32a77 is replaced.
It stays attributable to its own manifest and earns no credit. The
measured subject, all 61 cases, 87 children, 22 synthetic Make owners,
the operational holds and the allocation block do not change.
No live dispatch, Make, CTest, workflow or native credit.

[Amendment catalogue](continuity.tsv) lists the new controls and the
relabelled frozen controls. Each control must reach its named check
after an intact positive in the same call context.

## V0-F2 · demonstrated scope

V0-F2 qualifies only the synthetic orchestration below and the decisions
of the production helpers it calls. The test overlay, not production
code, sequences each operation.

| Exercised production code | Substituted by the test overlay |
| --- | --- |
| `runCTest` and `runReserved` for execution legs | `operation.run`, `preflight`, `execute` and `liveStage` sequencing |
| `inventoryPipe` with `runReserved` for listing legs | Listing routing through `runCTest`; the overlay calls `runReserved` directly |
| `acknowledgement` on the recorded observation | Delivery over the Make link; the value is computed only |
| `mayRelease` and `releasable` | Make completion, scripted as exit zero |
| `verifyLock`, `claim.verify` and plan reuse refusal | The release callback: `report.verify` in place of `checkEvidence` |
| `checkEvidence` in the negative probe below only | `Status`, never set; inventory, generated registration, products and executable record, never bound |

Vocabulary:

* **Computed acknowledgement** replaces "actual acknowledgement". Record
  it as `ComputedAck` and `SilentComputedAck`.
* **Synthetic helper release** replaces "release" for operation outcomes.
  Record it as `HelperRelease` and `SilentHelperRelease`. Operation
  records must not carry `Ack`, `SilentAck`, `Release` or `SilentRelease`.
* The six releases (T01, T02 and T03, both repetitions) are synthetic
  helper outcomes. Count them as `helper_releases`. A legacy field in an
  operation record fails at `legacy decision field`.
* Inherited reason names `Make acknowledgement` and `false release` are
  frozen by the V.0 catalogue. They name the checks on the computed
  acknowledgement and synthetic helper release.

Preserve the selected acknowledgement and release helper tests.

## Identity record

Capture identities at every checkpoint: acquire, begin and end of each
leg, ack, make-complete and decision. Capture the close checkpoint after
any marker removal and before the lock closes. Record:

* the lock descriptor's device and inode, from `fstat`;
* the plan directory's device and inode, from `lstat`;
* the marker's device, inode and SHA-256 of its contents, from `lstat`
  and a read, or absence.

Keep the existing Go continuity checks at each checkpoint. Create every
operation's fixture directory on the top-level test goroutine. Keep it
until the top-level test ends, so all operation directories in a pass
coexist.

Normalization:

* The bundle records per-operation ordinals: `LockIdentity`,
  `DirectoryIdentity` and `MarkerIdentity`. The ordinal of a value is
  its first-appearance position among the distinct values of that kind
  in the operation, counted from one. An absent marker is zero.
* Raw values go to a per-pass sidecar outside the bundle. The sidecar
  covers every scheduled operation and fault trial, and no other key. It
  is excluded from the repeat inventory and retained as evidence.
* Replay recomputes the ordinals from the sidecar. It requires an exact
  match with the bundle.

The independent reader requires, in this order, with these reasons:

| Requirement | Reason |
| --- | --- |
| One raw entry per checkpoint, for exactly the recorded operations | `identity record` |
| Lock descriptor equals the plan directory at each checkpoint | `lock descriptor` |
| One lock identity throughout the operation | `lock identity` |
| Marker present at every checkpoint before close | `held marker` |
| One marker device and inode while held | `marker identity` |
| One marker digest while held | `marker digest` |
| At close, marker absent exactly after a synthetic helper release | `marker release` |
| Bundle ordinals equal the recomputed ordinals | `identity ordinal` |
| No lock, directory or marker tuple shared between operations of a pass | `shared identity` |

The bundle alone must show ordinal one everywhere, except a zero marker
at close after a synthetic helper release. Its reason is `identity pattern`.

## Evidence callback probe

After the decision and before marker removal, call `mayRelease` again
with the same arguments. Pass the operation's real `checkEvidence`,
wrapped only to record whether it was called and its error. The probe
releases nothing. It stays outside the event stream. Record it as
`EvidenceProbe` with `Reached`, `HelperRelease` and `Error`.

| Operations | Callback | Probe outcome |
| --- | --- | --- |
| T03, both repetitions | Reached | Refused, error `open Makefile: no such file or directory` |
| T01 and T02, both repetitions | Not reached, registration only | Allowed without evidence |
| T04 and every other operation and fault trial | Not reached, refused earlier | Refused, no error |

T03 fails at the first source check, because the synthetic workspace has
no authenticated Make recipe. Later evidence checks are not reached. The
probe establishes refusal, not which missing evidence would fail next.
Reasons: `evidence callback`, `evidence refusal` and `evidence error`.

## Amendment controls

Selections: all 22 scheduled operations; the 6 released and 16 retained
ones; or both repetitions of one pair. Identity controls mutate a copy
of the pass sidecar or bundle record, then check the whole pass.
Checkpoint 1 is the first leg's begin.

| Mutation | Change |
| --- | --- |
| lock-descriptor | Checkpoint 1 lock inode plus one |
| directory-replacement | Checkpoint 1 lock and directory inodes plus one |
| marker-gap | Checkpoint 1 marker absent |
| marker-replacement | Checkpoint 1 marker inode plus one |
| marker-rewrite | Checkpoint 1 marker digest replaced |
| retained-after-release | Close marker equal to the acquire marker |
| lost-claim-marker | Close marker absent |
| missing-identity | Last raw entry removed |
| ordinal-drift | Checkpoint 1 bundle `MarkerIdentity` two |
| shared-identity | Every lock and directory value replaced by the next scheduled operation's acquire values, cyclically |
| legacy-decision | `Release` added, equal to `HelperRelease` |
| unreached-evidence | Probe `Reached` false |
| released-evidence | Probe `HelperRelease` true |
| silent-evidence | Probe `Error` empty |
| reached-registration, reached-diagnostic | Probe `Reached` true |

Relabelled frozen controls keep their mutation and selection. Only the
required check changes, as the `replaces` column shows.

## Outstanding qualification obligations

These remain open and are not credited by V.0a:

* production operation orchestration (`operation.run`, `preflight`,
  `execute`, `liveStage`);
* an actual Make acknowledgement delivered over the link;
* complete evidence validation through `checkEvidence`;
* a successful production release.

## Reader and control corrections

* **T06 before witness.** Read the restarted deadline from each
  recorded T06 restart trial. Bind V.0's duration predicate to its
  source text in the V.0 overlay, `until.Sub(x.Now) > ctestRetirement`.
  Require it to accept the recorded entry and supplied deadline. Require
  V.0a to reject the same record at `original deadline`.
* **Unique labels.** Each reason in `operations.py` and `uncapped.py`
  names one check. For each duplicated reason, the occurrence that the
  frozen controls reach keeps it. The other becomes the name in
  parentheses: `late completion` (completion window), `drain completion`
  (completion record), `shared clock` (event clock), `leg order` (event
  legs), `owner continuity` (operation identity), `claim continuity`
  (closing claim), `observation field` (child field), `admission
  refusal` (refused child), `boundary refusal` (boundary call) and
  `wait retry` (wait order). No frozen control reaches either `stop
  authority`; the stop call becomes `stop call`. Frozen controls reach
  both `settlement order` checks. The membership poll during settlement
  becomes `settlement poll order`. Only the frozen controls listed as
  relabelled in the catalogue change reason.
* **Fault drain controls.** For capped, refusal and late EOF, use the
  fault child without the scheduled row's outside proof and pass the
  fault. Each intact fault child must pass that same call first.
  Scheduled listings keep their own outside proof.
* **Runner.** Check for overlay shadows after the subject is staged.
  Recreate both archive copies before each pass instead of merging.
* **History.** Also attest the 41 checksums of the replaced V.0a
  publication at 1f32a77.

Disclosures, unchanged by this amendment:

* Scheduled listings call `runReserved` directly and bypass `runCTest`
  routing. The selected Q3b.1 tests cover routing and partial files.
* Writer timeout, overflow and denial errors are injected after the real
  drain returns. The drain timer and read-error branches of
  `inventoryPipe` are not exercised in credited cases.
* `uncapped.py` takes cancellation and the primary outcome from the
  pinned trace fields.

## R1 · accepted non-blocking follow-up

CI does not yet run the `cteststage` scripted boundary tests. This
amendment changes no workflow, production source or pinned subject. R1
stays open until a correction:

* runs the existing `cteststage` scripted boundary tests directly in
  ordinary automated CI;
* triggers on changes to `tools/internal/reservedwait/**` and
  `tools/internal/cteststage/**`;
* reuses an existing job, with no additional macOS allocation and no
  duplicate test implementation;
* demonstrates that removing the retirement-start clause
  `o.TimedOut && !o.limits.Enclosing.IsZero()` in
  `tools/internal/reservedwait/owner.go` fails an automated test.

## Expected results

* All 1,140 inherited controls keep their labels and reasons.
* The 194 frozen V.0a additions keep their labels. The 4 relabelled
  controls reach their new reason; the other 190 keep theirs.
* The 230 amendment controls reach their catalogued reason, for 1,564.
* 6 synthetic helper releases; 2 callbacks reached, both refused.
* Every pass has identical bundle files; sidecar raw values may differ.
