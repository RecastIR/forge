"""Model the writable-cell walk on the recorded graph and tag every premise an admission needs.

Tags, in the order the production walk tests a predecessor:
  G0  decided by a structural rule the walk already has
  G1  structural, but outside the instruction forms the walk accepts today
  S0  returning import with a declared read-only effect
  S1  returning import in the catalogue without that declaration
  S2  returning import outside the catalogue
  C   returning direct guest call: the whole callee cone must be clean
  R   returning indirect call whose own admission is another site's proof
  U   returning indirect transfer without a static candidate
  A   store through a computed pointer or of unknown extent
  W   store that overlaps the cell
"""

import sys
from collections import Counter, defaultdict

import census
import ledger
from ledger import require

BUDGET = 256
TAGS = ("G0", "G1", "S0", "S1", "S2", "C", "R", "U", "A", "W")
SCALAR = (1, 2, 4, 8)
INTEGER = ("mov", "movabs", "add", "sub", "and", "or", "xor", "inc", "dec", "neg", "not", "shl",
           "shr", "sar", "rol", "adc", "sbb")
REASONS = {"S1": "unproved returning call effects", "S2": "unproved returning call effects",
           "C": "unproved returning call effects", "R": "unproved returning call effects",
           "U": "unproved returning call effects", "W": "overlapping write"}


