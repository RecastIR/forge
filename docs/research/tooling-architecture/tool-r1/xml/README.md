# TOOL.R1 · XML cost and dependency decision

**[R1.4 accepted](../decisions.md).** The selected candidate is the strict streaming `github.com/go-xml-experiment/xml/xmltext` API at [5b6beafd8ca94efda9d0e4961792d42877fc7c71](https://github.com/go-xml-experiment/xml/tree/5b6beafd8ca94efda9d0e4961792d42877fc7c71). The narrow dependency exception applies only to that candidate. Production adoption, implementation and qualification remain separate decisions. Preserve D01, D02 and D04.

On the retained Dev input, Go 1.27.4 spent **93.15%** of sampled CPU inside `encoding/xml.RawToken`. Narrower extraction above that tokenizer saved little. Switching the tokenizer and compatibility path together cut the all-stream facts median from 10.788 to **1.616 ms** (85%), versus 4.375 ms for ElementTree. A late malformed document reversed part of the gain because the prototype independently reconstructs the established diagnostic. Complete configured admission, protection and builds are priced separately in the [parent investigation](../README.md). All new results are local Linux amd64 observations.

## Screen before building adapters

The public Go proxy resolved all modules on 2026-12-12. GitHub listed all four repositories as unarchived. The linked source and [module pins](go.mod) identify reviewed revisions. The [checksums](go.sum) include test and indirect dependencies. Dates below describe the latest default branch commit observed, a maintenance signal with no guarantee of support. All five APIs built with the verified Go 1.27.4 driver, ordinary compiler settings, CGO disabled and no experimental SIMD. [Screen](screen.go) and [raw outcomes](screen.json) cover one valid and eleven invalid inputs. A raw event stream can reach EOF on a malformed document. Such results identify work left to the caller.

| Candidate and metadata | Syntax screen and coverage | Cost to Forge and decision |
|---|---|---|
| [encoding/xml](https://pkg.go.dev/encoding/xml) in Go 1.27.4, BSD-3-Clause, maintained with Go | RawToken rejected 3/11. It checked illegal control characters, unknown entities and literal `]]>` in text. It accepted mismatched names, extra roots, adjacent or duplicate attributes, unbound prefixes, alias duplicates, colon PI targets and a surrogate reference. | Zero dependencies. Keep #112 as control. Its strict tokenizer still needs Forge framing, name, namespace, declaration, reference and normalization guards. The [optimized control](adapters/stdlib.go) retained those checks. |
| [xmltext](https://github.com/go-xml-experiment/xml/tree/5b6beafd8ca94efda9d0e4961792d42877fc7c71/xmltext) v0.0.0-20261108153755-5b6beafd8ca9, Go 1.25, BSD-3-Clause, 2026-11-08 | Strict decoder rejected 11/11. Emits resolved names and normalized attributes, checks lexical and expanded duplicates, references, document structure and PI syntax. XML 1.0 fifth-edition names. No internal DTD entity expansion. Its permissive v1 interface retains unsuitable leniency. | **Shortlist and recommend** the strict API. Experimental, untagged and unofficial, with possible API churn. Zero additional required modules. Three external packages, 23 active Go files. |
| [Helium](https://github.com/lestrrat-go/helium/tree/600a01ab27246e55cc3eb2558a9100d395115a33) v0.12.0, Go 1.26.11, MIT, 2026-11-29 | Default parser with external entity loading blocked rejected 11/11. SAX2 checks structure and namespace validity. Broader DTD, encoding and XML version features need restriction. Upstream [conformance](https://github.com/lestrrat-go/helium/blob/600a01ab27246e55cc3eb2558a9100d395115a33/CONFORMANCE.md) reports eight XML exceptions. We did not rerun its full suite. | **Shortlisted**, then rejected for copying, footprint and additional compatibility work. 21 Helium packages (90 files) plus 14 from x/text v0.44.0 (35 files, BSD-3-Clause). regexp2 v1.12.0, testify v1.12.1 and indirect yaml/v3 v3.0.5 appear in the module graph but are absent from this build closure. |
| [gosax](https://github.com/orisano/gosax/tree/e6a3812b4d8f441737c67995a920a45a68c25418) v1.1.4, Go 1.22.2, BSD-2-Clause with reader notices, [2025-11-11](https://github.com/orisano/gosax/commit/ceaba345d4ac603aef92373a9d46fde7f7da3134) | Event plus TokenE rejected one unknown entity, panicked converting the qualified PI and accepted the other nine invalid inputs. The harness records that panic separately. | Reject before adapter. One external package (3 files), no further modules. Reconstructing lexical validation, framing, reference constraints and namespaces is too much custom parser work. |
| [xmltokenizer](https://github.com/muktihari/xmltokenizer/tree/9b321fcec2b52a2821dbcb35dfa1c67a55c30580) v0.0.5, Go 1.20, MIT in LICENCE, [2025-03-02](https://github.com/muktihari/xmltokenizer/commit/5d45a12228369e198fb41135f746002ad29966cf) | Token loop accepted all eleven invalid inputs. Prefix/local fields do not establish namespace scope. Explicitly aimed at simple non-namespace XML. | Reject before adapter. One package (2 files), go-cmp v0.6.0 absent from the runtime closure. Forge would own document, name, namespace, entity and character validation. |

These checks establish coverage only for the listed Forge cases. A full W3C conformance run remains open. The selected package closures on linux/amd64 have no active external assembly or Cgo files. “Pure Go” here still allows use of the Go unsafe package. Review the selected source including compiler-specific files and notices again for each target. No published benchmark numbers enter the selection.

## Compatibility and ownership

The [shared projector](adapters/facts.go) preserves document order, every occurrence, expanded attribute keys, absent versus empty values, direct marker presence and anonymous records. A testcase at the root is excluded. Each stream copies decoded chunks before the decoder advances. Comments and PIs do not interrupt text, CDATA participates, and the first nested element stops collection, excluding tails. Every direct stream contributes an entry, even an empty one. Internal ordered slices supplement the exact V1 first-stream JSON. Downstream policy checks multiplicity and truncation across concatenated direct texts. Cases are published only after successful end of document. Builders stay at stable addresses, case references are indexes across slice growth, and consumers borrow the finished data read-only within one operation.

- **D01** remains UTF-8 XML 1.0 with optional BOM. Both external paths reuse the input guard. DTD-like bytes trigger the established scan before external parsing, including harmless lookalikes. No DTD resolution or expansion is needed. Errors rerun validation only to recover the original byte offset and typed diagnostic. A rejection remains a rejection. If only the new library objects, the prototype anchors at byte zero. Such disagreements require investigation and a precise token location before adoption.
- **D02–D04** remain separate from syntax. An absent name survives extraction for admission to diagnose. D03 is under reconsideration. Policy retains the lazy canonical inventory read, eligibility checks, integer rules and D04 error precedence. The staged tests include the absent inventory and missing-name diagnostics. The parser never opens the inventory.
- **Standard control** uses a narrower ordinary path for unqualified names, up to sixteen attributes, direct fact maps and exact end matching. It restarts the extended baseline for complex shapes and errors. This is a dispatch threshold, never a rejection limit. The duplicate path and slow malformed case argue against retaining it.
- **[xmltext](adapters/xmltext.go)** reads bytes in place, uses strict token views, checks namespace URI spelling for ElementTree compatibility and copies only retained attributes and texts. The default token and attribute limits are removed and depth is bounded by input length. **[Helium](adapters/helium.go)** uses SAX callbacks without building the DOM, limits external features, restores attribute prefix scopes and removes default size/depth caps for these trusted, bounded experiments. Initial SAX extraction decoded literal tab plus CRLF as three spaces instead of two. Normalizing literal CRLF and CR before parsing fixed that failed case and preserves referenced whitespace. Extra copying and unbounded-resource behavior warrant review.
- **Complexity** compares 170 lines of #112 parsing and 244 of XML compatibility with 100 lines of shared projection and 65 xmltext, 81 Helium or 86 optimized standard lines, counting comments and blanks. All prototypes still retain #112 for diagnostics or fallback. No lines were retired. If native diagnostic locations prove equivalent, xmltext could retire the old stack and most of the compatibility layer after `xmlInput`, including duplicate and namespace resolution, attribute reparsing and surrogate scanning. Helium still needs namespace tracking and line normalization. Retaining both full paths indefinitely would undermine the simplification.

[Checks](checks.json) cover all four overlays. Each passed the staged #112 Go tests including seed cases and an additional ordered-stream assertion. [The original comparison](../../junit-reader/validate.py) accounts for 53 frozen dispositions (43 XML, five access/decode, five CLI-only recorded outside parsing), 21 supplemental, eight XML compatibility cases including offsets, 12 comparator mutants and three authenticated A1.CPU.2 inputs. We ran `compare_all` without the separate raw replay wrapper. All 54 current V1 projections matched ElementTree. A V1 match alone cannot detect a lost later stream. [The supplemental test](supplement.py) checks ordered lists against ElementTree after clearing input bytes. [Complete current checks](../check.py) separately compare stage records, exits and both output streams. [All four workers matched in all 54 cases](../results/parity.json). The 38 known standalone discrepancies remain historical observations.

## Measurements

The source checkout is [PR #112 at 3e7fca9](https://github.com/RecastIR/forge/commit/3e7fca9a113c5dadccb4b7405dcc48244a5f7440). [Input reconstruction](../inputs.py) verifies CI.6c.3 split archive and member identities against [current observations](https://github.com/RecastIR/forge/blob/3e7fca9a113c5dadccb4b7405dcc48244a5f7440/docs/research/tooling-architecture/junit-integration/current.json), tested producer `4229677841f8036888e3594e48a7541e592ee59c`, run 48956426210 attempt 1. Dev (950,401 bytes, 89 cases), Sanitize (951,056, 89) and Release (478,593, 7) are originals. Failure (950,326) is the recorded synthetic Dev mandatory failure. Malformed (950,402) appends a single `<` after the complete Dev XML to challenge late failure. [Raw samples](samples.json) include per-input SHA-256. No modified input represents a hosted result.

Median wall milliseconds per in-process operation, five batches of seven after warm-up. The first table includes complete typed facts or the cost to reject malformed input. Times vary across independent batches. The #112 row uses the unchanged parser and first streams. All remaining rows include ordered streams. No tokenizer-only row competes with a full extraction.

| Reader | Dev | Sanitize | Release | Failure | Malformed | Dev MB/s |
|---|---:|---:|---:|---:|---:|---:|
| [Unmodified #112](legacy.json) | 12.495 | 11.695 | 5.357 | 12.038 | 11.152 | 76.1 |
| Extended #112 | 10.788 | 11.504 | 5.450 | 11.799 | 12.186 | 88.1 |
| Narrow standard | 11.007 | 11.349 | 5.555 | 10.599 | 23.451 | 86.3 |
| ElementTree, CPython 3.12.14 | 4.375 | 4.281 | 1.740 | 4.337 | 3.986 | 217.2 |
| xmltext | 1.616 | 1.375 | 0.410 | 1.552 | 13.845 | 588.1 |
| Helium | 3.016 | 2.616 | 1.756 | 3.214 | 15.834 | 315.1 |

| Dev reader | CPU ms | Allocations/op | Bytes/op | Peak process KiB | #112 policy with parse, ms |
|---|---:|---:|---:|---:|---:|
| Unmodified #112 | 13.262 | 2,874 | 2,158,704 | — | 13.292 |
| Extended #112 | 11.268 | 2,962 | 2,164,408 | 11,092 | 12.026 |
| Narrow standard | 11.717 | 2,873 | 2,166,281 | 11,104 | 13.029 |
| ElementTree | 4.376 | — | — | 15,752 | — |
| xmltext | 2.003 | 949 | 1,272,391 | 9,616 | 2.095 |
| Helium | 4.570 | 687 | 4,864,808 | 13,136 | 3.180 |

The last column uses the same candidate selection and lift policy for all Go variants. It excludes configured process admission and cannot justify a cutover. The [current gate experiment](../campaign.py) includes Python, complete configured policy, separate process boundaries and rejection costs. [Fifty rotated runs per variant](../results/gate.json) yielded the following medians in ms, excluding construction. The protected columns use the [proposed sealed session](../trust.md). Python uses its incumbent trust boundary. The adverse input here is Dev `wrong_command` to challenge the full policy even when the standalone selection would pass.

| Current gate | Dev | Dev protected | Wrong command | Wrong command protected |
|---|---:|---:|---:|---:|
| Python | 66.191 | — | 68.320 | — |
| Extended #112 | 24.337 | 29.024 | 22.369 | 29.365 |
| Narrow standard | 23.430 | 30.328 | 21.680 | 31.217 |
| xmltext | 10.151 | 17.784 | 9.858 | 17.659 |
| Helium | 14.737 | 25.893 | 15.268 | 26.880 |

For the same protected Dev operation, the xmltext prototype saved 11.240 ms (39%) relative to extended #112. That comparison includes the effect of changed executable size and source closure. The Python comparison combines more differences and cannot isolate a language effect. These are offline report decisions, with no producer authority or native execution.

**Attribution.** The [unmodified Dev profile](legacy-profile.json) sampled 3.21 CPU seconds. Of these 2.99 s were in RawToken and 2.90 s in decoder text handling, including byte reads, buffer writes and character checks. Cumulative samples overlap. The [standalone phase timings](legacy.json) show 11.643 ms for raw tokens, 11.637 for compatibility validation without collection, 12.495 for facts, 0.794 for policy alone and 1.513 for encoding V1 JSON into a discard sink. The first two are indistinguishable at this precision. The difference between separate medians cannot isolate a few microseconds.

[Focused replay](components.json) uses the actual Dev token boundaries. Median whole-report input checks took 31.9 µs, raw attribute checks 17.2 µs, namespace expansion plus duplicate and attribute maps 37.1 µs and rescanning text for surrogate references 29.3 µs. Dev has no namespace declarations. This prices the ordinary checks, leaving shadowing and normalization stress costs open. Copying already-decoded first streams into builders took 362 µs and 961,568 B/op. These controls overlap the walk. Decoder buffer growth and stream writes respectively accounted for 47.82% and 44.58% of sampled allocated bytes. [Overlay profiles](profiles.json) put 91.38% of extended #112 CPU inside RawToken. In xmltext, stream writes now dominate sampled allocated space at 75.65%. Helium's cursor and refill path accounted for 72.08% cumulatively. Consolidating downstream reads over one immutable projection can avoid more parsing and serialization. Retaining borrowed decoder chunks across tokens would corrupt facts.

**Method.** Each Go batch stores iterations, wall ns, process user plus system ns, allocation count and allocated bytes as totals. The Python rows keep the first three fields. Reads, warm-up, MemStats snapshots and profiles are outside the timed loop. Separate Dev CPU and allocation sampling uses five batches of 55 with startup and warm-up included in profiles. Profiling results provide attribution only. Process CPU includes runtime threads and can exceed wall time. Python tracemalloc separately reported 2,444,608 peak bytes and 908 live blocks for Dev, unlike cumulative Go allocations. The original wait4 RSS field inherited the Python parent's high baseline, producing identical peaks across variants. We kept it and repeated the measurement with a [small launcher](rss.go). [Corrected RSS](rss-kib.json) is median peak KiB of five fresh V1 reader processes including startup and serialization. The independent runs used the same pinned inputs and two Go schedulers. Reader order was fixed, so small differences such as the extension appearing faster than unmodified #112 should be treated as noise.

## Build and qualification impact

[Five cold and cached construction pairs](../results/builds.json) per variant include the same independent launcher and current admission worker. A cold pair starts with an empty compilation cache and populated, verified module downloads. The launcher builds first, so it warms some standard packages for the worker. Median seconds use each phase's own observations. Compiler acquisition and initial module downloads are excluded.

| Gate worker | Executable bytes | Cold worker compile | Cached worker compile | Cold construction | Cached construction |
|---|---:|---:|---:|---:|---:|
| Extended #112 | 4,961,201 | 1.318 | 0.245 | 9.634 | 1.865 |
| Narrow standard | 4,967,738 | 1.208 | 0.222 | 9.270 | 1.937 |
| xmltext | 5,234,897 | 1.480 | 0.269 | 10.444 | 2.456 |
| Helium | 7,451,573 | 3.715 | 0.298 | 12.507 | 2.608 |

xmltext adds 273,696 bytes (5.5%) and roughly 0.81 s to measured cold construction versus extended #112. The parser-only gain of about 9 ms per Dev report would need around 90 reports to offset that difference under constant costs. This is illustrative arithmetic. Complete session results and the required build boundaries determine adoption economics. The shared research module includes screened alternatives. Full module verification and receipt costs here may exceed those of a dedicated single dependency closure.

An offline vendor trial in each staged reader used `go mod vendor` followed by `go build -buildvcs=false -mod=vendor` with a fresh GOPATH and warm build cache. Both built without network. xmltext needed 26 files totaling 220,901 bytes and Helium 145 files totaling 5,999,459 bytes including license and module notices. The corresponding ordinary and vendored untrimmed binaries differed in digest. These builds did not demonstrate cross-mode bit reproducibility. The original trial had to disable automatic VCS stamping for disposable directories under a non-repository workspace. No vendored source enters Forge here.

**Conditions on the approved exception.** The current D14 verifier still excludes external imports. A separately authorized implementation must address that restriction and document the diagnostic fallback’s disposition and the retirement of redundant compatibility code. Require a reviewed source snapshot with license and checksum, exact toolchain, build flags and target-specific dependency list, a fixed offline build mode and independent artifact provenance. Bind module metadata, every selected source and all relevant build constraints to provisioning and qualification. Reject unexpected packages, assembly or Cgo. A pin alone cannot attest to the bytes in a mutable cache. Retain independent producer rereads. Recompute qualification successors only under the separate authorization and renewed owner review. Never use these samples for hosted savings or qualification.

Before replacing the diagnostic fallback, check differential name handling across Unicode editions, entity and namespace edge cases, exact byte anchors, declaration precedence, very large streams, pathological depth and bounded failures. Exercise actual native Darwin targets and offline package closure, reassess dependency maintenance and re-run the complete current gate, producer and historical replay. No claim is made for untested XML syntax or resource limits.

## Reproduce

Use clean C and M checkouts and the Git objects specified by the [parent instructions](../README.md), CPython 3.12 and the verified absolute Go 1.27.4 driver first on PATH. Run in a disposable research checkout because the experiments rewrite their own sample files. From `tool-r1`, set up a private GOPATH. A one-time online acquisition is separate from all testing and measurement. An independently prepared cache can skip the online command.

```sh
export GOENV=off GOWORK=off GOTOOLCHAIN=local CGO_ENABLED=0 GOMAXPROCS=2 GOFLAGS=
export PYTHONDONTWRITEBYTECODE=1
(cd xml && GOPROXY=https://proxy.golang.org GOSUMDB=sum.golang.org go mod download all)
export GOPROXY=off
(cd xml && go mod verify)
python3 -B xml/experiment.py
python3 -B xml/legacy.py
python3 -B xml/supplement.py
```

[Experiment](experiment.py) applies [disposable staging](../stage.py), [test harnesses](testdata) and exactly one adapter. The adapter sources are mutually exclusive overlays. Testing all files as one package would define the same scanner several times. The V1 round trip compares only public fields. The supplemental command runs vet and compares ordered texts for all 54 inputs, optionally reusing a directory of reconstructed inputs after checking every XML hash. [Legacy](legacy.py) stages the untouched #112 Go sources for independent measurement. Run the parent campaign separately, with no concurrent timing load. The checked-in evidence was gathered in stages with the authenticated temporary inputs reused. Go 1.27.4, linux/amd64, CPython 3.12.14, Xeon Platinum 8573C, portable code paths only.
