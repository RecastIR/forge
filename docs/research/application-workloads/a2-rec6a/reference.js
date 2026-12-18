// Independent calculation for this fixed shape. No CFG worklist,
// effect cache, admission verdict or candidate continuation is an input.
// Work backwards from each required restore to its source save.
function backward(body, write) {
    const ops = body.ops.slice();
    demand(ops.pop() === 'ret', 'reference return');
    const demandAt = new Map(), lost = new Set(), args = [];
    let result = null, offset = -8, depth = 8;
    for (const instruction of ops.reverse()) {
        const [action, reg] = instruction.split(' ');
        if (action === 'restore' || action === 'release') {
            offset -= 8;
            depth = Math.max(depth, -offset);
            demandAt.set(offset, reg ?? 'local');
        } else if (action === 'save' || action === 'reserve') {
            demand(demandAt.get(offset) === (reg ?? 'local'), 'reference save origin');
            demandAt.delete(offset);
            offset += 8;
        } else if (action === 'scratch') {
            demand([...demandAt.values()].includes(reg), 'reference live clobber');
        } else if (action === 'store8') {
            // Enumerate each possible byte of each eight-byte store.
            const first = write.exact ?? write.lo;
            const last = write.exact ?? (write.end - 8);
            for (let start = first; start <= last; start++) {
                for (let byte = start; byte < start + 8; ++byte) {
                    demand(byte >= offset && byte < -8, 'reference write outside locals');
                    const source = demandAt.get(8 * Math.floor(byte / 8));
                    if (source !== 'local') lost.add(source);
                }
            }
        } else if (action === 'need') {
            args.unshift(reg);
        } else {
            demand(action === 'result' && result === null && +reg === (+reg >>> 0),
                   'reference result');
            result = +reg;
        }
    }
    demand(!demandAt.size && offset === -8, 'reference frame');
    return {args, result, depth, i: lost.has('RSI') ? '?' : 'I', t: lost.has('R15') ? '?' : 'T'};
}

function reference(m, base, graph, budget) {
    const b = graph.blocks;
    // Check that the independent tree of choices describes this fixture.
    const late = b.returned.includes('extra');
    equal(b, {
        seed: ['zeroAndBase', 'args'], args: ['prepare', 'read'], read: ['indexedCall', 'post'],
        post: ['consume', 'score'], score: ['choice', 'direct', 'copy'],
        direct: ['inc64', 'directTest'], directTest: ['eq8', 'exit', 'args'],
        copy: ['inc64', 'help'], help: ['helperCall', 'returned'],
        returned: late ? ['choice', 'copyTest', 'extra'] : ['choice', 'copyTest'],
        ...(late ? {extra: ['set9', 'copyTest']} : {}),
        copyTest: ['ne8', 'args', 'exit'], exit: ['finish']
    }, 'reference graph');
    demand(graph.entry === 'seed' && graph.baseRva === 0x6000n, 'reference root');
    demand(graph.helperRva === 0x3400n && m.helper.rva === 0x3400n, 'reference direct call');
    demand(graph.successors.post === 0x2404n && graph.successors.returned === 0x2445n,
           'reference continuations');
    demand(m.table.lo === 0x6000n && m.table.end === 0x6040n &&
           m.table.access === 'r' && m.table.sealed && m.table.stableMapping &&
           !m.table.writableAliases && !m.table.laterWrites, 'reference seal');
    demand(m.code.access === 'rx' && m.code.stable && m.stack.low <= -32 &&
           m.stack.high >= 32 && m.stack.s % 16n === 0n, 'reference profile');
    const second = new Map();
    for (const body of m.entries) {
        const facts = budget.inspect('reference', body, backward);
        equal(facts.args, graph.prepared, 'reference argument profile');
        demand(facts.i === 'I' && facts.t === 'T' && facts.result !== null, 'reference entry');
        second.set(0x140000000n + body.rva, facts);
    }
    ++budget.work.helpers;
    const helper = backward(m.helper, graph.store);
    demand(helper.t === 'T', 'reference base preservation');

    const arrivals = new Set(), direct = new Set(), copy = new Set(), helpers = new Set();
    const outside = new Set(), unknown = new Set(), selected = new Map();
    const paths = {complete: 0, blocked: 0, unresolved: 0};
    let witness = null;
    function shortest(path) {
        if (!witness || path.length < witness.length) witness = path;
    }

    // An ordinary branch advances exactly once. Explore every score history
    // through exit, the first unsafe address, or the first missing fact.
    function walk(i, prefix) {
        demand(prefix.length < 128, 'path budget');
        arrivals.add(i);
        const path = prefix.concat('args(' + i + ')', 'read(' + i + ')');
        const offset = 0x6000n + BigInt(i) * 8n;
        if (offset < 0x6000n || offset + 8n > 0x6040n) {
            ++paths.blocked;
            outside.add(i);
            shortest(path);
            return;
        }

        ++budget.work.pathReads;
        const raw = m.table.words[i];
        const body = second.get(raw);
        demand(body && m.table.dir64[i] === offset, 'reference field');
        selected.set(i, [i, hex(base + offset), hex(raw - 0x140000000n + base),
                         hex(base + 0x2404n), body.result, body.depth]);
        const through = path.concat('post(' + i + ')', 'score(' + i + ')');
        const n = i + 1;
        direct.add(n);
        if (n === 8) ++paths.complete;
        else walk(n, through.concat('direct(' + i + ')', 'directTest(' + n + ')'));

        helpers.add(n);
        const arm = through.concat('copy(' + i + ')', 'help(' + n + ')');
        if (helper.i === '?') {
            ++paths.unresolved;
            unknown.add(n);
            shortest(arm.concat('restore(RSI=?)'));
            return;
        }
        const resumed = arm.concat('returned(' + n + ')');
        copy.add(n);
        if (n !== 8) walk(n, resumed.concat('copyTest(' + n + ')'));
        else ++paths.complete;
        if (late) {
            copy.add(9);
            walk(9, resumed.concat('extra(' + n + ')', 'copyTest(9)'));
        }
    }

    walk(0, ['seed']);
    const outcome = paths.blocked ? 'outside' : paths.unresolved ? 'unknown' : 'proved';
    const numbers = items => Array.from(items).sort((x, y) => x - y);
    const published = outcome === 'proved'
        ? [...Array.from(selected.keys(), i => 'M' + i), ...Array.from(helpers, n => 'H' + n)].sort()
        : [];
    const facts = {
        arrivals: numbers(arrivals), direct: numbers(direct), helpers: numbers(helpers),
        copy: numbers(copy), exits: paths.complete ? [8] : [], outside: numbers(outside),
        unknown: numbers(unknown), selected: numbers(selected.keys()).map(i => selected.get(i)),
        helperReturn: hex(base + 0x2445n), outcome, witness, helper, published
    };
    return {facts, paths};
}
