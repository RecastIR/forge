'use strict';

const {check, same, hex, series} = require('../a2-rec6/records.cjs');
const {walk, tsv} = require('./graph.cjs');
const {seed, meet, step, inspect, losses, savedV, savedQ} = require('./facts.cjs');

function equal(a, b) {
    return !!b && Object.keys(a).length === Object.keys(b).length &&
        Object.keys(a).every(k => a[k] === b[k]);
}

const join = 0x35bb;
const staged = [0x332e, 0x338a, 0x343c, 0x3498, join];
const ordered = (values, desc) => desc ? [...values].reverse() : values;

// A revision owns an output per instruction. A changed edge invalidates
// the destination and all consumers, including through backedges. No
// provisional result is exposed during the update.
function update(x, g, input, support, reverse, loss, previous, epoch, injectStale) {
    function edges(a, stage) {
        const list = ordered(g.pred.get(a), reverse);
        if (!staged.includes(a)) return list;
        return list.slice(0, a === join && stage < 4 ? 1 : stage);
    }
    const pred = a => edges(a, epoch);
    const roots = staged.filter(a => pred(a).length > edges(a, epoch - 1).length);
    if (loss !== 'none') roots.push(losses[loss]);
    const dirty = previous ? walk(g.succ, roots) : new Set(g.nodes);
    const cache = new Map(previous?.cache);
    const stats = {visits: 0, merges: 0, stale: 0, dropped: 0};
    for (const a of dirty) {
        if (cache.delete(a)) stats.dropped++;
    }
    if (injectStale) cache.set(g.goal, previous.cache.get(g.goal));
    function read(a) {
        const value = cache.get(a);
        if (value && value.epoch !== epoch && dirty.has(a)) {
            stats.stale++;
            throw new Error('stale consumer ' + hex(a));
        }
        return value?.out;
    }
    check(!read(g.goal), 'old conclusion retained');
    const pending = new Set(ordered(g.nodes, reverse).filter(a =>
        dirty.has(a) && (a === g.start || pred(a).some(p => cache.has(p)))));
    while (pending.size) {
        const a = pending.values().next().value;
        pending.delete(a);
        const states = pred(a).map(read).filter(Boolean);
        if (a === g.start) states.push(input);
        check(states.length, 'unreachable evaluation');
        stats.visits++;
        check(stats.visits <= 10000, 'worklist did not settle');
        if (states.length > 1) stats.merges++;
        const out = step(x.byPC.get(a), meet(states), support, loss);
        if (equal(out, read(a))) continue;
        cache.set(a, {out, epoch});
        for (const t of ordered(g.succ.get(a), reverse)) {
            if (!pred(t).includes(a)) continue;
            check(dirty.has(t), 'incomplete invalidation');
            pending.add(t);
        }
    }
    same(cache.size, g.nodes.length, 'all rows settled');
    return {cache, stats, result: inspect(read(g.goal))};
}

// Discover genuine alternatives in increasing or decreasing RVA order.
// A loop still needs its first reachable input before a backedge can fire.
function revision(x, g, input, support, reverse, loss, previous, injectStale = false) {
    if (previous) return update(x, g, input, support, reverse, loss, previous, 4, injectStale);
    same(loss, 'none', 'early assumptions');
    const stats = {visits: 0, merges: 0, stale: 0, dropped: 0};
    const stages = [];
    let state;
    for (const epoch of [1,2,3]) {
        state = update(x, g, input, support, reverse, loss, state, epoch);
        for (const key in stats) stats[key] += state.stats[key];
        stages.push(state.stats.visits);
    }
    const delayed = ordered(g.pred.get(join), reverse)[1];
    return {...state, stats, stages, delayed};
}

// Separate full sweeps, empty start, opposite order, all edges present.
// Compare the complete fixed point including transient-register facts.
function cold(x, g, input, support, reverse, loss, final) {
    const states = new Map();
    let changed = true, visits = 0, sweeps = 0;
    while (changed) {
        check(++sweeps <= g.nodes.length + 1, 'sweep limit');
        changed = false;
        for (const a of ordered(g.nodes, !reverse)) {
            const pred = g.pred.get(a).map(p => states.get(p)).filter(Boolean);
            if (a === g.start) pred.push(input);
            if (!pred.length) continue;
            const value = step(x.byPC.get(a), meet(pred), support, loss);
            visits++;
            if (equal(value, states.get(a))) continue;
            states.set(a, value);
            changed = true;
        }
    }
    for (const a of g.nodes)
        check(equal(states.get(a), final.cache.get(a).out), 'cold mismatch ' + hex(a));
    return {visits, sweeps};
}

