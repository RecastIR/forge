'use strict';

const {check, same, one, hex, series} = require('../a2-rec6/records.cjs');
const {call, sorted, next, graph, cut, expect, frame, walk, tsv} = require('./graph.cjs');
const size = {byte: 1, word: 2, dword: 4, qword: 8, xmmword: 16};

function stack(operand) {
    const m = operand.match(/^(\w+) ptr \[rsp(?: \+ (0x[\da-f]+))?\]$/);
    if (!m) return null;
    check(Object.hasOwn(size, m[1]), 'stack width');
    return [+m[2] || 0, size[m[1]]];
}

function helpers(x, main, input) {
    const heads = new Set(x.functions.map(f => +f.start_rva));
    const rip = new Map(x.references.map(([r, a]) => [r.pc, a]));
    const crt = x.pe.imports[1];
    same(crt.name, 'msvcrt.dll', 'CRT');
    const first = x.iat[0] + 8 * (1 + x.pe.imports[0].symbols.length);
    const thunks = new Map();
    const seen = new Map(), interior = [], outerWrites = [], indirect = [];
    const queue = [0x4500, 0x4550, 0x46c0, 0x4a80, 0x73d0, 0x59c0];

    function service(row, site) {
        same(row.edge, 'IAT', 'import thunk ' + hex(row.pc));
        const slot = rip.get(row.pc);
        const name = crt.symbols[(slot - first) / 8].name;
        if (!thunks.has(name)) thunks.set(name, {slot, sites: new Set()});
        const use = thunks.get(name);
        same(use.slot, slot, 'unique slot');
        use.sites.add(site);
    }

    function dispatch(row) {
        if (row.edge === 'IAT') return service(row, row.pc);
        for (const a of row.targets) {
            const target = x.byPC.get(a);
            if (target?.edge === 'IAT' && target.op.startsWith('JMP')) service(target, row.pc);
            else if (heads.has(a)) queue.push(a);
            else interior.push([row.pc, a]);
        }
    }
    for (const a of main.nodes)
        if (call(x.byPC.get(a)) && a !== main.goal) dispatch(x.byPC.get(a));

    // Inventory all declared rows of these helpers, including failure paths.
    // Never expand either encoding site or a mask body.
    while (queue.length) {
        const a = queue.shift();
        if (seen.has(a)) continue;
        check(a === 0x2fc0 || a === 0x3040 || (a >= 0x42f0 && a < 0x7550) ||
              [0x7f50,0x7fd0,0x8010,0x8030,0x17f60].includes(a), 'outside scope ' + hex(a));
        const label = x.byPC.get(a).name;
        const {body, end, detail} = x.entry(a, label);
        const depth = [...detail.matchAll(/ALLOC_\w+ size=(\d+)|PUSH_NONVOL reg=/g)]
            .reduce((n, m) => n + Number(m[1] || 8), 0);
        const writes = [], external = [];
        let local = 0;
        for (const row of body) {
            if (row.edge.startsWith('initial-rel32')) indirect.push(row.pc);
            else check(['', 'return', 'direct', 'IAT'].includes(row.edge), 'edge ' + hex(row.pc));
            if (call(row) || row.targets.some(t => t < a || t >= end)) {
                dispatch(row);
                external.push(row.pc);
            }
            if (row.effects[1] !== 'W' || row.asm.startsWith('push ')) continue;
            const dst = row.asm.split(',')[0].split(' ').slice(1).join(' ');
            if (!dst.includes('[rsp')) {
                writes.push(row.pc);
                continue;
            }
            const [offset, n] = stack(dst);
            if (offset + n <= depth) local++;
            else {
                const relative = offset - depth - 8;
                check(relative >= 0 && relative + n <= 32, 'cross-frame write ' + hex(row.pc));
                outerWrites.push([row.pc, relative, n]);
            }
        }
        seen.set(a, [hex(a), label, body[0].line, body.at(-1).line, body.length, depth,
                     local, series(writes) || '-', series(external) || '-']);
    }

    same(interior, [[0x17f69, 0x5bf0]], 'cold rejoin');
    expect(x, [[0x5baa, 0x17f60], [0x17f69, 0x5bf0]]);
    same(sorted(indirect), [0x4321,0x490d,0x4b27,0x5bc1], 'initial jump projections');
    same(outerWrites, [[0x6a39,8,8], [0x6cbc,0,8]], 'caller home writes');
    const table = [['helper','symbol','first_line','last_line','rows','depth','local_stores',
                    'other_store_sites','call_or_exit_sites']];
    for (const a of sorted(seen.keys())) table.push(seen.get(a));
    const services = [['import','iat','signature_name','sites_in_scope']];
    const absent = [];
    for (const name of [...thunks.keys()].sort()) {
        const {slot, sites} = thunks.get(name);
        const listed = input.signature.includes('"msvcrt.dll", "' + name + '"');
        services.push([name, hex(slot), listed, series(sorted(sites))]);
        if (!listed) absent.push(name);
    }
    same(absent, ['_strdup','memmove','memset','realloc'], 'missing names');
    return {helpers: tsv(table), services: tsv(services),
        functions: seen.size, rows: table.slice(1).reduce((n, row) => n + row[4], 0)};
}

