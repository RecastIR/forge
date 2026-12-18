'use strict';

const {preferred, check, same, fields} = require('../a2-rec6/records.cjs');

// Reconstruct internal branches from printed operands and intersect
// dominator sets instead of asking whether deletion cuts the graph.
function dominators(x, g, frees) {
    const edges = [];
    for (const r of g.fn.body) {
        if (r.pc === g.goal || r.asm === 'ret') continue;
        if (!r.asm.startsWith('jmp ')) edges.push([r.pc, r.pc + r.size]);
        if (r.asm.startsWith('j')) {
            const dest = Number(r.asm.split(' ')[1]) - preferred;
            check(x.byPC.has(dest), 'printed branch target');
            edges.push([r.pc, dest]);
        }
    }
    function mark(root, reverse) {
        const set = new Set([root]);
        let prior = 0;
        while (set.size !== prior) {
            prior = set.size;
            for (const [a, b] of edges) if (set.has(reverse ? b : a)) set.add(reverse ? a : b);
        }
        return set;
    }
    const reachable = mark(g.start, false), back = mark(g.goal, true);
    const nodes = g.fn.body.map(r => r.pc).filter(a => reachable.has(a) && back.has(a));
    same(nodes, g.nodes, 'prefix from assembly');
    const preds = new Map(nodes.map(a => [a, edges.filter(([p, t]) => t === a && reachable.has(p))
        .map(([p]) => p)]));
    same(nodes.filter(a => preds.get(a).length > 1), g.joins, 'printed joins');
    const dom = new Map(nodes.map(a => [a, a === g.start ? [a] : nodes]));
    let changed = true;
    while (changed) {
        changed = false;
        for (const [a, prev] of preds) {
            if (a === g.start) continue;
            const keep = dom.get(a).filter(i => i === a || prev.every(p => dom.get(p).includes(i)));
            if (keep.length === dom.get(a).length) continue;
            dom.set(a, keep);
            changed = true;
        }
    }
    const required = dom.get(g.goal);
    for (const [pc,,,pre,,to,necessary] of fields(frees).slice(1)) {
        same([reachable.has(+pc), back.has(+pc), required.includes(+pc)].map(String),
             [pre,to,necessary], 'free classification ' + pc);
    }
    same(required.length, 130, 'mandatory rows including endpoints');
    return required.length;
}

// Count modules directly, without laying out cells or consulting marker coordinates.
function capacity(table) {
    for (const row of fields(table).slice(1)) {
        const [v,,w,,reserved,scan,open,rem,d,e] = row.map(Number);
        const n = Math.floor(v / 7) + 2;
        const alignment = v < 2 ? 0 : 25 * (n * n - 3) - 10 * (n - 2);
        const fixed = 225 + 2 * (w - 17) + alignment + (v >= 7 ? 36 : 0);
        same([reserved, scan, open, 8 * (d + e) + rem],
             [fixed, w * (w - 1) - 18, w * w - fixed, w * w - fixed], 'symbol count');
    }
}

module.exports = {dominators, capacity};
