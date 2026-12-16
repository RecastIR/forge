"""Independent readback. This entry point never loads the fixture writers or invokes Go."""
import gc
import gzip
import hashlib
import os
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from admission import check_dispatch
from baseline import preserved
from bindings import Inputs, clean, files_under, impact, revision
from controls import planning_controls, receipt_controls
from history import verify_history
from inventory import contradictory, reconcile
from planning import check_profiles
from wire import (AMEND, AMENDMENT, CASES, CLAIMS, CLAIMS_FREEZE, FREEZE, HERE, MIB, OWNERSHIP,
                  OWNERSHIP_FREEZE, SELF, SOURCES, encode, file, git, lines, load, need, sha,
                  trusted_root, write)

CORE = {"events.jsonl","dispatch.gz","history.json","history.gz"}
DETAIL = {p+"-"+k+".gz" for p in ("parent","jump") for k in ("fifo","rows")}
READBACK = {"ledger.jsonl.gz","verdict.json"}


def identity():
    commit,tree = git("log","-1","--format=%H %T","--",str(SELF)+"/*.py",str(SELF)+"/*.go").decode().split()
    need(git("merge-base",FREEZE,commit).decode().strip()==FREEZE,"implementation parent")
    need(commit!=AMENDMENT and git("merge-base",AMENDMENT,commit).decode().strip()==AMENDMENT,"amendment ancestry")
    need(commit!=OWNERSHIP_FREEZE and git("merge-base",OWNERSHIP_FREEZE,commit).decode().strip()==OWNERSHIP_FREEZE,
         "ownership ancestry")
    need(commit!=CLAIMS_FREEZE and git("merge-base",CLAIMS_FREEZE,commit).decode().strip()==CLAIMS_FREEZE,
         "claims ancestry")
    return dict(measured=commit,tree=tree,freeze=FREEZE,candidate=revision("candidate"),
                claims=CLAIMS_FREEZE,claims_sha256=sha(file(HERE/"claims.json")),
                q5b2=CLAIMS["reviewed"],q5b2_manifest=CLAIMS["manifest"],
                ownership=OWNERSHIP_FREEZE,ownership_sha256=sha(file(HERE/"ownership.json")),
                q5b1=OWNERSHIP["reviewed"],q5b1_manifest=OWNERSHIP["manifest"],
                amendment=AMENDMENT,amendment_sha256=sha(file(HERE/"amendment.json")),
                reviewed=AMEND["reviewed"],reviewed_manifest=AMEND["manifest"],
                q5a=revision("q5a"),reader=revision("reader"),source_map=sha(file(HERE/"sources.json")))


def describe(path):
    blob = file(path,8*MIB)
    stats = dict(bytes=len(blob),sha256=sha(blob))
    if path.suffix == ".gz":
        n = size = 0
        h = hashlib.sha256()
        with gzip.open(path) as stream:
            for row in lines(stream):
                size += len(row)
                n += 1
                h.update(row)
        stats.update(uncompressed=size, lines=n, canonical=h.hexdigest())
    return stats


def index(root, names):
    need(files_under(root,len(names)) == set(names), "inventory "+root.name)
    return {key:describe(root/key) for key in sorted(names)}


def relocated(source):
    trusted_root(source)
    need(source.parts[-2:] == ("relocated","bundle") and
         not os.path.lexists(source.parents[1]/"generated"),"producer still present")


def seal(root, scope):
    generated = root/"generated"
    write(root/"producer.json",index(generated,CORE if scope=="focused" else CORE|DETAIL))
    (root/"relocated").mkdir()
    generated.rename(root/"relocated/bundle")
    relocated(root/"relocated/bundle")


