"""Reopen the frozen diagnostic records, independently of native execution."""
import csv
import gzip
import io
import json
import re
import shlex
from statistics import median
import sys
from xml.etree import ElementTree

from history import APP, HERE, MAIN, ROOT, git, read, require, sha

PLAN = read(HERE / "plan.json")
INVENTORY = json.loads(gzip.decompress((HERE / "inventory.json.gz").read_bytes()))
RAW = HERE / "evidence"
PRE = "bc379034dca8ce6e45dbbe01b93f5bc7ba9d69a1"
POST = "692949060ef95684ef43ea135b6b54df1bd62ab6"
sys.path.insert(0, str(ROOT / "tools"))
import native_oracles


def unique(pairs):
    return native_oracles.process.unique(pairs)


def opened(path):
    return [json.loads(line, object_pairs_hook=unique) for line in path.read_bytes().splitlines()]


def event_times(r):
    events = r["events"]
    if not r["probe"]:
        require(not events, "control instrumentation")
        return {}
    stamps = [r["start"], *[v[0] for v in events], r["end"]]
    require(stamps == sorted(stamps), "timeline")
    labels = [v[1] for v in events]
    require(labels[:3] == ["identity", "exec_pipe", "constructed"]
            and labels[-4:] == ["wait", "status", "collected", "closed"]
            and all(k == "read" for k in labels[3:-4]), "landmarks")
    require(events[-3][2:] == [r["exit"]], "status")
    reads = events[3:-4]
    require({v[2] for v in reads} == {"stdout", "stderr"}, "streams")
    for channel in ("stdout", "stderr"):
        sizes = [v[3] for v in reads if v[2] == channel]
        require(sizes[-1] == 0 and all(type(n) is int and n > 0 for n in sizes[:-1])
                and sum(sizes) == len(bytes.fromhex(r[channel + "_hex"])), "EOF or byte count")
    first = next((v[0] for v in reads if v[3]), None)
    return dict(identity=events[0][0]-r["start"], handoff=events[1][0]-r["start"],
                constructor=events[2][0]-r["start"],
                to_read=reads[0][0]-events[2][0], first_data=first-r["start"] if first else None,
                drain=reads[-1][0]-reads[0][0], wait_status=events[-3][0]-events[-4][0],
                status_collect=events[-2][0]-events[-3][0], collect_close=events[-1][0]-events[-2][0],
                read_to_return=r["end"]-reads[0][0])


