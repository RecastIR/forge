# FS.1 qualification package

This package supports the [filesystem architecture recommendation](../guest-filesystem-architecture.md).
It contains native reference/capability fixtures and a separate executable
candidate model. None of these programs links Forge or admits a new guest API.

The source audit baseline is
`34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f`. Each retained capture names its own
committed producer revision and SHA-256 scope. The audit baseline and capture
revision have different meanings; later captures do not silently advance the
source audit.

## Files and authority

| File | Purpose |
| --- | --- |
| [windows.cpp](windows.cpp) | Native Windows x64 / local NTFS reference behavior, using wide Win32 APIs |
| [windows-reference.md](windows-reference.md) | Windows fixture contracts, source references, error-state rules and limits |
| [posix.cpp](posix.cpp) | Darwin ARM64 host capabilities; Linux execution is portability evidence only |
| [host-paths.md](host-paths.md) | Host mechanism scope, references, cleanup and profile considerations |
| [path-corpus.json](path-corpus.json) | Proposed parser examples, explicitly unexecuted against a production guest parser |
| [model.go](model.go) | Bounded logical acquisition, publication, effect, cleanup and retirement schedules |
| [capture/main.go](capture/main.go) | Go orchestration, compiler/execution records, source checks and failure preservation |
| [revision.py](revision.py) | Thin bridge to the repository's shared `evidence_revisions.History` |
| [validate.py](validate.py) | Typed semantic predicates, historical integrity, applicability and corruption controls |
| [lifecycle.py](lifecycle.py) | Independent v2 action, identity, admission and ownership replay |
| [historical_inventory.py](historical_inventory.py) | Authoritative ledger membership, profile and hosted-provenance binding |
| [producer_contracts.py](producer_contracts.py) | Exact command contracts selected by historical capture-driver bytes |
| [captures.json](captures.json) | Versioned authoritative receipt/raw inventory, producer revisions and hosted artifact provenance |
| [fs1a-review.md](fs1a-review.md) | Review-finding disposition, reproduced false passes and qualification boundaries |
| [validation.md](validation.md) | Exact repository checks, results, failure history and resource-safety scope |

The new orchestration and model use only the Go standard library. They are
standalone research executables: `go run path/to/file.go` does not enter the
`tools/` module or change its pinned toolchain. Local development used Go
1.26.5; every capture records the actual compiler. The existing
[`evidence_revisions.py`](../evidence_revisions.py) remains the authority for
reading committed objects, ancestry, missing history and applicability. Its
Python implementation is reused rather than translated into a second Go revision
implementation. The CMake/performance-specific helpers under
`tools/internal/research` do not supply these native filesystem predicates and
are not imported across their module's `internal` boundary.

## FS.1a evidence correction

FS.1a starts from reviewed head `58ed2223a9fac13e6e3b677a4fc815e193cdd4c7`.
The [review disposition](fs1a-review.md) records three reproduced false-pass
families and their separate fixes. The original 23 receipts, 21 retained raw
files and three APFS setup logs remain byte-for-byte unchanged, including four
failed captures and two failed setup attempts. Historical producer commits must
remain reachable; merge this PR while preserving its commit identities.

The original `forge-fs-model-v1` receipts establish their recorded aggregate
ownership transitions. They do **not** establish schedule-specific process,
handle, acquisition, operation or delivery causality. The new
`forge-fs-model-v2` contract records those transitions during execution and is
registered separately under profile `lifecycle-causality-v2`. Its production
and native qualification boundaries are unchanged.

## Retained results

The original FS.1 Windows/v1-model/Linux producer is
`1462b8028bf65d3974fb23c1f60a63d743751041`; the final Darwin producer is
`5cddc7fdd21fb25b0730420e57e9074e05f58c53`. Their fixture/driver/validator source
scopes agree. The later revision corrects and records the case-sensitive image
recipe without changing native predicates. The audited production baseline remains
`34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f`. Source identities, command output and
raw observations are in each linked receipt; the [capture ledger](captures.json)
also records archive digests and hosted run/job identities. Results below are
native observations or model results, not Forge implementation qualification.

