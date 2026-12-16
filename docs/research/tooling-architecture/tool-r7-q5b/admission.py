"""Derive dispatch receipts from immutable events, source windows and Q4a facts."""
import gzip

from rights import AUTH, DISPATCH as D, disposition, focal, journals, prefix
from wire import CASES, LIMITS, SECOND, encode, lines, need, parse, sha

MAX = (1 << 63)-1
BUILD, USE, OTHER, CHEAP = (D[k] for k in ("focal","use","companion","cheap"))
SUITE = BUILD.split("#")[0]
PUBLICATION = SUITE+"#1584"
B, OBS = D["bounds_ns"], D["observations_ns"]


def checked(n):
    if not 0 <= n <= MAX:
        raise OverflowError(n)
    return n


def accounts(rows, event, stage, at, epochs, build_window, denial):
    """Expand by owner from the outermost obligation, then project the suffix."""
    use = stage == "use"
    window = rows[USE].seconds*SECOND if use else build_window
    costs = {
        "allocation":{"custody": B["custody"]+event["custody_extra_ns"]},
        "job":dict(driver_cleanup=rows[SUITE+"#0"].cleanup, required_job_suffix=B["required_job_suffix"],
                   transfer=B["transfer"], readback=B["readback"],
                   finalization=B["finalization"]+event["final_extra_ns"]),
        "suite":{k:B[k] for k in ("assertions","teardown","publication")},
        "permit":{} if use else {"first_use":rows[USE].seconds*SECOND},
    }
    for key, rid in (("use", USE),) if use else (("use", USE), ("build", BUILD)):
        costs["permit"][key+".drain"] = B["drain"]
        costs["permit"][key+".settlement"] = rows[rid].cleanup-B["drain"]
    unknown = event["missing"]
    reserves, details, failures = {}, [], []
    for name in reversed(costs):
        start, deadline = epochs[name]
        for item, bound in costs[name].items():
            need(item not in reserves, "overlapping charge")
            reserves[item] = None if item.split(".")[-1] == unknown else checked(bound)
        if name=="permit" and denial:
            failures.append([name,denial,0])
            slack = None
        elif None in reserves.values():
            failures.append([name,"unknown",0])
            slack = None
        else:
            total = sum(reserves.values())
            checked(at+window+total)
            slack = deadline-at-window-total
            if slack < 0:
                failures.append([name,"insufficient",-slack])
        details.append([name,start,deadline,window,reserves.copy(),slack])
    return details, failures


class Halt(Exception):
    pass


