// Reconstruct liveness from events, separately from the model's maps.
// Every use has an owner. Every dependent must die before its source.
function monitor(events, expected) {
    let epoch = 0, sealed = false, approved = false;
    const active = new Set(), derived = new Set(), sent = new Set();
    const counts = {issued: 0, used: 0, forgotten: 0, retired: 0, retained: 0};
    for (const [action, version, id] of events) {
        if (action === 'begin') {
            demand(!sealed && version === epoch + 1, 'bad revision');
            demand(!active.size && !derived.size, 'surviving old revision');
            epoch = version;
            continue;
        }
        demand(epoch > 0 && epoch === version, 'old generation');
        if (action === 'issue') {
            demand(!sealed && !active.has(id), 'duplicate or late issue');
            active.add(id);
            ++counts.issued;
        } else if (action === 'use') {
            demand(!sealed && active.has(id), 'use after removal');
            derived.add(id);
            ++counts.used;
        } else if (action === 'forget') {
            demand(derived.delete(id), 'unknown dependent');
            ++counts.forgotten;
        } else if (action === 'retire') {
            demand(!derived.has(id) && active.delete(id), 'dangling dependent');
            ++counts.retired;
        } else if (action === 'seal') {
            demand(!sealed, 'double seal');
            sealed = true;
            approved = id;
        } else {
            demand(action === 'publish' && sealed && approved, 'premature publication');
            demand(derived.has(id) && active.has(id) && !sent.has(id), 'invalid publication');
            sent.add(id);
        }
    }
    demand(sealed, 'unsettled graph');
    equal([...active].sort(), expected, 'retained after refusal or missing ticket');
    equal([...derived].sort(), expected, 'stale derived state');
    equal([...sent].sort(), expected, 'publication mismatch');
    counts.retained = sent.size;
    demand(counts.issued === counts.retired + counts.retained &&
           counts.used === counts.forgotten + counts.retained, 'ticket accounting');
    return counts;
}

function trial(kind, base, order) {
    const graph = scenario(kind);
    const budget = meter();
    const result = prove(image, base, graph, order, budget);
    const oracle = reference(image, base, graph, budget);
    const {facts, relation, log, events} = result;
    equal(facts, oracle.facts, 'independent calculation ' + kind + ' ' + order);
    const counts = monitor(events, oracle.facts.published);
    const {work} = budget;
    demand(work.proof + work.reference <= 16 && work.lookups === work.proof + work.hits,
           'inspection accounting');
    for (const stage of log) {
        demand(stage.reads === stage.arrivals.filter(i => i >= 0 && i < 8).length, 'read count');
    }
    equal(facts.selected.map(row => row[0]), [0, 1, 2, 3, 4, 5, 6, 7], 'safe local choices');
    demand(log[0].arms === (order === 'helper-first' ? 'copy' : 'direct'), 'exposure order');
    if (kind === 'ordinary') {
        demand(facts.outcome === 'proved' && counts.retained === 16, 'positive proof');
        equal(facts.arrivals, [0, 1, 2, 3, 4, 5, 6, 7], 'positive indices');
        equal(oracle.paths, {complete: 256, blocked: 0, unresolved: 0}, 'ordinary paths');
    } else {
        demand(counts.retained === 0 && facts.witness, 'refusal must have a reason');
        if (kind === 'late-nine') {
            demand(facts.outcome === 'outside' && facts.witness.at(-1) === 'read(9)',
                   'late witness');
            equal(facts.outside, [9], 'only nine');
            demand(log.length === 3 && log[1].outcome === 'proved' && log[1].issued === 16 &&
                   log[2].retired === 16 && log[2].incoming === 2, 'late invalidation');
            equal(oracle.paths, {complete: 256, blocked: 255, unresolved: 0}, 'late paths');
        } else {
            demand(facts.outcome === 'unknown' && facts.helper.i === '?' &&
                   facts.helper.t === 'T' && !facts.outside.length, 'missing helper evidence');
            equal(facts.unknown, [1, 2, 3, 4, 5, 6, 7, 8], 'unknown helper outputs');
            equal(oracle.paths, {complete: 1, blocked: 0, unresolved: 8}, 'unknown paths');
        }
    }
    return {kind, base, order, facts, relation, log, events, work, counts, paths: oracle.paths};
}