def focus(slot, rows, ids):
    head, terminal = rows[0], rows[-1]
    revision = PRE if slot == "dev-minimal" else POST
    subject = MAIN if slot.startswith("main") else APP
    san = slot.startswith("sanitize")
    profile = INVENTORY["profiles"]["corrected" if san else "console"]
    method = "Native.test_compiled_programs" if san else "Console.test_hello"
    require(head["kind"] == "diagnostic" and head["slot"] == slot and head["run"] not in ids, "producer")
    ids.add(head["run"])
    require((head["research"], head["subject"], head["tree"], head["preset"], head["method"]) ==
            (revision, subject, INVENTORY["trees"][subject], "sanitize" if san else "dev", method), "subject")
    source = str((HERE / "observe.py").relative_to(ROOT))
    require(head["adapter_sha256"] == sha(git(ROOT, "show", revision + ":" + source))
            and head["plan_sha256"] == sha((HERE / "plan.json").read_bytes()), "probe source")
    bindings = read(RAW / "bindings.json")[slot.split("-")[0]]
    require(all(head[k] == v for k, v in bindings.items()), "configuration or product")
    if subject == APP:
        require(head["products"] == profile["tools"], "application products")

    calls = profile["methods"][method]["commands"]
    require(len(rows) == 2 + len(calls)*2 and terminal["complete"] is True
            and terminal["commands"] == len(calls), "completion")
    require(set(head["inputs"].values()) == ({c[3] for c in calls if c[3]} if san else {calls[0][3]}), "PE")
    hashes = read(RAW / "local-hashes.json")
    helpers = json.loads(unpack("preparation.json"), object_pairs_hook=unique)
    previous = head["stamp"]
    published = None
    observed, group = [], []
    for i, (name, status, subtest, pe, _, _) in enumerate(calls):
        start, row = rows[1+2*i:3+2*i]
        require([start["begin"], start["command"], row["index"], row["command"], row["pe"],
                 row["subtest"], row["expected_exit"], row["exit"]] == [i, name, i, name, pe, subtest, status, status],
                "ordered command")
        require(previous <= start["stamp"] <= row["start"] < row["end"], "command interval")
        previous = row["end"]
        require(row["timeout"] == (10 if name == "guest program" else 30), "timeout")
        require(row["native"] is (name in ("guest program", "translated")), "kind")
        if pe:
            published = row["end"]

        if not row["native"]:
            for channel in ("stdout", "stderr"):
                key = f"{slot}-{i}.{channel}"
                require(hashes[key] == row[channel + "_hash"], "preparation stream")
                if "$" not in helpers[key]:
                    require(sha(helpers[key].encode()) == hashes[key], "unredacted helper output")
            stdout = helpers[f"{slot}-{i}.stdout"]
            if name == "otool":
                require("libclang_rt.asan_osx_dynamic.dylib" in stdout, "sanitizer dependency")
            if name == "llvm-readobj":
                require("Format: Mach-O arm64" in stdout, "object format")
            continue

        require(published is not None, "missing producer")
        publication = len(observed) // (2 if san else 1) + 1
        ordinal = len(observed) % (2 if san else 1) + 1
        detailed = ((publication-1) % 2 == int(slot.endswith("odd"))) if san else slot.endswith("probe")
        require(row["publication"] == publication and row["ordinal"] == ordinal
                and row["probe"] is detailed and row["observation"] not in ids, "duplicate or displaced launch")
        ids.add(row["observation"])
        out = b"" if san else [b"Hello from Windows!\n", b"Hello from Windows?\0"][publication-1]
        err = b"forge: guest memory fault address=0x1 access=1 reason=2\n" if status == 125 else b""
        for stream, expected in (("stdout", out), ("stderr", err)):
            require(row[stream + "_hex"] == expected.hex() and row[stream + "_hash"] == sha(expected), "guest bytes")

        wall = row["end"]-row["start"]
        parent, user, system = row["cpu_ns"]
        values = dict(slot=slot, publication=publication, ordinal=ordinal, detailed=detailed, exit=status,
                      setup=row["start"]-start["stamp"], wall=wall, headroom=row["timeout"]*10**9-wall, parent=parent, child=user+system,
                      since_producer=row["start"]-published, **event_times(row))
        group.append(values)
        observed.append(values)
        if not san or ordinal == 2:
            executable = row["executable_sha256"]
            require(re.fullmatch("[0-9a-f]{64}", executable) and
                    executable == read(RAW / "executables.json")[slot][publication-1], "publication identity")
            for item in group:
                item["product"] = executable
            group = []
    require(not group and previous <= terminal["stamp"] and len(observed) == (20 if san else 2), "launch count")
    return observed


def distribution(values):
    return [len(values), *[round(f(values)/1e6, 6) for f in (min, median, max)]]


def summarize(observed):
    output = {}
    for family in ("dev", "main", "sanitize"):
        for ordinal in ([1, 2] if family == "sanitize" else [1]):
            group = [v for v in observed if v["slot"].startswith(family) and v["ordinal"] == ordinal]
            key = family + str(ordinal)
            metrics = {}
            for field in ("wall", "headroom", "parent", "child", "since_producer", "identity", "handoff",
                          "constructor", "to_read",
                          "first_data", "drain", "wait_status", "status_collect", "collect_close", "read_to_return"):
                values = [r[field] for r in group if r.get(field) is not None]
                if values:
                    metrics[field] = distribution(values)
            for field in ("wall", "parent", "setup"):
                measured, controls = ({r["publication"]: r[field] for r in group if r["detailed"] == arm}
                                      for arm in (True, False))
                require(measured.keys() == controls.keys() and len(measured)*2 == len(group), "observer pairing")
                metrics[field+"_delta"] = distribution([v-controls[k] for k, v in measured.items()])
            output[key] = metrics
    deployed = [r for r in observed if r["slot"].startswith("sanitize")]
    output["first_minus_second"] = distribution([a["wall"]-b["wall"] for a, b in zip(deployed[::2], deployed[1::2])])
    return output



