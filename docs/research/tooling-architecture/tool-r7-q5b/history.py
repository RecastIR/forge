"""Check retained, failed history without rerunning any historical command."""
from collections import Counter
import csv
from decimal import Decimal
import gzip
from io import BytesIO
import json
import re
from xml.etree import ElementTree

from wire import BASE, CASES, LIMITS as L, MIB, SECOND, SOURCES, blob, encode, git, lines, load, need, parse, sha

BASELINE = "docs/research/application-workloads/a2-rec2"
PRIOR = str(BASE/"tool-r7-q3b-v0")+"/"
EXPECTED = CASES["history"]


def unpack(raw, cap=8*MIB):
    with gzip.GzipFile(fileobj=BytesIO(raw)) as stream:
        result = stream.read(cap+1)
    need(len(result)<=cap,"history bound")
    return result


def original(path):
    return blob("history",BASELINE+"b1c/"+path)


def command_table(label, profile, short):
    raw = blob("parent", BASELINE+"b1/follow-up/"+label+".jsonl.gz")
    need(sha(raw) == profile["trace_sha256"], "trace")
    details = []
    for line in unpack(raw).splitlines():
        r = json.loads(line,parse_float=Decimal)
        if r["script"] == "test_executable.py" and r["kind"] == "command":
            us = r["seconds"]*1_000_000
            need(0 <= us == int(us) < 2**53, "microseconds")
            details.append([r["name"],r["exit"],r["subtest"],r.get("input_hash"),r.get("base"),int(us)])
    spans = []
    offset = 0
    for expected, delivered in zip(profile["methods"].values(),short["methods"],strict=True):
        group = details[offset:offset+len(expected["commands"])]
        offset += len(group)
        need(group == expected["commands"] and delivered == [
             {"name":c,"code":code,"us":us} for c,code,*_,us in group], "method grouping")
        # Partition at each consumption. Search backwards only as far as
        # the previous use, so intervening observations belong to one use.
        prior = 0
        for index,(name,*_,us) in enumerate(group):
            if name not in {"guest program","translated","baseline.native","baseline.o2.native"} and \
                    not name.startswith("dynamic-tls-"):
                continue
            parts = group[prior:index]
            prior = index+1
            for pos in reversed(range(len(parts))):
                cmd, code, *_, duration = parts[pos]
                if cmd in {"forge lift","executable_contract","xcrun"} and code == 0:
                    spans.append([duration,sum(x[-1] for x in parts[pos+1:]),us])
                    break
    need(len(details) == offset == (853 if label == "console" else 777), "commands")
    times = [sum(t) for t in zip(*spans,strict=True)]
    need([len(spans),times[2]] == profile["by_preceding_command_us"]["first"][:2], "proxy")
    return times,sorted(x[-1] for x in spans)


def stopped(console):
    tests = ElementTree.fromstring(unpack(original("evidence/dev.xml.gz"))).findall("testcase")
    need([t.get("name") for t in tests] == ["fixtures","native_console","guest_stack","guest_image"],
         "stopped selection")
    ms = []
    for t in tests[1:]:
        need(t.find("failure").get("message") == "Timeout", "cohort watchdog")
        ms.append(1000*Decimal(t.get("time")))
    log = unpack(original("evidence/dev.ctest.log.gz"))
    need(log.index(b"Start 82: guest_image") < log.index(b"***Timeout") and
         ms == EXPECTED["timeouts_ms"],"timeout log")
    text = tests[1].findtext("system-out")
    methods = re.findall(r"(?m)^test_\w+ \(__main__\.(Console\.test_\w+)\) \.\.\. ",text)
    need(len(methods) == text.count("ok\n") == 25 and methods == list(console["methods"])[:25]
         and len(console["methods"]) == 53, "partial console")
    end,start = map(lambda x: parse(original("evidence/"+x+".json")),("end","start"))
    need(end["ctest_exit"] == EXPECTED["ctest"] and end["descendants"] == "unconfirmed"
         and end["owner"] == "preserved" and not end["additional_experiments"]
         and end["monotonic_ns"]-start["start"] == 540421587625, "settlement")
    return dict(timeouts_ms=[int(n) for n in ms],completed=25,methods=53,ctest=end["ctest_exit"],
                settlement="UNCONFIRMED",semantic="failed",completeness="incomplete")


