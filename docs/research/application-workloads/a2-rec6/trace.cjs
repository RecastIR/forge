// Narrow checks for the two recorded loops and their incoming edges.
'use strict';

const {check, same, hex, series, preferred} = require('./records.cjs');

function survey(x, p, stopEarly) {
    const seen = new Set();
    const queue = [+x.pe.entry_point_rva, 0x1010, 0x1130,
                   ...x.pe.tls.callback_vas.map(v => Number(v) - preferred)];
    while (queue.length) {
        const pc = queue.pop();
        if (seen.has(pc)) continue;
        seen.add(pc);
        if (stopEarly && (pc === p.site || pc === p.other)) continue;
        const row = x.byPC.get(pc);
        queue.push(...row.targets);
        if (!/^(jmp |ret)/.test(row.asm)) queue.push(pc + row.size);
    }
    return seen;
}

// Assume successful calls return preserving the stated loop invariant.
// Explore both score outcomes, including the distinct Release memcpy path.
function loop(x, p, backwards) {
    const {debug, byPC} = x;
    const start = debug ? 0xb7fd : 0x7e66;
    const end = debug ? 0xb8ee : 0x7f1b;
    const seeds = [[start, undefined]];
    const visited = new Set();
    const hits = new Set();
    const loads = new Set();
    const latches = new Set();
    let exits = 0;
    while (seeds.length) {
        const [pc, incoming] = seeds.pop();
        const key = hex(pc) + '/' + incoming;
        if (visited.has(key)) continue;
        check(visited.size < 1500, 'unbounded loop states');
        visited.add(key);
        let i = incoming;
        if (pc === end) {
            same(i, 8, 'exit index');
            ++exits;
            continue;
        }

        const r = byPC.get(pc);
        const fall = pc + r.size;
        let next = [fall];
        if (pc === start) {
            same(r.asm, debug ? 'mov dword ptr [rbp - 0x4], 0x0' : 'xor esi, esi', 'init');
            i = 0;
        } else if (debug ? pc === 0xb8e0 : pc === 0x7e80 || pc === 0x7f08) {
            same(r.asm, debug ? 'add dword ptr [rbp - 0x4], 0x1' : 'add rsi, 0x1', 'increment');
            latches.add(pc);
            ++i;
        }
        if (pc === p.read) {
            check(i >= 0 && i < 8, 'read outside table');
            loads.add(i);
        }
        if (pc === p.site) hits.add(i);
        if (r.asm.startsWith('jmp ')) next = r.targets;
        if (r.op.startsWith('JCC')) {
            const taken = r.targets[0];
            if (pc === 0xb8e8) next = [i <= 7 ? taken : fall];
            else if (pc === 0x7e88) next = [i === 8 ? taken : fall];
            else if (pc === 0x7f15) next = [i !== 8 ? taken : fall];
            else {
                same(pc, debug ? 0xb8bf : 0x7ef6, 'score branch');
                next = [fall, taken];
            }
        }
        if (backwards) next.reverse();
        for (const succ of next) seeds.push([succ, i]);
    }
    const order = set => [...set].sort((a, b) => a - b);
    same(order(loads), [0, 1, 2, 3, 4, 5, 6, 7], 'indices');
    same(order(hits), order(loads), 'loaded indices reach call');
    same(order(latches), debug ? [0xb8e0] : [0x7e80, 0x7f08], 'latches');
    same(exits, 1, 'distinct exit states');
    return [visited.size, series(order(latches)), order(loads).join(',')];
}