function memory(x, input) {
    const rip = new Map(x.references.map(([r, a]) => [r.pc, a]));
    const list = [
        [0x1b528, 8, '.rdata', [0x33cb]],
        [0x1b660, 25, 'finder.0', [0x6820]],
        [0x1b680, 49, 'finder.1', [0x6627]],
        [0x1b740, 34 * 4, 'versionPattern', [0x689e]],
        [0x1b7e0, 41 * 8, 'alignmentPattern', [0x6797]],
        [0x1b940, 41 * 32, 'eccTable', [0x64e1]],
        [0x1bea0, 41 * 28, 'qrspecCapacity', [0x6350,0x63f0,0x6410,0x64e8,0x65f1]]
    ];
    const section = one(x.pe.sections.filter(s => s.name === '.rdata'), 'constants');
    same(section.permissions, 'r--', 'declared read-only');
    for (const [a, n, name, refs] of list) {
        const owner = a === 0x1b528 ? 'qrencode.c.obj' : 'qrspec.c.obj';
        x.object('.rdata', a, n, owner);
        if (a !== 0x1b528) same(x.symbol(a, name), 'r', 'constant symbol');
        for (const pc of refs) same(rip.get(pc), a, 'RIP ' + hex(pc));
        check(a >= +section.rva && a + n <= +section.rva +
              Math.min(section.raw_size, section.virtual_size), 'constant extent');
        for (const b of x.pe.relocations)
            check(!b.entries.some(e => e.type && +e.rva < a + n && +e.rva + 8 > a), 'constant fixup');
    }
    same(rip.get(0x63a0), 0x1bea0 + 32, 'first words');
    for (const [src, anchor] of [
        ['instance', 'bytes(size)'], ['instance', 'std::vector<uint8_t> bytes;'],
        ['heap', 'addressSpace.findVacant'], ['heap', 'addressSpace.publish'],
        ['heap', 'instance.heap.find(address)'], ['heap', 'addressSpace.release'],
        ['crtHeap', 'allocate(owner, count * size, *outAddress)'],
        ['crtHeap', 'freeHeapBlock(owner, address, releasedSize)'],
        ['qrencode', 'filler->dir = -1;'], ['qrencode', 'filler->bit = -1;'],
        ['qrinput', 'QRinput_setVersion(input, ver);'], ['qrinput_h', 'struct _QRinput {'],
        ['bitstream', 'malloc((size + 7) / 8)'], ['rsecc', 'memmove(&ecc[0], &ecc[1], ecc_length - 1);']
    ]) check(input[src].includes(anchor), 'source anchor ' + anchor);
}

