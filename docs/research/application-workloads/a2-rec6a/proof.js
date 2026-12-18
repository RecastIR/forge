// Candidate model. A ticket is a provisional continuation. Consuming it
// creates a dependent fact (a score input or a return from the helper).
// All graph-dependent state belongs to one revision.
function continuations() {
    const active = new Map(), dependents = new Set(), events = [];
    let generation = 0;
    function retire() {
        for (const id of dependents) events.push(['forget', generation, id]);
        dependents.clear();
        for (const id of active.keys()) events.push(['retire', generation, id]);
        active.clear();
    }

    function begin() {
        retire();
        events.push(['begin', ++generation]);
    }

    function issue(id, next, value) {
        demand(!active.has(id), 'duplicate continuation');
        const ticket = {id, generation, next, value};
        active.set(id, ticket);
        events.push(['issue', generation, id]);
        return ticket;
    }

    function use(ticket, next) {
        demand(ticket.generation === generation && active.get(ticket.id) === ticket &&
               ticket.next === next, 'stale continuation');
        dependents.add(ticket.id);
        events.push(['use', generation, ticket.id]);
        return ticket.value;
    }

    function settle(complete, proved) {
        demand(complete, 'open inventory');
        events.push(['seal', generation, proved]);
        if (!proved) retire();
        for (const id of active.keys()) {
            demand(dependents.has(id), 'continuation not checked');
            events.push(['publish', generation, id]);
        }
        return [...active.keys()].sort();
    }
    return {events, begin, issue, use, settle, size: () => active.size};
}

// Reveal actual successor lists, rather than a flag saying a proof is bad.
// At a revision boundary only immutable effects survive. Each worklist
// starts at the seed, including when an earlier version reached the same PC.
function revisions(graph, order) {
    const {blocks} = graph;
    const arms = blocks.score.slice(1);
    if (order === 'helper-first') arms.reverse();
    // The discovery harness supplies just the exposed subgraph. The block
    // assigning nine and its edge to copyTest arrive together, last.
    function view(n, last) {
        const visible = {};
        const names = new Set([graph.entry]);
        for (const pc of names) {
            let record = blocks[pc];
            if (pc === 'score') record = ['choice', ...arms.slice(0, n)];
            if (pc === 'returned' && !last) record = record.slice(0, 2);
            visible[pc] = record;
            for (const next of record.slice(1)) names.add(next);
        }
        return visible;
    }
    const steps = [view(1, false), view(2, false)];
    if (blocks.returned.length > 2) steps.push(view(2, true));
    return steps;
}

function sameInventory(blocks, recorded) {
    const shape = mapping => Object.keys(mapping).sort().map(pc => {
        const [op, ...edges] = mapping[pc];
        return [pc, op, op === 'choice' ? edges.sort() : edges];
    });
    return JSON.stringify(shape(blocks)) === JSON.stringify(shape(recorded));
}