class Model:
    """One image with its census, caller index and per-position interference tags."""

    def __init__(self, image, sites, names, preserving):
        self.image, self.names, self.preserving = image, names, preserving
        self.site = {site["rva"]: site for site in sites}
        self.by_name = {identity[1]: identity for identity in image.imports.values()}
        self.body, self.origins, self.calls = defaultdict(list), defaultdict(list), {}
        self.cache, self.recorded = {}, set(image.starts)
        for pc in image.order:
            self.body[image.owner[pc]].append(pc)

        # Only code that the PE entry can reach supplies callers, as in entry-rooted recovery.
        self.reachable = self.closure([image.entry])
        for pc in image.order:
            row, owner = image.rows[pc], image.owner[pc]
            if owner not in self.reachable:
                continue

            if row["opcode"].startswith("CALL"):
                kind, detail, _ = self.callee(pc)
                if kind == "guest":
                    for target in detail:
                        self.origins[target].append(pc)
            elif row["opcode"].startswith(("JMP_", "JCC_")):
                # A direct jump into another function is a tail origin of that function.
                target = int(row["ordered_targets"], 16)
                if image.owner.get(target) == target != owner:
                    self.origins[target].append(pc)

    def callee(self, pc):
        """Import identity, guest entries or nothing, and whether another site's proof names it."""
        if pc in self.calls:
            return self.calls[pc]

        kind, detail = self.image.call(pc)
        answer = (kind, [detail] if kind == "guest" else detail, False)
        if kind == "indirect":
            site = self.site[pc]
            shape, target = site["shape"], site["target"]
            if shape.startswith("iat-"):
                answer = ("import", self.image.imports[int(site["field"], 16)], False)
            elif shape == "frame-reload" and target:
                answer = ("import", self.by_name[target], True)
            elif target and shape.startswith(("cell-", "table-")):
                answer = ("guest", [int(entry, 16) for entry in target.split(",")], True)
            else:
                answer = ("unknown", None, True)

        self.calls[pc] = answer
        return answer

    def service(self, identity):
        if identity in self.preserving:
            return "S0"
        return "S1" if identity in self.names else "S2"

    def tag(self, pc, cell):
        """The interference class of one position against an eight-byte cell, with a reason."""
        key = (pc, cell)
        if key not in self.cache:
            self.cache[key] = self._tag(pc, cell)
        return self.cache[key]

    def _tag(self, pc, cell):
        image = self.image
        row = image.rows[pc]
        if row["opcode"].startswith("CALL"):
            kind, detail, dependent = self.callee(pc)
            if kind == "unknown":
                return "U", "indirect call without a candidate"
            if dependent:
                return "R", f"indirect call admitted by its own site proof ({self.site[pc]['shape']})"
            if kind == "import":
                return self.service(detail), detail[1]
            return "C", f"{detail[0]:#x}"

        if row["opcode"] == "JMP64m" and row["edge"] == "IAT" and image.owner[pc] in self.recorded:
            identity = image.imports[image.rip(pc)]
            return self.service(identity), identity[1]
        if row["opcode"] == "JMP64m" and row["edge"] == "initial-iob":
            return "R", "tail through the cell"
        if row["opcode"] == "JMP64r" and row["edge"] == "unknown":
            return "U", "indirect jump without a candidate"

        store = image.store(pc)
        if store is None:
            return None, ""

        kind, detail, width = store
        words = row["assembly"].split(" #")[0].split(" ")
        mnemonic = words[1] if words[0] in ledger.PREFIXES and len(words) > 1 else words[0]
        plain = mnemonic == "mov" and row["mc_effects"].split()[0] == "-W" and width in SCALAR
        if kind == "image":
            if cell is not None and detail < cell + 8 and cell < detail + width:
                return "W", "overlapping write"
            if mnemonic in INTEGER or mnemonic.startswith("set"):
                return "G0", "disjoint image store"
            return "G1", "image store of an unmodelled form"
        if kind == "frame":
            return ("G0", "frame store") if plain else ("G1", "frame update outside scalar MOV")
        if kind == "frame-mov":
            return "G1", "frame store through MOV RBP, RSP"
        if kind == "repeated":
            return "A", "unknown write extent"
        return "A", "unknown store destination"

    def ordered(self, pc):
        """Predecessors in the production order: the sequential one, then branch sources."""
        sources = self.image.preds.get(pc, ())
        first = [source for source in sources
                 if source + int(self.image.rows[source]["size"]) == pc and
                 not self.image.rows[source]["opcode"].startswith("JMP")]
        return first + [source for source in sources if source not in first]

    def as_written(self, producer, cell):
        """The walk with today's checks and budgets, stopping at its first refusal."""
        image = self.image
        seen, work, edges = {producer}, [producer], 0

        def stop(reason, at):
            return reason, at, len(seen), edges

        while work:
            pc = work.pop()
            function = image.owner[pc]
            arrivals = []
            if pc == function:
                origins = self.origins.get(function, ())
                if function != image.entry and not origins:
                    return stop("independent or unknown caller", function)
                if function == image.entry and image.tls:
                    return stop("unproved pre-entry TLS callback effects", function)
                arrivals = [(site, False) for site in origins]

            arrivals += [(source, True) for source in self.ordered(pc)]
            for source, stepped in arrivals:
                tag, why = self.tag(source, cell) if stepped else (None, "")
                if tag not in (None, "G0", "S0"):
                    return stop(REASONS.get(tag, why), source)

                edges += 1
                if edges > BUDGET:
                    return stop("predecessor edge budget exhausted", source)
                if source in seen:
                    continue
                seen.add(source)
                if len(seen) > BUDGET:
                    return stop("predecessor position budget exhausted", source)
                work.append(source)
        return "proved", producer, len(seen), edges

    def prefix(self, producer):
        """The same walk without checks or budgets: everything that can run before the load."""
        image = self.image
        seen, work, edges, stepped = {producer}, [producer], 0, set()
        functions, independent, entered = set(), set(), False
        while work:
            pc = work.pop()
            function = image.owner[pc]
            arrivals = []
            if pc == function:
                functions.add(function)
                origins = self.origins.get(function, ())
                entered = entered or function == image.entry
                if function != image.entry and not origins:
                    independent.add(function)
                arrivals = list(origins)

            sources = image.preds.get(pc, ())
            stepped.update(sources)
            for source in arrivals + list(sources):
                edges += 1
                if source not in seen:
                    seen.add(source)
                    work.append(source)
        return seen, edges, stepped, functions, independent, entered

    def cone(self, positions):
        """Every function that a returning guest call among these positions can run."""
        entries = []
        for pc in positions:
            if self.image.rows[pc]["opcode"].startswith("CALL"):
                kind, detail, _ = self.callee(pc)
                if kind == "guest":
                    entries.extend(detail)
        return self.closure(entries)

    def closure(self, entries):
        """Functions reachable from these entries through calls, tails and known cell targets."""
        image = self.image
        seen, work = set(), list(entries)
        while work:
            function = image.owner[work.pop()]
            if function in seen:
                continue
            seen.add(function)
            for pc in self.body[function]:
                row = image.rows[pc]
                if row["opcode"].startswith("CALL"):
                    kind, detail, _ = self.callee(pc)
                    if kind == "guest":
                        work.extend(detail)
                elif row["opcode"].startswith(("JMP_", "JCC_")):
                    target = int(row["ordered_targets"], 16)
                    if image.owner.get(target) not in (None, function):
                        work.append(target)
                elif row["opcode"] == "JMP64m" and row["edge"] == "initial-iob":
                    work.extend(int(entry, 16) for entry in row["ordered_targets"].split(","))
        return seen

    def premises(self, stepped, cell):
        """Tagged positions that an admission has to discharge: the prefix and its callee cones."""
        positions = set(stepped)
        cone = self.cone(stepped)
        for function in cone:
            positions.update(self.body[function])

        tagged = {}
        for pc in positions:
            tag, _ = self.tag(pc, cell)
            if tag is not None:
                tagged[pc] = tag
        return tagged, cone, positions