def reconstruct(rows, book, event, *, altered=None):
    """No producer state. 'altered' separately proves the adverse copy is coherent."""
    build_window = rows[BUILD].seconds*SECOND
    original_suite = rows[SUITE+"#0"].seconds*SECOND
    reset = D["after_start_ns"]["handoff"] if altered=="handoff" else 0
    if altered == "shorten":
        build_window -= 2_000_000
    rights, remaining, denied = prefix(book,event)
    timeline, checks, launches, queue, pending = [], [], [], [], {}
    observed_assertion = False
    released = False
    at = launcher = 0

    def stop(stage, reason, name, rid=BUILD, deficit=0):
        raise Halt(stage,reason,name,rid,deficit)

    def span(label, duration):
        nonlocal at
        finish = checked(at+checked(duration))
        timeline.append([label,at,finish])
        at = finish

    def log(rid, state):
        queue.append([at,rid,state])

    def request(rid):
        lane = rows[rid].lane
        if lane in pending:
            log(rid,"duplicate")
            stop("enqueue","one-pending","permit",rid)
        pending[lane] = (at,len(queue),rid)
        log(rid,"enqueue")

    def validate(stage, elapsed):
        if elapsed < 0:
            stop(stage,"reversed","suite")
        if stage != "enqueue":
            span({"grant":"wait","start":"construction","use":"use_delay"}[stage],elapsed)
        rid = USE if stage == "use" else BUILD
        balances, failures = accounts(rows,event,stage,at,epochs,build_window,denied)
        checks.append([stage,rid,at,balances,failures])
        if failures:
            # A missing child settlement affects the permit as well, but is
            # reported at its original owning suite.
            owner = "suite" if event["missing"] == "settlement" else failures[0][0]
            _, reason, deficit = next(f for f in failures if f[0] == owner)
            stop(stage,reason,owner,rid,deficit)

    def child(rid, duration, window, confirmed):
        cutoff = checked(at+window)
        cleanup_by = checked(at+min(duration,window)+rows[rid].cleanup)
        launches.append([rid,at,cutoff,cleanup_by])
        span(rid,duration)
        observed = at
        span(rid+".drain",OBS["drain"])
        if not confirmed:
            timeline.append([rid+".settlement",at,None])
            stop("settlement","unconfirmed","permit",rid)
        span(rid+".settlement",OBS["settlement"])
        need(at < cleanup_by, "late retirement")
        if observed >= cutoff:
            stop("primary","watchdog","command",rid,observed-cutoff)

    try:
        before = D["prelude_ns"]
        for label in ("job_offset","preparation","build","fixtures","external_queue","gap"):
            span(D["shared"] if label == "fixtures" else label,before[label])
        span("prework",event["prework_ns"])
        launcher = at
        for label in ("message","handoff","enqueue"):
            span(label,checked(launcher+D["after_start_ns"][label])-at)
        if event["clock"] != AUTH["domain"]:
            stop("enqueue","clock","suite")
        job = before["job_offset"]
        cap = LIMITS["job_seconds"][rows[BUILD].job]
        epochs = dict(allocation=(0,LIMITS["synthetic"]["allocation_s"]*SECOND),
                      job=(job,checked(job+cap*SECOND)),
                      suite=(launcher+reset,checked(launcher+reset+original_suite)),
                      permit=(at,None if denied else checked(at+remaining)))
        validate("enqueue",0)
        request(BUILD)
        action = event["action"]
        if action == "duplicate":
            request(USE)
        candidate = BUILD
        if action == "bypass":
            need(rows[CHEAP].seconds < rows[BUILD].seconds,"cheaper")
            request(CHEAP)
            candidate = CHEAP
        validate("grant",event["queue_ns"])
        if min(pending.values())[2] != candidate:
            log(candidate,"bypass")
            stop("grant","fifo","permit",candidate)
        if action == "cancel":
            stop("grant","cancelled","permit")
        log(candidate,"grant")
        validate("start",event["post_ns"])
        if action == "stop":
            stop("start","cancelled","permit")
        pending.pop(SUITE)
        log(BUILD,"start")
        child(BUILD,event["primary_ns"],build_window,True)
        validate("use",event["use_delay_ns"])
        observation = rows[USE]
        observed_assertion = (observation.streams["stdout"] == 448 and
                              observation.content["stderr"] == sha(b"unsupported guest memory query"))
        need(observed_assertion, "first-use predicate")
        confirmed = disposition(book,event["authority"],True)[0] == "confirmed"
        if not confirmed:
            request(CHEAP)
        child(USE,OBS["first_use"],rows[USE].seconds*SECOND,confirmed)
        log(BUILD,"released")
        released = True
        span("assertions",OBS["assertions"])
        span("teardown",OBS["teardown"])
        span("publication",event["publication_ns"])
        published = at-epochs["suite"][0]
        span("driver_cleanup",OBS["driver_cleanup"])
        need(at < epochs["suite"][1]+rows[SUITE+"#0"].cleanup, "driver cleanup")
        if published >= original_suite:
            stop("publication","watchdog","suite",PUBLICATION,published-original_suite)
        focal_close, at = at, launcher
        span(OTHER,event["companion_ns"])
        span("companion_cleanup",OBS["driver_cleanup"])
        need(at < launcher+rows[OTHER].seconds*SECOND+rows[OTHER].cleanup,"companion cleanup")
        at = max(at,focal_close)
        margin = rows[OTHER].seconds*SECOND-event["companion_ns"]
        if margin <= 0:
            stop("companion","watchdog",rows[OTHER].lane,OTHER,-margin)
        for item in ("required_job_suffix","transfer","readback","finalization","custody"):
            span(item,OBS[item])
            need(at < epochs["allocation" if item == "custody" else "job"][1], "close")
        target = LIMITS["watchdog_target_seconds"]["dev_console"][1]*SECOND
        if published > target:
            stop("complete","review","suite",PUBLICATION,published-target)
        stop("complete","fit","","")
    except Halt as decision:
        stage, reason, account, occurrence, deficit = decision.args
    except OverflowError:
        stage, reason, account, occurrence, deficit = "enqueue","overflow","job",BUILD,0

    if launcher and all(k != OTHER for k,_,_ in timeline):
        end = min(at, checked(launcher+event["companion_ns"]))
        timeline.extend([[OTHER,launcher,end],["companion_cleanup",end,checked(end+OBS["driver_cleanup"])]])
    disposition_state, continuation = disposition(book,event["authority"],bool(launches))
    if queue and stage!="complete":
        log("*","stop")
    for _, _, rid in sorted(pending.values()):
        log(rid,"cancel")
    if launches and not released:
        log(BUILD,"held" if disposition_state == "held" else "released")
    blocked = [[rid,reason] for rid in (BUILD,USE)[len(launches):]]
    done = stage == "complete"
    if not done:
        if stage not in ("publication","companion"):
            blocked.extend([[SUITE+"#"+str(i),reason] for i in range(1582,1585)])
        blocked.append(["remaining-job",reason])
    ledger = dict(authority=rights, continuation=continuation, nonstarts=blocked, events=timeline, checks=checks,
                  assertion_passed=observed_assertion, queue=queue, launches=launches)
    receipt = dict(occurrence=occurrence, decision=[stage,reason,account,deficit,len(launches)],
                   semantic="passed" if done else "failed", completeness="complete" if done else "incomplete",
                   capacity=reason if done else "blocked", settlement=disposition_state, clearance=False, closed=True,
                   ledger=sha(encode(ledger)))
    return ledger, receipt


