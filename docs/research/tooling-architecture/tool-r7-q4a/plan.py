"""Independent case specification. No Go output is read here."""
import gzip
import hashlib
import itertools
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BIND = dict(Anchor="anchor", Clock="ticks", Domain="shared", Epoch="first",
            History="history", Incarnation="boot", Lock="lock", Profile="two-domains", Version=1)
FACTS = dict(Access="ok", Bind=BIND, Clearance=True,
             Exclusions=["old-1", "old-2", "scratch-1", "scratch-2"],
             Historical="unconfirmed", Intent="", LostOwner=False,
             Originals=True, Receipt="", Restore=False, Veto=False)
PHASES = "before empty partial written syncing synced closing closed publishing visible directory durable checked".split()
BARRIERS = "P-file P-directory H-file H-directory C-file C-directory reopen".split()
CONTROLS = {1, 2, 3, 13, *range(16, 31)}


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha(obj):
    return hashlib.sha256(encode(obj)).hexdigest()


def request(n, op, task="A", **changes):
    child = op in ("borrow", "permit", "start")
    row = dict(At=n, Authorized=True, Budget=40-n if child else 80, Cancelled=False,
               Clock="ticks", Deadline=70 if child else 100, Grant=3,
               Op=op, Owner="owner-" + task, Plan="plan", Producer="test",
               Proof="isolated" if op == "release" else "",
               Purpose="compile" if child else "build",
               Root="root-a/child" if child else "root-" + task.lower(),
               Task=task, Tx="t" + str(n), Version=1)
    return row | changes


def step(op, reason, task="A", **changes):
    return op, reason, task, changes


def sequence(steps):
    return [request(i, op, task, **changes)
            for i, (op, _, task, changes) in enumerate(steps, 1)]


G0 = [step("register", "registered"), step("register", "registered", "B")]
G1 = G0 + [step("acquire", "granted")]
G2 = G1 + [step("stop", "closed")]
G3 = G2 + [step("release", "released")]
BORROW = G1 + [step("borrow", "borrowed")]
INTENT = BORROW + [step("permit", "permitted", Proof="t4")]
RUN = INTENT + [step("start", "dispatched", Proof="t5")]
CLOSE = [step("stop", "closed"), step("resolve", "resolved", Proof="t5/terminal/drained/absent"),
         step("return", "returned", Proof="t4"), step("release", "released")]
EMPTY = dict(Cut="", Fault="", Outcome="", Part="")


def case(control, name, steps, *, twin="clean", change="", cut=None, fail="",
         veto=False, settlement=True, observe=True, target=None, result=None,
         probe="busy", row=False, replay=True, follow=None, probe_at=12, probe_root="root-b"):
    prefix = f"C{control:02}-"
    tx = target or "t" + str(len(steps))
    trial = dict(Bind=BIND, Change=change, Control=control, Cut=cut or EMPTY,
                 External=FACTS, Failure=fail, Follow=[follow[0]] if follow else [], Genesis=sha(BIND), Id=prefix + name,
                 Observation=observe, Paper=row,
                 Probe=request(probe_at, "acquire", "B", Tx="probe", Root=probe_root, Budget=min(80,100-probe_at)),
                 Replay=replay, Requests=sequence(steps), Settlement=settlement, Target=tx,
                 Twin=prefix + twin, Version=1, Veto=veto)
    outcome = result or ("C", steps[-1][1])
    expected = dict(Class=outcome[0], Follow=[follow[1]] if follow else [], Id=trial["Id"], Input=sha(trial),
                    Probe=probe, Reason=outcome[1], Steps=[s[1] for s in steps])
    return trial, expected


