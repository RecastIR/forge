"""Rebuild the fixed placement and release windows directly from joined Q5a facts."""
from collections import Counter, defaultdict, deque
from graphlib import TopologicalSorter
import gzip
from heapq import heappop, heappush
from itertools import pairwise

from wire import LIMITS as L, SECOND, WAVES, encode, lines, need

MODEL = L["synthetic"]["planning"]
TARGETS = L["watchdog_target_seconds"]
MAX = (1 << 63)-1
FAMILIES = set(L["protected_counts"])
USES = {"program","pipe","merged","isolation","dispatch","guest-return","trap","startup-failure"}
PRESETS = ("dev","sanitize","release","xcode-debug","xcode-release")


def ns(value):
    need(type(value) is int and 0 <= value <= MAX, "clock range")
    return value


def duration(row, service):
    cost = MODEL["logical_ns"]
    if row.acquisition == "in-process":
        cost = {"selection":MODEL["gap_ns"],"job":MODEL["prepare_ns"],"upload":MODEL["transfer_ns"],
                "job-result":MODEL["readback_ns"]+MODEL["finish_ns"]}.get(row.kind,cost)
    if row.kind == "build-stage":
        cost = MODEL["build_ns"]
    if row.launched:
        if row.kind != "build-stage":
            cost = service if row.outcome != "timeout" else row.seconds*SECOND
        need(row.cleanup > MODEL["drain_ns"] and (row.seconds is None or cost < row.seconds*SECOND
             or row.outcome == "timeout" and cost == row.seconds*SECOND), "watchdog "+row.rid)
    if row.kind=="complete" or (row.launched and row.kind!="driver"):
        cost += MODEL["drain_ns"]
    return ns(cost)


def category(row):
    if row.kind in {"command-complete","driver"}:
        return "nested"
    if row.launched:
        return "physical" if row.seconds is not None else "unresolved"
    if row.kind == "shared":
        return "shared"
    return "logical" if row.acquisition == "in-process" else "blocked"


def slots(props, capacity):
    return capacity if props.get("RUN_SERIAL") == "TRUE" else props.get("PROCESSORS",1)


def check_slots(drivers, cap):
    costs = [slots(d.props,cap) for d in drivers]
    need(costs and min(costs)>0 and sum(costs)<=cap, "slot cost")
    locks = [key for d in drivers for key in d.props.get("RESOURCE_LOCK",[])]
    need(len(locks) == len(set(locks)), "lock overlap")


def fixture(driver, prior):
    if driver.props.get("FIXTURES_REQUIRED"):
        need(driver.lane.split("/")[0]+"/fixtures" in prior, "fixture not closed")


def placement(rows, lock_order):
    drivers = {r.lane:r for r in rows.values() if r.kind=="driver"}
    lanes = defaultdict(list)
    graph = {k:set(r.after) for k,r in rows.items()}
    for key, row in rows.items():
        if row.driver in drivers:
            lanes[row.driver].append(key)
    for lane, ids in lanes.items():
        need(ids[0] == drivers[lane].rid and rows[ids[-1]].kind == "complete", lane)
        for u,v in pairwise(ids):
            graph[v].add(u)
    groups, order = [], {}
    for preset in PRESETS:
        ordered = [v for k,v in drivers.items() if k.startswith(preset+"/")]
        closed = set()
        for wave in WAVES[preset]:
            batch = [ordered[i] for i in wave]
            check_slots(batch,L["workers"][preset])
            for driver in batch:
                need(driver.lane not in closed, "duplicate placement")
                fixture(driver,closed)
                # All earlier waves are predecessors. The producer uses
                # only the immediately preceding barrier.
                graph[driver.rid].update(lanes[lane][-1] for lane in closed)
                for key in driver.props.get("RESOURCE_LOCK",[]):
                    order.setdefault(preset,{}).setdefault(key,[]).append(driver.lane.split("/")[1])
            closed.update(v.lane for v in batch)
            groups.append([v.lane for v in batch])
        need(len(closed) == len(ordered) == sum(map(len,WAVES[preset])), preset)
    need(order == lock_order, "recorded lock order")
    order = list(TopologicalSorter(graph).static_order())
    need(set(order) == rows.keys(), "unknown dependency")
    return graph, order, lanes, groups


