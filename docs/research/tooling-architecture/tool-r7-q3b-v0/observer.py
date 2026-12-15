"""Independent scripted observer input. No process lookup, wait or signal."""

MISSING = {"no-room", "launch", "before", "pre-cancel"}


def witness(name):
    phase, key = name.split("/")
    # Each row uses a fresh virtual namespace. Identity survives PID recycling.
    if key in MISSING:
        result = dict(id=name, kind="synthetic", identities=[], events=[], final=[])
        if key == "no-room":
            result.update(boundary_ns=2_000_000, cutoff_ns=0, retiring_ns=0, budget_ns=0, start_ns=[])
        return result
    group, session = 41, 17 if phase.startswith("T") else 41
    targets = [41, 42] if key in ("child", "survivor", "denied-stop", "writer", "exhausted") else [41]
    births = {pid: f"{name}@{pid}" for pid in targets}
    identities = [dict(pid=p, birth=births[p], group=group, session=session) for p in targets]
    events = ["ready"]
    if key == "continued":
        events += ["stopped", "nonterminal", "continued"]
    if key == "delayed":
        events += ["finish"]
    if key == "race":
        events += ["cancel", "exit"]
    if len(targets) == 2:
        events += ["writer-ready"]
        if key == "child":
            events += ["writer-finish", "leader-exit"]
        elif key == "writer":
            events += ["leader-exit", "drain-timeout"]
        else:
            events += ["leader-exit", "survivor"]
    final = []
    for pid in targets:
        result = {"missing": "unavailable", "reused": "occupied", "exhausted": "unresolved",
                  "writer": "unresolved"}.get(key, "absent")
        final.append(dict(pid=pid, birth=births[pid], result=result,
                          observed="different" if result == "occupied" else None))
    result = dict(id=name, kind="synthetic", identities=identities, events=events, final=final)
    # The normal scripts advance ten microseconds per operation. Cancellation
    # retires at the first poll, before it consumes an observation interval.
    if phase.startswith("T"):
        result.update(boundary_ns=15_000_000_000, cutoff_ns=10_000_000_000,
                      retiring_ns=30_000 if key == "cancel" else 40_000,
                      budget_ns=5_000_000_000, start_ns=[10_000, 20_000])
    if key in ("acquire", "exhausted", "exit-race"):
        # Q3b.1 virtual clock from the fixture contract, origin before open.
        result["boundary_ns"] = 5_002_000_000
        result["cutoff_ns"] = 2_000_000
        result["start_ns"] = [10_000, 3_000_000 if key == "acquire" else 20_000]
        result["retiring_ns"] = 3_010_000 if key == "acquire" else 2_000_000
        result["budget_ns"] = 4_998_990_000 if key == "acquire" else 5_000_000_000
    if key == "exit-race":
        result["terminal_ns"] = 2_000_000
    return result