def scenarios():
    yield case(1, "clean", G1)
    for first, second in (("A", "B"), ("B", "A")):
        win = G0 + [step("acquire", "granted", first)]
        name = "win-" + first
        answer = "busy" if first == "A" else "already-held"
        yield case(1, name, win, twin=name, probe=answer)
        for alias in (False, True):
            root = "alias-" + first.lower() if alias else "root-" + second.lower()
            yield case(1, name + ("-alias" if alias else "-race"), win + [
                step("acquire", "busy", second, Root=root),
                step("register", "task-limit", "C")], twin=name, probe=answer)
    queued = G1 + [step("wait", "queued", "B")]
    queue_hash = sha(sequence(queued)[-1])
    yield case(1, "withdraw", queued + [step("withdraw", "withdrawn", "B", Cancelled=True)])
    yield case(1, "duplicate", queued + [step("wait", "duplicate-request", "B")], probe="duplicate-request")
    yield case(1, "expiry", queued + [step("dequeue", "expired", "B", At=84, Budget=1, Proof=queue_hash)], probe="clock")
    available = queued + G3[3:]
    yield case(1,"expiry-without-owner",available+[step("acquire","granted",At=84,Budget=12)],probe_at=85)
    yield case(1,"expiry-held",queued,probe_at=84)
    yield case(1,"cancel-dequeue",queued+[step("dequeue","cancelled","B",Proof=queue_hash,Cancelled=True)])
    yield case(1, "precedence", available + [step("acquire", "fifo")], probe="duplicate-request")
    yield case(1, "dequeue", available + [step("dequeue", "granted", "B", Proof=queue_hash)], probe="already-held")
    yield case(1, "leave", G1 + [step("leave", "left")])
    yield case(1, "reuse-task", G1 + [step("leave","left"),step("register","reserved-task")])
    for name, reason, changes in [
        ("clock", "clock", dict(At=0)), ("domain", "clock", dict(Clock="other")),
        ("deadline", "budget", dict(Deadline=3)), ("overrun", "budget", dict(Budget=98)),
        ("denied", "identity", dict(Authorized=False)), ("cancel", "cancelled", dict(Cancelled=True)),
        ("root", "root-or-purpose", dict(Root="unknown"))]:
        yield case(1, name, G0 + [step("acquire", reason, **changes)], probe="granted")

    yield case(2, "clean", G1)
    yield case(2, "later", G1 + [step("acquire", "busy", "B")], target="t3", result=("C", "granted"))
    yield case(2, "lost", G1, cut=dict(EMPTY, Part="ack", Cut="lost"))
    yield case(2, "disconnected", G1, change="disconnect", result=("U","owner-lost"), probe="owner-lost")
    yield case(2,"reissue",G1,follow=(sequence(G1)[-1],"duplicate-transaction"))
    yield case(2,"use-unanswered",G1,cut=dict(EMPTY,Part="ack",Cut="lost"),
               follow=(request(4,"borrow"),"no-delivery"))
    yield case(2, "hold", G1, veto=True, probe="external-hold")
    yield case(3, "clean", RUN + CLOSE, probe="granted")
    yield case(3, "foreign", BORROW + [step("release", "foreign-owner", "B")])
    yield case(3, "stale", BORROW + [step("return", "stale-grant", Grant=2, Proof="t4")])
    yield case(3, "widen", G1 + [step("borrow", "scope", Root="root-b/child")])
    yield case(3, "cancel-construction", INTENT + [
        step("stop", "closed"), step("start", "stopped", Proof="t5"),
        step("permit", "stopped", Proof="t4"), step("resolve", "resolved", Proof="t5/non-start"),
        step("return", "returned", Proof="t4"), step("release", "released")], probe="granted")
    yield case(3, "stop-first", BORROW + [step("stop","closed"),step("permit","stopped",Proof="t4"),
               step("return","returned",Proof="t4"),step("release","released")],probe="granted")
    yield case(3, "missing-borrow", G1 + [step("permit","no-borrow")])
    yield case(3, "foreign-producer", G1 + [step("borrow","grant-binding",Producer="sibling")])
    yield case(3, "overrun", BORROW + [step("permit","borrow-budget",Proof="t4",Budget=36)])
    short = BORROW + [step("permit","permitted",Proof="t4",Budget=3)]
    yield case(3,"short",short+[step("start","dispatched",Proof="t5",Budget=2)]+CLOSE,probe="granted",twin="short")
    yield case(3,"late",short+[step("start","permit-budget",Proof="t5",At=8,Budget=1)],twin="short")
    yield case(3,"extend",short+[step("start","permit-budget",Proof="t5",Budget=3)],twin="short")
    yield case(3,"borrow-lost",BORROW,cut=dict(EMPTY,Part="ack",Cut="lost"),
               follow=(request(5,"permit",Proof="t4"),"borrow-undelivered"))
    yield case(3,"permit-lost",INTENT,cut=dict(EMPTY,Part="ack",Cut="lost"),
               follow=(request(6,"start",Proof="t5"),"permit-undelivered"))
    yield case(3, "outstanding", RUN + [step("return", "intent-open")])
    yield case(3, "false-nonstart", RUN + [step("resolve", "unsettled", Proof="t5/non-start")])
    yield case(13, "clean", RUN + CLOSE, probe="granted")
    yield case(13, "assertion", RUN + CLOSE, observe=False, probe="granted")
    yield case(13, "unsettled", RUN + [step("stop", "closed"), step("release", "unsettled")])
    for c, steps in [(16,G0),(17,G1),(18,G1),(19,G0),(20,G1),(21,G3),(22,G1),
                     (23,G1),(24,G3),(25,G3),(26,G0),(27,G0),(28,G0),(29,G3),(30,G0)]:
        yield case(c, "clean", steps, probe="busy" if steps == G1 else "granted")
    yield case(16, "hold", G0, veto=True, probe="external-hold")
    for root in ("old-1","old-2","alias-old-1","alias-old-2","scratch-1","scratch-2"):
        yield case(16, root, G0, probe_root=root, probe="excluded-root")

    for c, steps, change, reason in [
        (2,G1,"torn","history-record"), (2,G1,"lost-owner","owner-lost"), (2,G1,"replace-history","binding"),
        (16,G0,"rewrite","historical-settlement"), (16,G0,"clear","exclusions"),
        (16,G0,"missing-clearance","clearance"), (16,G0,"missing-original","missing-original"),
        (17,G1,"history-g0","anchor-ahead"), (18,G1,"receipt","missing-decision"),
        (19,G0,"missing","anchor-missing"), (19,G0,"unreadable","anchor-unreadable"),
        (19,G0,"replace-anchor","binding"), (20,G1,"anchor-g0","history-ahead"),
        (21,G3,"history-g1","anchor-ahead"), (22,G1,"fork","anchor-link"),
        (26,G0,"empty-history","empty-store"), (26,G0,"empty-anchor","empty-store"),
        (26,G0,"replace-history","binding"), (26,G0,"replace-anchor","binding"),
        (26,G0,"seed-history","genesis"), (26,G0,"seed-anchor","genesis"),
        (27,G0,"boot","incarnation"), (28,G1,"restore","known-restore"), (28,G1,"receipt","missing-decision")]:
        yield case(c, change, steps, change=change, result=("U",reason),probe=reason)
    yield case(25,"closing",G3,change="closing",result=("N","untouched"))
    yield case(28,"invisible",G1,change="invisible",result=("N","untouched"),probe="granted")
    for change, reason in [("restore","known-restore"),("intent","surviving-intent"),("invisible","untouched")]:
        yield case(30,change,G1,change=change,cut=dict(EMPTY,Part="P",Cut="checked",Outcome="new"),
                   result=("N" if reason=="untouched" else "U",reason),
                   probe="granted" if reason=="untouched" else reason)
    yield case(24,"no-proof",G2+[step("release","unsettled",Proof="")])
    yield case(24,"unavailable-witness",G3,cut=dict(EMPTY,Part="witness",Cut="missing"),result=("N","untouched"))
    yield case(24,"two-releases",G3+[step("acquire","granted","B"),step("stop","closed","B",Grant=6),
               step("release","released","B",Grant=6)],probe="granted")
    yield case(24,"missing-close",G3,settlement=False,result=("U","close-witness"),probe="close-witness")
    yield case(24,"revive",G3,cut=dict(EMPTY,Part="ack",Cut="lost"),probe="granted",
               follow=(request(6,"borrow"),"no-delivery"))
    yield case(29,"gap-fault",G3,fail="gap-fault",cut=dict(EMPTY,Part="C",Cut="visible",Outcome="warm"),
               result=("U","P-create"),probe="P-create")
    for fault in ["",*BARRIERS,"replay","gap"]:
        reason = {"":"released","replay":"replay-unavailable","gap":"stale-snapshot"}.get(fault,"barrier-"+fault)
        yield case(29,"visible-"+(fault or "ok"),G3,fail=fault,
                   cut=dict(EMPTY,Part="C",Cut="visible",Outcome="warm"),
                   result=("U" if fault else "C",reason),probe=reason if fault else "granted")

    # Second review. External facts that change after a verified release
    # must not alter its close witness, and only the derived witness counts.
    yield case(2,"released-owner-lost",G3,change="lost-owner",result=("U","owner-lost"),probe="owner-lost")
    yield case(18,"receipt-present",G3,change="late-receipt",probe="granted")
    yield case(24,"stale-witness",G3,change="stale-witness",result=("U","close-witness"),probe="close-witness")
    # Both implementations refuse inconsistent delivery receipts.
    yield case(2,"duplicate-receipt",G1,change="duplicate-receipt",
               result=("U","foreign-or-repeated-receipt"),probe="foreign-or-repeated-receipt")
    yield case(2,"forged-issuance",G1,change="forged-issuance",result=("U","issuance"),probe="issuance")
    # A malformed request is refused locally and never journaled.
    yield case(1,"empty-tx",G0+[step("acquire","invalid-request",Tx="")],result=("N","untouched"),probe="granted")


