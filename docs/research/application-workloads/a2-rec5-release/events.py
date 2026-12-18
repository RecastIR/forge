"""Read the final notifying attempt in isolation. Earlier passes are never evidence."""


def require(ok, message):
    if not ok:
        raise ValueError(message)


def settled(trace, report):
    raw, attempts, current = [], [], None
    for line in trace.splitlines(keepends=True):
        if not line.startswith(b"@"):
            raw.append(line)
            if current is not None:
                require(current[0] == 1 and line[:1].isdigit(), "unexpected notification")
                current[1].append(("bound", tuple(map(int, line.split()[:3]))))
            continue
        tag, *fields = line.decode("ascii").split()
        values = tuple(map(int, fields))
        if tag == "@attempt":
            require(current is None and not raw and values in ((0,), (1,)), "mixed attempts")
            current = (values[0], [])
        elif tag in ("@discard", "@settled"):
            require(current is not None and values == (current[0],), "unpaired attempt")
            attempts.append((*current, tag))
            current = None
        else:
            require(current is not None, "event outside attempt")
            current[1].append((tag[1:], values))
    require(b"".join(raw) == report, "instrumentation changed observer output")
    require(current is None and len(attempts) >= 2 and attempts[-1][::2] == (1, "@settled")
            and attempts[-2][::2] == (0, "@settled")
            and all(a == 0 and end == "@discard" for a, _, end in attempts[:-2]), "unsettled attempt")
    return len(attempts), attempts[-1][1]


def rows(events, tag, caller=None):
    return [row for kind, row in events if kind == tag and (caller is None or row[0] == caller)]


def calls(events, caller, sites, slot, *, reverse=False):
    """Require exactly one matching discovery and one fresh proof per site."""
    order = sites[::-1] if reverse else sites
    expected = [(caller, pc, slot) for pc in sites]
    require(rows(events, "proved", caller) == expected, "provisional slot or order")
    require(rows(events, "final", caller) == [(caller, pc, slot) for pc in order],
            "final certificates")
    require([r for r in rows(events, "bound", caller) if r[1] in sites] == expected, "bindings")
    start = rows(events, "begin", caller)
    check = rows(events, "recheck", caller)
    require([pc for _, pc, _ in start] == sites and check == (start[::-1] if reverse else start),
            "different dependency cut")
    walks = [r for r in rows(events, "walk") if r[0] in sites]
    require([r[0] for r in walks] == sites + order, "query order or extra query")
    for pc, states, edges, target, offset in walks:
        require(states == edges == 9 + 7 * sites.index(pc) and target == slot and offset == -96,
                f"saved provenance or budget at {pc:x}")
    frames = [r for r in rows(events, "frame") if r[0] in sites]
    require([r[0] for r in frames] == sites + order, "missing frame")
    for pc, _, count, edges, rsp, floor, disp in frames:
        require(0 < count <= 1024 and 0 < edges <= 4096 and
                rsp == -152 and floor <= -96 and disp == 56, f"storage or budget at {pc:x}")
    return frames