def check(source, directory, scope, args):
    inputs = Inputs(args)
    relocated(source)
    names = CORE if scope=="focused" else CORE|DETAIL
    producer = index(source,names)
    need(producer == load(source.parents[1]/"producer.json"), "producer commitment")
    inputs.verify()
    need(not {"stimuli","fixtures","synthetic","campaign","mutations"}.intersection(sys.modules),
         "reader separation")
    result = dict(version=1,scope=scope,source=identity(),producer=producer,
                  q4a=SOURCES["q4a_verdicts"], q5a=sha(file(inputs.records/"verdict.json")),
                  replay_index=sha(file(inputs.replay/"index.json")),
                  synthetic="review-only",host=CASES["planning"]["actual"],clearance=False,
                  qualification="denied", profiles={}, planning={})
    result["historical"] = verify_history(source)
    summaries = result["profiles"]
    success, summaries["witness"] = reconcile(inputs,"witness")
    failed, summaries["watchdog"] = reconcile(inputs,"watchdog")
    need(list(success)==list(failed) and all(r.plan_hash == failed[k].plan_hash
         for k,r in success.items()), "different witness plans")
    result["contradictory"] = contradictory(inputs, failed, summaries["watchdog"])
    del success, failed
    directory.mkdir()
    with (directory/"ledger.jsonl.gz").open("xb") as raw, \
            gzip.GzipFile(filename="",mode="wb",fileobj=raw,mtime=0) as ledger:
        def save(profile, scenario, totals, windows):
            for account, entry in totals.items():
                ledger.write(encode([profile,scenario,account,entry])+b"\n")
        for profile in (("parent",) if scope=="focused" else ("parent","jump")):
            rows, summary = reconcile(inputs,profile)
            summaries[profile] = summary
            if profile=="parent":
                result["dispatch"] = check_dispatch(rows,source)
                result["controls"] = planning_controls(rows,result["contradictory"])
                result["additional"] = receipt_controls(source)
                for name,entry in result["dispatch"]["outcomes"].items():
                    ledger.write(encode(["parent","dispatch",name,entry])+b"\n")
            if scope!="focused":
                result["planning"][profile] = check_profiles(rows,profile,summary,source,save)
            del rows
            gc.collect()
    result["preserved"] = preserved(source,directory,result)
    result["ledger"] = describe(directory/"ledger.jsonl.gz")
    need(index(source,names)==producer,"input changed")
    relocated(source)
    clean(inputs.checkout)
    clean(Path.cwd())
    write(directory/"verdict.json",result)
    print("reader",sha(file(directory/"verdict.json")),result["ledger"]["canonical"])


def binding(directory,args):
    inputs = Inputs(args)
    inputs.verify()
    status = impact()
    status.update(head=git("rev-parse","HEAD").decode().strip(),
                  tree=git("rev-parse","HEAD^{tree}").decode().strip(),identity=identity())
    write(directory/"impact.json",status)
    print(status["head"],status["tree"],sha(encode(status)))


def compare(directory, first, second, replay):
    need(len({first,second,replay}) == 3,"independent roots")
    for root,mode in ((first,"full"),(second,"full"),(replay,"replay")):
        trusted_root(root)
        run = load(root/"resources.json")
        need(run["mode"]==mode and run["complete"] and
             load(root/"impact.json")["identity"]==identity(),"cohort")
    result = {}
    for root in (first,second):
        src = root/"relocated/bundle"
        relocated(src)
        need(index(src,CORE|DETAIL) == load(root/"producer.json"), "source inventory")
    for names, paths in ((CORE|DETAIL,[r/"relocated/bundle" for r in (first,second)]),
                         (READBACK,[r/"readback" for r in (first,second,replay)])):
        reference = index(paths[0], names)
        for path in paths[1:]:
            need(index(path,names) == reference,"index disagreement")
            for name in names:
                need(file(path/name,8*MIB) == file(paths[0]/name,8*MIB), "bytes "+name)
        result.update(reference)
    need(file(replay/"reopened.json") == file(second/"producer.json"),"relocated input")
    verdict = load(replay/"readback/verdict.json")
    need(verdict["scope"]=="full" and verdict["source"]==identity() and
         verdict["producer"] == load(second/"producer.json"),"replay identity")
    write(directory/"comparison.json",dict(version=1,identity=identity(),files=result,
        producer_runs=2,independent_reads=3,original_absent=True))
    print("comparison",sha(file(directory/"comparison.json")))


def main():
    mode, *args = sys.argv[1:]
    if mode == "bind":
        binding(Path(args[0]),args[1:])
    elif mode == "seal":
        seal(Path(args[0]),args[1])
    elif mode == "read":
        root, source = map(Path,args[:2])
        check(source,root/"readback",args[2],args[3:])
        write(root/"reopened.json",load(source.parents[1]/"producer.json"))
    elif mode == "compare":
        compare(*map(Path,args))
    else:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