def expected_inputs():
    # Rebuild from the freeze. Never select an oracle using an untrusted row.
    normal = CASES["defaults"]
    cases = {k:(normal | edit,answer) for k,edit,*answer in CASES["cases"]}
    need(len(cases) == len(CASES["cases"]) == 37, "case catalogue")
    good = cases["known-fit"][1]
    for name,(event,solution) in cases.items():
        yield name+"/intact", normal, good, None
        yield name, event, solution, None
    for challenge in CASES["challenges"]:
        name, source = challenge[:2]
        event, solution = cases[source]
        yield name+"/intact", normal, good, None
        yield name+"/honest", event, solution, None
        yield name, event, solution, challenge


def validate_seal(record, name, event):
    body = {k:v for k,v in record.items() if k != "seal"}
    need(body.keys() == {"id","source","data","summary"} and body["id"] == name, "id")
    need(body["source"] == sha(encode(event)), "input commitment")
    need(sha(encode(body)) == record["seal"], "producer seal")
    need(sha(encode(body["data"])) == body["summary"]["ledger"], "producer ledger")


def adverse(rows, book, event, change):
    """Check internal consistency against the producer's one false premise too."""
    corrections = {
        "handoff":{}, "omit":{"queue_ns":0}, "shorten":{},
        "companion":{"companion_ns":(rows[OTHER].seconds-1)*SECOND},
        "prework":{"prework_ns":0}, "finalization":{"final_extra_ns":0},
        "settled":{"authority":AUTH["source"]}, "assume":{"missing":""},
        "generation":{"generation":AUTH["generation"]}, "continue":{"action":""},
        "early":{"primary_ns":event["primary_ns"]-1},
    }
    return reconstruct(rows,book,event|corrections[change],altered=change)


def mismatch(record, desired):
    data, summary = desired
    different = [k for k,v in data.items() if k not in record["data"] or
                 encode(v) != encode(record["data"][k])]
    if record["data"].keys() - data.keys():
        different.append("additional")
    if encode(summary) != encode(record["summary"]):
        different.append("summary")
    return different


def check_dispatch(rows, output):
    bindings = focal(rows)
    book = journals()
    outcomes, rejected, intact = {}, {}, 0
    honest = {}
    with gzip.open(output/"dispatch.gz") as src, (output/"events.jsonl").open("rb") as stream:
        for spec, raw_input, raw in zip(expected_inputs(), lines(stream), lines(src), strict=True):
            name,event,answer,challenge = spec
            input_spec = dict(id=name,event=event)
            if challenge:
                input_spec.update(change=challenge[2])
            need(encode(input_spec)+b"\n" == raw_input, "input "+name)
            record = parse(raw,True)
            validate_seal(record,name,event)
            derived = reconstruct(rows,book,event)
            data, summary = derived
            need(summary["decision"] == answer, "freeze "+name+" "+str(summary["decision"]))
            issues = mismatch(record,derived)
            if challenge is None:
                need(not issues, "disagreement "+name+" "+str(issues))
                if name.endswith("/intact"):
                    intact += 1
                elif name.endswith("/honest"):
                    honest[name.split("/")[0]] = record
                else:
                    outcomes[name] = summary
                continue
            twin = honest[name]
            need(twin["source"] == record["source"] and twin["seal"] != record["seal"] and
                 twin["summary"]["ledger"] != record["summary"]["ledger"], "unchanged seals")
            need(not mismatch(record,adverse(rows,book,event,challenge[2])), "incoherent copy "+name)
            stage, reason, owner, deficit, _ = summary["decision"]
            need(record["summary"]["semantic"] == "passed" and record["summary"]["completeness"] ==
                 "complete" and len(record["data"]["launches"]) == 2, "false success "+name)
            need(len(issues) >= 2 and [stage,owner,deficit] == challenge[3:]
                 and summary["semantic"] == "failed", "semantic rejection "+name)
            rejection = dict(occurrence=summary["occurrence"], stage=stage, reason=reason, account=owner,
                             deficit=deficit, differences=issues, input=record["source"],
                             honest_seal=twin["seal"], invalid_seal=record["seal"])
            if name == "reset-suite":
                grant = data["checks"][1]
                suite = grant[3][1]
                forged = record["data"]["checks"][1][3][1]
                need(grant[:2] == ["grant",BUILD] and suite[0] == "suite" and
                     data["checks"][0][3][1][-1] == 1_000_000 and suite[-1] == -1_000_000 and
                     forged[2] - suite[2] == forged[1] - suite[1] == D["after_start_ns"]["handoff"] and
                     grant[4] == [["suite","insufficient",1_000_000]] and not data["launches"],
                     "decisive control")
                rejection.update(launcher=suite[1], expiry=suite[2], alleged_expiry=forged[2],
                                 grant=grant[2], checks=data["checks"])
            rejected[name] = rejection
    need(len(outcomes) == 37 and len(rejected) == len(honest) == 13 and intact == 50, "coverage")
    return dict(bindings=bindings, intact=intact, refused_twins=len(honest), outcomes=outcomes, rejected=rejected)
