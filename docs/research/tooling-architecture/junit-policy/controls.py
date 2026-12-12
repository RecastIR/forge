"""Independent mutations of authenticated report members, with expected outcomes."""

from copy import deepcopy
from dataclasses import dataclass
import json
from xml.etree import ElementTree as ET

TRUNCATION = "[This part of the test output was removed since it exceeds the threshold of "
PREFIX = "lift record "
GROUP = "lift_writable_code"


@dataclass
class Control:
    name: str
    tree: ET.Element
    suite: str = "native"
    missing: tuple = ()
    cli_error: str = ""
    projection_error: str = ""
    strict: bool = False
    producer: bool = False
    stream_value: tuple = ()


def case(tree, name):
    matches = [t for t in tree.findall(".//testcase") if t.get("name") == name]
    if len(matches) != 1:
        raise ValueError(f"ambiguous control target {name}")
    return matches[0]


def stream(t, channel, text):
    for child in t.findall(channel):
        t.remove(child)
    if text is not None:
        ET.SubElement(t, channel).text = text


def policy_controls(native, release):
    for suite, source in (("native", native), ("release", release)):
        for channel in ("system-out", "system-err"):
            for name in ("cli", "native", "unselected"):
                tree = deepcopy(source)
                target = tree.find(f".//testcase[@name='{name}']")
                if target is None:
                    target = ET.SubElement(tree, "testcase", name=name, status="run")
                stream(target, channel, "prefix " + TRUNCATION)
                error = "" if name == "unselected" else f"{name}: truncated CTest {channel}"
                yield Control(f"{suite}_{name}_{channel}", tree, suite,
                              cli_error=error, projection_error=error)

        tree = deepcopy(source)
        ET.SubElement(tree, "testcase", status="run")
        yield Control(suite + "_anonymous", tree, suite, cli_error="name", projection_error="name")
        tree = deepcopy(source)
        ET.SubElement(tree, "testcase", status="run", name="")
        yield Control(suite + "_empty_name", tree, suite)

        for status in (None, "", "Run"):
            tree = deepcopy(source)
            target = case(tree, "cli")
            if status is None:
                del target.attrib["status"]
            else:
                target.set("status", status)
            yield Control(f"{suite}_status_{status}", tree, suite, ("cli",))

        tree = deepcopy(source)
        for tag in ("failure", "error", "skipped"):
            ET.SubElement(case(tree, "cli"), tag)
        tree.append(deepcopy(case(tree, "fixtures")))
        case(tree, "runtime_contract").set("status", "failed")
        yield Control(suite + "_compound", tree, suite, ("cli", "fixtures", "runtime_contract"))

    for channel in ("system-out", "system-err"):
        for label, value in (("absent", None), ("empty", ""), ("last", "last Ω\r\n")):
            tree = deepcopy(native)
            first = case(tree, "native")
            stream(first, channel, "first")
            ET.SubElement(first, channel).text = "ignored"
            stream(ET.SubElement(tree, "testcase", name="native", status="run"), channel, value)
            field = "behavior" if channel == "system-out" else "stderr"
            yield Control(f"overwrite_{channel}_{label}", tree, missing=("native",),
                          stream_value=(field, "first" if value is None else value))
        tree = deepcopy(native)
        stream(case(tree, "native"), channel, TRUNCATION)
        stream(ET.SubElement(tree, "testcase", name="native", status="run"), channel, "clean")
        error = f"native: truncated CTest {channel}"
        yield Control("overwritten_truncation_" + channel, tree, missing=("native",),
                      cli_error=error, projection_error=error)

    tree = deepcopy(native)
    stream(case(tree, "cli"), "system-out", TRUNCATION[:-1])
    yield Control("truncation_near_match", tree, producer=True)
    tree = deepcopy(native)
    ET.SubElement(ET.SubElement(tree, "testcase", name="unselected", status="failed"), "error")
    yield Control("failed_nonrequired", tree)
    tree = deepcopy(native)
    stream(case(tree, "native"), "system-err", TRUNCATION)
    case(tree, "cli").set("status", "bad")
    ET.SubElement(tree, "testcase", status="run")
    yield Control("anonymous_before_stderr", deepcopy(tree), missing=("cli",),
                  cli_error="name", projection_error="name")
    stream(case(tree, "fixtures"), "system-out", TRUNCATION)
    out_error = "fixtures: truncated CTest system-out"
    yield Control("stdout_before_anonymous", tree, missing=("cli",),
                  cli_error=out_error, projection_error="name")
    tree = deepcopy(native)
    stream(case(tree, "cli"), "system-err", TRUNCATION)
    stream(case(tree, "fixtures"), "system-out", TRUNCATION)
    case(tree, "runtime_contract").set("status", "bad")
    yield Control("stdout_before_stderr_and_missing", tree, missing=("runtime_contract",),
                  cli_error=out_error, projection_error=out_error)


