// Local effects over tokens at entry, without using a caller edge.
// An opaque value that overlaps a save kills just that save.
function auditEffects(body, stack, store) {
    const args = [];
    const registers = {RSI: 'I', R15: 'T'};
    const slots = new Map([[-8, 'return']]);
    let sp = -8, depth = 8, result = null, returned = false;
    function push(token) {
        sp -= 8;
        demand(sp >= stack.low && !slots.has(sp), 'stack extent');
        slots.set(sp, token);
        depth = Math.max(depth, -sp);
    }

    function pop() {
        demand(sp < -8 && slots.has(sp), 'frame underflow');
        const token = slots.get(sp);
        slots.delete(sp);
        sp += 8;
        return token;
    }

    for (const line of body.ops) {
        demand(!returned, 'operation after return');
        const [op, name] = line.split(' ');
        if (op === 'need') {
            args.push(name);
        } else if (op === 'save' || op === 'scratch' || op === 'restore') {
            demand(Object.hasOwn(registers, name), 'untracked register');
            if (op === 'save') push(registers[name]);
            if (op === 'scratch') registers[name] = 'scratch';
            if (op === 'restore') registers[name] = pop();
        } else if (op === 'reserve') {
            push('local');
        } else if (op === 'store8') {
            demand(store && store.lo >= sp && store.end <= stack.high, 'write envelope');
            const lo = store.exact ?? store.lo;
            const end = store.exact === null ? store.end : lo + 8;
            demand(lo >= store.lo && end <= store.end && lo + 8 <= end, 'invalid write fact');
            for (const offset of slots.keys()) {
                if (lo < offset + 8 && offset < end) slots.set(offset, '?');
            }
        } else if (op === 'release') {
            pop();
        } else if (op === 'result') {
            result = Number(name);
            demand(Number.isInteger(result) && result >= 0 && result < 2 ** 32, 'EAX definition');
        } else {
            demand(op === 'ret' && sp === -8 && slots.get(sp) === 'return', 'return slot');
            returned = true;
        }
    }
    demand(returned && slots.size === 1, 'unbalanced return');
    return {args, result, depth, i: registers.RSI, t: registers.R15};
}

// Check the supplied sealed-image evidence before following any guest path.
// Reading this immutable input record does not perform a modeled guest read.
function checkImage(m, base) {
    const {code, table, stack} = m;
    demand(table.access === 'r' && table.sealed && table.stableMapping &&
           table.writableAliases === 0 && table.laterWrites === 0, 'unsealed table');
    demand(code.access === 'rx' && code.stable && code.lo < code.hi &&
           code.hi <= table.lo && table.end - table.lo === 64n, 'image extent');
    demand(base > 0n && base + table.end <= addressLimit &&
           (base + table.lo) % 8n === 0n, 'placement');
    demand(stack.low <= -8 && stack.high >= 32 && stack.s % 16n === 0n &&
           stack.s + BigInt(stack.low) >= 0n && stack.s + BigInt(stack.high) <= base,
           'separate stack');
    const executable = rva => rva >= code.lo && rva < code.hi;
    for (const site of [m.site, m.helpSite]) {
        demand(executable(site.rva) && site.length > 0n && executable(site.rva + site.length),
               'continuation outside code');
    }

    const entries = new Map();
    for (const body of m.entries) {
        demand(executable(body.rva) && !entries.has(base + body.rva), 'entry identity');
        entries.set(base + body.rva, body);
    }
    demand(executable(m.helper.rva) && !entries.has(base + m.helper.rva), 'helper identity');
    demand(table.dir64.length === 8 && table.words.length === 8, 'slot inventory');
    // Eight distinct required starts in a list of length eight leave no
    // room for duplicates, omissions or a partial overlapping fixup.
    const starts = new Set(table.dir64);
    const mapped = table.words.map((raw, index) => {
        const rva = table.lo + BigInt(index) * 8n;
        demand(starts.has(rva), 'DIR64 coverage');
        const live = raw + (base - m.preferred);
        demand(live >= 0n && live < addressLimit && entries.has(live), 'uncovered full VA');
        return live;
    });
    demand(new Set(mapped).size === 8 && entries.size === 8, 'distinct targets');
    return {entries, mapped};
}

// A revision changes the graph, never the frozen body, base or entry domain.
function checksForTrial(m, base, graph, budget) {
    const {entries, mapped} = checkImage(m, base);
    const cached = new Map();
    const {work} = budget;
    demand(graph.helperRva === m.helper.rva, 'wrong helper');
    ++work.helpers;
    const helper = auditEffects(m.helper, m.stack, graph.store);
    demand(helper.t === 'T' && (helper.i === 'I' || helper.i === '?'), 'helper clobber');
    demand(helper.args.length === 0, 'unsupported helper input');

    function select(i, tableBase, args) {
        // Called only after the index check. Guard the full actual access
        // again here so a bug in the caller cannot turn into a silent read.
        const address = tableBase + 8n * i;
        const offset = address - (base + m.table.lo);
        demand(tableBase === base + m.table.lo && i >= 0n && i < 8n &&
               offset >= 0n && offset % 8n === 0n && address + 8n <= base + m.table.end,
               'unsafe read attempt');
        ++work.lookups;
        const value = mapped[Number(offset / 8n)];
        demand(entries.has(value), 'unresolved selection');
        if (!cached.has(value)) {
            const body = entries.get(value);
            cached.set(value, budget.inspect('proof', body, b => auditEffects(b, m.stack)));
        } else {
            ++work.hits;
        }
        const facts = cached.get(value);
        demand(facts.args.every(arg => args.includes(arg)), 'missing entry input');
        demand(facts.i === 'I' && facts.t === 'T', 'nonvolatile lost');
        demand(facts.result !== null, 'continuation requires EAX');
        return {address, value, result: facts.result, depth: facts.depth};
    }

    return {select, helper};
}