def unpack(name):
    return gzip.decompress((RAW / (name + ".gz")).read_bytes()).decode()


def cohort(tests, xml):
    # Restore absolute path shapes only. The reader does not launch these commands.
    native_oracles.configured_commands(tests, "dev")
    selection = ["fixtures", "native_console", "guest_stack", "guest_image"]
    require(set(selection[1:]) == set(PLAN["cohorts"]["dev"]), "target and companions")

    log = unpack("dev.ctest.log")
    require(re.findall(r"Start \d+: (\w+)", log) == selection and
            log.index("Start 82: guest_image") < log.index("***Timeout"), "overlap")
    commands = re.findall(r"(?m)^\d+: Test command: (.+)$", log)
    require(len(commands) == len(selection), "CTest commands")
    for name, line in zip(selection, commands):
        test, = [t for t in tests if t["name"] == name]
        props = {p["name"]: p["value"] for p in test["properties"]}
        require(test["config"] == "Debug" and test["command"] == shlex.split(line.replace("$", "/redacted/")),
                "execution disagrees with configuration")
        if name != "fixtures":
            require(props["TIMEOUT"] == 180 and props.get("PROCESSORS", 1) == 1
                    and props["FIXTURES_REQUIRED"] == ["pe_images"], "cohort properties")

    products = read(RAW / "dev.products.json")
    require(all(products[k] == v for k, v in INVENTORY["profiles"]["console"]["tools"].items()), "products")
    fixtures = read(RAW / "dev.fixtures.json")
    require(len(fixtures) == 298 and all(fixtures[k] == v for k, v in
            read(RAW / "bindings.json")["dev"]["inputs"].items()), "PEs")

    cases = xml.findall(".//testcase")
    for element in ("system-out", "system-err"):
        native_oracles.oracle_streams(cases, element)
    require([c.get("name") for c in cases] == selection and cases[0].get("status") == "run"
            and len(native_oracles.missing_oracles(cases)) == len(native_oracles.REQUIRED)-1, "failed subset")
    last = unpack("dev.LastTest.log")
    for case in cases[1:]:
        require(case.get("status") == "fail" and case.find("failure").get("message") == "Timeout"
                and float(case.get("time")) >= 180, "watchdog")
        require(re.search(rf'{case.get("name")} \.+\*\*\*Timeout', log), "missing timeout")
    require(last.count("Test Failed.") == 3 and log.count("***Timeout") == 3, "CTest outcome")

    stream = cases[1].findtext("system-out")
    require(stream in last and stream in log and "Ran " not in stream, "incomplete console stream")
    names = re.findall(r"(?m)^(test_\w+) \(__main__\.Console\.\1\) \.\.\. ", stream)
    methods = INVENTORY["profiles"]["console"]["methods"]
    prefix = ["Console." + n for n in names]
    require(len(prefix) == stream.count("ok\n") == 25 and prefix == list(methods)[:25], "method prefix")
    return dict(observed_seconds={c.get("name"): float(c.get("time")) for c in cases},
                console_prefix=len(names), earlier_prefix_seconds=round(sum(methods[n]["seconds"] for n in prefix), 6),
                earlier_prefix_native=sum(methods[n]["totals"].get("native", [0])[0] for n in prefix))


def cost_model():
    projections = {}
    for group in ("console", "corrected"):
        profile = INVENTORY["profiles"][group]
        costs = {k: profile["totals"][k][1] for k in ("native", "forge lift", "executable_contract")}
        costs["combined"] = sum(costs.values())
        costs["first"] = profile["by_preceding_command_us"]["first"][1] / 1e6
        if group == "corrected":
            costs["saved"] = profile["methods"]["Native.test_saved_import_dispatch"]["seconds"]
        projections[group] = {k: [round(profile["seconds"] + x * v, 3) for x in (0.1, 0.25, 0.5)]
                              for k, v in costs.items()}
    return projections


