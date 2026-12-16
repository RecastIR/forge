"""Reopen the immutable reviewed publication, separate from the current receipts."""
from collections import Counter
from copy import deepcopy
import gzip
from io import BytesIO

from wire import (AMEND, AMENDMENT, CASES, CLAIMS, CLAIMS_FREEZE, FREEZE, HERE, MIB, OWNERSHIP,
                  OWNERSHIP_FREEZE, SELF, SOURCES, encode, file, git, lines, need, parse, sha)

OLD = AMEND["reviewed"]
MANIFEST = "SHA256SUMS"


def original(name, revision=OLD):
    ref = f"{revision}:{SELF}/evidence/{name}"
    need(0<int(git("cat-file","-s",ref))<=8*MIB, "reviewed member bound")
    return git("show",ref)


def binding():
    base = SOURCES["roles"]["candidate"]["commit"]
    bind_review(base, FREEZE, AMEND, AMENDMENT, "amendment")
    bind_review(base, AMENDMENT, OWNERSHIP, OWNERSHIP_FREEZE, "ownership")
    bind_review(base, OWNERSHIP_FREEZE, CLAIMS, CLAIMS_FREEZE, "claims")
    policy = str(SELF.parent/"tool-r7-q3/settlement.md")
    need(sha(git("show",base+":"+policy))==AMEND["settlement_policy"]==sha(file(SELF.parent/"tool-r7-q3/settlement.md")),
         "deadline policy")


def bind_review(base, prior, spec, freeze, stem):
    reviewed = spec["reviewed"]
    need(git("show","-s","--format=%T %P",reviewed).decode().split()==[spec["tree"],spec["measured"]]
         and git("merge-base","--all",base,reviewed).decode().split()==[base]
         and git("merge-base",prior,spec["measured"]).decode().strip()==prior,"reviewed lineage "+stem)
    need(git("rev-parse",freeze+"^").decode().strip()==reviewed and
         git("merge-base",freeze,"HEAD").decode().strip()==freeze,"freeze lineage "+stem)
    files = git("diff","--name-only",reviewed,freeze).decode().splitlines()
    need(files==[str(SELF/(stem+ext)) for ext in (".json",".md")],"freeze membership "+stem)
    for path in files:
        need(file(HERE/path.split("/")[-1])==git("show",freeze+":"+path),"changed freeze "+path)
    manifest = original(MANIFEST,reviewed)
    need(sha(manifest)==spec["manifest"],"reviewed manifest "+stem)
    members = git("ls-tree","--name-only",reviewed+":"+str(SELF)+"/evidence").decode().splitlines()
    need(len(members)==17 and MANIFEST in members and
         manifest==b"".join((sha(original(n,reviewed))+"  "+n+"\n").encode() for n in members if n!=MANIFEST),
         "reviewed evidence "+stem)


def expanded(name):
    with gzip.GzipFile(fileobj=BytesIO(original(name))) as stream:
        yield from lines(stream,limit=8*MIB)


def reconcile_dispatch(current,rows):
    """Identify the reviewed defects from launch and event facts, never the old verdict."""
    names = {case[0] for case in CASES["cases"]}
    raw = list(expanded("dispatch.gz"))
    need(len(raw)==113 and sha(b"".join(raw))==AMEND["expanded"] and
         sha(original("dispatch.gz"))==AMEND["dispatch"],"reviewed dispatch")
    original_cases = {}
    for line in raw:
        record = parse(line,True)
        name = record["id"]
        if name in names:
            need(name not in original_cases,"duplicate original "+name)
            original_cases[name] = record
    need(names==current.keys()==original_cases.keys(),"named cases")
    stops,omissions = {},{"confirmed":[],"held":[]}
    reconciliation = {}
    totals = Counter()
    driver = "dev/native_console#0"
    for name,before in original_cases.items():
        old = before["data"]
        new = current[name]["data"]
        disposition = before["summary"]["settlement"]
        summary = current[name]["summary"]
        need(disposition==new["q4a"]==summary["settlement"],"changed original disposition "+name)
        for key in ("decision","occurrence","semantic","capacity","completeness","clearance","closed"):
            need(before["summary"][key]==summary[key],"original "+key+" "+name)
        for key in ("checks","launches","authority","continuation","nonstarts","assertion_passed"):
            need(old[key]==new[key],"changed original "+key+" "+name)
        need(before["source"]==current[name]["source"],"stimulus "+name)
        facts = {label:(start,end) for label,start,end in old["events"]}
        started = "handoff" in facts
        owners = [r for r in new["retirements"] if r[0]==driver]
        need(len(owners)==int(started),"driver count "+name)
        if not started:
            need(name=="time-overflow" and not new["retirements"],"unstarted charge")
            totals["unstarted"] += 1
            continue
        owner, = owners
        totals[owner[4]] += 1
        need(owner[4]==("open" if name=="child-open" else "confirmed"),"driver retirement "+name)
        if "driver_cleanup" not in facts:
            omissions[disposition].append(name)
            reconciliation[name] = dict(q4a=disposition,launches=len(old["launches"]),driver=owner,
                                        aggregate=summary["settlement"],costs=new["costs"])
        else:
            need(tuple(owner[2:4])==facts["driver_cleanup"],"moved original cleanup "+name)
        if name=="grant-minus-ms":
            need(facts["message"][0]==100000000000 and old["checks"][-1][2]==237001000000
                 and not old["launches"] and facts["companion_cleanup"]==(237001000000,237101000000)
                 and owner[2:4]==[237001000000,237101000000] and
                 new["costs"]["retirement_wall_ns"]==100000000 and
                 new["costs"]["retirement_worker_ns"]==200000000,"refusal accounting")
        if name in AMEND["baseline"]["stops"]:
            launch, = [r for r in old["launches"] if r[0]=="dev/native_console#1580"]
            if name.startswith("command"):
                required = launch[1]+rows[launch[0]].seconds*10**9
                need(required==launch[2],"command cutoff")
            else:
                suite = "dev/guest_stack#0" if name=="companion-late" else driver
                required = facts["message"][0]+rows[suite].seconds*10**9
            prior, = [at for at,_,op in old["queue"] if op=="stop"]
            stops[name] = [required,prior,prior-required]
            need(new["stop"][0]==required and new["watchdogs"][0][3]==summary["decision"][3],
                 "corrected watchdog "+name)
    need(dict(stops=stops,omissions=omissions)==AMEND["baseline"],"reviewed observations")
    need(totals=={"confirmed":35,"open":1,"unstarted":1},"dispositions")
    return dict(stops=stops,omissions=reconciliation,totals=dict(totals))


