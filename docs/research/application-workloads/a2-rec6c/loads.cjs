// Backward per-byte check, independent of forward register tags and
// of the forward stack parser. Include nominal through-pointer writes
// into P and report all intervening opaque effects which need a proof.
'use strict';

const {same, check, hex, one, series} = require('../a2-rec6/records.cjs');
const {call, sorted, tsv} = require('./graph.cjs');

const widths = {
    MOVUPSmr: 16, MOV64mr: 8, MOV32mr: 4, MOV32mi: 4, MOVPQI2QImr: 8,
    MOV64rm: 8, MOV32rm: 4, CMP32rm: 4, MOVSX64rm32: 4
};

function loads(x, g) {
    const writes = new Map(), reads = new Map(), opaque = new Set();
    for (const a of g.nodes) {
        const r = x.byPC.get(a);
        if (call(r)) {
            const parts = [[0, 32]];
            if (a === 0x31ff) parts.push([0x60, 20]);
            if ([0x3413, 0x3463, 0x34f1].includes(a)) parts.push([0x70, 16]);
            writes.set(a, parts);
        } else if (r.asm.includes('[rsp') && !r.op.startsWith('LEA')) {
            const base = Number(r.asm.match(/\[rsp \+ (0x[\da-f]+)\]/)?.[1]);
            const n = widths[r.op];
            check(Number.isInteger(base) && n, 'fixed operand ' + hex(a));
            check(base + n <= 0xa8 || (base === 0xf0 && n === 8), 'stack ownership ' + hex(a));
            if (r.effects[1] === 'W') writes.set(a, [[base, n]]);
            else reads.set(a, [base, n]);
        } else if (r.effects[1] === 'W' && !r.asm.startsWith('push ')) opaque.add(a);
    }

    const rows = [['load','line','offset','bytes','origin','byte_visits','calls_crossed','other_stores_crossed']];
    let visits = 0;
    for (const [pc, [offset, n]] of reads) {
        const sites = new Set(), calls = new Set(), stores = new Set();
        const start = visits;
        for (let b = offset; b < offset + n; b++) {
            const todo = [...g.pred.get(pc)], seen = new Set();
            const defs = new Set();
            while (todo.length) {
                const a = todo.pop();
                if (seen.has(a)) continue;
                seen.add(a);
                visits++;
                if (writes.get(a)?.some(([lo, width]) => b >= lo && b < lo + width)) {
                    defs.add(a);
                    continue;
                }
                check(a !== g.start, 'uninitialized stack byte ' + hex(b));
                if (call(x.byPC.get(a))) calls.add(a);
                if (opaque.has(a)) stores.add(a);
                todo.push(...g.pred.get(a));
            }
            sites.add(one([...defs], 'conditional reaching write ' + hex(pc)));
        }
        const origin = one([...sites], 'inconsistent byte provenance ' + hex(pc));
        if (offset === 0x44) same(origin, 0x3239, 'version spill');
        if (offset === 0xf0) same(origin, 0x317e, 'input spill');
        if (pc === 0x3324) same(origin, 0x32cc, 'raw save');
        rows.push([hex(pc), x.byPC.get(pc).line, hex(offset), n, hex(origin), visits - start,
                   series(sorted(calls)) || '-', series(sorted(stores)) || '-']);
    }
    same([reads.size, opaque.size], [35, 18], 'load inventory');
    return {table: tsv(rows), visits};
}

module.exports = {loads};