def lift_controls(native):
    original = case(native, GROUP).findtext("system-out")
    lines = [line for line in original.splitlines() if line.startswith(PREFIX)]
    if len(lines) != 10:
        raise ValueError("unexpected writable-code run")
    selected, first, second, third, complete = (lines[i] for i in (0, 1, 2, 3, -1))

    def build(label, text, *, valid=False, strict=False):
        tree = deepcopy(native)
        stream(case(tree, GROUP), "system-out", text)
        return Control("lift_" + label, tree, missing=() if valid else (GROUP,),
                       strict=strict, producer=valid or strict)

    def edit(label, row, old, new, **outcome):
        if row.count(old) != 1:
            raise ValueError(f"ambiguous record edit {label}")
        return build(label, original.replace(row, row.replace(old, new)), **outcome)

    for literal in ("true", "1.0", "1e0", "1.00000000000000001"):
        yield edit("strict_" + literal, complete, ": 1}", ": " + literal + "}", strict=True)
    for literal in ("0", "2", "null", '"1"', "false", "-1"):
        yield edit("fixture_" + literal, complete, ": 1}", ": " + literal + "}")
    for literal in ("true", "6.0", "6e0", "-1", "null", '"6"', "1e9999", "NaN", "18446744073709551616"):
        yield edit("count_" + literal, first, ": 6}", ": " + literal + "}")
    for label, n, good in (("over64", "18446744073709551616", True),
                           ("digit_limit", "9" * 4300, True), ("over_limit", "9" * 4301, False),
                           ("float", "12.0", False), ("negative", "-1", False)):
        yield edit("objdump_" + label, third, '"llvm-objdump": 12', '"llvm-objdump": ' + n, valid=good)
    for n in ("-0", "9"):
        yield edit("zero_min_" + n, second, "{}", '{"llvm-objdump": ' + n + '}', valid=True)
    yield edit("duplicate_nested", first, ": 6}", r': 6, "forge \u006cift": 6}')
    yield edit("duplicate_fixture", complete, ": 1}", ': 1, "forge inspect": 1}')
    yield edit("null_subtests", second, "[]", "null")
    yield edit("null_counts", second, "{}", "null")
    yield edit("unknown_operation", second, "{}", '{"other":0}')
    yield edit("independent_count", third, '"recovery_contract": 9', '"recovery_contract": 8')
    yield edit("wrong_group", selected, GROUP, "lift_general")
    yield edit("wrong_prefix", first, PREFIX, " " + PREFIX)
    yield edit("extra_field", second, "{}]", "{},null]")
    yield edit("missing_field", second, ", {}]", "]")
    yield edit("invalid_json", first, PREFIX, PREFIX + "{")
    yield edit("trailing_value", second, "{}]", "{}] {}")
    yield build("unknown_record", original + "\n" + PREFIX + '["other"]')
    yield build("extra_completion", original + "\n" + complete)
    yield build("missing_selected", original.replace(selected, ""))
    yield build("swapped_cases", "\n".join([selected, second, first, *lines[3:]]))
    for label, row in (("selection_order", selected), ("subtest_order", first)):
        parsed = json.loads(row[len(PREFIX):])
        parsed[2].reverse()
        yield build(label, original.replace(row, PREFIX + json.dumps(parsed)))
    for sep in ("\r\n", "\r", "\u0085", "\u2028", "\u2029"):
        yield build("line_" + sep.encode().hex(), sep.join(lines), valid=True)
    yield build("long_line", original.replace(first, first + " " * 70000), valid=True)
