"""Render a private input stream without supplying any expected decisions."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))

from wire import AMEND, CASES, encode, need


def events():
    base = CASES["defaults"]
    sources = {}
    for name, change, *_ in CASES["cases"]:
        need(len(change) == (name != "known-fit") and change.keys() <= base.keys(), "single cause")
        need(name not in sources and all(base[k] != v for k,v in change.items()), name)
        sources[name] = base | change
        yield dict(id=name+"/intact", event=base)
        yield dict(id=name, event=sources[name])
    for name, source, change, *_ in CASES["challenges"]:
        yield dict(id=name+"/intact", event=base)
        yield dict(id=name+"/honest", event=sources[source])
        yield dict(id=name, event=sources[source], change=change)


    for name, original, patch, *_ in AMEND["cases"]:
        event = sources[original] | patch
        if event.get("waiter"):
            event["wait"] = AMEND["waiter"]
        sources[name] = event
        yield dict(id="q5b1/"+name,event=event)
    for name, original, *_ in AMEND["challenges"]:
        yield dict(id="q5b1/"+name+"/intact",event=sources[original])
        yield dict(id="q5b1/"+name,event=sources[original],change=name)


def render(path):
    with path.open("xb") as stream:
        for case in events():
            stream.write(encode(case)+b"\n")


def observations(target):
    """Extract facts from retained Git objects. No policy comparisons."""
    import gzip
    from decimal import Decimal
    from io import BytesIO
    import json
    from wire import BASE, MIB, blob, parse, write

    raw = blob("history","docs/research/application-workloads/a2-rec2b1c/inventory.json.gz")
    with gzip.GzipFile(fileobj=BytesIO(raw)) as stream:
        raw = stream.read(MIB+1)
        need(len(raw)<=MIB,"inventory")
    profiles = json.loads(raw,parse_float=Decimal)["profiles"]
    cases = {}
    for label in ("console","corrected"):
        sample = profiles[label]
        methods = [[dict(name=r[0],code=r[1],us=r[-1]) for r in m["commands"]]
                   for m in sample["methods"].values()]
        cases[label] = dict(ms=int((1000*sample["seconds"]).to_integral_exact()),methods=methods)
    base = str(BASE/"tool-r7-q3b-v0")+"/"
    steps = parse(blob("preparation",base+"preparation.json"))
    write(target,dict(profiles=cases,steps=[[s["id"],s["parent"] or ""] for s in steps]))


if __name__ == "__main__":
    directory = Path(sys.argv[1])
    render(directory/"events.jsonl")
    observations(directory/"history.json")