// One fact per reachable (block, index, base, arguments, continuation).
// An over-budget worklist rejects the run. It cannot manufacture a bound.
function closePrefix(blocks, graph, m, base, checks, tickets, work) {
    const queue = [{pc: graph.entry, i: null, t: null, ready: false, ticket: null, path: []}];
    const reached = new Set(), transfers = new Set(), arrivals = new Set(), exits = new Set();
    const identity = ({pc, i, t, ready, ticket}) =>
        [pc, i, t === null ? null : t - base, ready, ticket?.id].join('/');
    const direct = new Set(), copy = new Set(), helpers = new Set();
    const selected = new Map(), unknown = new Set(), outside = new Set();
    const nextVA = base + m.site.rva + m.site.length;
    const helperVA = base + m.helpSite.rva + m.helpSite.length;
    let witness = null;
    for (let cursor = 0; cursor < queue.length; ++cursor) {
        demand(queue.length <= 512, 'worklist budget');
        work.pendingPeak = Math.max(work.pendingPeak, queue.length - cursor);
        const {pc, i, t, ready, ticket, path} = queue[cursor];
        const key = identity(queue[cursor]);
        if (reached.has(key)) continue;
        reached.add(key);
        ++work.visits;
        const trail = [...path, pc + (i === null ? '' : '(' + i + ')')];
        const [op, a, b] = blocks[pc];
        function send(to, index = i, table = t, args = ready, pending = ticket) {
            ++work.transfers;
            const next = {pc: to, i: index, t: table, ready: args, ticket: pending, path: trail};
            transfers.add(key + '>' + identity(next));
            queue.push(next);
        }

        switch (op) {
        case 'zeroAndBase':
            demand(i === null && t === null, 'independent seed');
            send(a, 0n, base + graph.baseRva);
            break;
        case 'prepare':
            send(a, i, t, true);
            break;
        case 'indexedCall': {
            demand(typeof i === 'bigint', 'missing index origin');
            demand(ready && t === base + m.table.lo, 'base or arguments');
            arrivals.add(Number(i));
            // No access, push or dispatch at the failing arrival.
            if (i < 0n || i >= (m.table.end - m.table.lo) / 8n) {
                outside.add(Number(i));
                witness ??= trail;
                break;
            }
            const hit = checks.select(i, t, graph.prepared);
            const id = 'M' + i;
            selected.set(Number(i), [Number(i), hex(hit.address), hex(hit.value),
                                     hex(nextVA), hit.result, hit.depth]);
            send(a, i, t, false, tickets.issue(id, nextVA, hit.result));
            break;
        }
        case 'consume':
            demand(tickets.use(ticket, base + graph.successors.post) === selected.get(Number(i))[4],
                   'result mismatch');
            send(a, i, t, false, null);
            break;
        case 'choice':
            for (const successor of blocks[pc].slice(1)) send(successor);
            break;
        case 'inc64':
            send(a, BigInt.asUintN(64, i + 1n));
            break;
        case 'helperCall': {
            ++work.helperUses;
            helpers.add(Number(i));
            const resume = tickets.issue('H' + i, helperVA, checks.helper.i);
            if (tickets.use(resume, base + graph.successors.returned) === '?') {
                // The helper may return. Its restored index is unknown.
                unknown.add(Number(i));
                witness ??= trail.concat('restore(RSI=?)');
                break;
            }
            send(a);
            break;
        }
        case 'set9':
            send(a, 9n);
            break;
        case 'eq8':
            direct.add(Number(i));
            send(i === 8n ? a : b);
            break;
        case 'ne8':
            copy.add(Number(i));
            send(i !== 8n ? a : b);
            break;
        case 'finish':
            exits.add(Number(i));
            break;
        default:
            throw new Error('unmodeled block ' + pc);
        }
    }
    const sorted = s => [...s].sort((a, b) => a - b);
    const outcome = outside.size ? 'outside' : unknown.size ? 'unknown' : 'proved';
    const facts = {
        arrivals: sorted(arrivals), direct: sorted(direct), helpers: sorted(helpers),
        copy: sorted(copy), exits: sorted(exits), outside: sorted(outside), unknown: sorted(unknown),
        selected: sorted(selected.keys()).map(i => selected.get(i)),
        helperReturn: hex(helperVA), outcome, witness
    };
    return {facts, relation: {states: [...reached].sort(), transfers: [...transfers].sort()}};
}

function prove(m, base, graph, order, budget) {
    const {blocks: inventory, ...inputs} = graph;
    const checks = checksForTrial(m, base, inputs, budget);
    const tickets = continuations(), log = [];
    const steps = revisions(graph, order);
    let facts, relation;
    for (const blocks of steps) {
        const retired = tickets.size();
        const before = budget.work.lookups;
        tickets.begin();
        ({facts, relation} = closePrefix(blocks, inputs, m, base, checks, tickets, budget.work));
        const incoming = Object.values(blocks).filter(r => r.slice(1).includes('copyTest')).length;
        log.push({arms: blocks.score.slice(1).join('+'), incoming, blocks: Object.keys(blocks).length,
                  retired, issued: tickets.size(), states: relation.states.length,
                  reads: budget.work.lookups - before,
                  arrivals: facts.arrivals, outcome: facts.outcome});
    }
    const closed = sameInventory(steps.at(-1), inventory);
    const published = tickets.settle(closed, facts.outcome === 'proved');
    return {facts: {...facts, helper: checks.helper, published}, relation, log, events: tickets.events};
}
