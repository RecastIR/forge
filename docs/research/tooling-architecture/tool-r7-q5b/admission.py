"""Derive dispatch receipts from immutable events, source windows and Q4a facts."""
from copy import deepcopy
import gzip

from rights import AUTH, DISPATCH as D, disposition, focal, journals, prefix
from itertools import chain
from wire import AMEND, CASES, CLAIMS, LIMITS, OWNERSHIP, SECOND, encode, lines, need, parse, sha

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


DRIVER = SUITE+"#0"


def charges(timeline):
    """Sweep endpoints, counting concurrent service separately from elapsed time."""
    from collections import Counter
    active, retiring = Counter(), Counter()
    work = retirement = 0
    job_end = extent = 0
    for label, start, end in timeline:
        if end is None:
            continue
        length = checked(end-start)
        extent = max(extent,end)
        if label in ("job_offset","custody"):
            continue
        job_end = max(job_end,end)
        weight = {"build":LIMITS["build_workers"], D["shared"]:2, "gap":0,
                  "external_queue":0, "prework":0}.get(label,1)
        work += length*weight
        active[start] += 1
        active[end] -= 1
        if label.endswith(("_cleanup",".drain",".settlement")):
            retirement += length
            retiring[start] += 1
            retiring[end] -= 1

    def union(changes):
        count = total = previous = 0
        for time, delta in sorted(changes.items()):
            if count:
                total += time-previous
            count += delta
            previous = time
        need(count==0,"open charge")
        return checked(total)

    return dict(job_observed_ns=union(active),job_end_ns=job_end,allocation_end_ns=extent,
                worker_ns=checked(work),retirement_wall_ns=union(retiring),
                retirement_worker_ns=checked(retirement))


def eligible(rows, w, epochs):
    from planning import check_slots
    owner, link, use, tail = [rows[w[k]] for k in ("driver","request","use","tail")]
    check_slots([owner,rows[DRIVER],rows[OTHER]],LIMITS["workers"]["dev"])
    need(D["shared"] in owner.after and all(r.launched and r.lane==owner.lane for r in
         (link,use,tail)) and link.after==["dev/guest_image#1472"] and use.source==link.rid and
         use.after==[link.rid] and tail.after==[use.rid] and
         (link.kind,use.kind,tail.kind)==("link","guest-return","image-stats"),"waiter prerequisites")
    protected = sum(r.seconds*SECOND+r.cleanup for r in (link,use))
    rest = tail.seconds*SECOND+tail.cleanup+sum(B[k] for k in ("assertions","teardown","publication"))
    launch, arrival = w["start_ns"],w["enqueue_ns"]
    until = checked(launch+owner.seconds*SECOND)
    suite = checked(arrival+protected+rest)
    job = checked(suite+owner.cleanup+sum(B[k] for k in
                  ("required_job_suffix","transfer","readback","finalization")))
    need(launch<=arrival and suite<=until and job<=epochs["job"][1] and
         job+B["custody"]<=epochs["allocation"][1],"waiter slack")
    return [link.rid,use.rid,launch,arrival,until,protected,rest,until-suite,
            epochs["job"][1]-job,epochs["allocation"][1]-job-B["custody"]]


def retirement(rows, owner, anchor, start, duration, reason=""):
    deadline = checked(anchor+rows[owner].cleanup)
    if start is None:
        need(reason, "open reason")
        return [owner,deadline,None,None,"open",reason]
    end = checked(start+duration)
    if end >= deadline:
        return [owner,deadline,start,end,"late","cutoff"]
    return [owner,deadline,start,end,reason or "confirmed",reason]


def settle(data, receipt):
    owners = data["retirements"]
    held = data["q4a"]!="confirmed" or any(r[4]!="confirmed" for r in owners) or "foreign_start" in data
    receipt["settlement"] = "held" if held else "confirmed"
    receipt["settled_ns"] = None if held or not owners else max(r[3] for r in owners)
    data["costs"] = charges(data["events"])
    receipt["ledger"] = sha(encode(data))
    return data,receipt


class Halt(Exception):
    pass


