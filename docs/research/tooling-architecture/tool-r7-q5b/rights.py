"""Read the original Q4a authority journals after their own retained verification."""
import gzip

from wire import CASES, LIMITS, Q4, SECOND, blob, lines, need, parse, sha

DISPATCH = LIMITS["synthetic"]["dispatch"]
AUTH = DISPATCH["authority"]


def journals():
    result = {}
    names = {AUTH["source"], AUTH["nonstart"]} | {
        row[1]["authority"] for row in CASES["cases"] if "authority" in row[1]}
    with gzip.open(Q4/"evidence/traces.gz") as stream:
        for raw in lines(stream):
            trace = parse(raw)
            name = trace["Id"]
            if name in names:
                need(name not in result, "duplicate Q4a trace")
                result[name] = (trace,sha(raw[:-1]))
    need(result.keys() == names, "Q4a membership")
    reference = result[AUTH["source"]][0]["Attempts"][:5]
    for name in (AUTH["nonstart"], "C13-unsettled"):
        need(result[name][0]["Attempts"][:5] == reference, "different grant or intent")
    return result


def prefix(book, case):
    name = case["authority"]
    trace, digest = book[name]
    chain = []
    for i, action in enumerate(trace["Attempts"], 1):
        q = action["Request"]
        need(q["Tx"] == f"t{i}" and action["Read"] == "verified" and action["Ack"] == "sent", "tx")
        chain.append([q["Tx"], action["Reason"], action["Delivered"], action["Issued"]])
    ext = trace["End"]["External"]
    need(ext["Bind"] == trace["End"]["Enrollment"] and ext["Access"] == "ok" and
         ext["Exclusions"] == ["old-1","old-2","scratch-1","scratch-2"] and ext["Originals"]
         and not ext["Veto"] and ext["Historical"] == "unconfirmed", "excluded roots")
    facts = [name,digest,chain,ext["Exclusions"]]
    limits = []
    for i, tx in enumerate(AUTH["transactions"]):
        a = trace["Attempts"][i+2]
        r = a["Request"]
        if a["Reason"] == "closed":
            need(r["Op"] == "stop" and r["Grant"] == AUTH["generation"], "shared stop")
            return facts, None, "stopped"
        op, reason, lost = [("acquire","granted","no-delivery"),
                            ("borrow","borrowed","borrow-undelivered"),
                            ("permit","permitted","permit-undelivered")][i]
        need((r["Owner"],r["Task"],r["Plan"],r["Producer"]) == ("owner-A","A","plan","test")
             and r["Grant"] == AUTH["generation"] and r["Op"] == op and r["Tx"] == tx and
             r["Root"] == ("root-a/child" if i else "root-a") and
             r["Purpose"] == ("compile" if i else "build") and r["Clock"] == AUTH["clock"]
             and r["Proof"] == ("t4" if i==2 else "") and r["At"] == i+3 and
             r["Authorized"] and not r["Cancelled"], "owner or proof")
        if not a["Delivered"]:
            return facts, None, lost
        if i == 0 and (not a["Issued"] or r["Grant"] != case["generation"]):
            return facts, None, "stale-grant"
        expiry = r["At"]+r["Budget"]
        if expiry > min([r["Deadline"],*limits]):
            need(i == 2 and a["Reason"] == "borrow-budget" and expiry > limits[1], "borrow budget")
            return facts, None, "borrow-budget"
        need(a["Reason"] == reason and r["Budget"] > 0, "current rights")
        limits.append(expiry)
    ticks = min(limits) - r["At"]
    need(ticks > 0 and AUTH["lower_ns_per_remaining_tick"] == 2*SECOND, "bridge")
    return facts, ticks*AUTH["lower_ns_per_remaining_tick"], ""


def disposition(book, name, launched):
    if not launched and name == AUTH["source"]:
        name = AUTH["nonstart"]
    trace, commitment = book[name]
    actions = trace["Attempts"]
    if launched:
        start, stop = actions[5:7]
        q, p = start["Request"], actions[4]["Request"]
        need(start["Delivered"] and start["Reason"] == "dispatched" and
             q["Proof"] == p["Tx"] and q["Op"] == "start" and
             all(q[k] == p[k] for k in ("Grant","Clock","Owner","Root","Purpose","Plan","Task"))
             and p["At"] < q["At"] < q["At"]+q["Budget"] <= p["At"]+p["Budget"] and
             stop["Reason"] == "closed" and stop["Delivered"], "start/stop")
    last = actions[-1]
    if last["Reason"] != "released":
        need(not trace["End"]["Close"] and (not launched or last["Reason"] == "unsettled"),
             "unconfirmed intent")
        return "held", commitment
    returned = actions[-2]
    need(last["Delivered"] and last["Witness"] and trace["End"]["Close"] == [last["Witness"]]
         and returned["Delivered"] and returned["Reason"] == "returned"
         and returned["Request"]["Proof"] == "t4", "return and release")
    if name == AUTH["nonstart"] or launched:
        resolved = actions[-3]
        suffix = "terminal/drained/absent" if launched else "non-start"
        need(resolved["Reason"] == "resolved" and resolved["Request"]["Proof"] == "t5/"+suffix
             and resolved["Delivered"], "settlement proof")
    return "confirmed", commitment


def focal(rows):
    ids = [DISPATCH[k] for k in ("focal","use","companion","cheap","shared")]
    build, use, other, cheap, shared = (rows[x] for x in ids)
    driver = rows[build.lane+"#0"]
    source = blob("parent","tests/integration/test_executable.py").decode().splitlines()
    need(source[3544].strip() == "self.compile(pe)" and source[3545].strip() == "child = self.program()"
         and "timeout=30" in source[82] and "timeout=10" in source[242], "caller")
    need(build.kind == "build" and use.kind == "program" and use.source == build.rid and
         [build.seconds,use.seconds,cheap.seconds,other.seconds,driver.seconds] == [30,10,10,180,180]
         and all(r.launched for r in (build,use,driver,other,cheap)) and shared.kind == "shared"
         and shared.rid in driver.after and shared.rid in other.after, "focal binding")
    for n in range(1580,1585):
        row = rows[f"{build.lane}#{n}"]
        need(row.after == [f"{build.lane}#{n-1}"], row.rid)
    return {r.rid:[r.plan_hash,r.execution_hash,r.seconds,r.cleanup]
            for r in (build,use,driver,other,cheap,shared)}
