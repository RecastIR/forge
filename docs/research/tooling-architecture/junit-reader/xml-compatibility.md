# TOOL.2b.1 XML compatibility closure

## F1 disposition

The pinned reader accepted literal `]]>` in quoted attributes at reviewed PR #108 head `140af648d744008a39b504affc8a5ba66a800579`, based on `4f6690db7b742966c0aa8b4ab2b79e0f8349161c`. The local probe used Go `1.27.4 darwin/arm64` and Python `3.12.16` with Expat `2.7.4`. It compared unmodified `ElementTree.parse`, strict `encoding/xml.RawToken` fed the original bytes, and the complete `ctest-junit -- REPORT` command.

Go's upstream fix for [issue #68387](https://github.com/golang/go/issues/68387) makes the delimiter check apply outside quoted attributes. The upstream change explains the difference from the review's Go 1.23.2 observation. The pinned standard library's `TestIssue68387` passed. F1 closes with supplemental regression coverage. The production reader and its JSON interface have the same tracked bytes as the reviewed revision. [Upstream tokenizer change](https://go.googlesource.com/go/+/794b0a07483fdae7125f325d34fbea6b40a67885)

The [eight fixtures](xml-compatibility-controls.json) specify the exact input bytes as UTF-8 encodings of their JSON `xml` values, including the BOM and escaped line endings. The expected case records and rejection conditions were authored independently of Go output. The harness compares them with ElementTree and the built command. It checks the complete typed projection, empty stderr on success and empty stdout on rejection. Run the [offline build and equivalence commands](validation.md#reproduce-the-comparison) to repeat the comparison. To repeat the tokenizer probe, pass each fixture's bytes to `xml.NewDecoder`, iterate `RawToken` to EOF or error, and record attributes, character data and `InputOffset` before and after the failing call.

| Fixture | Bytes | Input SHA-256 | Decoded observation |
| --- | ---: | --- | --- |
| `double_quoted_attribute` | 78 | `fef58e671e225df3e6efec511ed885cbe0f4ab511caac222b9feb09338d2d273` | All three decoded `name="example]]>variant"` and `status="run"`. |
| `single_quoted_attribute` | 72 | `5656272ff699a238c8b8bc3fd897b7d35c8dd7ad3dd7db169a991fb79371e5f1` | All three decoded the same name and status with single quotes. |
| `attribute_references` | 100 | `a3ff10f9f6e045e8b00560dbaddf31fdde1d598fdffa14e225def6c3978283aa` | All three decoded both `name` and `note` as `example]]>variant`. |
| `attribute_whitespace` | 69 | `5a78df5b0684d724176a242ba435cee4f2b32860a18f633a3005dd2140bed8e0` | `RawToken` decoded `"pre\t]]>\npost\t\r\n"`. ElementTree and the command produced `"pre ]]> post\t\r\n"`, with XML attribute whitespace normalization and referenced whitespace preserved. |
| `literal_character_data` | 110 | `9e33b5dd8bb1a5ec20449856ec319500f569ce10898007be3488c70da395c08c` | All three rejected the input. Diagnostics are recorded below. |
| `cdata_adjacent_text` | 119 | `19cd87e4acdb1f4252ea63b5deab0704b4ed33fe21a751a4eaf31ae196bdeaf9` | `RawToken` emitted `"before"`, `"<text>"`, `"after"`, `"]]"` and `">end"` as separate character-data tokens. ElementTree and the command joined them as `before<text>after]]>end`. |
| `character_data_references` | 115 | `b34326bc709629b89e8c0b6a778e2c39418f1300f4a3c9be1d7f562882a324b7` | All three decoded `one]]>two]]>three]]>four]]>end`. |
| `literal_character_data_bom` | 98 | `d7a63f5f1291840197a87fb84665b77ec7fa9bda12f206d85eef8695c36de374` | All three rejected the input. The command's byte offset includes the original BOM. |

The two literal text controls produced Go's `XML syntax error on line 1: unescaped ]]> not in CDATA section`. The raw decoder offset advanced from 57 to 67 for `literal_character_data` and from 57 to 61 for `literal_character_data_bom`. In both cases the command exited 4 with schema version 1, kind `xml`, code `malformed_xml`, the supplied report path and `byte_offset` 57 at the start of the text token. Stdout was empty even though each input contained an earlier complete testcase. ElementTree raised `ParseError` with code 4 and message `not well-formed (invalid token): line 1, column 66` and `not well-formed (invalid token): line 1, column 57`, respectively.

## Maintainer decisions

The maintainer explicitly accepted D01 through D03 as scoped on 2026-12-11.

| Decision | Accepted scope |
| --- | --- |
| **D01 — Experimental XML input** | UTF-8 XML 1.0, optional UTF-8 BOM, supported namespaces, standard entities and character references, and the existing CTest testcase, attribute, marker and stream semantics. DTDs, XML versions other than 1.0 and non-UTF-8 encodings are rejected. The supplemental controls retain the intentional differences from ElementTree, and the authentic reports examined in TOOL.2b fit the accepted scope. TOOL.2d must verify applicability to every active producer and consumer ahead of authority cutover. |
| **D02 — Anonymous testcases** | Preserve a testcase with a missing `name` as an observable record, distinct from an empty name. The incumbent `KeyError` traceback is a diagnostic deficiency. TOOL.2c owns an actionable missing-name diagnostic at the existing qualification admission threshold. |
| **D03 — Performance** | Keep the standard-library tokenizer. On the retained macOS arm64 inputs, standalone Go took 7.50–12.35 ms versus 29.24–35.30 ms for equivalent Python runs and used less peak process memory. Go in-process projection took 2.5–3.2 times as long. Evaluate the complete Go qualification path once the policy exists. |

The decisions apply to the experimental reader. Python remains the sole active qualification and producer-admission authority. PR #108 remains a draft pending separate merge authorization. [Supported inputs and diagnostic schema](README.md) · [Original measurements](performance.md)

## Qualification and validation

The applicability run against the current integrated base reproduced the [original identity record](applicability.json) byte for byte. It recomputed 29 selected observation contracts, 93 active source files, 32 form digests and 21 shared-scalar inputs. The active observation digests, protected baseline and associations, original corpus bytes, producer and archive identities, and shared-scalar inventory matched the integrated base. The parser, workflows and active consumers match the reviewed reader revision. The historical replay continues to use its own recorded producers.

| Local check | Result |
| --- | --- |
| Exact offline Go build, `gofmt -l`, `go test -mod=readonly -count=1 ./...`, `go vet -mod=readonly ./ctest-junit` and reader `go test -mod=readonly -race -count=1 ./ctest-junit` | Passed on Darwin arm64. |
| `go test -mod=readonly -fuzz=FuzzScanReport -fuzztime=15s -parallel=2 ./ctest-junit` | Passed with 88,263 executions. The existing fuzz invariants cover projection-independent validation, absence of partial results and JSON round-trip equivalence. |
| `validate.py --binary REPORT_READER --record OUTPUT` | The nested frozen replay used `--check-raw --self-test` and completed 53/53 cases with zero failures, omissions or corpus errors. The complete harness reproduced all original dispositions, including 21 supplemental controls, 12 rejected comparator mutants and the three retained A1.CPU.2 reports. All eight new parser controls passed. |
| `test_qualify_native_ctest.py`, `test_coverage.py`, `test_qualification.py` and `test_qualification_evidence.py` with Python 3.12 | All 207 tests passed. The final suite used the existing local environment with Unicorn 2.1.4 for its emulation control. |
| `applicability.py --base 4f6690db7b742966c0aa8b4ab2b79e0f8349161c` and `qualification.py --base-ref` that revision, with and without `--structural-only` | Passed the applicability, structural and historical evidence checks. |
| Python syntax, relative documentation links and `git diff --check` | Passed. |

The eight new cases verify XML syntax, projected facts and command diagnostics. The frozen comparison continues to report Python policy and producer-admission outcomes in their original categories. Performance evidence comes from the original measurement campaign. This follow-up changed research tests and documentation and used local portable checks only.

## TOOL.2c handoff

F1 is closed for the reviewed reader, D01 through D03 are accepted, and the typed facts boundary is ready for TOOL.2c policy investigation. Review mandatory native and Release oracle selection, cardinality and execution state, stream truncation, missing-oracle determination, and the actionable missing-name diagnostic. Use the frozen adverse cases to test policy and keep producer admission Python-owned.

Review CI.5 lift-validator integration and ownership as a separate decision. Keep one owner for the lift inventory and exercise the existing adverse lift cases. TOOL.2d owns applicability to all producers and consumers, successor evidence where needed and any active authority cutover. [Corrected corpus handoff](../junit-corpus/README.md#tool2b-through-tool2d-handoff) · [Accepted tooling roadmap](../roadmap.md#dependency-aware-roadmap-and-delivery-slots)