function trace(x, p) {
    const {rows, debug, byPC} = x;
    const root = debug ? 0xb78a : 0x7e10;
    const {body, end} = x.entry(root, 'Mask_mask');
    const seen = survey(x, p, false);
    check(rows.every(r => seen.has(r.pc) === r.candidate), 'candidate projection');
    const cut = survey(x, p, true);
    check(cut.has(p.site) && cut.has(p.other) === debug, 'first arrivals');
    check(byPC.get(p.site).targets.every(t => !cut.has(t)), 'independent target path');

    // Count explicit targets including repeated slots. Calls also have a possible fallthrough.
    const incoming = rows.flatMap(r => r.targets.filter(t => t >= root && t < end)
        .map(t => hex(r.pc) + '>' + hex(t)));
    const expected = debug
        ? '51f7>b78a b7c3>b7cf b7ca>b8fe b7e5>b7fd b7f8>b8fe b804>b8e4 b8bf>b8e0 b8e8>b809'
        : '35cd>7e10 7e4a>7f41 7e60>7f39 7e75>7e8e 7e88>7f1b 7ef6>7e80 7f15>7e8e 7f48>7f23';
    same(incoming.map(s => s.replaceAll('0x', '')).join(' '), expected, 'incoming edges');
    const ops = debug ? {
        b810: 'mov eax, dword ptr [rbp - 0x4]', b813: 'cdqe', b815: 'lea rdx, [8*rax]',
        b81d: 'lea rax, [rip + 0x1081c]', b824: 'mov r9, qword ptr [rdx + rax]',
        b828: 'mov rcx, qword ptr [rbp - 0x18]', b82c: 'mov rdx, qword ptr [rbp + 0x18]',
        b830: 'mov eax, dword ptr [rbp + 0x10]', b833: 'mov r8, rcx', b836: 'mov ecx, eax',
        b838: 'call r9', b83b: 'mov dword ptr [rbp - 0x28], eax',
        b86b: 'idiv dword ptr [rbp - 0xc]', b8e4: 'cmp dword ptr [rbp - 0x4], 0x7', b8e8: 'jle'
    } : {
        '7e6e': 'lea r15, [rip + 0x144ab]', '7e84': 'cmp rsi, 0x8', '7e88': 'je',
        '7e8e': 'mov r8, rdi', '7e91': 'mov rdx, r14', '7e94': 'mov ecx, ebp',
        '7e96': 'call qword ptr [r15 + 8*rsi]', '7eaa': 'mov ebx, eax',
        '7ec2': 'idiv r12d', '7f0c': 'call 0x140017300 <memcpy>', '7f11': 'cmp rsi, 0x8', '7f15': 'jne'
    };
    for (const [pc, op] of Object.entries(ops)) {
        const asm = byPC.get(parseInt(pc, 16)).asm.split(' #')[0];
        same(op.startsWith('j') ? asm.split(' ')[0] : asm, op, 'instruction ' + pc);
    }
    const writes = body.filter(r => debug ? /^(?:add|mov) dword ptr \[rbp - 0x4\],/.test(r.asm)
        : /^(?:[a-z]+) (?:rsi|esi|r15|r15d),/.test(r.asm) && !r.asm.startsWith('cmp'));
    same(writes.map(r => r.pc), debug ? [0xb7fd, 0xb8e0] : [0x7e34, 0x7e66, 0x7e6e, 0x7e80, 0x7f08],
         'listed counter/base definitions');
    const result = loop(x, p, false);
    same(loop(x, p, true), result, 'loop order');
    const jumps = rows.filter(r => r.edge === 'unknown' && r.op.startsWith('JMP'));
    const unknown = rows.filter(r => r.edge === 'unknown');
    return [p.build, hex(root), series([p.read, p.site]), seen.size, cut.size, cut.has(p.other),
            unknown.length, unknown.filter(r => r.candidate).length, series(jumps.map(r => r.pc)),
            ...result, expected];
}

// In main only. Grant ordinary returns, stop at exit. Suppress the
// candidate continuation in one pass to test dependence on that edge.
function prefix(x, p, cut) {
    const main = x.functions.find(f => +f.start_rva <= p.scalar && p.scalar < +f.end_rva);
    const from = new Map();
    const reachable = new Set([+main.start_rva]);
    for (const pc of reachable) {
        check(pc >= +main.start_rva && pc < +main.end_rva, 'main extent');
        const r = x.byPC.get(pc);
        if (cut && pc === p.scalar) continue;
        if (r.asm.endsWith(' <exit>')) {
            const thunk = x.byPC.get(r.targets[0]);
            check(thunk.edge === 'IAT' && thunk.asm.endsWith(' <__imp_exit>'), 'exit thunk');
            continue;
        }
        const next = r.asm.startsWith('j') ? [...r.targets] : [];
        if (!/^(ret|jmp )/.test(r.asm)) next.push(pc + r.size);
        for (const target of next) {
            if (!from.has(target)) from.set(target, []);
            from.get(target).push(pc);
            reachable.add(target);
        }
    }
    check(reachable.has(p.scalar), 'missing candidate');
    const seen = new Set([p.scalar]);
    const edges = [];
    for (const target of seen) {
        for (const pc of from.get(target) || []) {
            edges.push(pc + '>' + target);
            seen.add(pc);
        }
    }
    check(!seen.has(p.scalar + x.byPC.get(p.scalar).size), 'self-dependent slice');
    check(seen.has(x.debug ? 0x42a3 : 0x17458), 'parser absent');
    if (x.debug && p.scalar === 0x3c88) {
        const parser = new Set([0x42a3]);
        let visits = 0;
        for (const next of parser) {
            for (const prev of from.get(next) || []) {
                ++visits;
                parser.add(prev);
            }
        }
        same([parser.size, visits], [279, 315], 'earlier parser slice');
        same([...seen].filter(pc => !parser.has(pc)), [0x3c88, 0x3c81, 0x3c7c, 0x3c76],
             'additional size-error positions');
    }
    return [seen.size, edges.length, new Set(edges).size];
}

function storage(x, p) {
    const widths = {byte: 1, word: 2, dword: 4, qword: 8, xmmword: 16};
    const writes = x.references.filter(([r]) => r.effects.includes('W'));
    for (const [r, a] of writes) {
        const width = widths[r.asm.match(/(\w+) ptr \[rip/)[1]];
        check(width && [p.table, p.cell].every(b => a + width <= b || a >= b + (b === p.cell ? 8 : 64)),
              'overlapping fixed write ' + hex(r.pc));
    }
    const arrivals = prefix(x, p, true);
    same(arrivals, prefix(x, p, false), 'scalar prefix without cut');
    same(arrivals, x.debug ? [283, 319, 315] : [240, 276, 272], 'main prefix');
    const producer = prefix(x, {...p, scalar: p.producer}, true);
    same(producer, x.debug ? [282, 318, 314] : arrivals, 'load prefix');
    return [p.build, x.references.length, writes.length, hex(p.scalar), ...arrivals,
            hex(p.producer), ...producer];
}

module.exports = {trace, storage};