function normalized(row) {
    const selected = row.facts.selected.map(([i, a, v, ret, tag, depth]) =>
        [i, hex(BigInt(a) - row.base), hex(BigInt(v) - row.base),
         hex(BigInt(ret) - row.base), tag, depth]);
    return {...row.facts, selected, helperReturn: hex(BigInt(row.facts.helperReturn) - row.base)};
}

function verifyMatrix() {
    const ordinary = scenario('ordinary');
    const missing = scenario(control);
    const added = scenario('late-nine');
    const {extra, ...withoutExtra} = added.blocks;
    equal(extra, ['set9', 'copyTest'], 'single added predecessor');
    equal(added.blocks.returned, [...ordinary.blocks.returned, 'extra'], 'single new path');
    equal({...withoutExtra, returned: ordinary.blocks.returned}, ordinary.blocks, 'unchanged loop');
    equal(added.store, ordinary.store, 'unchanged helper');
    equal(missing.blocks, ordinary.blocks, 'control changes no instruction');
    equal(missing.store, {...ordinary.store, exact: null}, 'only remove the exact offset');

    const results = [];
    for (const kind of [...required, control]) {
        for (const base of bases) {
            const pair = orderings.map(order => trial(kind, base, order));
            equal(pair[0].facts, pair[1].facts, 'settled facts across orders');
            equal(pair[0].paths, pair[1].paths, 'paths across orders');
            equal(pair[0].relation, pair[1].relation, 'settled state graph across orders');
            results.push(...pair);
        }
        const group = results.filter(r => r.kind === kind);
        for (const r of group) {
            equal(normalized(r), normalized(group[0]), 'rebased facts');
            const twin = group.find(peer => peer.order === r.order && peer.base !== r.base);
            equal(r.relation, twin.relation, 'rebased state graph');
            equal([r.work, r.log, r.events], [twin.work, twin.log, twin.events], 'base-independent work');
        }
    }
    demand(results.length === 12, 'trial count');
    return results;
}

// Checker challenges use copies of traces, metadata and counters.
// They are outside the trial matrix and do not inspect extra target bodies.
function challenges(results) {
    const rejections = [];
    function reject(label, reason, run) {
        try {
            run();
        } catch (error) {
            demand(error.message === reason, label + ' unexpected ' + error.message);
            rejections.push([label, reason]);
            return;
        }
        throw new Error('accepted ' + label);
    }

    const late = results.find(r => r.kind === 'late-nine');
    const log = late.events;
    const without = (op, generation) => log.filter(([name, v, id]) =>
        !(name === op && v === generation && id === 'M0'));
    reject('skip-invalidation', 'surviving old revision', () => monitor(without('retire', 2), []));
    reject('orphan-consumer', 'dangling dependent', () => monitor(without('forget', 2), []));
    const stale = log.slice();
    const current = stale.findIndex(([op, v, id]) => op === 'use' && v === 3 && id === 'M0');
    demand(current > 0, 'third revision not exercised');
    stale.splice(current, 0, ['use', 2, 'M0']);
    reject('reuse-old-id', 'old generation', () => monitor(stale, []));
    reject('publish-refused', 'premature publication', () =>
        monitor([...log, ['publish', 3, 'M0']], []));
    const kept = without('forget', 3).filter(([op, v, id]) =>
        !(op === 'retire' && v === 3 && id === 'M0'));
    reject('leave-live-on-refusal', 'retained after refusal or missing ticket', () => monitor(kept, []));

    const graph = scenario('late-nine');
    const open = revisions(graph, 'helper-last')[1];
    reject('ignore-predecessor', 'open inventory', () =>
        continuations().settle(sameInventory(open, graph.blocks), true));
    const changed = fields => checkImage({...image, table: {...image.table, ...fields}}, bases[0]);
    reject('writable-alias', 'unsealed table', () => changed({writableAliases: 1}));
    reject('partial-fixup', 'DIR64 coverage', () =>
        changed({dir64: [0x6004n, ...image.table.dir64.slice(1)]}));
    reject('same-low-half', 'uncovered full VA', () =>
        changed({words: [image.table.words[0] + 2n ** 32n, ...image.table.words.slice(1)]}));

    const isolated = meter();
    const checks = checksForTrial(image, bases[0], graph, isolated);
    reject('without-zero-seed', 'missing index origin', () =>
        closePrefix(graph.blocks, {...graph, entry: 'args'}, image, bases[0], checks,
                    continuations(), isolated.work));
    reject('ninth-slot', 'unsafe read attempt', () =>
        checks.select(8n, bases[0] + image.table.lo, graph.prepared));
    demand(isolated.work.lookups === 0 && isolated.work.proof === 0, 'failed before read');
    const tokens = continuations();
    tokens.begin();
    const t = tokens.issue('M0', bases[0] + 0x2404n, 101);
    reject('changed-return-address', 'stale continuation', () =>
        tokens.use(t, bases[0] + 0x2405n));
    const capped = meter();
    capped.work.proof = capped.work.reference = 8;
    reject('seventeenth-check', 'full target budget', () =>
        capped.inspect('proof', image.entries[0], () => { throw new Error('late cap'); }));
    return rejections;
}

