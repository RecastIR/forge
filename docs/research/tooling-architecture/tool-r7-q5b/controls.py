"""Local arithmetic and structural regression pairs for the planning reader."""
from collections import Counter, deque
from copy import deepcopy
from dataclasses import replace
import gzip

from admission import BUILD, USE, OTHER, SUITE, validate_seal, mismatch
from inventory import membership, physical
from planning import (check_holds, check_slots, fixture, limits, metric, ns, serial, windows)
from wire import CASES, LIMITS, SECOND, encode, lines, need, parse, sha


def failure(call, message):
    try:
        call()
    except ValueError as e:
        need(str(e) == message, "unexpected failure "+str(e))
        return str(e)
    raise ValueError("missing rejection "+message)


def window_cases():
    """Tiny integer examples. An entry fit can fail at a later release."""
    def compare(at, deadline, good, bad):
        def check(holds):
            found, = [row for row in windows(holds) if row[:2] == [at,deadline]]
            return found
        twin, changed = check(good), check(bad)
        need(twin[-1] >= 0 and changed[-1] == -1,"permit sensitivity")
        return [twin,changed]

    a = ("a","use-a",0,0,6,10)
    b = ("b","use-b",0,6,10,10)
    within = compare(0,10,[("a","u",0,0,10,10)],[("a","u",0,0,11,10)])
    collective = compare(0,10,[a,b],[a,("b","use-b",0,6,11,10)])
    first = [("a","u",7,7,10,10)]
    later = [("a","u",8,8,11,10)]
    late = list(windows(later))
    need(late[0][-1] == 7 and late[1][-1] == -1 and list(windows(first))[1][-1]==0,"late window")
    carry = compare(4,10,
        [("a","x",0,0,6,20),("b","y",4,6,10,10)],
        [("a","x",0,0,7,20),("b","y",4,7,11,10)])
    need(carry[1][2:4] == [4,3], "active residual")
    return {"within":within,"collective":collective,"later-window":[list(windows(first)),late],
            "active-carry":carry}


def partition(rows):
    sources = {k:r.lane for k,r in rows.items() if r.kind=="differential-call"}
    def verify(assignment):
        occupancy = Counter(assignment.values())
        for cfg in ("release","debug"):
            workers = [cfg+"/worker-"+str(i) for i in range(1,LIMITS["differential_workers"]+1)]
            need(min(occupancy[w] for w in workers)>0 and sum(occupancy[w] for w in workers)==586,
                 "worker membership")
        need(all(k.split("#")[0]==lane for k,lane in assignment.items()),"worker substitution")
        return dict(occupancy)
    twin = verify(sources)
    key = next(k for k,l in sources.items() if l=="release/worker-1")
    return [twin, failure(lambda:verify(sources|{key:"release/worker-2"}),"worker substitution")]


def planning_controls(rows, contradictory):
    result = window_cases()
    ids = [SUITE+"#0",BUILD,USE]
    held = [(BUILD,USE,1,1,5,10)]
    good = {ids[0]:[0,1,0],BUILD:[1,3,0],USE:[3,5,0]}
    def hold(table):
        check_holds(rows,{SUITE:ids},table,held)
    hold(good)
    result["no-split"] = [5,failure(lambda:hold(good|{USE:[4,6,0]}),"split permit "+BUILD)]

    def span(shift):
        times = {BUILD:[0,6,0], OTHER:[shift,shift+5,0]}
        a = metric(times,rows,times,{BUILD:2,OTHER:2},0,shift+5)
        return [a["busy"],a["worker"],a["idle"],a["peak_bytes"]]
    pair = [span(1),span(6)]
    need(pair == [[6,22,0,4*LIMITS["synthetic"]["planning"]["per_worker_bytes"]],
                  [11,22,0,2*LIMITS["synthetic"]["planning"]["per_worker_bytes"]]],"wall union")
    result["overlap"] = pair
    hard,target = LIMITS["watchdog_target_seconds"]["combined"]
    pair = [limits(95*SECOND+65*SECOND+n,hard,target) for n in (-1,1)]
    need(pair[0][0]==1 and pair[1][0]==-1, "process aggregate")
    result["group-limit"] = pair
    d1,d2 = rows["dev/build_config#0"],rows["dev/build_provisioning#0"]
    check_slots([d1,d2],3)
    added = replace(d2,props=d2.props|{"PROCESSORS":2})
    result["slot-cost"] = [3,failure(lambda:check_slots([d1,added],3),"slot cost")]
    fixture(rows[ids[0]],{"dev/fixtures"})
    result["fixture-close"] = ["dev/fixtures",failure(lambda:fixture(rows[ids[0]],set()),"fixture not closed")]
    result["worker-partition"] = partition(rows)

    def ordered(earlier):
        requests = {"cheap":deque([("c","uc",earlier,1)]),"long":deque([("l","ul",1,5)])}
        holds = serial(requests,{"c":9,"l":2},{"cheap":20,"long":20})
        return [h[0] for h in holds]
    pair = [ordered(0),ordered(1)]
    need(pair == [["c","l"],["l","c"]],"tie-break")
    result["equal-order"] = pair

    request = {"occurrence":BUILD}
    expected = sha(encode(request))
    physical("acquired",expected,[request],BUILD)
    result["missing-physical"] = [1,failure(lambda:physical("acquired",expected,[],BUILD),
                                           "acquisition.state "+BUILD)]
    raw,seen = encode({"id":BUILD}),set()
    membership(rows,raw,seen,False)
    result["double-charge"] = [len(seen),failure(lambda:membership(rows,raw,seen,False),
                                                  "journal membership "+BUILD)]
    need(contradictory["first"]=="release/inputs#0" and contradictory["violations"]==72,"C08")
    result["witness-contradiction"] = [0,contradictory["first"],contradictory["rule"]]
    need(set(result)==set(CASES["planning"]["controls"]),"planning catalogue")
    return result


def receipt_controls(output):
    """A valid seal is necessary, but cannot establish capacity."""
    with gzip.open(output/"dispatch.gz") as f:
        record = parse(next(lines(f)),True)
    name,event = "known-fit/intact",CASES["defaults"]
    def verify(r):
        validate_seal(r,name,event)
    verify(record)
    original = record["data"],record["summary"]
    changes = {}
    for field in ("events","checks","nonstarts","queue"):
        copy = deepcopy(record)
        verify(copy)
        copy["data"][field].append(["unowned"])
        failure(lambda:verify(copy),"producer seal")
        copy["summary"]["ledger"] = sha(encode(copy["data"]))
        del copy["seal"]
        copy["seal"] = sha(encode(copy))
        verify(copy)
        changes[field] = mismatch(copy,original)
        need(changes[field]==[field,"summary"],"semantic check")
    need(ns((1<<63)-1) == (1<<63)-1, "maximum")
    failure(lambda:ns(1<<63),"clock range")
    failure(lambda:ns(-1),"clock range")
    return changes
