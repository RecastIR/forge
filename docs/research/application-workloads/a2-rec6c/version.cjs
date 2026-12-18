'use strict';

const {check, same, hex} = require('../a2-rec6/records.cjs');
const {graph, expect, cut, call, sorted} = require('./graph.cjs');

// Prove the range of a normal return without assuming a capacity value.
function minimum(x) {
    const f = x.entry(0x63a0, 'QRspec_getMinimumVersion');
    expect(x, [
        [0x63a7, 'mov r9d, 0x1'], [0x63ad, 'mov edx, edx'], [0x63af, 0x63c6],
        [0x63b8, 'add r9d, 0x1'], [0x63bc, 'add r8, 0x1c'],
        [0x63c0, 'cmp r9d, 0x29'], [0x63c4, 0x63e0], [0x63c6, 'mov eax, dword ptr [r8]'],
        [0x63c9, 'sub eax, dword ptr [r8 + 4*rdx + 0x8]'], [0x63d0, 0x63b8],
        [0x63d2, 'mov eax, r9d'], [0x63e0, 'mov r9d, 0x28'], [0x63e6, 'mov eax, r9d']
    ]);
    same(f.body.filter(r => r.edge === 'return').map(r => r.pc), [0x63d5, 0x63e9], 'minimum exits');
    same(f.body.filter(r => r.edge === 'direct').map(r => r.asm.split(' ')[0]),
         ['jmp', 'je', 'jl'], 'minimum control');
    for (let i = 1; i <= 40; i++) {
        const ptr = 0x1bec0 + 28 * (i - 1);
        for (let l = 0; l < 4; l++)
            same(ptr + 4 * l + 8, 0x1bea0 + 28 * i + 12 + 4 * l, 'capacity access');
    }
}

// Reaching low-EAX producers at the comparisons and store, with no
// appeal to source-level loop order. Every incoming route must agree.
function writers(x, g, pc) {
    const todo = [...g.pred.get(pc)], found = new Set(), seen = new Set();
    while (todo.length) {
        const a = todo.pop();
        if (seen.has(a)) continue;
        seen.add(a);
        const r = x.byPC.get(a);
        if (call(r) || /^(?!test |cmp )\w+ (?:[re]ax|ax|al|ah),/.test(r.asm)) found.add(a);
        else {
            check(a !== g.start, 'incoming EAX');
            todo.push(...g.pred.get(a));
        }
    }
    return sorted(found);
}

function conversion(x, reverse, allowMicro = false) {
    minimum(x);
    expect(x, [
        [0x52ec, 'mov rsi, rcx'], [0x5300, 'mov r9d, dword ptr [rsi + 0x18]'], [0x5307, 0x5630],
        [0x53a1, 0x63a0], [0x53c2, 0x63a0], [0x5451, 0x63a0], [0x5485, 0x63a0],
        [0x53e0, 'cmp dword ptr [rsi], eax'], [0x53e2, 0x545a],
        [0x5456, 'cmp eax, dword ptr [rsi]'], [0x5458, 0x548e],
        [0x545a, 'mov edx, dword ptr [rsi + 0x18]'], [0x545f, 0x5684],
        [0x5465, 'cmp eax, 0x28'], [0x5468, 0x5684], [0x5472, 'mov dword ptr [rsi], eax'],
        [0x548a, 'cmp eax, dword ptr [rsi]'], [0x548c, 0x545a],
        [0x549b, 0x55a0], [0x55a0, 0x6350], [0x5580, 0x6240], [0x558b, 0x6320],
        [0x5431, 'xor ebx, ebx'], [0x5433, 'mov rax, rbx'], [0x5590, 'mov rax, rbx']
    ]);
    same([0x5307, 0x53e2, 0x5458, 0x545f, 0x5468, 0x548c, 0x549b]
        .map(a => x.byPC.get(a).asm.split(' ')[0]), ['jne','jl','jle','jne','ja','jg','je'], 'guards');
    // Before excluding either update-error edge, establish the EAX sources.
    const all = graph(x, 0x52e0, 0x559f);
    same(all.fn.body.filter(r => r.edge === 'return').map(r => r.pc), [0x5442, 0x559f], 'stream exits');
    const zero = graph(x, 0x52e0, 0x5442);
    check(cut(zero, [0x5431]), 'failure clears return');
    const tests = [0x53e0, 0x5456, 0x548a, 0x5465, 0x5472];
    const defs = tests.map(pc => writers(x, all, pc));
    const updates = [0x53a1, 0x53c2, 0x5451, 0x5485];
    same(defs, [updates.slice(0, 2), [0x5451], [0x5485], updates, updates], 'version sources');

    const g = graph(x, 0x52e0, 0x559f, false, (a, t) =>
        !allowMicro && ((a === 0x5307 && t === 0x5630) || (a === 0x549b && t === 0x54a1) ||
                        ([0x545f, 0x5468].includes(a) && t === 0x5684)));
    const stores = g.nodes.filter(a => {
        const r = x.byPC.get(a);
        return r.effects[1] === 'W' && !r.asm.startsWith('push');
    });
    if (!allowMicro) {
        same(stores, [0x5357,0x535b,0x53e8,0x5472,0x5474,0x5674,0x5678], 'stream writes');
        for (const pc of [0x53e0, 0x548e, 0x55a0, 0x5580, 0x558b])
            check(cut(g, [pc]), 'QR success through ' + hex(pc));
    }

    // Two classes, 0 and [1,40], exact for positivity under an intact Q
    // and no other overlapping write. A failed access supplies no result.
    const pending = [[g.start, false], [g.start, true]], seen = new Set();
    const exits = new Set();
    while (pending.length) {
        const [a, positive] = pending.pop();
        const key = a * 2 + Number(positive);
        if (seen.has(key)) continue;
        seen.add(key);
        if (a === g.goal) exits.add(positive);
        const succ = [...g.succ.get(a)];
        for (const t of reverse ? succ.reverse() : succ) {
            // Zero is smaller than every normal minimum. It must take the update.
            if (!positive && [0x53e2, 0x5458, 0x548c].includes(a) && t !== 0x545a) continue;
            pending.push([t, positive || a === 0x5472]);
        }
    }
    check(exits.size, 'no version exit');
    return {allRows: all.nodes.length, rows: g.nodes.length, joins: g.joins.length,
        visits: seen.size, positive: !exits.has(false), stores: stores.map(hex)};
}

module.exports = {conversion};