function localReturns(x) {
    expect(x, [
        [0x63f7, 'movsxd rcx, ecx'], [0x63fa, 'lea rax, [8*rcx]'], [0x6402, 'sub rax, rcx'],
        [0x6405, 'mov eax, dword ptr [rdx + 4*rax]'], [0x6425, 'mov eax, dword ptr [rdx + 4*rax + 0x8]'],
        [0x64f4, 'lea r9, [rdx + 4*rcx]'], [0x652e, 'idiv r10d'], [0x655f, 'idiv ebx'],
        [0x65e0, 'lea eax, [rcx - 0x1]'], [0x65e5, 'cmp eax, 0x27'], [0x65e8, 0x69b9],
        [0x65ee, 'movsxd rsi, ecx'], [0x65f8, 'lea rax, [8*rsi]'], [0x6600, 'sub rax, rsi'],
        [0x6603, 'mov ebx, dword ptr [rdx + 4*rax]'], [0x6606, 'mov edx, 0x1'],
        [0x660b, 'mov ecx, ebx'], [0x660d, 'imul ecx, ebx'], [0x6610, 'movsxd rcx, ecx'],
        [0x6613, 0x17270], [0x6618, 'mov r10, rax'], [0x661e, 0x69b9],
        [0x692b, 'mov rax, r10'], [0x69b9, 'xor r10d, r10d'], [0x69bc, 0x692b],
        [0x6a41, 'mov rbx, rcx'], [0x6a52, 'cmp qword ptr [rsp + 0x118], 0x1e'],
        [0x6a5b, 0x6dbb], [0x6a7c, 0x17310], [0x6aa6, 'test rbx, rbx'], [0x6aa9, 0x6bd0],
        [0x6b06, 0x17308], [0x6b9b, 0x17308], [0x6103, 0x17320], [0x61b3, 0x17320],
        [0x625e, 0x172f8], [0x62b2, 'mov byte ptr [r8], al'], [0x6331, 0x172b8], [0x633e, 0x172b8]
    ]);
    const construct = graph(x, 0x65d0, 0x693e, false, (_, t) => t === 0x69b9);
    same(construct.fn.body.filter(r => /^(?!test |cmp )\w+ r10[bdw]?,/.test(r.asm))
         .map(r => r.pc), [0x6618, 0x69b9], 'return provenance');
    for (const pc of [0x65e8,0x6603,0x6613,0x6618,0x692b])
        check(cut(construct, [pc]), 'constructor success ' + hex(pc));
    const nonempty = graph(x, 0x6a20, 0x6bd0, false, (a, t) => a === 0x6aa9 && t === 0x6bd0);
    const either = [0x6b06, 0x6b9b];
    check(cut(nonempty, [0x6a7c]) && cut(nonempty, either) &&
          either.every(pc => !cut(nonempty, [pc])), 'mandatory services for nonempty success');
    check(!cut(graph(x, 0x6a20, 0x6bd0), either), 'zero data bypass');
    return {constructorRows: construct.nodes.length, nonemptyRows: nonempty.nodes.length};
}

function releases(x, g) {
    const post = walk(graph(x, g.start, 0x356c).all, [next(x.byPC.get(g.goal))]);
    const rows = [['free','line','arg_instruction','pre_goal','post_return','to_goal','necessary']];
    const required = [];
    for (const [i, r] of g.fn.body.entries()) {
        if (!r.targets.includes(0x172b8)) continue;
        const arg = g.fn.body[i - 1];
        check(arg.asm.startsWith('mov rcx, '), 'free argument');
        const necessary = cut(g, [r.pc]);
        if (necessary) required.push(r.pc);
        rows.push([hex(r.pc), r.line, arg.asm, g.reachable.has(r.pc), post.has(r.pc),
                   g.back.has(r.pc), necessary]);
    }
    same(required, [0x349d,0x34a7,0x34b1,0x34b9], 'necessary frees');
    same(rows.length, 20, 'all releases');
    return tsv(rows);
}

function audit(x, g, input) {
    same([g.fn.body.length, g.nodes.length, g.joins.length, frame(x, g).delta],
         [309, 240, 12, 232], 'prefix');
    same(x.rows.filter(r => r.edge === 'unknown').length, 34, 'unresolved survey transfers');
    same(x.rows.filter(r => r.targets.includes(0x7e10)).map(r => r.pc), [g.goal], 'mask caller');
    memory(x, input);
    return {...helpers(x, g, input), ...localReturns(x), frees: releases(x, g)};
}

module.exports = {audit, stack};