def requests(rows, ids, expenses):
    # Move forward to an explicit consumer, close at first use and discard
    # every candidate already covered by that interval.
    elapsed, candidates, result = 0, {}, deque()
    for key in ids:
        row = rows[key]
        if row.kind in USES and row.source in candidates:
            ready = candidates[row.source]
            result.append((row.source,key,ready,ns(elapsed+expenses[key]-ready)))
            candidates.clear()
        candidates[key] = elapsed
        elapsed = ns(elapsed+expenses[key])
    return result


def serial(requests_by_lane, ordinal, limits):
    heap, holds = [], []
    def push(lane, delay):
        if requests_by_lane[lane]:
            source, use, offset, duration = requests_by_lane[lane].popleft()
            heappush(heap,(ns(offset+delay),ordinal[source],lane,source,use,duration,delay))

    for lane in requests_by_lane:
        push(lane,0)
    busy = 0
    while heap:
        request, _, lane, source, use, duration, prior = heappop(heap)
        start = max(busy,request)
        busy = ns(start+duration)
        holds.append((source,use,request,start,busy,limits[lane]))
        push(lane,ns(prior+start-request))
    return holds


def windows(holds):
    """Sweep outstanding totals by due date. Count a later active holder only once."""
    remaining = Counter()
    epochs = {0}
    for _, _, available, begin, end, due in holds:
        need(0 <= available <= begin < end, "interval")
        epochs.update((available,end))
        remaining[due] += end-begin
    active = iter(holds)
    head = next(active,None)
    for t in sorted(epochs):
        while head and head[4] <= t:
            remaining[head[5]] -= head[4]-head[3]
            head = next(active,None)
        running = head and head[3] <= t
        consumed = t-head[3] if running else 0
        due = 0
        for deadline in sorted(remaining):
            due += remaining[deadline]
            demand = due-(consumed if running and head[5] <= deadline else 0)
            carry = head[4]-t if running and head[5] > deadline else 0
            if demand:
                yield [t,deadline,demand,carry,deadline-ns(t+demand+carry)]


def demand(rows, lanes, groups, costs, service, send):
    position = {k:i for i,k in enumerate(rows)}
    waits, holds, summaries = {}, [], {}
    for group in groups:
        queue = {l:requests(rows,lanes[l],costs) for l in group if l.split("/")[1] in FAMILIES}
        if not queue:
            continue
        for lane, seq in queue.items():
            need(len(seq) == L["protected_counts"][lane.split("/")[1]], "protected "+lane)
        limits = {l:rows[lanes[l][0]].seconds*SECOND for l in queue}
        batch = serial(queue,position,limits)
        first = batch[0][0]
        for hold in batch:
            source,use,ready,begin,end,_ = hold
            need(source not in waits, "overlapping producer")
            waits[source] = begin-ready
            send(["hold",service,*hold])
        checks = list(windows(batch))
        for detail in checks:
            send(["due",service,first,*detail])
        late = [d for d in checks if d[-1]<0]
        later = [d for d in checks if d[0]>0]
        summaries[first] = dict(lanes=list(queue), protected=len(batch), checks=len(checks),
            entry=[d for d in checks if not d[0]], later_min=min(later,key=lambda x:x[-1]),
            first_failure=late[0] if late else None, failed=len(late),
            max_wait=max(h[3]-h[2] for h in batch))
        holds += batch
    return waits, holds, summaries


def schedule(rows, graph, order, groups, lanes, costs, waits, holds):
    intervals = {}
    for key in order:
        release = max((intervals[d][1] for d in graph[key]),default=0)
        wait = waits.get(key,0)
        start = ns(release+wait)
        intervals[key] = [start,ns(start+costs[key]),wait]
    partitions = {}
    for key,r in rows.items():
        if r.lane.startswith(("debug/worker-","release/worker-","negative/controls")):
            need(intervals[key][0]>=partitions.get(r.lane,0), "worker overlap")
            partitions[r.lane] = intervals[key][1]
    need(len(partitions)==2*L["differential_workers"]+1, "worker lanes")
    for group in groups:
        need(len({intervals[lanes[lane][0]][0] for lane in group}) == 1, "not simultaneous")
    check_holds(rows,lanes,intervals,holds)
    return intervals


def check_holds(rows,lanes,intervals,holds):
    for source, use, _, enter, leave, _ in holds:
        base = intervals[lanes[rows[source].driver][0]][0]
        need((enter+base,leave+base) == (intervals[source][0],intervals[use][1]), "split permit "+source)