def observations():
    for n, phase in enumerate(PHASES):
        if n <= 10:
            yield phase,"prior"
        if 1 <= n <= 10:
            yield phase,"debris"
        if n >= 8:
            yield phase,"new"


def matrix():
    for c, part, (phase, outcome), flags in itertools.product(
            (23,24), "PHC", observations(), itertools.product((False,True),repeat=4)):
        proof, replay, veto, settlement = flags
        untaken = part=="P" and outcome=="prior"
        committed = part=="C" and outcome=="new"
        failure = "P-file" if not proof else ""
        if outcome=="debris":
            result="U","debris"
        elif not (untaken or committed):
            result="U","pending"
        elif not proof:
            result="U","barrier-P-file"
        elif not replay:
            result="U","replay-unavailable"
        elif committed and c==24 and not settlement:
            result="U","close-witness"
        elif untaken:
            result="N","untouched"
        else:
            result="C","granted" if c==23 else "released"
        eligible = (untaken and c==23) or (committed and c==24)
        probe = result[1] if result[0]=="U" else "external-hold" if veto else "granted" if eligible else "busy"
        label = "-".join((part,phase,outcome,"".join(str(int(x)) for x in flags)))
        yield case(c,label,G1 if c==23 else G3,cut=dict(EMPTY,Part=part,Cut=phase,Outcome=outcome),
                   fail=failure,replay=replay,veto=veto,settlement=settlement,result=result,probe=probe,row=True)