def preparation(short):
    steps = parse(blob("preparation",PRIOR+"preparation.json"))
    need(short == [[r["id"],r["parent"] or ""] for r in steps],"preparation roles")
    nested = [r["id"] for r in steps if r["parent"] == "prepare"]
    need(nested == ["build-revision","build-tree","build-source-state","tool-go","build-runner"],
         "nested preparation")
    code = blob("preparation","tools/compilation-units/provenance.go").decode()
    seconds = 60*int(re.search(r"c\.timeout = (\d+) \* time.Minute",code)[1])
    retirement_ms = int(re.search(r'retirement_budget_ms"\] != "(\d+)"',code)[1])
    need(seconds == 120 and retirement_ms == 1000, "retirement")
    allocation = parse(blob("preparation",PRIOR+"allocation.json"))["limits"]
    # This additional file is read from the same pinned, verified Git tree.
    oracle = parse(git("show",SOURCES["roles"]["preparation"]["commit"]+":"+PRIOR+"oracle.json"))
    phases = oracle["phases"]
    need(phases == {("prepare" if k=="preparation" else k.lower()):v for k,v in L["darwin_phase_s"].items()}
         and sum(phases.values()) == allocation["wall_seconds"] == 2700 and
         sum(phases.values())-phases["custody"] == allocation["stop_seconds"] == 2400,"phase binding")
    def table(name):
        text = blob("preparation",PRIOR+name+".tsv").decode().splitlines()
        return csv.DictReader([s for s in text if not s.startswith("#")],delimiter="\t")
    durations = {r["key"]:int(r["outer_s"]) for r in table("expect")}
    charge, count = Counter(), Counter()
    for r in table("cases"):
        actions = r["invocations"].split()
        if r["companion"] != "-":
            actions.append(r["companion"])
        for k in actions:
            charge[r["phase"]] += durations[k]
            count[r["phase"]] += 1
    need(charge == {"shared":396,"build":322,"ctest":420} and count.total()==87,"no donor credit")
    need(b"Refuse the transfer" in blob("darwin",PRIOR[:-1]+"b/README.md"), "Darwin decision")
    duration = sum(seconds+retirement_ms//1000 for _ in nested)
    excess = duration-phases["prepare"]
    need([duration,phases["prepare"],excess] == EXPECTED["preparation_s"], "Darwin refusal")
    totals = [duration,-excess,allocation["stop_seconds"]+excess,allocation["wall_seconds"]+excess]
    return totals,dict(phase_s=phases,charged_s=dict(charge),children=nested,seconds=seconds,
                        retirement_ms=retirement_ms, lower_bounds_s=totals, overhead=None, refused="prepare")


def verify_history(output):
    raw = load(output/"history.json")
    inv = json.loads(unpack(original("inventory.json.gz")),parse_float=Decimal)["profiles"]
    result = dict(stopped=stopped(inv["console"]))
    with gzip.open(output/"history.gz") as observed:
        entries = lines(observed)
        for key,label,target in (("dev","console","dev_console"),("sanitize","corrected","sanitize_executable")):
            p = inv[label]
            delivered = raw["profiles"][label]
            times, dispersion = command_table(label,p,delivered)
            elapsed = delivered["ms"]*1_000_000
            hard,goal = [n*SECOND for n in L["watchdog_target_seconds"][target]]
            need(elapsed == p["seconds"]*SECOND and [elapsed,hard-elapsed,elapsed-goal] ==
                 [v*1_000_000 for v in EXPECTED[key]], "history margins")
            occupied = sum(times)*1000
            row = dict(elapsed=elapsed, hard=hard-elapsed, target=goal-elapsed,count=len(dispersion),
                       parts_us=times,protected=occupied,proxy_slack=hard-1000*times[-1],
                       protected_slack=hard-occupied)
            if key == "dev":
                row["two_companions"] = hard-(occupied+2*5*SECOND)
            need(next(entries) == encode(row)+b"\n","history replay "+key)
            row.update(proxy_target=goal-times[-1]*1000, protected_target=goal-occupied,
                       proxy_observed_us={str(q):dispersion[(len(dispersion)*q+99)//100-1] for q in (50,95,100)})
            result[key] = row
        totals,result["darwin"] = preparation(raw["steps"])
        need(next(entries) == encode(totals)+b"\n" and next(entries,None) is None,"phase accounting")
    return result