function joins(g, cache) {
    const summary = [];
    for (const a of g.joins) {
        const incoming = g.pred.get(a).map(p => cache.get(p).out);
        const s = meet(incoming);
        const keys = [savedQ, savedV, 'level'];
        if (a >= 0x33f1) keys.push('r13d', 'r14', 'extent', 'liveF');
        const missing = keys.filter(k => !s[k]);
        const conflict = keys.filter(k => new Set(incoming.map(v => v[k])).size > 1);
        const open = Object.keys(s).some(k => k.startsWith('?'));
        summary.push({a, missing, conflict, open});
    }
    return summary;
}

function trial(x, g, entry, support, reverse, loss) {
    const input = seed(entry);
    const early = revision(x, g, input, support, reverse, 'none');
    check(early.result.conditional && !early.result.admitted, 'nonvacuous provisional facts');
    const final = revision(x, g, input, support, reverse, loss, early);
    const reference = cold(x, g, input, support, reverse, loss, final);
    const {result, stats} = final;
    const expected = {none: [], spill: ['version','width','initialized'],
        lifetime: ['lifetime','initialized'], level: ['level']};
    same(result.lost, expected[loss], 'withdrawal ' + loss);
    same(result.missing, [...early.result.missing, ...(loss === 'none' ? [] : ['withdraw-' + loss])].sort(),
         'complete named obligations');
    check(result.missing.includes(entry.missing) && !result.admitted, 'premise lost');
    const merged = joins(g, final.cache);
    const gap = merged.filter(j => j.missing.length);
    const statsRow = [hex(entry.site), reverse ? 'reverse' : 'forward', loss, hex(early.delayed),
        ...early.stages, early.stats.dropped, stats.dropped, stats.visits, early.stats.merges + stats.merges,
        reference.visits, reference.sweeps, merged.length, gap.length, merged.filter(j => j.open).length,
        result.lost.join(',') || '-', result.missing.join(','), result.conditional,
        result.admitted, early.stats.stale + stats.stale];
    return {row: statsRow, merged, final};
}

function matrix(x, g, cases, support) {
    const rows = [['entry','order','withdraw','late_from','first','second','third',
        'early_discards','late_discards','repair_visits',
        'merge_visits','cold_visits','sweeps','joins','missing_fact_joins','open_joins',
        'lost_conditional_facts','outstanding','conditional_input','admitted','stale']];
    const mergeRows = [['withdraw','join','predecessors','missing_keys','different_on_inputs','open']];
    const reference = new Map(), canonical = new Map();
    for (const reverse of [false, true]) {
        for (const entry of ordered(cases, reverse)) {
            for (const loss of Object.keys(losses)) {
                const run = trial(x, g, entry, support, reverse, loss);
                const key = hex(entry.site) + '/' + loss;
                rows.push(run.row);
                if (!reference.has(loss)) {
                    reference.set(loss, run.merged);
                    for (const j of run.merged)
                        mergeRows.push([loss, hex(j.a), series(g.pred.get(j.a)), j.missing.join(',') || '-',
                                        j.conflict.join(',') || '-', j.open]);
                }
                same(run.merged, reference.get(loss), 'join outcomes');
                if (!reverse) canonical.set(key, run.final);
                else {
                    const earlier = canonical.get(key);
                    same(run.final.result, earlier.result, 'settled meaning ' + key);
                    for (const a of g.nodes)
                        check(equal(earlier.cache.get(a).out, run.final.cache.get(a).out),
                              'order difference ' + key + ' at ' + hex(a));
                }
            }
        }
    }
    same([canonical.size, rows.length - 1, rows.filter(r => r[2] === 'none').length],
         [24, 48, 12], 'matrix');
    const totals = {};
    for (const field of ['first','second','third','repair_visits','merge_visits','cold_visits',
                          'sweeps','early_discards','late_discards','open_joins','stale']) {
        const index = rows[0].indexOf(field);
        totals[field] = rows.slice(1).reduce((n, row) => n + row[index], 0);
    }
    return {trials: tsv(rows), joins: tsv(mergeRows), totals};
}

module.exports = {matrix, revision, cold, equal};