def faults():
    for c, steps in [(23,G1),(24,G3)]:
        for part in "PHC":
            for fault, phase, outcome in [("create","before","prior"),("write","partial","debris"),
                    ("sync","syncing","debris"),("close","closing","debris"),
                    ("publish-old","publishing","debris"),("publish-new","publishing","new"),
                    ("directory","directory","new"),("check","checked","new")]:
                yield case(c, part+"-io-"+fault,steps,fail="",
                           cut=dict(Part=part,Cut=phase,Outcome=outcome,Fault=fault),
                           result=("U",part+"-"+fault),probe=part+"-"+fault)
        for part, phase in [("read","failed"),("read","interrupted"),("ack","before"),
                            ("ack","during"),("ack","after"),("ack","lost")]:
            yield case(c,part+"-"+phase,steps,cut=dict(EMPTY,Part=part,Cut=phase),
                       probe="busy" if c==23 else "granted")
        # A stray staging name that is visible only after publication.
        yield case(c,"read-foreign",steps,cut=dict(EMPTY,Part="read",Cut="foreign"),
                   result=("U","debris"),probe="debris")


def corrections():
    # F1. Fork intact histories. The mutation changes only receipt evidence
    # except where a release also needs a fresh, consistent witness and links.
    stopped = BORROW + [step("stop", "closed"), step("permit", "stopped", Proof="t4")]
    late = INTENT + [step("start", "intent-binding", Proof="other")]
    second = G3 + [step("acquire", "granted", "B"),
                   step("borrow", "borrowed", "B", Grant=6, Root="root-b/child")]
    for name, steps, mutations in [
        ("borrow", BORROW, [("omit-t3", "no-delivery"), ("lost-t3", "no-delivery"),
                            ("misissued-t3", "issuance"), ("repeat-t3", "foreign-or-repeated-receipt")]),
        ("permit", INTENT, [("omit-t4", "borrow-undelivered"), ("lost-t4", "borrow-undelivered")]),
        ("start", RUN, [("omit-t5", "permit-undelivered"), ("lost-t5", "permit-undelivered")]),
        ("denied-borrow", G1 + [step("borrow", "scope", Root="other")], [("omit-t3", "no-delivery")]),
        ("denied-permit", stopped, [("omit-t4", "borrow-undelivered")]),
        ("denied-start", late, [("omit-t5", "permit-undelivered")]),
        ("denied-release", G1 + [step("release", "unsettled")], [("omit-t3", "no-delivery")]),
        ("release", G3, [("unanswered-release", "no-delivery")]),
        ("second", second, [("omit-t6", "no-delivery")]),
    ]:
        twin = "history-" + name
        probe = "granted" if steps == G3 else "already-held" if steps == second else "busy"
        yield case(3, twin, steps, twin=twin, probe=probe)
        for change, refusal in mutations:
            yield case(3, twin+"-"+change, steps, twin=twin, change=change,
                       result=("U", refusal), probe=refusal)

    for name, steps, change in [
        ("held", G1, "omit-t3"), ("stop", G2, "omit-t3"),
        ("return", BORROW + [step("return", "returned", Proof="t4")], "omit-t4"),
        ("resolve", INTENT + [step("resolve", "resolved", Proof="t5/non-start")], "omit-t5"),
        ("registration", RUN, "omit-t1"),
    ]:
        twin = "independent-" + name
        yield case(3, twin, steps, twin=twin)
        yield case(3, twin+"-"+change, steps, twin=twin, change=change)

    # F2. A local refusal has no transaction of its own in either store.
    for op in ("borrow", "permit", "start", "release"):
        yield case(2, "local-"+op, G0 + [step(op, "no-delivery")],
                   result=("N", "untouched"), probe="granted")
    yield case(2, "local-duplicate", G0 + [step("borrow", "duplicate-transaction", Tx="t1")],
               target="t1", result=("C", "registered"), probe="granted")
    yield case(2, "local-reuse", G3 + [step("borrow", "no-delivery")],
               result=("N", "untouched"), probe="granted")
    yield case(2, "lost-release-request", G1, cut=dict(EMPTY, Part="ack", Cut="lost"),
               follow=(request(4, "release"), "no-delivery"))
    yield case(3, "start-after-lost-borrow", BORROW, cut=dict(EMPTY, Part="ack", Cut="lost"),
               follow=(request(5, "start"), "borrow-undelivered"))
    yield case(3, "absent-intent", BORROW + [step("start", "intent-binding")])

    # F3. The wait at 4 buys time through 84. A continuation cannot resize it.
    queued = G1 + [step("wait", "queued", "B")]
    proof = sha(sequence(queued)[-1])
    available = queued + G3[3:]
    for name, fields in [
        ("zero", dict(Budget=0)), ("expired", dict(Deadline=6)),
        ("short", dict(Budget=1, Deadline=8)), ("large", dict(Budget=2**63-1)),
        ("late", dict(At=83, Budget=80, Deadline=100)),
    ]:
        grant = available + [step("dequeue", "granted", "B", Proof=proof, **fields)]
        for end, reason in [(84, "borrowed"), (85, "budget")]:
            child = step("borrow", reason, "B", Grant=7, Root="root-b/child",
                         At=83, Deadline=end, Budget=end-83)
            yield case(1, f"continue-{name}-{end}", grant + [child],
                       twin="dequeue", probe="already-held", probe_at=84)
    for name, fields, reason in [
        ("expiry", dict(At=84, Deadline=200, Budget=100), "expired"),
        ("plan", dict(Plan="changed"), "queue-binding"),
        ("authorization", dict(Authorized=False), "identity"),
        ("proof", dict(Proof="other"), "queue-binding"),
    ]:
        continuation = step("dequeue", reason, "B", **(dict(Proof=proof) | fields))
        expired = reason == "expired"
        yield case(1, "continue-"+name, available + [continuation], twin="dequeue",
                   probe="granted" if expired else "duplicate-request", probe_at=85 if expired else 12)


def inventory():
    yield from scenarios()
    yield from matrix()
    yield from faults()
    yield from corrections()


def freeze():
    ids, twins, controls = set(), set(), set()
    count = 0
    with gzip.GzipFile(HERE/"inputs.gz","wb",mtime=0) as inputs, gzip.GzipFile(HERE/"expected.gz","wb",mtime=0) as outputs:
        for trial, expected in inventory():
            if trial["Id"] in ids:
                raise ValueError("duplicate case")
            ids.add(trial["Id"])
            twins.add(trial["Twin"])
            controls.add(trial["Control"])
            count += trial["Paper"]
            inputs.write(encode(trial)+b"\n")
            outputs.write(encode(expected)+b"\n")
    if twins-ids or controls!=CONTROLS or count!=2496:
        raise ValueError("inventory incomplete")
    print(len(ids),count,len(ids)-count)


if __name__=="__main__" and sys.argv[1:]==["freeze"]:
    freeze()