def participants(rows, event, queue, waiter):
    """Derive roles from the frozen event, never from missing launch or cleanup evidence."""
    source = sha(encode(event))
    image = OWNERSHIP["waiter"]
    need(OWNERSHIP["focal"]==dict(request=BUILD,driver=DRIVER), "focal ownership")
    roles = {BUILD: ("driver", DRIVER)}
    if source == image["source"]:
        need(event["wait"]==AMEND["waiter"] and waiter and waiter[0]==image["request"]
             and event["wait"]["driver"]==image["driver"], "image launcher")
        roles[image["request"]] = ("driver", image["driver"])
    else:
        need(waiter is None, "unsupported image launcher")

    for probe in OWNERSHIP["probes"]:
        if source != probe["source"]:
            continue
        need(probe["request"]==CHEAP and CHEAP not in roles and rows[CHEAP].kind=="rejected-lift"
             and rows[CHEAP].seconds==10 and rows[CHEAP].seconds<rows[BUILD].seconds, "probe occurrence")
        arrival, cancel = probe["enqueue_ns"], probe["cancel_ns"]
        expected = [[arrival,CHEAP,"enqueue"]]
        if probe["purpose"]=="fifo":
            need(event["action"]=="bypass", "FIFO stimulus")
            expected.append([arrival,CHEAP,"bypass"])
        else:
            need(probe["purpose"]=="cancellation" and event["authority"]=="C13-unsettled", "child stimulus")
        expected.append([cancel,CHEAP,"cancel"])
        need([q for q in queue if q[1]==CHEAP]==expected and [cancel,"*","stop"] in queue, "probe trace")
        roles[CHEAP] = ("queue-only-probe", None)

    result = []
    for at,rid,op in queue:
        if op=="enqueue":
            need(rid in roles, "unclassified enqueue "+rid)
            result.append([at,rid,*roles.pop(rid)])
    need(not (roles.keys()-{BUILD}), "missing image request")
    return result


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

    alarms, owners = [], []
    published = stack_expiry = waiter = None
    active_open = False
    cut = None

    def stop(stage, reason, name, rid=BUILD, deficit=0, *, when=None):
        raise Halt(stage,reason,name,rid,deficit,at if when is None else when)

    def span(label, duration):
        nonlocal at
        finish = checked(at+checked(duration))
        timeline.append([label,at,finish])
        at = finish

    def expiry(rid, deadline, seen):
        if seen>=deadline:
            alarms.append([rid,deadline,seen,seen-deadline])
            return deadline
        return None

    def stack_due(through, competing=None):
        # A concurrent stack is priced from its own launcher, even if
        # its result is observed only after a console branch has exited.
        if stack_expiry is not None and stack_expiry<=through and (
                competing is None or stack_expiry<competing):
            stop("companion","watchdog",rows[OTHER].lane,OTHER,other-stack_deadline,when=stack_expiry)

    def log(rid,state,when=None):
        queue.append([at if when is None else when,rid,state])

    def request(rid,when=None):
        lane = rows[rid].lane
        if lane in pending:
            log(rid,"duplicate")
            stop("enqueue","one-pending","permit",rid)
        pending[lane] = (at if when is None else when,len(queue),rid)
        log(rid,"enqueue",when)

    def validate(stage, elapsed):
        if elapsed < 0:
            stop(stage,"reversed","suite")
        if stage != "enqueue":
            span({"grant":"wait","start":"construction","use":"use_delay"}[stage],elapsed)
        stack_due(at)
        rid = USE if stage == "use" else BUILD
        balances, failures = accounts(rows,event,stage,at,epochs,build_window,denied)
        checks.append([stage,rid,at,balances,failures])
        if failures:
            owner = "suite" if event["missing"] == "settlement" else failures[0][0]
            _, reason, deficit = next(f for f in failures if f[0] == owner)
            stop(stage,reason,owner,rid,deficit)

    def child(rid, duration, window, confirmed):
        nonlocal active_open
        cutoff = checked(at+window)
        cleanup_by = checked(at+min(duration,window)+rows[rid].cleanup)
        launches.append([rid,at,cutoff,cleanup_by])
        span(rid,duration)
        observed = at
        alarm = expiry(rid,cutoff,observed)
        span(rid+".drain",OBS["drain"])
        if not confirmed:
            timeline.append([rid+".settlement",at,None])
            active_open = True
        else:
            span(rid+".settlement",OBS["settlement"])
            need(at < cleanup_by, "late retirement")
        if altered=="delay-stop" and alarm is not None:
            alarm = at
        stack_due(at,alarm)
        if alarm is not None:
            stop("primary","watchdog","command",rid,observed-cutoff,when=alarm)
        if active_open:
            stop("settlement","unconfirmed","permit",rid)

    try:
        before = D["prelude_ns"]
        for label in ("job_offset","preparation","build","fixtures","external_queue","gap"):
            span(D["shared"] if label == "fixtures" else label,before[label])
        span("prework",event["prework_ns"])
        launcher = at
        stack = checked(launcher-event.get("companion_ahead_ns",0))
        need(stack>=next(end for label,_,end in timeline if label==D["shared"]),"stack start")
        other = checked(stack+event["companion_ns"])
        stack_deadline = checked(stack+rows[OTHER].seconds*SECOND)
        stack_expiry = expiry(OTHER,stack_deadline,other)
        suite_end = checked(launcher+reset+original_suite)
        if altered=="replace-stop":
            stack_expiry = suite_end
        for label in ("message","handoff","enqueue"):
            span(label,checked(launcher+D["after_start_ns"][label])-at)
            stack_due(at)
        if event["clock"] != AUTH["domain"]:
            stop("enqueue","clock","suite")
        job = before["job_offset"]
        cap = LIMITS["job_seconds"][rows[BUILD].job]
        epochs = dict(allocation=(0,LIMITS["synthetic"]["allocation_s"]*SECOND),
                      job=(job,checked(job+cap*SECOND)),suite=(launcher+reset,suite_end),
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
        if not (action=="stop" and event["post_ns"]==0):
            log(candidate,"grant")
        validate("start",event["post_ns"])
        if action == "stop":
            stop("start","cancelled","permit")
        pending.pop(SUITE)
        log(BUILD,"start")
        if event.get("waiter"):
            waiter = eligible(rows,event["wait"],epochs)
            need(waiter[2]>=next(end for label,_,end in timeline if label==D["shared"]),"image fixture")
            need(at<waiter[3]<at+min(build_window,event["primary_ns"]),"waiter arrival")
            request(waiter[0],waiter[3])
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
        for label in ("assertions","teardown"):
            span(label,OBS[label])
            stack_due(at)
        span("publication",event["publication_ns"])
        published = at
        due = expiry(PUBLICATION,suite_end,published)
        stack_due(at,due)
        if due is not None:
            stop("publication","watchdog","suite",PUBLICATION,published-suite_end,when=due)
        finish = checked(at+event.get("driver_ns",OBS["driver_cleanup"]))
        retirement_end = checked(at+rows[DRIVER].cleanup)
        stack_due(finish,retirement_end)
        if finish>=retirement_end:
            stop("retirement","late","job",DRIVER,finish-retirement_end,when=retirement_end)
        if event.get("driver_unconfirmed"):
            stop("retirement","unconfirmed","job",DRIVER,when=finish)
        stack_due(other)
        target = LIMITS["watchdog_target_seconds"]["dev_console"][1]*SECOND
        excess = published-epochs["suite"][0]-target
        if excess>0:
            stop("complete","review","suite",PUBLICATION,excess)
        stop("complete","fit","","")
    except Halt as decision:
        stage, reason, account, occurrence, deficit, cut = decision.args
    except OverflowError:
        stage, reason, account, occurrence, deficit, cut = "enqueue","overflow","job",BUILD,0,at

    done = stage=="complete"
    disposition_state, continuation = disposition(book,event["authority"],bool(launches))
    if not done:
        log("*","stop",cut)
    for _, _, rid in sorted(pending.values()):
        log(rid,"cancel",cut)
    if launches and not released:
        log(BUILD,"held" if disposition_state=="held" else "released")

    if launcher:
        anchor = min(suite_end,published if published is not None else cut)
        if not done:
            anchor = min(anchor,cut)
        if altered=="reset-cleanup":
            anchor = published
        issue = ("child-outstanding" if active_open else "missing-observation" if event.get("driver_open")
                 else "unconfirmed" if event.get("driver_unconfirmed") else "")
        observed = None if active_open or event.get("driver_open") else at
        console = retirement(rows,DRIVER,anchor,observed,event.get("driver_ns",OBS["driver_cleanup"]),issue)
        owners.append(console)
        if observed is not None:
            timeline.append(["driver_cleanup",*console[2:4]])
        end = other if done or stack_deadline<=cut else min(cut,other)
        companion = retirement(rows,OTHER,min(end,stack_deadline),end,OBS["driver_cleanup"])
        owners.append(companion)
        timeline.extend([[OTHER,stack,end],["companion_cleanup",*companion[2:4]]])
        if waiter:
            image = retirement(rows,event["wait"]["driver"],cut,cut,OBS["driver_cleanup"])
            timeline.extend([["image_prefix",waiter[2],waiter[3]],["image_wait",waiter[3],cut],
                             ["image_cleanup",*image[2:4]]])
            owners.append(image)
        if done:
            need(all(x[4]=="confirmed" for x in owners),"unsettled completion")
            at = max(x[3] for x in owners)
            for item in ("required_job_suffix","transfer","readback","finalization","custody"):
                span(item,OBS[item])
                need(at < epochs["allocation" if item=="custody" else "job"][1], "close")

    blocked = [[rid,reason] for rid in (BUILD,USE)[len(launches):]]
    if not done:
        if published is None:
            blocked.extend([[SUITE+"#"+str(i),reason] for i in range(1582,1585)])
        blocked.append(["remaining-job",reason])
    ledger = dict(authority=rights, continuation=continuation, nonstarts=blocked, events=timeline, checks=checks,
                  assertion_passed=observed_assertion, queue=queue, launches=launches, q4a=disposition_state,
                  watchdogs=alarms, waiter=waiter, retirements=owners,
                  stop=None if done else [cut,stage,reason,account,occurrence])
    receipt = dict(occurrence=occurrence, decision=[stage,reason,account,deficit,len(launches)],
                   semantic="passed" if done else "failed", completeness="complete" if done else "incomplete",
                   capacity=reason if done else "blocked", clearance=False, closed=True)
    ledger["participants"] = participants(rows,event,queue,waiter)
    required = {DRIVER, OTHER} if launcher else set()
    required.update(owner for _,_,role,owner in ledger["participants"] if role=="driver")
    need(len(owners)==len(required) and {r[0] for r in owners}==required,"owner coverage")
    return settle(ledger,receipt)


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


def amended_inputs():
    """Build the second inventory without importing the writer or its selection."""
    sources = {name:CASES["defaults"]|patch for name,patch,*_ in CASES["cases"]}
    for name,base,patch,*expect in AMEND["cases"]:
        need(name not in sources,"duplicate amendment id")
        event = sources[base]|patch
        if event.get("waiter"):
            event["wait"] = AMEND["waiter"]
        sources[name] = event
        yield "q5b1/"+name,event,expect,None
    for name,source,rule,rid in AMEND["challenges"]:
        yield "q5b1/"+name+"/intact",sources[source],None,None
        yield "q5b1/"+name,sources[source],None,(name,rule,rid)


def counterfactual(rows,book,event,change):
    """Reprice the altered evidence independently, including invalid admission claims."""
    data,summary = reconstruct(rows,book,event,altered=change)
    owners = data["retirements"]
    events = data["events"]
    if change in ("expiry-start","gap-start"):
        rid = data["waiter"][0]
        at = data["stop"][0]+(0 if change=="expiry-start" else 50_000_000)
        events.append([rid,at,None])
        data["foreign_start"] = [rid,at,"outstanding"]
        data["queue"].append([at,rid,"start"])
        data["queue"].sort(key=lambda entry:entry[0])
    if change=="omit-driver":
        data["events"] = [v for v in events if v[0]!="driver_cleanup"]
        data["retirements"] = [r for r in owners if r[0]!=DRIVER]
    if change=="duplicate-driver-cost":
        events.append(next(v for v in events if v[0]=="driver_cleanup"))
        owners.append(next(v for v in owners if v[0]==DRIVER))
    if change=="substitute-driver":
        next(v for v in events if v[0]=="driver_cleanup")[0]="companion_cleanup"
        next(v for v in owners if v[0]==DRIVER)[0]=OTHER
    settle(data,summary)
    if change in ("premature","credit-unconfirmed"):
        summary.update(settlement="confirmed",settled_ns=max(v[3] or 0 for v in owners))
    if change=="early-confirm":
        summary["settled_ns"] = owners[0][2]
    return data,summary


def diagnose(record, expected):
    """Classify by violated invariant, without consulting a mutation name."""
    raw,truth = expected
    seen,claim = record["data"],record["summary"]
    cut = raw["stop"]
    if seen["stop"][1:]!=cut[1:]:
        return "first-cause",cut[-1]
    if seen["stop"][0]!=cut[0]:
        return "stop-time",cut[-1]
    for at,rid,op in seen["queue"]:
        if op=="start" and at>=cut[0]:
            return ("start-at-stop" if at==cut[0] else "start-after-stop"),rid
    charges = [r for r in seen["retirements"] if r[0]==DRIVER]
    if not charges:
        return ("foreign-cleanup" if len(seen["retirements"])==len(raw["retirements"])
                else "missing-cleanup"),DRIVER
    if len(charges)>1:
        return "duplicate-cleanup",DRIVER
    if charges[0][1]!=raw["retirements"][0][1]:
        return "cleanup-cutoff",DRIVER
    if claim["settlement"]=="confirmed" and truth["settlement"]=="held":
        return raw["retirements"][0][4]+"-settlement",DRIVER
    if claim["settled_ns"]!=truth["settled_ns"]:
        return "settlement-time",DRIVER
    raise ValueError("missing targeted semantic rejection")


def check_new(rows,book,record,derived,challenge,spec,twins,controls):
    name,event,answer,_ = spec
    data,summary = derived
    if not challenge:
        need(not mismatch(record,derived),"amendment disagreement "+name)
        need(all(op not in ("grant","start") or when<data["stop"][0]
                 for when,_,op in data["queue"]),"admission after cutoff "+name)
        if answer is None:
            twins[name.removesuffix("/intact")] = record
            return
        at,rid,status = answer
        need(data["stop"][0]==at and summary["occurrence"]==rid and
             data["retirements"][0][4]==status,"amendment expectation "+name)
        need(summary["settlement"]==("confirmed" if status=="confirmed" else "held") and
             summary["semantic"]=="failed" and not summary["clearance"],"aggregate "+name)
        if name=="q5b1/waiting":
            image = AMEND["waiter"]["request"]
            need(data["queue"][-4:]==[[266000000000,image,"enqueue"],[at,"*","stop"],
                 [at,image,"cancel"],[267099000000,BUILD,"released"]] and
                 data["retirements"][0][2:4]==[267099000000,267199000000] and
                 data["waiter"][5:7]==[62000000000,32000000000] and len(data["launches"])==1,
                 "waiting through retirement")
        if name in ("q5b1/tie-grant","q5b1/tie-start"):
            actions = [q[2] for q in data["queue"]]
            wanted = ["enqueue"]+(["grant"] if name.endswith("start") else [])+["stop","cancel"]
            need(actions==wanted and not data["launches"],"tie priority "+name)
        controls[name] = dict(stop=data["stop"],owners=data["retirements"],queue=data["queue"],
                              costs=data["costs"],summary=summary)
        return
    change,rule,rid = challenge
    twin = twins.pop(name)
    need(twin["source"]==record["source"] and twin["seal"]!=record["seal"],"amendment seals")
    need(not mismatch(record,counterfactual(rows,book,event,change)),"incoherent premise "+name)
    need(diagnose(record,derived)==(rule,rid),"semantic diagnostic "+name)
    controls[name] = dict(rule=rule,occurrence=rid,differences=mismatch(record,derived),
                          intact=twin["seal"],invalid=record["seal"])


def check_ownership(record, derived):
    """Check the claim against both the submitted queue and the independent reconstruction."""
    seen = record["data"]
    claims = seen.get("participants")
    enqueued = [[at,rid] for at,rid,op in seen["queue"] if op=="enqueue"]
    expected = derived[0]["participants"]
    for i,entry in enumerate(expected):
        need(isinstance(claims,list) and i<len(claims) and i<len(enqueued)
             and encode(claims[i])==encode(entry) and encode(enqueued[i])==encode(entry[:2]),
             "queue-ownership "+entry[1])
    need(isinstance(claims,list) and len(claims)==len(enqueued)==len(expected),
         "queue-ownership inventory "+record["id"])


def hidden_cleanup(twin, derived, event):
    """One private change of role, with the resulting cost and seal changes."""
    image = OWNERSHIP["waiter"]
    rid, driver = image["request"], image["driver"]
    # Called only after the normal seal, ownership and amendment checks.
    copy = deepcopy(twin)
    data, summary = copy["data"], copy["summary"]
    claim, = [p for p in data["participants"] if p[1]==rid]
    owner, = [r for r in data["retirements"] if r[0]==driver]
    span, = [v for v in data["events"] if v[0]=="image_cleanup"]
    need(claim[2:]==["driver",driver] and owner[2:4]==span[1:]==[266999000000,267099000000]
         and data["costs"]["retirement_wall_ns"]==300000000
         and data["costs"]["retirement_worker_ns"]==400000000, "image cleanup twin")
    claim[2:] = ["queue-only-probe",None]
    data["retirements"].remove(owner)
    data["events"].remove(span)
    settle(data,summary)
    del copy["seal"]
    copy["seal"] = sha(encode(copy))
    validate_seal(copy,image["case"],event)
    need(copy["seal"]!=twin["seal"] and summary["ledger"]!=twin["summary"]["ledger"]
         and data["costs"]["retirement_worker_ns"]==300000000
         and data["costs"]["retirement_wall_ns"]==300000000
         and data["costs"]["worker_ns"]==twin["data"]["costs"]["worker_ns"]-100000000
         and summary["settlement"]==twin["summary"]["settlement"]=="confirmed"
         and summary["settled_ns"]==twin["summary"]["settled_ns"]==267199000000, "repriced image cleanup")
    target = OWNERSHIP["challenge"]
    try:
        check_ownership(copy,derived)
    except ValueError as error:
        need(str(error)==target["rule"]+" "+target["occurrence"], "wrong ownership rejection")
        return dict(target, diagnostic=str(error), intact=twin["seal"], invalid=copy["seal"],
                    source=copy["source"], differences=mismatch(copy,derived),
                    costs=data["costs"], summary=summary)
    raise ValueError("accepted hidden image cleanup")


def claim_control(record, derived, event, change):
    """Change only the claim of an accepted record. The frozen rejection must follow."""
    copy = deepcopy(record)
    data, summary = copy["data"], copy["summary"]
    claims = data["participants"]
    if change in ("duplicate","omitted","unsupported","transferred"):
        need(claims and claims[-1][2]=="queue-only-probe", "probe claim "+change)
    if change == "absent":
        del data["participants"]
    elif change == "duplicate":
        claims.append(list(claims[-1]))
    elif change == "omitted":
        claims.pop()
    elif change == "unsupported":
        claims[-1][2:] = ["observer",None]
    elif change == "transferred":
        claims[-1][2:] = ["driver",OWNERSHIP["waiter"]["driver"]]
    elif change == "invented":
        need(not claims, "invented claim")
        claims.append([data["stop"][0],BUILD,"driver",DRIVER])
    else:
        raise ValueError("unknown claim change "+change)

    summary["ledger"] = sha(encode(data))
    del copy["seal"]
    copy["seal"] = sha(encode(copy))
    validate_seal(copy,record["id"],event)
    differences = mismatch(copy,derived)
    need(copy["seal"]!=record["seal"] and differences==["participants","summary"] and
         [k for k in summary if summary[k]!=record["summary"][k]]==["ledger"], "isolated claim "+change)
    try:
        check_ownership(copy,derived)
    except ValueError as error:
        return dict(diagnostic=str(error), intact=record["seal"], invalid=copy["seal"],
                    differences=differences)
    raise ValueError("accepted claim "+change+" "+record["id"])


def census(named):
    names = {v[0] for v in CASES["cases"]} | {"q5b1/"+v[0] for v in AMEND["cases"]}
    need(named.keys()==names, "named participant coverage")
    for rule in [*OWNERSHIP["probes"],OWNERSHIP["waiter"]]:
        need(named[rule["case"]]["source"]==rule["source"], "role stimulus "+rule["case"])
    cases = {name:r["data"]["participants"] for name,r in named.items()}
    queued = sum(op=="enqueue" for r in named.values() for _,_,op in r["data"]["queue"])
    roles = [p[2] for entries in cases.values() for p in entries]
    drivers, probes = roles.count("driver"), roles.count("queue-only-probe")
    counts = dict(cases=len(names),empty=sum(not v for v in cases.values()),enqueues=queued,
                  drivers=drivers,probes=probes,unclassified=queued-drivers-probes)
    need(counts==OWNERSHIP["census"], "queue census "+str(counts))
    return dict(census=counts,cases=cases)


def check_dispatch(rows, output):
    bindings = focal(rows)
    book = journals()
    outcomes, rejected, intact = {}, {}, 0
    honest,twins,controls,named,claims = {},{},{},{},{}
    challenge_result = None
    with gzip.open(output/"dispatch.gz") as src, (output/"events.jsonl").open("rb") as stream:
        for spec, raw_input, raw in zip(chain(expected_inputs(),amended_inputs()), lines(stream), lines(src), strict=True):
            name,event,answer,challenge = spec
            input_spec = dict(id=name,event=event)
            if challenge:
                input_spec.update(change=challenge[0] if name.startswith("q5b1/") else challenge[2])
            need(encode(input_spec)+b"\n" == raw_input, "input "+name)
            record = parse(raw,True)
            validate_seal(record,name,event)
            derived = reconstruct(rows,book,event)
            data, summary = derived
            if challenge is None:
                check_ownership(record,derived)
            if name.startswith("q5b1/"):
                check_new(rows,book,record,derived,challenge,spec,twins,controls)
                if answer is not None:
                    need(name not in named, "duplicate "+name)
                    named[name] = record
                if name==OWNERSHIP["waiter"]["case"]:
                    challenge_result = hidden_cleanup(record,derived,event)
                continue
            need(summary["decision"] == answer, "freeze "+name+" "+str(summary["decision"]))
            issues = mismatch(record,derived)
            if challenge is None:
                need(not issues, "disagreement "+name+" "+str(issues))
                if name.endswith("/intact"):
                    intact += 1
                elif name.endswith("/honest"):
                    honest[name.split("/")[0]] = record
                else:
                    need(name not in named, "duplicate "+name)
                    outcomes[name] = summary
                    named[name] = record
                    for case,change,expected in CLAIMS["controls"]:
                        if case == name:
                            result = claim_control(record,derived,event,change)
                            need(result["diagnostic"]==expected, "wrong claim rejection "+case+"/"+change)
                            claims[case+"/"+change] = dict(case=case, change=change, **result)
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
    need(not twins and len(controls)==len(AMEND["cases"])+len(AMEND["challenges"]),"amendment inventory")
    need(challenge_result is not None, "missing waiter control")
    need(len(claims)==len(CLAIMS["controls"]), "claim control inventory")
    ownership = census(named)
    ownership["challenge"] = challenge_result
    ownership["claims"] = claims
    from baseline import reconcile_dispatch
    return dict(bindings=bindings, intact=intact, refused_twins=len(honest), outcomes=outcomes, rejected=rejected,
                amendment=controls,ownership=ownership,
                reconciliation=reconcile_dispatch({name:named[name] for name in outcomes},rows))
