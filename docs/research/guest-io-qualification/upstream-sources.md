# IO.1b pinned upstream and producer inventory

This inventory distinguishes public contracts, comparative implementation source,
current Forge source and executable specimen producers. A source pin supports
inspection at that revision; it is not evidence that the captured native OS was
built from that source. Mutable documentation URLs are paired with pinned source
files where available. No upstream implementation is copied into the specimens.

## Authoritative inputs and source families

| Family | Exact revision | Use and qualification limit |
| --- | --- | --- |
| Forge audited main | [`2f27727a35f56a1d9977e38c3af7a4a58bffe594`](https://github.com/RecastIR/forge/commit/2f27727a35f56a1d9977e38c3af7a4a58bffe594) | Contains merged IO.1a/IO.1a.1 PR #61. [Audit manifest](source-audit.json) records paths, Git blob and SHA-256 identities for the exact inspected source. Later main changes are separate from this audit. |
| Microsoft SDK API documentation | [`656e9656bfaef34dd29cd7ee9e1146aec17e924c`](https://github.com/MicrosoftDocs/sdk-api/tree/656e9656bfaef34dd29cd7ee9e1146aec17e924c) | File, operation, cancellation, event and result-query contracts; public API authority. |
| Microsoft Win32 conceptual documentation | [`bc82a65f74ef2c4f2f44a3d7db5f7cfebfdc3583`](https://github.com/MicrosoftDocs/win32/tree/bc82a65f74ef2c4f2f44a3d7db5f7cfebfdc3583) | IOCP, alertable/APC and asynchronous I/O concepts; carrier-specific qualifications remain explicit. |
| Wine | [`42c95e676ec8d00245af5839d39ba330dc6576d0`](https://github.com/wine-mirror/wine/tree/42c95e676ec8d00245af5839d39ba330dc6576d0) | `dlls/kernelbase/file.c`, `server/async.c` and named-pipe cleanup illustrate decomposed mechanisms and corroborate a closure result; Wine is not the native Windows oracle. |
| Apple XNU, `xnu-12377.1.9` | [`f6217f891ac0bb64f3d375211650a4c1ff8ca1ea`](https://github.com/apple-oss-distributions/xnu/tree/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea) | `bsd/kern/kern_aio.c`, `bsd/sys/aio.h`, `bsd/kern/kern_event.c`: eligibility, cancellation and event-filter source assessment. |
| Apple libdispatch, `libdispatch-1542.0.4` | [`2361ffb78a76f7ee488cd052eb0bc5c767118bf9`](https://github.com/apple-oss-distributions/libdispatch/tree/2361ffb78a76f7ee488cd052eb0bc5c767118bf9) | `dispatch/io.h` and `dispatch/source.h`: callback multiplicity, stop and cleanup ordering. |
| liburing, `liburing-2.8` | [`80272cbeb42bcd0b39a75685a50b0009b77cd380`](https://github.com/axboe/liburing/tree/80272cbeb42bcd0b39a75685a50b0009b77cd380) | Primary documentation for the hypothetical Linux multishot/suppression stress case; no Linux guest support. |
| Linux, `v6.12` | [`adc218676eef25575469234709c2d87185ca223a`](https://github.com/torvalds/linux/tree/adc218676eef25575469234709c2d87185ca223a) | UAPI flag declarations for that stress case, not a Darwin host execution mechanism. |

The machine-readable inventories contain every inspected upstream file's
immutable URL, Git blob identity and source-text SHA-256:

- [Windows inventory](windows-sources.json), with public API source keys W01 onward.
- [Darwin inventory](darwin-sources.json), D-SRC01–D-SRC05 and D-DOC01–D-DOC12.
- [Linux stress inventory](linux-sources.json), L01–L03.

The [Windows assessment](windows-contracts.md) and
[Darwin assessment](darwin-mechanisms.md) explain what each source establishes.
Apple archived manpages have explicit age/conflict qualifications: the kqueue
archive's AIO statement does not override the pinned filter source or establish
the current SDK's behavior. Native host receipts separately identify the actual
kernel, SDK and compiler. A matching source-release name is not assumed.

## Linux stress-case sources

| ID | Pinned file | Contract used |
| --- | --- | --- |
| L01 | [io_uring_prep_recv_multishot.3](https://github.com/axboe/liburing/blob/80272cbeb42bcd0b39a75685a50b0009b77cd380/man/io_uring_prep_recv_multishot.3) | One admitted request can generate repeated completion entries; absence of `IORING_CQE_F_MORE` terminates that multishot request. Buffer selection has separate per-completion obligations. |
| L02 | [io_uring_sqe_set_flags.3](https://github.com/axboe/liburing/blob/80272cbeb42bcd0b39a75685a50b0009b77cd380/man/io_uring_sqe_set_flags.3) | `IOSQE_CQE_SKIP_SUCCESS` suppresses success CQEs; request lifetime cannot be inferred from a universal exactly-one notification rule. |
| L03 | [include/uapi/linux/io_uring.h](https://github.com/torvalds/linux/blob/adc218676eef25575469234709c2d87185ca223a/include/uapi/linux/io_uring.h) | Confirms the named submission/completion flags and guest interface declarations at the pinned revision. |

These are deliberate architectural stress cases. They do not constitute a Linux
execution profile, a comprehensive io_uring survey, or a proposed universal
operation API. POSIX AIO, readiness interests and Windows overlapped operations
retain distinct semantics even when they reuse storage and identity helpers.

## Specimen producer history

The earliest committed local model producer is
`24d45a344e4a854b9370bf47aac42720afa3ce8e`. Its original release and sanitizer
receipts are retained, and [the producer bundle](evidence/local-producer.bundle)
preserves its exact Git identity and objects. Its tree is identical to the first
published producer below. See the qualification README's fetch command before
historical validation in a fresh clone. This archive supplements published Git
ancestry; it does not relabel local observations as hosted execution.

The append-only [capture ledger](captures.json) is the exact producer/receipt
index; [semantic profiles](semantic-profiles.json) bind reviewed fixture and
predicate versions to the current validator. The first published producer is
[`cd499a625a7c893a57c5d2d51e3e5991765d8aba`](https://github.com/RecastIR/forge/commit/cd499a625a7c893a57c5d2d51e3e5991765d8aba).
Subsequent producers remain ancestors in the focused research PR; no rebase or
squash of this branch is used to erase evidence identities.

The corrected Windows predicate's native producer is
[`a7b8dd72aa5e9e0f787724b67ce576fcf2bd82f6`](https://github.com/RecastIR/forge/commit/a7b8dd72aa5e9e0f787724b67ce576fcf2bd82f6).
The C specimen is unchanged from the first producer; the exact closure-error
expectation and its corruption control are the changed producer input. Both the
failed first receipt and the passing recapture are retained.

Hosted capture event merge commits are also retained as ancestors when the next
research commit is published. This preserves the exact workflow bytes and parent
relationships used by the receipt validator in an ordinary full-history fetch,
instead of depending on an expired artifact or unreachable synthetic merge ref.
Those integration commits can include later independent `main` documentation;
they do not change the explicitly pinned source-audit baseline.

`capture.py` records the common capture driver, selected fixture and semantic
predicate, existing `evidence_revisions.py`, and the Windows host-identity helper
when applicable. Source hashes cover the actual files used. Compiler and SDK
identities, exact commands, instrumented translation units, executable hash,
stdout/stderr and observations are in each immutable receipt. A later report or
validator edit does not alter those historical bytes; applicability is checked
separately against the final source revision.

The final PR revision and CI run are reported in the PR publication record.
Embedding a commit's own hash in its tree would require changing that hash;
receipt producers are immutable earlier commits, not an invented self-reference.