def hard_limit(name):
    preset,driver = name.split("/")
    key = {"guest_process":"release_process" if preset == "release" else "ordinary",
           "guest_process_managed":"managed",
           "native_console":preset+"_console", "native_executable":preset+"_executable"}.get(driver)
    return TARGETS[key] if key else (L["partitions_s"].get(driver),None)


def limits(used, hard, target):
    ns(used)
    return [None if n is None else ns(n*SECOND)-used for n in (hard,target)]


def metric(ids, rows, times, weights, start, end):
    # Sweep only exclusive service. An enclosing timer cannot double the
    # worker or memory charge of the children it contains.
    changes, total, peak, occupied, active, last = Counter(), 0, 0, 0, 0, start
    for key in ids:
        left, right, _ = times[key]
        need(start <= left < right <= end, "outside owner "+key)
        changes[left] += weights[key]
        changes[right] -= weights[key]
        total += weights[key]*(right-left)
    for at in sorted(changes):
        if active:
            occupied += at-last
        active += changes[at]
        peak = max(peak,active)
        last = at
    need(not active and last == end and ns(total) % MODEL["cpu_divisor"] == 0,"worker intervals")
    return dict(busy=occupied, idle=ns(end-start-occupied), worker=total,
                cpu=total//MODEL["cpu_divisor"], peak_bytes=ns(peak*MODEL["per_worker_bytes"]),
                max_permit_wait=max(times[k][2] for k in ids),
                files_bytes=sum(sum(rows[k].files.values()) for k in ids),
                stream_bytes=sum(sum(n or 0 for n in rows[k].streams.values()) for k in ids))


def summarize(rows, lanes, groups, times, service, fifo, send):
    results = {}
    weights = {k:(L["build_workers"] if r.kind == "build-stage" else
                  slots(rows[lanes[r.driver][0]].props,L["workers"][r.lane.split("/")[0]])
                  if r.driver in lanes else 1) for k,r in rows.items()}

    def report(scope, name, start, end, hard, target=None):
        slack, gap = limits(end-start,hard,target)
        send([scope,service,fifo,name,start,end,slack,gap])
        need(name not in results,"duplicate charge "+name)
        status = ("unknown" if slack is None else "hard" if slack <= 0 else
                  "review" if gap is not None and gap<0 else "fit")
        results[name] = dict(scope=scope,start=start,end=end,elapsed=end-start,slack=slack,target=gap,
                             sensitivity=status)
        return results[name]

    for batch in groups:
        for lane in batch:
            keys = lanes[lane]
            driver = rows[keys[0]]
            hard,target = hard_limit(lane)
            need(hard is None or driver.seconds == hard, lane)
            start, end = times[keys[0]][0], times[keys[-1]][1]
            result = report("suite",lane,start,end,driver.seconds,target)
            result.update(metric(keys,rows,times,weights,start,end))
            eligible = max(times[d][1] for d in driver.after)
            result.update(prestart=ns(start-eligible),processors=weights[keys[0]],
                          cost_hint=driver.props.get("COST"))
            result.update(publication=end-MODEL["drain_ns"],cleanup=MODEL["drain_ns"])
            if lane.split("/")[1] in ("guest_process","guest_process_managed"):
                methods = [k for k in keys if rows[k].kind=="process-method"]
                published, = [k for k in keys if rows[k].kind=="process-publication"]
                need(methods[0]==keys[1] and published==keys[-2] and
                     len(methods)==(1 if lane.endswith("_managed") else 27), "process extent")
                report("body",lane+"/body",times[methods[0]][0],times[published][1],driver.seconds,target)
            if driver.seconds is None and lane.split("/")[0] in ("dev","sanitize"):
                result["if_matched_slack"] = L["matched_fallback_s"]*SECOND-(end-start)
    for preset in ("dev","sanitize"):
        for family, drivers, ceilings in (
                ("process", ("guest_process","guest_process_managed"), TARGETS["combined"]),
                ("bodies", ("guest_process/body","guest_process_managed/body"), TARGETS["combined"]),
                ("lift", ("lift_general","lift_cyclic_state","lift_writable_code"), (L["lift_ceiling_s"],None))):
            spans = [results[preset+"/"+d] for d in drivers]
            need(all(a["end"]<=b["start"] for a,b in pairwise(spans)), "lock order")
            amount = sum(s["elapsed"] for s in spans)
            report("sum",preset+"/"+family,0,amount,*ceilings)
    starts, per_job = {}, defaultdict(list)
    for key,r in rows.items():
        per_job[r.job].append(key)
        if r.kind == "job" and r.acquisition == "in-process":
            starts[r.job] = times[key][0]
    for key,r in rows.items():
        name = r.job
        if r.kind == "job-result" and name in starts:
            left,right = starts[name],times[key][1]
            result = report("job",name,left,right,L["job_seconds"].get(name))
            result.update(metric(per_job[name],rows,times,weights,left,right))
            result["max_prestart"] = max((results[l]["prestart"] for l,v in lanes.items()
                                          if rows[v[0]].job == name),default=0)
    end = max(t[1] for t in times.values())
    allocation = report("allocation","all",0,end,L["synthetic"]["allocation_s"])
    allocation.update(metric(rows,rows,times,weights,0,end))
    allocation["max_prestart"] = max(results[j]["max_prestart"] for j in starts)
    allocation["preparation_jobs"] = len(starts)
    allocation["endpoints"] = [k for k,t in times.items() if t[1]==end]
    allocation["service"] = service
    # No inference from an absent target or an unbounded interval.
    return results