def compare_participants(source):
    """Rebuild every Q5b.1 line by reversing only the ownership addition."""
    reviewed = OWNERSHIP["reviewed"]
    prior = original("dispatch.gz",reviewed)
    need(sha(prior)==OWNERSHIP["dispatch"],"Q5b.1 dispatch")
    with gzip.GzipFile(fileobj=BytesIO(prior)) as stream:
        before = list(lines(stream,limit=8*MIB))
    need(len(before)==144 and sha(b"".join(before))==OWNERSHIP["expanded"],"Q5b.1 records")
    with gzip.open(source/"dispatch.gz") as stream:
        for raw, old in zip(lines(stream,limit=8*MIB),before,strict=True):
            row = parse(raw,True)
            del row["data"]["participants"], row["seal"]
            row["summary"]["ledger"] = sha(encode(row["data"]))
            row["seal"] = sha(encode(row))
            need(encode(row)+b"\n"==old,"changed Q5b.1 dispatch "+row["id"])


def compare_published(source, directory, result, names):
    """Require the reviewed Q5b.2 bytes and decisions apart from the new claim controls."""
    reviewed = CLAIMS["reviewed"]
    prior = original("dispatch.gz",reviewed)
    need(sha(prior)==CLAIMS["dispatch"],"Q5b.2 dispatch")
    with gzip.GzipFile(fileobj=BytesIO(prior)) as stream:
        before = b"".join(lines(stream,limit=8*MIB))
    with gzip.open(source/"dispatch.gz") as stream:
        after = b"".join(lines(stream,limit=8*MIB))
    need(sha(before)==CLAIMS["expanded"] and after==before,"changed Q5b.2 dispatch")
    for name in ["events.jsonl",*names]:
        need(file(source/name,8*MIB)==original(name,reviewed),"changed Q5b.2 bytes "+name)

    raw = original("verdict.json",reviewed)
    need(sha(raw)==CLAIMS["verdict"],"Q5b.2 verdict")
    current = deepcopy(result["dispatch"])
    need(set(current["ownership"].pop("claims"))=={case+"/"+change for case,change,_ in CLAIMS["controls"]},
         "claim control inventory")
    need(encode(current)==encode(parse(raw,True)["dispatch"]),"changed Q5b.2 dispatch decisions")
    if result["scope"]=="full":
        with gzip.open(directory/"ledger.jsonl.gz") as src:
            need(sha(b"".join(lines(src)))==CLAIMS["ledger"],"changed Q5b.2 ledger")


def preserved(source,directory,result):
    names = ["history.json","history.gz"]
    need(file(source/"events.jsonl").startswith(original("events.jsonl")),"changed original stimuli")
    if result["scope"]=="full":
        names.extend(profile+"-"+kind+".gz" for profile in ("parent","jump") for kind in ("fifo","rows"))
    compare_participants(source)
    for name in names:
        need(file(source/name,8*MIB)==original(name)==original(name,OWNERSHIP["reviewed"]),"changed bytes "+name)
    need(file(source/"events.jsonl")==original("events.jsonl",OWNERSHIP["reviewed"]),"changed Q5b.1 stimuli")
    compare_published(source,directory,result,names)
    prior = parse(original("verdict.json"),True)
    for key in ("historical","controls","contradictory","additional"):
        need(encode(result[key])==encode(prior[key]),"changed "+key)
    for profile,summary in result["profiles"].items():
        need(encode(summary)==encode(prior["profiles"][profile]),"changed profile "+profile)
    if result["scope"]=="full":
        need(encode(result["planning"])==encode(prior["planning"]),"changed planning")
        with gzip.open(directory/"ledger.jsonl.gz") as src:
            unchanged = b"".join(line for line in lines(src) if parse(line)[1]!="dispatch")
        need(unchanged==b"".join(line for line in expanded("ledger.jsonl.gz") if parse(line)[1]!="dispatch"),
             "changed planning ledger")
    return names
