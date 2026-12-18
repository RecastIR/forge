'use strict';

const {check, same, one, hex} = require('../a2-rec6/records.cjs');
const {call, next, graph, cut, expect, frame, incoming, series, sorted, tsv} = require('./graph.cjs');

// Slice only the demanded pointer. Stop at each constructor, incoming RCX
// or list projection. Unrecognized definitions on the slice invalidate it.
function sources(x, g, before, register, reverse) {
    const pending = [[before, register]], seen = new Set(), result = new Set();
    while (pending.length) {
        const [pc, reg] = pending.pop();
        const key = pc + '/' + reg;
        if (seen.has(key)) continue;
        seen.add(key);
        if (pc === g.start) {
            same(reg, 'rcx', 'incoming input pointer');
            result.add(pc);
            continue;
        }
        const order = [...g.pred.get(pc)];
        for (const a of reverse ? order.reverse() : order) {
            const r = x.byPC.get(a);
            const def = r.asm.match(/^(\w+) ([a-z0-9]+), (.+)$/);
            if (call(r) && reg !== 'rbx') {
                check(reg === 'rax' && [0x4500, 0x4550].includes(r.targets[0]),
                      'pointer through volatile at ' + hex(a));
                result.add(a);
            } else if (def && !['cmp', 'test'].includes(def[1]) &&
                       [reg, 'e' + reg.slice(1), reg.slice(1), reg[1] + 'l'].includes(def[2])) {
                same(def.slice(1, 3), ['mov', reg], 'full pointer ' + hex(a));
                if (['rbx', 'rcx', 'rax'].includes(def[3])) pending.push([a, def[3]]);
                else {
                    same(def[3], 'qword ptr [rbx]', 'list projection');
                    result.add(a);
                }
            } else pending.push([a, reg]);
        }
    }
    check(result.size, 'no origin');
    return {origins: sorted(result), visits: seen.size};
}

function producers(x) {
    expect(x, [
        [0x3db4, 'mov dword ptr [rsp + 0x20], 0x0'], [0x3dc3, 0x3ac0],
        [0x3df2, 'mov dword ptr [rsp + 0x20], 0x0'], [0x3dfc, 0x3ac0],
        [0x3f39, 'mov dword ptr [rsp + 0x20], 0x1'], [0x3f43, 0x3ac0],
        [0x3ae3, 'mov r8d, dword ptr [rsp + 0x60]'], [0x3aeb, 0x3b40],
        [0x450a, 'cmp ecx, 0x28'], [0x450f, 'cmp edx, 0x3'],
        [0x4514, 'mov ecx, 0x28'], [0x4519, 0x172f8], [0x4523, 'mov dword ptr [rax], ebx'],
        [0x4529, 'mov dword ptr [rax + 0x4], esi'], [0x452c, 'mov qword ptr [rax + 0x18], 0x0'],
        [0x4534, 'movups xmmword ptr [rax + 0x8], xmm0'], [0x456f, 0x4500],
        [0x4579, 'mov dword ptr [rax + 0x18], 0x1'], [0x4a90, 0x49e0],
        [0x4a9a, 'mov rdx, qword ptr [rbx + 0x10]'], [0x4aa3, 'mov qword ptr [rdx + 0x18], rax'],
        [0x4aa7, 'mov qword ptr [rbx + 0x10], rax'], [0x4aab, 'mov qword ptr [rax + 0x18], 0x0'],
        [0x4ac0, 'mov qword ptr [rbx + 0x8], rax'], [0x73f8, 0x17390], [0x74c9, 0x7230],
        [0x74ef, 0x7230], [0x6f81, 0x4a80], [0x719c, 0x4a80], [0x72a6, 0x4a80], [0x731f, 0x4a80],
        [0x41cc, 0x40c0], [0x421c, 0x40c0], [0x427f, 0x40c0],
        [0x40f3, 0x4500], [0x4114, 0x73d0], [0x4158, 0x4500], [0x4173, 0x4a80],
        [0x59d3, 'mov ecx, dword ptr [rcx + 0x18]'], [0x59d8, 0x5e49],
        [0x473a, 0x4838], [0x4838, 0x4500],
        [0x4120, 0x59c0], [0x4130, 0x3ff0], [0x413b, 0x57d0], [0x5a0e, 0x4720],
        [0x5c18, 0x4500], [0x5dc0, 0x4500], [0x5ccd, 0x5740], [0x5e65, 0x5740],
        [0x3ffc, 'mov rbx, qword ptr [rcx + 0x8]'], [0x4044, 'mov rbx, qword ptr [rbx + 0x8]'],
        [0x4062, 'mov qword ptr [rdi + 0x8], rax']
    ]);
}

