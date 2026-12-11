# TOOL.2b CTest JUnit reader

`ctest-junit` reads a completed CTest JUnit file and emits decoded testcase facts. It uses the existing `tools/go.mod` with the standard library and Go 1.27.4. The executable and the comparison harness are opt-in research tools. Native and Release selection, cardinality, status interpretation, truncation rejection, lift validation, inventory reconciliation and evidence admission remain with the existing Python owners.

## Build and run

From the Forge root, with the exact local toolchain available:

```sh
mkdir -p build/tools/bin build/tools/cache
(
    cd tools
    export GOTOOLCHAIN=local GOWORK=off GOENV=off GOPROXY=off GOSUMDB=off GOFLAGS=
    export GOCACHE="$PWD/../build/tools/cache"
    test "$(go env GOVERSION)" = go1.27.4 &&
        go build -mod=readonly -o ../build/tools/bin/ctest-junit ./ctest-junit
) && build/tools/bin/ctest-junit -- path/to/required-tests.xml
```

The command reads one filesystem path. Use `--` before paths that begin with a hyphen. `--help` prints usage. File acquisition closes the descriptor before parsing. The parser stages the typed result through the closing document boundary, and JSON encoding completes before the first output write. A failed output write can leave a partial line on the receiving side, so consumers require both a zero exit and exactly one complete document.

## Version 1 JSON

The success object contains the integer `schema_version` (currently `1`) and the ordered `cases` array. A valid report without matching testcases has `"cases":[]`. Discovery order is document order, and every occurrence occupies its own array position. The caller’s input path and the zero-based position identify a record even when the name is absent or repeated.

| Case field | JSON type | Observable value |
| --- | --- | --- |
| `attributes` | Object with string values | Decoded testcase attributes. Omit absent keys and preserve empty strings. Keys use ElementTree’s expanded `{uri}local` spelling for namespaced attributes. Namespace declarations belong to parsing scope and are excluded. |
| `failure`, `skipped`, `error` | Boolean | A direct unnamespaced element with the corresponding name occurs. Empty and repeated markers still give `true`. |
| `system_out`, `system_err` | String or null | Text before the first nested element in the first matching direct unnamespaced stream. `null` means absent and `""` means present with no initial text. |

All six case fields are required. Attribute and document object key order is immaterial. The harness checks both field sets and exact JSON value types and rejects duplicate object keys. Incompatible field or semantic changes require a new schema version. The report contains each testcase’s facts, including unknown testcase names and unexpected status values. The three deterministic stream names are selected only by the existing Python policy.

On failure the command emits one diagnostic object on stderr if the channel can be written. Required fields are `schema_version`, `kind`, `code` and `message`. `path` accompanies report errors and `byte_offset` is a zero-based byte position in the original input for XML errors. The offset anchors the token or document boundary where rejection occurred. The diagnostic message is intended for a person and can vary by platform.

| Exit | Kind | Codes |
| ---: | --- | --- |
| 0 | Successful report or help | A missing name, status or stream remains observable in a successful parse. |
| 2 | `invocation` | `usage` |
| 3 | `input_access` | `read_report` |
| 4 | `xml` | `malformed_xml`, `unsupported_encoding`, `unsupported_version`, `unsupported_dtd` |
| 5 | `internal` | `write_output`, or the diagnostic channel itself failed |

## XML compatibility

The accepted research input is UTF-8 XML 1.0, with or without a UTF-8 BOM. There is no application-defined report-size limit. The reader uses strict `encoding/xml` tokens with a command-local element stack. The stack supplies document framing, exact qualified closing-name checks, namespace scope, duplicate expanded-attribute rejection and direct-child context. The reader keeps the source bytes through the walk to normalize literal attribute whitespace without altering decoded references. It rejects malformed declarations, invalid encoded characters, unbound prefixes, invalid processing instructions and trailing content that the tokenizer alone can accept.

Discovery follows ElementTree’s `.//testcase`. A root named `testcase` is excluded, a nested unnamespaced testcase is discovered even below a namespaced parent, and a namespace reset restores ordinary matching. Stream extraction follows `findtext` on the first matching direct child. It joins adjacent decoded text and CDATA across ignored comments and processing instructions, stops at the first element child, and excludes tails after that child. Literal CR and CRLF follow XML normalization. Explicit CR and LF references retain their decoded values. Attribute normalization affects only literal tabs and line endings.

The supplemental controls record Python-accepted DTD declarations with a default attribute, an internal entity or an unused external identifier. The Go reader rejects these declarations before any external resolution or expansion. It also rejects Python-accepted XML 1.1 declarations and declared or detected non-UTF-8 encodings. The controls demonstrate UTF-16, Windows-1252, ISO-8859-1 and an explicit US-ASCII declaration. The maintainer accepted these scope differences for the experimental reader. The retained CTest reports exercised here all fit the chosen scope. [Supplemental expectations](controls.json) · [XML compatibility and acceptance](xml-compatibility.md)

An anonymous testcase is preserved as a record with no `name` key. The frozen projection can raise `KeyError`, and the original CLI can print a traceback. The test harness added an anonymous testcase to an otherwise admitted native report. The pinned projection and producer raised `KeyError`, and the CLI exited 1. The test records the incumbent diagnostic deficiency for review without copying it into Go or making the anonymous record disappear. An empty `name` value remains a distinct fact. [Retained results](equivalence.json)

## Comparison and handoff

The pinned replay verifies every frozen source, archive and selected member before comparing all 53 raw observations. The Go comparison uses 43 XML reports for facts and applicable Python outcomes, five cases for access or decode diagnostics, and the original replay alone for the five CLI-only controls. The Release-report CLI cases still exercise policy through the Go facts. The harness injects a test-only implementation of element attribute and direct-child lookup into the pinned functions and runs the original CLI in an isolated process when applicable. It compares the complete existing projection and producer outcomes with the frozen records.

The ordered facts and raw attributes, markers and stream strings come from Go. Sorting, selected-stream overwrite, interpretation, missing-oracle lists, configured inventory checks and qualification outcomes come from the pinned Python policy. The combined projection demonstrates that the facts are sufficient for that Python path. The test-only adapter can be retired when the later policy migration has a reviewed entry point and matching adverse cases. TOOL.2c owns the qualification diagnostic for a missing name and a separate decision on lift validation and inventory authority. TOOL.2d owns producer and consumer applicability, source successors, native qualification and any active consumer switch. [TOOL.2c handoff](xml-compatibility.md#tool2c-handoff)

See [validation and applicability](validation.md) for commands and source-closure checks, and [performance](performance.md) for measured cost and retained report identities.
