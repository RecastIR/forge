# Compatibility at each boundary

**Historical review.** See [integrated authority and current controls](reconciliation.md) for A1.EXEC.1. Replay earlier 54-name expectations at the accepted 2b.1 revision.

## What the producer actually wrote

The [archive scan](reports.py) checked identities, UTF-8 decoding, XML declarations, namespace events, ElementTree facts and complete CLI results on the same bytes. [Per-member records](callers.json) separate the archive, member, producer when known, and local interpretation. All 14 declare XML 1.0 with UTF-8, without BOM or namespace declarations. All facts and gate bytes matched under the **current** policy.

| Retained input | Observed scope |
| --- | --- |
| Before CI.5 Dev, CI.5 Dev, Release | 79, 81, 7 rows. Earlier Dev fails the current split lift requirement despite passing executions. Preserve its original interpretation. |
| A1.CPU.1 Dev, Sanitize, Release | 84, 84, 7 rows. All mandatory gates pass. |
| A1.CPU.2 first, second and third retained runs | 86 rows per available native member, seven per Release. First Dev has a failed nonmandatory row. First Sanitize XML is unavailable. Second Sanitize fails a mandatory row. All three third-run reports pass. See [admission](ownership.md#why-standalone-success-cannot-admit-a-producer). |

D01 allows the [reviewed UTF-8 XML 1.0 subset](../junit-reader/xml-compatibility.md), including optional UTF-8 BOM. Keep the reviewed XML compatibility layer and exact expanded-name handling. Never strip arbitrary prefixes to create testcase matches. A different encoding accepted by ElementTree can now fail. D03 retains the standard-library approach with its measured cost.

[Root CMake](../../../../CMakeLists.txt) declares 3.20. CTest added [`--output-junit` in 3.21](https://cmake.org/cmake/help/v3.21/release/3.21.html#ctest). A project configuration floor alone cannot establish gate support. Successful recent receipts report CMake 4.5.1. They do not independently identify the CTest executable for every attempt. Both Debug presets and Release use CTest JUnit, as do worker trials outside the shell. Xcode CLI filters and preset admission have no corresponding reader. Worker setup already records [both version commands](../../../../tools/qualify-native-ctest.py#L107). Trial XML is written after a separate offline CTest invocation. The local 4.5.1 check only lists synthetic names.

Before cutover capture actual `ctest --version`, path, hash, configuration and raw passing and failing XML in each authorized environment. Check declarations, BOM, namespaces, byte limits, streams and both readers. Unverified here are the broader supported version range, fresh Darwin output, matched hosts, trial output and authentic unsuccessful Release. Explicitly resolve unsupported producers with owners before activation. A decoding rejection blocks qualification.

## Status and compatibility matrix

The [command](../../../../tools/ctest-junit/main.go#L99) emits a single UTF-8 JSON diagnostic with integer `schema_version` 1, `kind`, `code`, `message` and applicable report `path`, except for the two established text failures and a failed writer. Keep original bytes and status.

| Status | Interpretation and expectations |
| --- | --- |
| 0 | Gate silent on both streams. Filter prints one anchored expression and LF. Evidence prints one object and LF with no stderr. A valid projection can describe a rejected run. Facts-only output has its own schema. |
| 1 | Mandatory omissions and truncation keep exact Python CLI stderr, including final LF. D02 `policy/missing_name` replaces Python `KeyError('name')` with report path and zero-based occurrence. Evidence truncation is typed `policy/truncated`. |
| 2 | `invocation/usage` without a path. Operator or integration error. Preserve separate shell worker validation status 2. |
| 3 | `input_access/read_report` or D04 `input_access/lift_inventory`. Path identifies the report. Preserve the inventory location from the message. Distinguish unavailable configuration from observed test failure. |
| 4 | `xml` with `malformed_xml`, `unsupported_encoding`, `unsupported_version` or `unsupported_dtd`. Keep the zero-based original byte offset, including a BOM. |
| 5 | Output failure, possibly `internal/write_output`, possibly partial stdout or no diagnostic if writing stderr failed. Discard the result unconditionally. |

| Consumer | Current dependency | Required transition behavior |
| --- | --- | --- |
| Shell, Make, Actions | Filter byte equality, shell exit, silent success and exact text failures. [Stage tests](../../../../tests/differential/test_coverage.py#L1046) require “CTest” on absent or malformed Release XML. | Raw Go 3/4 diagnostics can lack that substring. Emit a separate CTest context line in the proposed shell wrapper on 3/4 only. Preserve the JSON line and child status in timing, and combined presets exit 1. Keep reports on failure. |
| Trial [measure and read_trial](../../../../tools/qualify-native-ctest.py#L287) | Catches `OSError`, `ParseError`, `KeyError` and `ValueError`. Writes exception text in `junit_error`, rereads independently and retains discrepancies. | Supply a contextual `ValueError` and preserve the diagnostic. Review changed strings explicitly. Keep missing lists on valid projections, row order, absent vs empty streams, failed markers and saved-field comparisons. |
| [Host comparison](../../../../tests/differential/compare_hosts.py#L101) | Producer checks precede projection. Main catches `ValueError`, `KeyError`, `OSError`, `TypeError` and `struct.error`. Raw XML parse failure is normally wrapped by admission. | Preserve per-role errors and comparable values. Reject malformed projections before constructing a successful host result. Never compare error prose for host equality. |
| [Admission](../../../../tools/host_evidence.py#L24), [aggregate](../../../../tests/differential/coverage_report.py#L482) and managed verification | Admission wraps malformed XML as `ValueError`. Aggregate handles invalid value, OS, key and type errors. Hosted qualification also catches lookup and subprocess errors and records invalid evidence. | Preserve catchable errors, context and failed receipts through both independent verification paths. A stricter report result blocks admission. Verify combined-defect order separately before producer delegation. |
| Reference tests, [replay](../junit-corpus/replay.py) and [candidate controls](../junit-policy/compare.py) | Exact historical exception class, message, status, JSON types and ordering where recorded. | Keep originals. Compare typed candidate outcomes and intentional differences separately. Never normalize a failure into success. |

## Ordering and adapter requirements

[Policy](../../../../tools/ctest-junit/policy.go) reads and parses the report first. Native gate computes missing names in declaration order. The first unique successful selected lift triggers one validation of the whole inventory. D04 failure wins over stream and name defects here. Then check stdout truncation before name access, then stderr truncation, then emit ordinary missing names. Both suites scan native mandatory streams. Parser, filters, Release policy and operations without eligible lifts never open the inventory.

Evidence requires names first, then stdout, stderr and native missing checks, even for Release input. Thus a missing name can hide a stream or configuration error. Preserve stable order for equal names and the last present first direct stream per behavior name. With a valid inventory, a defective lift contributes its group once. Writable code needs exactly one integer fixture inspection. Python equality also admits `true` or `1.0`. With invalid inventory Python can instead report missing groups or a different exception. See [compound controls](../junit-policy/inventory-failures.md).

Python admission checks configuration, then streams and nonempty stdout before missing oracles. Replacing its parse with evidence can change the first error for truncation plus absent name, or empty stdout plus invalid inventory. Require adverse pairs, recorded diagnostics and explicit owner disposition of each order change in 3p. Keep the incumbent until resolved.

The [probe](adapter.py) uses the prebuilt absolute command, no shell, `--root` and `--`. A future caller must capture raw stdout, stderr, exit and launch context **before** decoding. Reject missing tools, launch errors, timeout, signal, unexpected status or interruption. Propagate cancellation through the existing owner. The local 15 s probe timeout has no production authority. Require empty stdout for exits 1–4, validate the exact envelope against status, path, code and types, and fail closed on invalid diagnostics. Reject partial writes, noise on success, invalid UTF-8, multiple objects, duplicate keys at any depth, schema drift, bad order and integer/boolean substitutions. Validate the exact four-field projection including nullable status, three boolean markers, stream names and ordered unique mandatory omissions. Keep rejected bytes separate from accepted evidence. No retry or new process owner.

[Inventory rerun differences](inventory-delta.json) include seven message variants. Go 1.27.4 [chooses “cannot” or “unable to” once per process](https://github.com/golang/go/blob/go1.27.4/src/encoding/json/v2/errors.go#L322-L333). Match the typed error and relevant location, retain literal output, and avoid depending on that verb.