def work(rows, profile):
    missing = [r.rid for r in rows.values() if r.launched and r.seconds is None]
    need(Counter(rows[key].kind for key in missing) ==
         {"driver":69,"process-call":6,"command-complete":5,"build-stage":1}, "missing helpers")
    streams = Counter()
    for r in rows.values():
        streams.update({key:n or 0 for key,n in r.streams.items()})
    differential = Counter()
    workers = Counter()
    for row in rows.values():
        if row.kind in ("differential-call","negative-call"):
            need(row.seconds in L["differential_s"].values() and row.cleanup==SECOND,"helper scope")
            if row.kind == "differential-call":
                workers[row.lane] += 1
            differential[row.seconds] += 1
    need(differential == {1:2,10:482,180:727,360:410}, "window population")
    need(sum(r.kind=="upload" for r in rows.values()) == (37 if profile=="parent" else 30), "transfer")
    need(sum(r.kind=="shared" for r in rows.values()) == 5, "fixture ownership")
    return dict(classes=dict(Counter(map(category,rows.values()))), streams=dict(streams), unresolved=missing,
                filters=dict(Counter(r.kind for r in rows.values() if category(r)=="blocked")),
                deadlines=dict(Counter(str(r.seconds) for r in rows.values() if r.launched)),
                differential={str(k):v for k,v in differential.items()}, partitions=dict(workers))


def canonical_rows(rows, timelines):
    for key, row in rows.items():
        window = -1 if row.seconds is None else ns(row.seconds*SECOND)
        yield [key,row.job,category(row),row.acquisition,window,row.cleanup,sum(row.files.values()),
               sum(n or 0 for n in row.streams.values()),[times[key] for times in timelines]]


def check_profiles(rows, profile, inventory, output, save):
    graph, order, lanes, groups = placement(rows,inventory["locks"])
    summary = work(rows,profile)
    timelines = []
    coverage = {}
    with gzip.open(output/(profile+"-fifo.gz")) as src:
        stream = lines(src)
        def send(item):
            need(encode(item)+b"\n" == next(stream),"plan "+str(item[:4]))
        for level in MODEL["service_ns"]:
            costs = {k:duration(r,level) for k,r in rows.items()}
            for fifo in (False,True):
                label = ("upper" if level == max(MODEL["service_ns"]) else "nominal")+("-fifo" if fifo else "-free")
                waits,holds,checks = demand(rows,lanes,groups,costs,level,send) if fifo else ({},[],{})
                intervals = schedule(rows,graph,order,groups,lanes,costs,waits,holds)
                timelines.append(intervals)
                totals = summarize(rows,lanes,groups,intervals,level,fifo,send)
                save(profile,label,totals,checks)
                coverage[label] = dict(allocation=totals["all"],protected=len(holds),windows=checks,
                                       hard=[k for k,v in totals.items() if v["sensitivity"]=="hard"],
                                       review=[k for k,v in totals.items() if v["sensitivity"]=="review"])
        need(next(stream,None) is None,"extra account")
    with gzip.open(output/(profile+"-rows.gz")) as observed:
        for raw, desired in zip(lines(observed),canonical_rows(rows,timelines),strict=True):
            need(raw == encode(desired)+b"\n","occurrence timing "+desired[0])
    need(coverage["nominal-fifo"]["hard"] == [] and coverage["upper-fifo"]["hard"], "stress")
    return dict(summary,scenarios=coverage,actual="blocked-unknown")