| Retained capture | Actual profile | Result and semantic controls |
| --- | --- | --- |
| [Windows reference](evidence/windows-1462b80/receipt.json) | Windows Server 2022 runner, OS 10.0.20348, x64, local NTFS, directory case flags 0; MSVC 194435230 from selected toolset 14.44.35207, SDK 10.0.26100.0 | Passed all seven native families, cleanup and historical integrity; 20 semantic negative controls, one coherent-identity positive control and four receipt controls. [Run 47951659725](https://github.com/RecastIR/forge/actions/runs/47951659725). |
| [Historical lifecycle model v1](evidence/model-1462b80/receipt.json) | Go 1.26.5, Linux amd64; abstract state, no filesystem calls | Passed original aggregate-transition predicates for 21 bounded schedules/eight sharing tuples; FS.1a demonstrates that its trace cannot establish schedule-specific causality. Original receipt and controls remain preserved. |
| [Lifecycle causality model v2](evidence/model-v2-edf1542/receipt.json) | Producer `edf15423810f906d481ff1f681840d4a9e53dcb4`; Go 1.26.5, Linux amd64; abstract state, no filesystem calls | Passed all 21 schedules/eight sharing tuples, 21 focused lifecycle negative controls and four positives; action, identity, retirement and delivery replay. |
| [Linux portability](evidence/linux-1462b80/receipt.json) | Linux 6.18.64, x86_64, tmpfs, GCC 14.2.0, 64-bit off_t | Passed six native capability families; 15 semantic negatives, three positive variations and four receipt controls. This is not Darwin evidence. |
| [Linux sanitizer portability](evidence/linux-sanitize-1462b80/receipt.json) | Same profile, standalone POSIX fixture instrumented with ASan/UBSan; leak detection disabled | Passed execution and the same controls; no Forge, kernel, race-detector or global leak-detection claim. |
| [Darwin APFS case insensitive](evidence/darwin-default-5cddc7f/receipt.json) | macOS 26.7.2 (25G332), ARM64, kernel 25.6.0, APFS at `/System/Volumes/Data`, mount flags 76582912; Apple clang 21.0.0, Xcode 26.6, SDK 26.5 | Passed six capability families and cleanup; 16 semantic negative controls, three positive variations and eight receipt controls. |
| [Darwin sanitizer](evidence/darwin-sanitize-5cddc7f/receipt.json) | Same APFS profile; standalone POSIX fixture instrumented with ASan/UBSan, leak detection disabled | Passed execution, cleanup and the same controls; no Forge, system-library or kernel instrumentation claim. |
| [Darwin APFS case sensitive](evidence/darwin-case-sensitive-5cddc7f/receipt.json) | Same OS/toolchain; isolated 8 GiB virtual sparse image, APFS case-sensitive personality, mount flags 78680600, owners disabled, unencrypted, 4,096-byte allocation blocks | Passed six families and the same 16 semantic/eight receipt/three positive controls. [Image setup and detach](evidence/darwin-5cddc7f-setup/apfs-image.log) passed. This qualifies the named image profile, not a Windows resolver implementation or physical-device durability. |

Earlier successful captures at `f925607`, `5aa4cbd` and `f729bf0` remain in the
ledger. Their historical passes are preserved, while source applicability reports
producer-tooling and predicate changes separately. The captures at `1462b80` and `5cddc7f`
establish their historical producer scopes; they do not overwrite earlier observations.
FS.1a preserves native fixture and capture-driver bytes while changing validator,
revision-helper and model source applicability. Those are separate assessments.

### Windows observations that changed or constrain the recommendation

| Question | Native observation on the retained NTFS profile | Architectural consequence |
| --- | --- | --- |
| Destructive open admission | Conflicting CREATE_ALWAYS returned error 32 and preserved all four original bytes. CREATE_ALWAYS/OPEN_ALWAYS recorded their defined success errors. | Check sharing before truncation and preserve success-error semantics. |
| Independent versus duplicated opens | First read returned `a`; duplicate read `b`; independent read `a`. Shared position was 2, independent position 1. A surviving duplicate read `c` after original close. | Object identity does not determine open-instance position or close lifetime. |
| Sharing and metadata-only opens | Both conflict directions returned error 32; closing one duplicate did not release the constraint. Zero-access/zero-share metadata opens succeeded in both tested orderings. | Keep nonempty data/delete sharing categories separate from metadata-only rights. |
| Classic replacement | Open destination: error 5, original target/source bytes and bindings retained. After closing every involved handle: replacement succeeded, with the old object still reachable through its hard link. | Do not translate every Windows replacement into unconditional POSIX rename. |
| Default DeleteFileW | Name reopen returned error 2; CREATE_NEW succeeded while the old duplicate still read `D`. New and retained-old identities differed; final old close preserved the new name. | A reused name and the retained old object need separate identity and cleanup state. The API's internal flags were not observed. |
| Explicit classic FileDispositionInfo | Reopen and early CREATE_NEW returned error 5. The duplicate still read `D`; recreation succeeded only after final old close. | Classic disposition and API-default deletion are distinct profiles. Other error-precedence cases remain explicitly bounded. |
| Delete-on-close | Reopen succeeded after closing only the original binding, then failed with error 5 after its last duplicate closed while an independent open remained readable. | Open-instance cleanup, name admission and final storage lifetime are distinct. |
| Case and representation | Alternate case, normal trailing dot/space and dot component resolved to the same object. Extended trailing-dot lookup missed. NFC/NFD names had distinct identities; an unpaired-surrogate name was accepted. | The proposed ASCII/validated-UTF-16 profile intentionally excludes broader native distinctions rather than lose them through conversion. |
| Synchronous boundaries | Zero operations left position/size unchanged; short read returned four bytes; EOF succeeded with zero; seek to 4,294,967,313 did not grow the file; negative seek returned 131; truncate preserved position; append produced `abZ`. | Preserve independent count/effect/cursor semantics. Concurrent append and late partial failures remain gates. |
| Cross-process scope | Child opens returned 32 before and after original close, then succeeded after final duplicate close. Native process retirement released an intentionally unclosed duplicate; retained byte `R` was visible. | Windows kernel enforcement is observed across processes; Darwin guest-domain enforcement needs its own scoped mechanism. |

### Darwin observations that constrain the recommendation

The [ordinary](evidence/darwin-default-5cddc7f/raw.json) and
[instrumented](evidence/darwin-sanitize-5cddc7f/raw.json) raw captures record the
case-insensitive profile; the [image capture](evidence/darwin-case-sensitive-5cddc7f/raw.json)
records the case-sensitive profile. Predicates characterize case behavior while
allowing descriptor and object identifiers to vary.

| Question | Native observation on the retained APFS profiles | Architectural consequence |
| --- | --- | --- |
| Acquisition and external effects | Nondestructive acquisition preserved size 6; later truncate produced 0. Closing an unpublished newly created descriptor left its name visible. | Acquisition, destructive effect and guest publication are separate commitments. |
| Duplicate state | Reads yielded `a`, `b`, `a` for original, duplicate and independent open; positions were 2/2/1. O_APPEND changed through the duplicate was visible on the original, not the independent open. | Native duplication isolates close ownership but shares offset/status state, including with an embedder. |
| Names and object lifetime | Hard-link/rename identities matched; replacement named a different object; the old open still read `old` after replacement and unlink, with link count zero. | Retained capability identity must outlive name bindings; recreation cannot retarget an old open. |
| Case and Unicode | On default APFS, alternate ASCII case resolved to the original object and exclusive creation failed with 17. On APFS-CS, lookup failed with 2 and a distinct alternate-case object was created; both spellings survived. On both volumes, composed/decomposed Unicode named one object, original composed bytes were preserved, and invalid UTF-8 creation failed with 92. | A case-insensitive guest needs a collision-aware adapter on APFS-CS. Both tested APFS Unicode profiles differ from the selected NTFS profile, where the two spellings were distinct; silent normalization loses a guest-visible distinction. |
| Capability traversal | No-follow symlink open failed with 62; a retained directory still resolved its original child after the directory name moved and was replaced. | Directory capabilities retain an object; they do not by themselves prove a root-confinement boundary. |
| Transfers and effects | A byte at offset 4,294,967,313 round-tripped; truncate left size 2 and cursor 4,294,967,314. A limit-controlled write transferred four bytes, followed by EFBIG 27, leaving `ABCD`. | Preserve 64-bit cursor, size and committed-byte state independently. The controlled limit is not Windows disk-full parity. |
| Flush | `fsync` and `F_FULLFSYNC` returned zero. | This qualifies successful return on the tested volume, not persistence through power loss. |
| External actors | A child opened and wrote while a competing advisory lock failed with 35; resulting bytes were `Nold`. | Native advisory locks do not enforce Windows sharing against unrelated native actors. |

### Preserved unsuccessful attempts

| Capture | Recorded outcome and explanation |
| --- | --- |
| [Windows f925607](evidence/windows-f925607-failed/receipt.json) | Compilation succeeded; execution stopped in Q04 because the fixture incorrectly required classic replacement of an open target to succeed. Actual error 5 exposed the missing contract distinction. Partial Q01–Q03 output is retained; this is not a successful native profile. |
| [Windows 5aa4cbd](evidence/windows-5aa4cbd-failed/receipt.json) | All native scenarios executed and cleaned up; semantic validation rejected the assumption that default DeleteFileW reopen must return 5. Actual error 2 led to the separate explicit-classic control and name-recreation probe. This failed receipt stays failed. |
| Darwin 96260ec [normal](evidence/darwin-default-96260ec-failed/receipt.json) / [sanitizer](evidence/darwin-sanitize-96260ec-failed/receipt.json) | Both failed compilation before execution because the explicit Apple Clang command lacked the selected SDK sysroot and could not find `algorithm`. The correction reuses IO.1a's recorded `xcrun --sdk macosx --show-sdk-path` / `-isysroot` contract. No native filesystem observations or sanitizer pass are claimed. |
| Darwin 96260ec [image setup](evidence/darwin-96260ec-setup/apfs-image.log) | `diskutil listFilesystems` listed APFSX, but the 128 MB image request returned `Invalid argument`. No image was attached and no case-sensitive probe started. The corrected recipe uses an 8 GiB virtual sparse image; this failure alone establishes neither a filesystem minimum nor lack of APFSX support. |
| Darwin 1462b80 [image setup](evidence/darwin-1462b80-setup/apfs-image.log) | Normal and sanitizer filesystem captures passed, but the 8 GiB SPARSE request with `-fs APFSX` again returned `Invalid argument`. No image was attached or case-sensitive probe started. The successful `5cddc7f` recipe changes only the filesystem argument to `Case-sensitive APFS` and records native help listing that spelling. A diskutil alias is not assumed to be an hdiutil alias. |

Historical integrity passes for the unsuccessful capture receipts: their files
agree with their recorded source/output provenance. That integrity result does
not turn a failed attempt into successful native qualification.

## Scenario scope and semantic predicates

| Family | Native Windows observation | Native Darwin/POSIX observation | Model |
| --- | --- | --- | --- |
| FS-Q01 | All five dispositions with present/absent target; documented success error state; sharing rejection before truncation | Exclusive create failure; missing open; nondestructive acquisition followed by truncation; creation survives closing unpublished descriptor | Committed creation/truncation survives failed publication |
| FS-Q02 | Independent opens and duplicate positions; same filesystem identity; surviving duplicate | Shared offset/status flags through `dup`, independent open state, surviving descriptor | Two entries share one open; a separate open has its own position |
| FS-Q03 | Both sharing directions; original/duplicate close transitions; metadata-only sharing exception | No Windows sharing emulation is claimed | Eight nonempty R/W/D access/share tuples; pending acquisition reserves sharing |
| FS-Q04 | Hard links, rename/replacement, API-default deletion, explicit classic disposition and delete-on-close with duplicates/independent opens | `fstat` identity retained through rename/replacement/unlink; new name binds a new object | Namespace replacement before the mediated destructive commit; native-ID/slot incarnation reuse |
| FS-Q05 | Ordinary/extended spellings, per-directory case configuration, NFC/NFD names, raw UTF-16 characterization | Case/Unicode lookup versus exclusive creation, raw directory names, invalid UTF-8, no-follow behavior, retained directory after rename | No guest path parser or confinement model |
| FS-Q06 | Zero operations, short read, EOF, seek above 4 GiB without growth, negative seek, truncate, append, flush, denied reduced-rights write | Zero/EOF/short operations, sparse-offset transfer, truncate without moving position, sequential append, flush, controlled partial write then EFBIG | Position ownership; committed effect and guest delivery are different states |
| FS-Q07 | No undefined concurrent close/use experiment | No claim that POSIX calls qualify Forge publication | Twenty-one deterministic schedules described below |
| FS-Q08 | Sharing rejection in a separate process; duplicate-close transitions; process retirement releases native opens | Advisory lock blocks a cooperating lock request but does not stop an unrelated native open/write | Separate source/target process admission for duplication |

All predicates inspect results rather than trusting a printed `passed` field.
Windows errors are captured immediately; an error after success is asserted only
for `CREATE_ALWAYS`/`OPEN_ALWAYS`, where the API defines it. Other successful
Win32 errors are `null`. Failed transfer counts that this fixture does not claim
as defined are also `null`. POSIX failures record `-1` and immediate `errno`;
successful calls record `error: null`.

The identity predicates compare scoped relations: alias and retained-handle
identities must agree, while concurrently pinned replacement objects must differ.
They never require particular device/inode/file-ID numbers. Windows identities
must agree with the captured volume serial. After complete destruction and
recreation, an identifier is allowed to be reused. No timestamp equality or
durability outcome is inferred from a successful flush syscall.

The case and Unicode probes are **characterization**. Their lookup, exclusive
creation, object identity and directory-name observations must agree, but the
validator accepts both admitted host equivalence modes. The Windows fixture
uses a named local NTFS profile and checks per-directory case flags against its
lookup observation when the query succeeds. Windows metadata-only zero-share
opens succeed in both directions in this ordinary local NTFS fixture. This
separate predicate follows the [MS-FSA sharing algorithm](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-fsa/8c0e3f4f-0729-49f4-a14d-7f7add593819):
the listed sharing comparison applies only when both opens request a
data/execute/delete category. The fixture creates no oplock or independent
access-denial precondition. Do not force that exception through the nonempty
R/W/D model. An unavailable case-configuration query remains recorded, not
invented.

Raw integer file descriptors may vary. Numeric fields remain integers rather
than floats or booleans; raw and normalized JSON are compared recursively with
type identity. Unknown fields do not become qualified behavior merely because
the known predicates pass.

### Deletion API selection and failure precedence

`DeleteFileW` is now a separately named API-default observation. The Windows
predicate profile is scoped to **Windows 10.0.20348 / local NTFS**: retained
observations returned `ERROR_FILE_NOT_FOUND` when reopening the name while old
handles survived. The expanded fixture tests whether a new `CREATE_NEW` binding
can coexist with the retained old object, verifies distinct identities while
both are live, and checks that closing the old object does not remove the new
name. It does not infer which internal NT disposition flags `DeleteFileW` used.
The successful `f729bf0` receipt establishes those expanded observations; an
earlier failed run's error alone would not establish early recreation behavior.

The explicit classic case calls `SetFileInformationByHandle(FileDispositionInfo)`
through a separate DELETE-granted setter, closes that setter, and retains the
old original/duplicate handles. It requires denied `OPEN_EXISTING` until final
old close, no premature new identity, preserved old data, and successful
recreation after cleanup. `CREATE_NEW` during classic deletion must fail with one
of the narrowly recorded condition classes: `ERROR_ACCESS_DENIED` (5),
`ERROR_FILE_EXISTS` (80), or `ERROR_DELETE_PENDING` (303). The
[MS-FSA existing-file algorithm](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-fsa/41f3734a-5bba-4c3b-9d04-7baafc9b7bfe)
has an existing-stream `FILE_CREATE` name-collision condition; the
[open algorithm](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-fsa/8ada5fbe-db4e-49fd-aef6-20d54b748e40)
also has delete-pending conditions. Their exact Win32 precedence for this
combined case remains separately qualified by the captured raw winner. Arbitrary
nonzero errors are rejected. A corruption control rejects premature recreation.

`GetFileAttributesEx` during deletion is independently characterized as the
original size or a bounded missing/pending/denied result. An attributes entry
does not imply that opening the file is admitted. Explicit extended POSIX
disposition flags remain a separate gate; the default API experiment is not a
substitute for calling and qualifying them.

## The logical model

The model has separate state for an object incarnation, open instance, live
handle bindings, pending acquisition/publication, admitted operation, temporary
storage pin, process admission, semantic cleanup and final native destruction.
The v2 trace records actual action entry/exit, process admission, each attempted
close, publication and delivery decisions, identity-bearing transitions, and
post-transition open snapshots. IDs are stable within each scenario: process,
acquisition, operation, storage pin and open identities are distinct; handle
bindings include process occurrence, slot and generation; filesystem objects
carry explicit incarnation identities. No native pointers serve as identities.

The independent Python replay owns sets of live bindings, pending acquisitions,
admitted operations and storage pins. It derives counters, snapshots and final
facts from those sets, checks the operands and operations required by each
scheduled action, and requires cleanup at the applicable action boundary.
Comparing action labels alone is insufficient: an additional negative control
changes both schedule and labels while retaining the wrong action body. A
`close-noop` event proves that an attempted close executed after retirement;
omitting that call is rejected. v1 receipts continue through the original
aggregate validator with their narrower scope explicitly reported.

| Schedule group | Count | Checked relationship |
| --- | ---: | --- |
| Duplicate publication / source close / target retirement | 6 | A reservation protects pending publication from source-close cleanup; target retirement can still reject it; every reservation settles once |
| Admitted operation completion / close / process retirement | 6 | Already committed bytes survive; guest delivery occurs only while the target remains admitted; native ownership outlives completion retention |
| Create or truncate followed by slot failure or retirement | 4 | Failed publication releases internal ownership while preserving committed name/size effects |
| Name replaced before destructive commit | 1 | A cooperative namespace incarnation mismatch aborts without truncating either object |
| Storage retained after last close | 1 | Semantic cleanup can precede storage reclamation; storage alone cannot reserve a duplicate |
| Independent opens versus duplicate position | 1 | Same object identity does not collapse open-instance position state |
| Pending open blocks conflicting admission | 1 | Pending sharing state is visible to the next admission and disappears after one-shot abort |
| Native identifier and handle-slot reuse | 1 | A retained binding's old generation cannot resolve to the new object incarnation |

This is an executable transition model, not exhaustive verification of an
implementation or arbitrary thread schedules. Transitions are sequential model
steps; the native probes use their own deterministic child-process handshakes.

The modeled native write **commits before** any close/completion/retirement
permutation. Once live handles and pending acquisitions reach zero, the model
claims semantic cleanup; admitted completion/storage retention can keep the
native owner alive. It does not establish that releasing sharing while an
operation still has uncommitted native effects is correct. That family-specific
boundary belongs to IO.1b/IO.2a and future production qualification. The model
does not exercise undefined Windows use of a handle after concurrent close.

The generation example concerns the identity token retained by an admitted
lookup. It does not claim that an arbitrary stale raw Windows `HANDLE` value
can never numerically equal a later valid handle, and it does not prescribe the
guest-value allocator. Generation exhaustion and the public token representation
remain production decisions. A scheduled close names a retained binding token;
its successful removal or no-effect attempt is observed. This is not a qualified
stale-handle API implementation.

Likewise, a modeled new-open reservation begins with an already identified
object and candidate owner. The model does not exercise the host path traversal,
native nondestructive discovery, resource-exhaustion failure or descriptor
cleanup needed before that boundary. Namespace replacement is mediated inside
one model domain. It does not prove atomicity against an uncooperative native
rename between revalidation and a syscall.

## Capture from a committed producer

Run commands from the repository root. Choose a **new** output directory for
every attempt; the driver refuses to overwrite an earlier receipt. The parent
directory must exist. Use the exact producer SHA, not a moving branch name.
Capture refuses changed producer files both before and after execution.

```sh
FS_REVISION="$(git rev-parse HEAD)"
go run docs/research/guest-filesystem-qualification/capture/main.go \
  --kind model --platform model --profile lifecycle-causality-v2 --expected-revision "$FS_REVISION" \
  --output /tmp/forge-fs-model-capture --go /absolute/path/to/go
```

Use a real Go compiler: a program named `go` can also be the GNU Go game on some
Linux development hosts. The historical v1 committed-source scope includes `model.go` or the
selected native fixture, the capture driver, revision bridge, semantic validator
and shared evidence helper. `forge-fs-producer-v2` additionally includes
`lifecycle.py` for a model capture. Inventory and command-contract modules are
loaded only by receipt/historical validation; the raw capture validator does not
silently depend on unrecorded helper files. Documentation and receipts are outside producer
scope. A changed producer requires a new capture or an explicit changed-source
applicability result; historical receipts remain unchanged.

On Darwin ARM64, put the fixture's temporary directory on the filesystem being
investigated. For example, a separately prepared APFS case-sensitive volume and
the default APFS volume require separate captures:

```sh
go run docs/research/guest-filesystem-qualification/capture/main.go \
  --kind native --platform darwin --profile darwin-apfs-case-sensitive \
  --expected-revision "$FS_REVISION" \
  --output /tmp/forge-fs-apfs-capture --cxx clang++ \
  --parent /Volumes/FSResearch
```

The driver checks native ARM64, captures `sw_vers`, the SDK version, compiler
invocation, fixture environment and actual `fstatfs` type. The profile label never substitutes for observed behavior: APFS case behavior
comes from the fixture, not a volume name. Registered labels must agree with
kind, platform, filesystem/case observations and instrumentation. Select
`darwin-apfs-default` on the ordinary case-insensitive volume or
`darwin-apfs-sanitize` with `--sanitize` for its instrumented capture.
An APFS-CS disk-image setup recipe should retain its creation/mount command and
cleanup result with the capture context. A root-directory mapping is not a
confinement test.

In a Windows x64 native MSVC developer shell:

```powershell
$fsRevision = git rev-parse HEAD
go run docs/research/guest-filesystem-qualification/capture/main.go `
  --kind native --platform windows --profile windows-ntfs --expected-revision $fsRevision `
  --output C:\fs-research-capture --cxx cl --python python
```

The Windows probe uses an isolated directory under the native temporary path;
the receipt must show local fixed NTFS. Configure the shell's temporary
directory if needed. MSVC identity, Windows build, SDK/toolset variables, volume
configuration, immediate errors and child results are retained. No Wine run
qualifies the native Windows profile.

A Linux portability run uses `--platform linux --profile linux-portability --cxx g++`.
It cannot satisfy either Darwin gate. Add `--sanitize` with profile
`linux-portability-sanitize` (or `darwin-apfs-sanitize`) only for the corresponding
POSIX fixture; the driver records
`ASAN_OPTIONS`/`UBSAN_OPTIONS`. This instruments the standalone probe and its
executed paths, not Forge or system libraries. If leak detection is disabled
for a particular environment, record the reason and do not claim a leak check.

Compilation and execution have bounded timeouts. Failed compilations, failed
execution, semantic rejection and source-identity rejection retain their command
output and `receipt.json`. A successful native execution with any stderr is
rejected, including RAII cleanup diagnostics or sanitizer errors. Fixture
processes have their own bounded cleanup/child protocol; the driver timeout is a
second failure boundary, not proof that a forcibly terminated process completed
its cleanup.

Keep `receipt.json` and `raw.json` in retained text evidence. Executable hashes
identify binaries produced during a run; absent binaries are not independently
rehashable. Do not commit generated executables or object files. Offline
consistency is not execution authentication.

## Validation and controls

```sh
python3 docs/research/guest-filesystem-qualification/validate.py historical \
  --evidence docs/research/guest-filesystem-qualification/evidence --self-check
python3 docs/research/guest-filesystem-qualification/validate.py applicability \
  --evidence docs/research/guest-filesystem-qualification/evidence --target HEAD
```

The four validation paths have distinct authority:

| Command | What it establishes | Historical/native gate authority |
| --- | --- | --- |
| `raw --file ... --platform ...` | Semantic predicates for the named observation schema | None |
| `receipt --file .../receipt.json` | Standalone development receipt, historical source/command integrity and retained raw semantics | None; a successful unregistered receipt is not inventory qualification |
| `historical --evidence .../evidence` | Complete versioned `captures.json` membership, digests, identities, outcomes, profiles, hosted relationships, historical producer commands and semantics | Only ledger-registered successful captures contribute |
| `applicability --evidence .../evidence --target ...` | The same authoritative historical validation, plus comparison of recorded source identities with the requested Git revision | Source identity only; no semantic equivalence or current production claim |

`historical` accepts the complete evidence directory, never an individual
receipt. The ledger format is `forge-fs-captures-v1`, with the original audit
baseline and a `captures` list. Duplicate names/paths, escaping or symlinked
paths, missing receipts/raw files/logs, unregistered files, stale digests and
contradictory revision/profile/outcome fields are rejected. Failed setup logs
are inventoried separately from completed capture receipts.

Hosted records bind repository, run/attempt, job, FS artifact identity/digest,
producer, event revision and workflow source bytes. The selected historical
workflow job must contain the capture profile and producer checkout contract.
When the synthetic event object is available, its second parent must be the
producer and its workflow bytes must agree. Missing event objects are explicitly
reported as an unverified graph relationship; missing producer/workflow history
is incomplete evidence. Local captures cannot borrow hosted provenance.
Offline consistency does not independently authenticate hosted execution or
rehash unavailable artifact archives or executables.

The command validator selects one of two reviewed capture-driver byte contracts,
before and after explicit Darwin SDK-path selection. Historical revision-helper
bytes separately select the identity/output schema. It checks exact ordered
stages, argument inventory, working directory, timeout, exit/timeout consistency,
compiler probe linkage, fixture input, compiled/executed output, actual raw
validation input, platform, validator path and source identity before/after.
Unknown capture-driver or revision-helper bytes require an explicit applicability assessment.
The early Windows producer intentionally had no separate compiler probe, and
the failed early Darwin producer intentionally had no sysroot stage; neither is
retroactively assigned a stage it did not execute.

Exact compiler arguments reject trailing overrides such as
`-fsanitize-recover=all`, extra source inputs and changed optimization/target/SDK
options. Sanitizer builds retain the historical `-O2 ... -O1` order (effective
`-O1`), ASan/UBSan, nonrecovering checks and frame pointers. Recorded
`ASAN_OPTIONS=detect_leaks=0` and
`UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1` are checked without inventing
other environment variables. LeakSanitizer and race detection are not claimed;
instrumentation covers executed standalone POSIX fixture paths only.

A failed receipt must preserve its actual failure stage and cannot acquire a
successful profile. Native and model semantics still compare typed raw and
normalized observations. Missing required history/evidence exits 2;
contradictions exit 1. No current working-tree source replaces missing Git bytes.

Add `--require-native` to require the original three successful profiles:
Windows x64/local NTFS, native Darwin ARM64/APFS case-insensitive, and native
Darwin ARM64/APFS case-sensitive. The instrumented Darwin profile is separately
reported. Add `--require-model-v2` to require the registered causality capture;
none of the historical v1 captures can satisfy it. Neither gate qualifies a
future Forge production implementation.

For an unregistered development receipt:

```sh
python3 docs/research/guest-filesystem-qualification/validate.py receipt \
  --file /tmp/forge-fs-model-capture/receipt.json --self-check
```

For focused development before capture:

```sh
go run docs/research/guest-filesystem-qualification/model.go > /tmp/fs-model.json
python3 docs/research/guest-filesystem-qualification/validate.py raw \
  --file /tmp/fs-model.json --platform model --self-check
```

`--self-check` reports each control's rejection layer and reason. Lifecycle
controls FS-N01–FS-N08 challenge trace swaps, action-body relabeling, retirement,
publication, delivery, identity and no-effect actions. Inventory controls
FS-N09–FS-N15 challenge authoritative membership and hosted relationships;
producer controls FS-N16–FS-N23 challenge exact commands and instrumentation
across every retained producer/platform form. Coordinated receipt mutations
reach the contract layer directly after baseline validation, without mistaking
a stale ledger digest for command validation. Raw semantic controls change raw
and normalized views **together**, preserving their
agreement so only semantic predicates reject the corruption. Controls include
one-way sharing, publication after cutoff, lost committed effects, duplicate
position divergence, incarnation confusion, missing pending authority, premature
or repeated native close, changed truncate position, incorrect successful
`GetLastError`, lost partial bytes and integer/boolean/float substitutions. A
separate control checks a normalized-only mismatch. These are semantic
corruption checks, not assertions that every possible false observation is
detectable.

Positive controls consistently renumber native identities and admit coherent
host case/Unicode equivalence variants. Deliberately characterized values, such
as the `F_FULLFSYNC` result on a particular filesystem, are not strengthened into
unobserved compatibility claims. Metadata-only sharing has its separate
documented NTFS predicate above. The raw capture and the report determine each
observation's interpretation.

## Remaining qualification boundaries

The main report records run-specific evidence and gaps. This package alone does
not qualify production path parsing, namespace race confinement, Windows ACLs,
general cross-Forge-process sharing, arbitrary native interference, concurrent
append atomicity, asynchronous buffers, mapped-file truncation, CRT `FILE*`,
concurrent close/use, error-injection publication ordering or crash durability.
Those require the corresponding IO.2a decision and IO.2b consumer plan.

Memory/resource review follows the same boundary: native fixture owners are
move-only RAII handles/descriptors, child processes have bounded handshakes, and
the model uses live Go objects without freed-memory access. Model counters prove
the modeled one-shot transitions only. Instrumented native paths and any
unavailable native profiles must be reported individually.