def cell_sites(model):
    """Every transfer through a writable non-import cell: the producer and the cell."""
    image = model.image
    for pc in image.order:
        row = image.rows[pc]
        if row["opcode"] == "JMP64m" and row["edge"] == "initial-iob":
            yield pc, "cell-tail", pc, image.rip(pc)

        site = model.site.get(pc)
        if site and site["shape"].startswith("cell-"):
            require(len(site["producers"]) == 1, f"several loads reach {pc:#x}")
            yield pc, site["shape"], site["producers"][0], int(site["field"], 16)


def rank(values):
    """Average ranks, for a Spearman coefficient without external packages."""
    order = sorted(range(len(values)), key=values.__getitem__)
    ranks, at = [0.0] * len(values), 0
    while at < len(order):
        end = at
        while end + 1 < len(order) and values[order[end + 1]] == values[order[at]]:
            end += 1
        for index in order[at:end + 1]:
            ranks[index] = (at + end) / 2 + 1
        at = end + 1
    return ranks


def spearman(left, right):
    first, second = rank(left), rank(right)
    mean = (len(left) + 1) / 2
    top = sum((a - mean) * (b - mean) for a, b in zip(first, second, strict=True))
    spread = (sum((a - mean) ** 2 for a in first) * sum((b - mean) ** 2 for b in second)) ** 0.5
    return top / spread if spread else float("nan")


def measure(model):
    """One record per cell site with both walks and the tagged premises."""
    image = model.image
    records = []
    for pc, shape, producer, cell in cell_sites(model):
        reason, at, positions, edges = model.as_written(producer, cell)
        seen, visits, stepped, functions, independent, entered = model.prefix(producer)
        tagged, cone, everything = model.premises(stepped, cell)
        records.append({
            "image": image.name, "site": pc, "shape": shape, "cell": cell, "producer": producer,
            "function": image.label(image.owner[pc]), "refusal": reason, "at": at,
            "positions": positions, "edges": edges, "prefix": len(seen), "visits": visits,
            "functions": len(functions), "independent": len(independent), "entered": entered,
            "cone": len(cone), "premises": len(everything), "tags": Counter(tagged.values()),
            "tagged": tagged, "seen": seen})
    return records


def reloads(model):
    """Activation-local account of each Release frame reload."""
    image = model.image
    rows = []
    earlier = set()
    for pc, site in sorted(model.site.items()):
        if site["shape"] != "frame-reload":
            continue

        (load,) = site["producers"]
        values, stores, calls, crossed, opened = census.frame_values(image, load)
        tags = Counter(model.tag(at, None)[0] for at in crossed)
        del tags[None]
        cone = model.cone(crossed)
        rows.append({
            "site": pc, "load": load, "stores": sorted(stores), "opened": opened,
            "values": sorted(f"{kind}:{field}" for kind, field in values),
            "crossed": len(crossed), "calls": len(calls), "tags": tags, "cone": len(cone),
            "reloads": len(earlier & crossed),
            "stack": sum(image.rows[at]["classifier"] == "stack"
                         or ledger.writes_register(image, at, "rsp") for at in crossed)})
        earlier.add(pc)
    return rows