function entries(x, main, reverse) {
    producers(x);
    const edges = incoming(x, main.start, main.fn.end);
    const expected = [
        [0x3b60, [0x3aed, 0x3b40], 0x3b08, 0x4a80, 'fresh+append'],
        [0x3bd0, [0x3bc0], 0, 0, 'borrow+inherited-return'],
        [0x3c2e, [0x3c00], 0x3c1b, 0x73d0, 'fresh+split'],
        [0x3d2e, [0x3d02], 0x3d1b, 0x73d0, 'micro+split+retry'],
        [0x3ed7, [0x3ea9], 0x3ec4, 0x4a80, 'micro+append+retry'],
        [0x4070, [0x4029, 0x405f], 0, 0, 'list+first+later']
    ];
    same(edges.map(r => r.pc), expected.map(e => e[0]), 'six arrivals');
    const rows = [['site','line','caller','start','outer_sites','op','candidate','return','delta',
                   'zero_edges','origins','helper','inferred_modes','past_zero_if_preserved',
                   'open_input','caller_rows','joins','slice_visits']];
    const cases = [];
    for (const r of reverse ? edges.reverse() : edges) {
        const site = r.pc;
        const [, origins, helper, dest, missing] = expected.find(([a]) => a === site);
        const fn = one(x.functions.filter(f => site >= +f.start_rva && site < +f.end_rva), 'caller');
        const g = graph(x, +fn.start_rva, site, true);
        const outer = incoming(x, g.start, g.fn.end);
        const {delta} = frame(x, g);
        same([call(r), r.candidate, delta === 0], [site !== 0x3bd0, site !== 0x3bd0, site === 0x3bd0],
             'call vs tail');

        let visits = 0;
        function trace(at, reg) {
            const s = sources(x, g, at, reg, reverse);
            visits += s.visits;
            return s.origins;
        }
        same(trace(site, 'rcx'), origins, 'current Q');
        const previous = pc => one(g.pred.get(pc), 'straight line before ' + hex(pc));
        const guards = g.pred.get(site);
        for (const branch of guards) {
            const j = x.byPC.get(branch);
            const test = previous(branch), read = previous(test);
            check((j.asm.startsWith('je ') && j.targets[0] === site) ||
                  (j.asm.startsWith('jne ') && next(j) === site), 'zero arm');
            const base = x.byPC.get(read).asm.match(/^mov eax, dword ptr \[(r[bc]x) \+ 0x18\]$/);
            check(base && x.byPC.get(test).asm === 'test eax, eax', 'mode test');
            same(trace(read, base[1]), trace(branch, 'rcx'), 'mode and receiver');
        }
        if (helper) {
            expect(x, [[helper, dest]]);
            check(cut(g, [helper]), 'no helper bypass');
            same(trace(helper, dest === 0x4a80 ? 'rcx' : 'rdx'), origins, 'same helper argument');
        }
        const modes = origins.map(a => {
            const row = x.byPC.get(a);
            if (!call(row)) return '?';
            return row.targets[0] === 0x4500 ? '0' : '1';
        });
        const compatible = origins.filter((a, i) => modes[i] !== '1');
        const ret = call(r) ? hex(next(r)) : 'inherited';
        const data = [hex(site), r.line, r.name, hex(g.start), series(outer.map(z => z.pc)) || '-',
            call(r) ? 'call' : 'jmp', r.candidate, ret, delta, series(guards), series(origins),
            helper ? hex(helper) : '-', modes.join(','), series(compatible) || 'none', missing,
            g.nodes.length, series(g.joins) || '-', visits];
        cases.push({site, origins, compatible, missing, ret, visits});
        rows.push(data);
    }
    if (reverse) {
        cases.reverse();
        rows.splice(1, rows.length - 1, ...rows.slice(1).reverse());
    }
    return {cases, table: tsv(rows)};
}

module.exports = {entries};