// All base/order collapses below follow equality checks in verifyMatrix.
function report(results, tests) {
    const lines = [];
    const row = (...fields) => lines.push(fields.map(v => Array.isArray(v) ? v.join(',') || '-' : v).join('\t'));
    function section(name, columns) {
        if (lines.length) lines.push('');
        lines.push('[' + name + ']');
        row(...columns.split(' '));
    }

    section('trials', 'case base order verdict full_checks state_visits issued used retired forgotten retained');
    for (const r of results) {
        const c = r.counts;
        row(r.kind, hex(r.base), r.order, r.facts.outcome, r.work.proof + r.work.reference,
            r.work.visits, c.issued, c.used, c.retired, c.forgotten, c.retained);
    }

    section('ordered slots', 'base i slot_va entry_va return_va eax_tag stack_bytes');
    for (const base of bases) {
        const rows = results.filter(r => r.base === base);
        for (const r of rows) equal(r.facts.selected, rows[0].facts.selected, 'fixed selection');
        for (const s of rows[0].facts.selected) row(hex(base), ...s);
    }

    const oneBase = results.filter(r => r.base === bases[0]);
    const canonical = oneBase.filter(r => r.order === orderings[0]);
    section('settled', 'case arrivals direct_cmp helper_inputs copy_cmp exits outside missing published_ids');
    for (const {kind, facts: f} of canonical) {
        row(kind, f.arrivals, f.direct, f.helpers, f.copy, f.exits, f.outside, f.unknown, f.published);
    }
    section('final graph', 'case states transitions');
    for (const {kind, relation} of canonical) {
        row(kind, relation.states.length, relation.transfers.length);
    }
    section('helper', 'case RSI R15 stack_bytes base1_return base2_return');
    for (const r of canonical) {
        const h = r.facts.helper;
        row(r.kind, h.i, h.t, h.depth,
            ...bases.map(b => results.find(x => x.base === b && x.kind === r.kind).facts.helperReturn));
    }
    section('path tree', 'case complete before_bad_read missing_fact safe_reads shortest_witness');
    for (const {kind, paths: p, work: w, facts: f} of canonical) {
        row(kind, p.complete, p.blocked, p.unresolved, w.pathReads, f.witness?.join(' ') ?? '-');
    }

    section('discovery', 'case order revision arms visible_blocks copy_cmp_predecessors ' +
            'retired_on_entry issued states reads arrivals local');
    for (const r of oneBase) {
        for (const [n, s] of r.log.entries()) {
            row(r.kind, r.order, n + 1, s.arms, s.blocks, s.incoming, s.retired, s.issued, s.states, s.reads,
                s.arrivals, s.outcome === 'proved' ? 'prefix-ok' : s.outcome);
        }
    }
    section('work', 'case order full_model full_reference helper_checks reads cache_hits ' +
            'helper_uses visits sends peak_pending');
    for (const {kind, order, work: w} of oneBase) {
        row(kind, order, w.proof, w.reference, w.helpers, w.lookups, w.hits, w.helperUses,
            w.visits, w.transfers, w.pendingPeak);
    }
    section('lifetime events', 'case order timeline');
    const codes = {begin: 'B', issue: '+', use: 'U', forget: 'F', retire: '-', seal: 'S', publish: 'P'};
    for (const r of oneBase) {
        const events = r.events.map(([op, v, id]) =>
            op === 'begin' ? codes[op] + v : codes[op] + id);
        row(r.kind, r.order, events.join(' '));
    }
    section('checker challenges', 'mutation rejection');
    for (const test of tests) row(...test);
    console.log(lines.join('\n'));
}

const observations = verifyMatrix();
report(observations, challenges(observations));