def crossings(model, pc):
    """Every returning call the walk from one site must cross, with the cone behind each."""
    image = model.image
    site = model.site[pc]
    cell = int(site["field"], 16)
    _, _, stepped, _, _, _ = model.prefix(site["producers"][0])
    plain = Counter(model.tag(at, cell)[0] for at in stepped
                    if not image.rows[at]["opcode"].startswith("CALL"))
    del plain[None]
    yield [image.name, f"{pc:#x}", "-", "-", "instructions", "walked prefix", 0,
           len(stepped), *(plain[tag] for tag in TAGS)]

    for at in sorted(stepped):
        if not image.rows[at]["opcode"].startswith("CALL"):
            continue

        tag, why = model.tag(at, cell)
        kind, detail, _ = model.callee(at)
        cone = model.closure(detail) if kind == "guest" else set()
        positions = [inner for function in cone for inner in model.body[function]]
        tags = Counter(model.tag(inner, cell)[0] for inner in positions)
        del tags[None]
        callee = image.label(image.owner[detail[0]]) if kind == "guest" else why
        yield [image.name, f"{pc:#x}", image.label(image.owner[at]), f"{at:#x}", tag, callee,
               len(cone), len(positions), *(tags[tag] for tag in TAGS)]


def main():
    names, preserving = ledger.catalogue()
    images = ledger.load()
    models = {name: Model(image, census.census(image), names, preserving)
              for name, image in images.items()}
    mode = sys.argv[1:] or ["--sites"]
    require(mode in (["--sites"], ["--summary"], ["--reloads"], ["--anchors"], ["--services"],
                     ["--switches"]),
            "usage: obligations.py [--sites | --summary | --reloads | --anchors | --services"
            " | --switches]")
    if mode == ["--anchors"]:
        print("image\tsite\tfunction\tcall\ttag\tcallee\tcone_functions\tcone_positions\t" +
              "\t".join(TAGS))
        for name, pc in (("Debug", 0x3c88), ("Release", 0x1749c)):
            for row in crossings(models[name], pc):
                print(*row, sep="\t")
        return

    if mode == ["--switches"]:
        # The reload proof reads the recorded graph of main. These are its computed jumps.
        print("image\tfunction\tjump\ttable\tcompare\tcompared\tbound\tentries\t"
              "entries_equal_bound_plus_one\tdistinct_targets\tsingle_path_from_compare\t"
              "reload_reads_compared_address")
        for name, model in models.items():
            image = model.image
            for pc in image.order:
                row = image.rows[pc]
                if row["opcode"] != "JMP64r" or not row["edge"].startswith("initial-rel32"):
                    continue

                def address(position):
                    """The memory operand as an image RVA, or as written when it is a frame."""
                    text = image.rows[position]["assembly"].split(" #")[0]
                    operand = text[text.index("[") + 1:text.index("]")]
                    return image.rip(position) if operand.startswith("rip") else operand

                # Back along the only predecessor to the bound check.
                at, single, reload = pc, True, None
                while not image.rows[at]["opcode"].startswith("CMP"):
                    single &= len(image.preds[at]) == 1
                    if image.rows[at]["opcode"] == "MOV32rm":
                        reload = address(at)
                    (at,) = image.preds[at][:1]
                text = image.rows[at]["assembly"].split(" #")[0]
                operand, bound = text[4:].rsplit(", ", 1)
                same = "-"
                if "[" in operand:
                    same = str(reload == address(at)).lower()
                    operand = "image dword" if "[rip" in operand else "frame dword"
                compared = operand
                targets = row["ordered_targets"].split(",")
                require(len(targets) == int(bound, 16) + 1 and single and same != "false",
                        f"the guard at {at:#x} does not account for the edges of {pc:#x}")
                print(name, image.label(image.owner[pc]), f"{pc:#x}", row["edge"].split("@")[1],
                      f"{at:#x}", compared, int(bound, 16), len(targets),
                      str(len(targets) == int(bound, 16) + 1).lower(), len(set(targets)),
                      str(single).lower(), same, sep="\t")
        return

    if mode == ["--services"]:
        print("image\tservice\ttag\tcall_sites_reachable_from_entry\ttail_jumps")
        for name, model in models.items():
            image = model.image
            calls, tails, tags = Counter(), Counter(), {}
            for pc in image.order:
                row = image.rows[pc]
                if image.owner[pc] not in model.reachable:
                    continue

                identity = None
                if row["opcode"].startswith("CALL"):
                    kind, detail, _ = model.callee(pc)
                    if kind == "import":
                        identity = detail
                        calls[identity[1]] += 1
                elif (row["opcode"] == "JMP64m" and row["edge"] == "IAT"
                      and image.owner[pc] in model.recorded):
                    identity = image.imports[image.rip(pc)]
                    tails[identity[1]] += 1
                if identity:
                    tags[identity[1]] = model.service(identity)

            for service in sorted(tags, key=lambda s: (tags[s], -calls[s] - tails[s], s)):
                print(name, service, tags[service], calls[service], tails[service], sep="\t")
        return

    if mode == ["--reloads"]:
        print("site\tload\treaching_stores\tvalues\tentry_open\tcrossed\tcalls\t" +
              "\t".join(TAGS) + "\tcone_functions\tearlier_reloads_crossed\t"
              "stack_pointer_writes_crossed")
        for row in reloads(models["Release"]):
            print(f"{row['site']:#x}", f"{row['load']:#x}",
                  ",".join(f"{store:#x}" for store in row["stores"]), ",".join(row["values"]),
                  str(row["opened"]).lower(), row["crossed"], row["calls"],
                  *(row["tags"][tag] for tag in TAGS), row["cone"], row["reloads"],
                  row["stack"], sep="\t")
        return

    measured = {name: measure(model) for name, model in models.items()}
    anchor = next(record for record in measured["Debug"] if record["site"] == 0x3c88)
    require((anchor["refusal"], anchor["at"], anchor["positions"], anchor["edges"]) ==
            ("unproved returning call effects", 0x42a3, 24, 23), "Debug anchor calibration")

    edges = set()
    settled, visits = ledger.reverse_closure(models["Debug"].image, 0x3c81, edges)
    require((len(settled), visits, len(edges)) == (282, 318, 314), "settled main calibration")

    if mode == ["--sites"]:
        print("image\tsite\tshape\tfunction\tas_written\tat\tpositions\tedges\tprefix_positions\t"
              "prefix_edges\tfunctions\tindependent\treaches_entry\tcone_functions\tpremises\t" +
              "\t".join(TAGS))
        for records in measured.values():
            for record in records:
                print(record["image"], f"{record['site']:#x}", record["shape"],
                      record["function"], record["refusal"], f"{record['at']:#x}",
                      record["positions"], record["edges"], record["prefix"], record["visits"],
                      record["functions"], record["independent"], str(record["entered"]).lower(),
                      record["cone"], record["premises"],
                      *(record["tags"][tag] for tag in TAGS), sep="\t")
        return

    print("image\tmeasure\tvalue")
    for name, records in measured.items():
        model = models[name]
        iob = [record for record in records if record["cell"] == records[0]["cell"]]

        def line(measure, value):
            print(name, measure, value, sep="\t")

        line("cell sites", len(records))
        line("sites on the most used cell", len(iob))
        for reason, count in sorted(Counter(record["refusal"] for record in records).items()):
            line(f"as written: {reason}", count)
        line("as written: admitted", sum(record["refusal"] == "proved" for record in records))
        line("prefix over 256 positions", sum(record["prefix"] > BUDGET for record in records))
        line("prefix over 256 edges", sum(record["visits"] > BUDGET for record in records))
        line("prefix positions min", min(record["prefix"] for record in records))
        line("prefix positions max", max(record["prefix"] for record in records))
        line("reaches PE entry", sum(record["entered"] for record in records))
        line("TLS callbacks before entry", len(model.image.tls))
        line("sites with an independent caller in the prefix",
             sum(record["independent"] > 0 for record in records))
        line("sites with zero A premises", sum(record["tags"]["A"] == 0 for record in records))
        line("A premises min", min(record["tags"]["A"] for record in records))
        line("A premises max", max(record["tags"]["A"] for record in records))
        line("spearman(prefix positions, A premises)",
             f"{spearman([r['prefix'] for r in records], [r['tags']['A'] for r in records]):.3f}")
        line("spearman(premises, A premises)",
             f"{spearman([r['premises'] for r in records], [r['tags']['A'] for r in records]):.3f}")

        union = {}
        for record in iob:
            union.update(record["tagged"])
        line("family: sum of per-site prefix positions", sum(r["prefix"] for r in iob))
        line("family: distinct prefix positions", len(set().union(*(r["seen"] for r in iob))))
        line("family: sum of per-site tagged premises", sum(len(r["tagged"]) for r in iob))
        line("family: distinct tagged premises", len(union))
        tags = Counter(union.values())
        for tag in TAGS:
            line(f"family: distinct {tag}", tags[tag])

        services = Counter()
        for pc, tag in union.items():
            if tag in ("S1", "S2"):
                services[(tag, model.tag(pc, None)[1])] += 1
        line("family: catalogued services lacking a declaration",
             sum(tag == "S1" for tag, _ in services))
        line("family: services outside the catalogue", sum(tag == "S2" for tag, _ in services))

        image = model.image
        reach = Counter()
        for pc in image.order:
            if image.rows[pc]["opcode"].startswith("CALL") and image.owner[pc] in model.reachable:
                kind, detail, _ = model.callee(pc)
                if kind == "import":
                    reach[model.service(detail)] += 1
        line("entry-reachable call sites of services with a declared effect", reach["S0"])
        line("entry-reachable call sites of catalogued services without one", reach["S1"])
        line("entry-reachable call sites of services outside the catalogue", reach["S2"])

        # The same family with each walk stopped at its function boundary.
        direct = [record for record in iob if record["shape"] != "cell-tail"]
        local = [ledger.reverse_closure(image, record["producer"]) for record in direct]
        line("intra-function: sites", len(direct))
        line("intra-function: positions summed", sum(len(seen) for seen, _ in local))
        line("intra-function: edge visits summed", sum(visits for _, visits in local))
        line("intra-function: distinct positions",
             len(set().union(*(seen for seen, _ in local))))
        line("intra-function: sites over 256 positions or edge visits",
             sum(len(seen) > BUDGET or visits > BUDGET for seen, visits in local))

        following, callees = Counter(), Counter()
        for record in direct:
            index = image.order.index(record["site"]) + 1
            tag = "none"
            while index < len(image.order) and \
                    image.owner[image.order[index]] == image.owner[record["site"]]:
                if image.rows[image.order[index]]["opcode"].startswith("CALL"):
                    tag = model.tag(image.order[index], None)[0]
                    break
                index += 1
            following[tag] += 1
            callees[model.tag(image.order[index], None)[1]] += tag == "C"
        for tag, count in sorted(following.items()):
            line(f"family: next call in address order is tagged {tag}", count)

        # What stands behind the guest function most of those sites call next.
        entry = int(callees.most_common(1)[0][0], 16)
        behind = model.closure([entry])
        outside = 0
        for pc in image.order:
            if image.rows[pc]["opcode"].startswith("CALL") and image.owner[pc] in behind:
                kind, detail, _ = model.callee(pc)
                outside += kind == "import" and model.service(detail) == "S2"
        line("family: most common next callee", f"{entry:#x} {image.label(entry)}")
        line("family: sites calling it next", callees.most_common(1)[0][1])
        line("family: functions behind it", len(behind))
        line("family: call sites of services outside the catalogue behind it", outside)


if __name__ == "__main__":
    main()