def replay():
    start = read(RAW / "start.json")["start"]
    ids, observed, previous = set(), [], start
    context = read(HERE / "context.json")
    merge = context["test_merge"]
    require(context["application"] == PLAN["application"] == APP and PLAN["main"] == MAIN and
            merge["parents"] == [MAIN, APP] and merge["sha"] == PLAN["test_merge"] and
            merge["tree"] == context["tree"] == INVENTORY["trees"][APP], "source plan")
    require(list(context["research"]) == [PRE, POST] and all(
        git(ROOT, "rev-parse", k + "^{tree}").decode().strip() == v
        for k, v in context["research"].items()), "observer trees")
    dev = context["dev"]
    require(dev["research"] == POST and dev["env"]["CTEST_PARALLEL_LEVEL"] == str(PLAN["workers"]["dev"])
            and dev["ctest"][-1] == "^(" + "|".join(PLAN["cohorts"]["dev"]) + ")$"
            and dev["complete"] is False and context["treatment"] is context["combined"] is None
            and context["pairs"] == [], "experiment scope")
    require((RAW / "stopped").read_text() == "dev-probe\n" and
            "unexpected earlier attempts" in (RAW / "dev-probe.log").read_text(), "preflight refusal")

    for slot in PLAN["focus"]:
        filename = slot + ".jsonl"
        require(sha((RAW / filename).read_bytes()) == read(RAW / "local-hashes.json")[filename], "trace drift")
        rows = opened(RAW / filename)
        log = ("" if slot == "dev-minimal" else "next-") + slot
        require((RAW / (log + ".log")).read_text().endswith("\nOK\n"), "unittest disposition")
        before, after = [int((RAW / (log + ext)).read_text().split()[0]) for ext in (".pre", ".post")]
        require(previous <= before < rows[0]["stamp"] < rows[-1]["stamp"] < after, "slot chronology")
        observed.extend(focus(slot, rows, ids))
        previous = after
    require(len(observed) == PLAN["caps"]["focus"], "allocation")
    require(len({r["product"] for r in observed}) == 28, "deployment digest count")

    begin, run, finish, status = (RAW / "dev.ctest.time").read_text().split()
    end = read(RAW / "end.json")
    require(int(status) == dev["exit"] == 8 and run == dev["run_id"] and run not in ids and end["ctest_exit"] == 8
            and end["owner"] == "preserved" and end["descendants"] == "unconfirmed"
            and end["additional_experiments"] is False, "stop condition")
    require(all((RAW / p).read_text() == "dev 8\n" for p in ("halted", "watchdog")), "halt records")
    require(previous < int(begin) < int(finish) < end["monotonic_ns"] <= start + 3600*10**9, "allocation time")

    tests = json.loads(unpack("dev.inventory.json").replace("$", "/redacted/"), object_pairs_hook=unique)["tests"]
    failure = cohort(tests, ElementTree.fromstring(unpack("dev.xml")))
    summary = dict(milliseconds=summarize(observed), dev=failure, projected_seconds=cost_model(),
                   charged_ns=end["monotonic_ns"]-start, ctest_ns=int(finish)-int(begin))

    table = io.StringIO()
    writer = csv.DictWriter(table, fieldnames=sorted({k for r in observed for k in r}), lineterminator="\n")
    writer.writeheader()
    writer.writerows(observed)
    return {"summary.json": json.dumps(summary, indent=2) + "\n", "timings.csv": table.getvalue()}


if __name__ == "__main__":
    require(sys.argv[1:] in ([], ["--emit"]), "usage: verify.py [--emit]")
    for name, content in replay().items():
        if sys.argv[1:]:
            with (HERE / name).open("x") as stream:
                stream.write(content)
        else:
            require((HERE / name).read_bytes() == content.encode(), name)
    print("Reconciled 48 diagnostics, three concurrent timeouts, preserved stop and zero qualifying cohorts.")
