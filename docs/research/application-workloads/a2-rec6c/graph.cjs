// Only recorded x64 rows. A call may fall through. No callee is inlined.
'use strict';

const {check, same, one, hex, series} = require('../a2-rec6/records.cjs');
const sorted = items => [...items].sort((a, b) => a - b);
const next = r => r.pc + r.size;
const call = r => r.op.startsWith('CALL');
const within = (a, first, end) => a >= first && a < end;
const tsv = rows => rows.map(row => row.join('\t') + '\n').join('');

function expect(x, pairs) {
    for (const [pc, value] of pairs) {
        const r = x.byPC.get(pc);
        check(r, 'instruction ' + hex(pc));
        if (typeof value === 'number') {
            same([r.edge, r.targets], ['direct', [value]], 'target ' + hex(pc));
        } else {
            same(r.asm.split(' #')[0], value, 'operand ' + hex(pc));
        }
    }
}

function incoming(x, start, end) {
    const external = x.rows.filter(r => !within(r.pc, start, end) &&
        r.targets.some(t => within(t, start, end)));
    for (const r of external)
        same(r.targets, [start], 'entry only ' + hex(r.pc));
    return external;
}

function walk(edges, seeds, blocked = new Set()) {
    const seen = new Set();
    const pending = [...seeds];
    while (pending.length) {
        const a = pending.pop();
        if (seen.has(a) || blocked.has(a)) continue;
        seen.add(a);
        pending.push(...edges.get(a));
    }
    return seen;
}

function graph(x, start, goal, repeat = false, exclude = () => false) {
    const fn = x.entry(start, x.byPC.get(start).name);
    const all = new Map(), reverse = new Map(fn.body.map(r => [r.pc, []]));
    for (const r of fn.body) {
        let succ = [];
        if (r.pc !== goal || repeat) {
            if (call(r) || !r.edge) succ = [next(r)];
            else if (r.op.startsWith('JCC')) succ = [next(r), one(r.targets, 'branch')];
            else if (r.op.startsWith('JMP')) {
                same(r.edge, 'direct', 'jump kind');
                succ = r.targets.filter(t => within(t, start, fn.end));
            } else same(r.edge, 'return', 'terminator');
        }
        succ = succ.filter(t => !exclude(r.pc, t));
        for (const t of succ) {
            check(reverse.has(t), 'edge ' + hex(r.pc));
            reverse.get(t).push(r.pc);
        }
        all.set(r.pc, succ);
    }
    const reachable = walk(all, [start]), back = walk(reverse, [goal]);
    const nodes = sorted([...reachable].filter(a => back.has(a)));
    check(nodes.includes(goal), 'missing arrival ' + hex(goal));
    const keep = new Set(nodes);
    const trim = map => new Map(nodes.map(a => [a, sorted(map.get(a).filter(b => keep.has(b)))]));
    const pred = trim(reverse), succ = trim(all);
    const joins = nodes.filter(a => pred.get(a).length > 1);
    return {start, goal, fn, nodes, pred, succ, joins, reachable, back, all};
}

function cut(g, removed) {
    return !walk(g.all, [g.start], new Set(removed)).has(g.goal);
}

// Decode the straight-line prologue independently of the unwind record.
function frame(x, g) {
    const {detail, body} = g.fn;
    let i = 0;
    const pushes = [];
    while (body[i].asm.startsWith('push ')) {
        pushes.push(body[i].asm.slice(5).toUpperCase());
        i++;
    }
    same(pushes, [...detail.matchAll(/PUSH_NONVOL reg=(\w+)/g)].map(m => m[1]).reverse(),
         'saved registers');
    const space = Number(body[i].asm.match(/^sub rsp, (0x[\da-f]+)$/)?.[1] || 0);
    same(space, Number(detail.match(/ALLOC_\w+ size=(\d+)/)?.[1] || 0), 'local allocation');
    if (space) i++;
    const save = body[i].asm.match(/^movups xmmword ptr \[rsp \+ (0x[\da-f]+)\], xmm6$/);
    same(save ? +save[1] : 0, Number(detail.match(/SAVE_XMM128 reg=XMM6, offset=(\w+)/)?.[1] || 0),
         'vector save');
    if (save) {
        check(+save[1] >= 32 && +save[1] + 16 <= space, 'vector offset');
        i++;
    }
    same(body[i].pc - g.start, Number(detail.match(/PrologSize: (\d+)/)[1]), 'prologue size');
    const delta = space + pushes.length * 8;
    for (const a of g.nodes) {
        const r = x.byPC.get(a);
        if (call(r)) check(space >= 32 && delta % 16 === 8, 'call alignment and home');
        if (a >= body[i].pc)
            check(!/^(push|pop|leave|enter)\b|^[a-z]+ [re]sp,/.test(r.asm), 'fixed stack ' + hex(a));
    }
    return {delta, space};
}

module.exports = {sorted, next, call, tsv, expect, incoming, walk, graph, cut, frame, series};
