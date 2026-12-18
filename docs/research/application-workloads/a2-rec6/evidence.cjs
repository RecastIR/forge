'use strict';

const {profiles, image, check, same, one, hex, preferred, va, bases, series, fields} =
    require('./records.cjs');
const entryRow = require('./entries.cjs');
const {trace, storage} = require('./trace.cjs');

function indexed(input, x, p, sites, slots, entries) {
    const {build, site, other, table} = p;
    const {debug, byPC} = x;
    const tableRows = fields(input['tables.tsv']).filter(row => row[0] === build &&
        parseInt(row[2], 16) === table);
    same(tableRows.map(r => r.slice(1)), [other, site].map(pc =>
        [pc.toString(16), table.toString(16), '8', 'va64']), 'reviewed table shapes');
    const refs = x.references.filter(([, a]) => a >= table && a < table + 64);
    same(refs.map(([r, a]) => [r.pc, r.op, a]), (debug ? [0xb14a, 0xb81d] : [0x7dc4, 0x7e6e])
         .map(pc => [pc, 'LEA64r', table]), 'RIP references');
    same(x.symbol(table, 'maskMakers'), debug ? 'd' : 'r', 'data symbol');
    const owner = x.object(debug ? '.data' : '.rdata', table, 64);
    same([Number(owner[1]) - preferred, +owner[2]], [table, 64], 'table owner');

    const targets = byPC.get(site).targets;
    same([targets.length, new Set(targets).size], [8, 8], 'target count');
    const extents = targets.map((t, i) => entryRow(x, p, i, t));
    entries.push(...extents);
    for (const pc of [site, other]) {
        const row = byPC.get(pc);
        const line = one(sites.filter(r => +r[1] === pc), 'site witness');
        const producer = pc === site ? p.read : debug ? 0xb151 : pc;
        same(row.targets, targets, 'ordered targets at both callers');
        same([row.op, row.edge], [debug ? 'CALL64r' : 'CALL64m', 'initial-va64@' + hex(table)],
             'table form');
        same(line.slice(2), [row.name, row.op, debug ? 'table-register' : 'table-memory',
             hex(table), series(targets), hex(producer), 'initial-va64', String(row.candidate)],
             'secondary site ledger');
    }
    for (const [i, t] of targets.entries()) {
        const end = Number(extents[i][3]);
        const external = x.rows.filter(r => (r.pc < t || r.pc >= end) &&
            r.targets.some(a => a >= t && a < end));
        same(external.map(r => r.pc), [other, site], 'outside arrivals');
        const address = table + 8 * i;
        const perm = debug ? 'rw-' : 'r--';
        const offset = x.field(address, perm);
        for (const base of bases) {
            const relocated = va(preferred, t) + (base - preferred);
            same(relocated, va(base, t), 'rebase');
            check(va(base, address) % 8 === 0 && address + 8 <= table + 64, 'slot extent');
            slots.push([build, hex(site), hex(base), i, perm, hex(address), hex(offset),
                        hex(va(base, address)), hex(t), hex(relocated), hex(base + byPC.get(site).size + site)]);
        }
    }
    // A real name collision. Only Debug has this other slot immediately
    // after the eight. Check both distinct directories and result paths.
    const micro = debug ? table + 64 : 0x1c520;
    const alternate = debug ? 0xbe81 : 0x8200;
    const use = byPC.get(debug ? 0xc1e6 : 0x849b);
    same([use.edge, use.targets[0]], ['initial-va64@' + hex(micro), alternate], 'Micro QR entry');
    x.field(micro, debug ? 'rw-' : 'r--');
    x.object(debug ? '.data' : '.rdata', micro, 32, 'mmask.c.obj');
    const otherMask = x.entry(alternate, 'Mask_mask0');
    x.object('.text', alternate, otherMask.end - alternate, 'mmask.c.obj');
    const otherOps = otherMask.body.map(r => r.asm.split(' <')[0]);
    if (debug) {
        same(otherOps.slice(-9), ['add dword ptr [rbp - 0x8], 0x1',
             'mov eax, dword ptr [rbp - 0x8]', 'cmp eax, dword ptr [rbp + 0x10]',
             'jl 0x14000be9d', 'nop', 'nop', 'add rsp, 0x10', 'pop rbp', 'ret'], 'Micro row counter');
    } else {
        same(x.symbol(table + 64, 'finder.0'), 'r', 'adjacent object');
        same(otherOps.slice(0, 5), ['push rdi', 'push rsi', 'push rbx', 'test ecx, ecx',
             'jle 0x140008252'], 'Micro nonpositive branch');
        same(otherOps.slice(-4), ['pop rbx', 'pop rsi', 'pop rdi', 'ret'], 'Micro exit');
        same(otherMask.body.at(-4).pc, 0x8252, 'Micro epilogue');
    }
}

// Repeat the narrow definition count. A branch to the defining instruction
// still executes it. An arrival after that definition invalidates the count.
function supplied(x, pc, incoming, limit) {
    let row = x.byPC.get(pc);
    for (let i = 1; i <= limit; i++) {
        check(!incoming.has(row.pc), 'bypass ' + hex(row.pc));
        const prev = x.rows[row.line - 3];
        same(prev.pc + prev.size, row.pc, 'predecessor');
        if (/^(mov ecx, 0x[\da-f]+|xor ecx, ecx)$/.test(prev.asm)) return i;
        const safeMove = /^mov /.test(prev.asm) && !/^mov (rcx|ecx|cx|ch|cl),/.test(prev.asm);
        check(safeMove || (pc === 0x178ad && prev.asm === 'cmovne rsi, r14'),
              'ECX prefix ' + hex(pc));
        row = prev;
    }
    throw new Error('no local ECX definition ' + hex(pc));
}

function scalar(x, p, sites, cells) {
    const {build, cell, wrapper, scalar, producer, thunk} = p;
    const {debug, byPC} = x;
    const r = byPC.get(scalar);
    const offset = x.field(cell, 'rw-');
    const f = x.entry(wrapper, '__acrt_iob_func');
    same(x.symbol(cell, '__imp___acrt_iob_func'), 'D', 'cell symbol');
    same([r.op, r.edge, r.targets], [debug ? 'CALL64r' : 'CALL64m', 'initial-iob', [wrapper]], 'cell');
    same(x.references.find(([row]) => row.pc === producer)[1], cell, 'operand');
    same(byPC.get(debug ? 0x3c7c : 0x17493).asm, 'mov ecx, 0x2', 'stderr index');
    same(byPC.get(debug ? 0x3c8a : 0x174ae).asm, 'mov rcx, rax', 'caller consumes RAX');
    const ops = f.body.map(row => row.asm);
    same(ops, ['push rbx', 'sub rsp, 0x20', 'mov ebx, ecx', 'call ' + hex(preferred + thunk) +
        ' <__iob_func>', 'mov ecx, ebx', 'lea rdx, [rcx + 2*rcx]', 'shl rdx, 0x4', 'add rax, rdx',
        'add rsp, 0x20', 'pop rbx', 'ret'], 'wrapper body');

    const crt = x.pe.imports[1];
    same([crt.normalized_name, crt.symbols[5].name], ['msvcrt.dll', '__iob_func'], 'import');
    const first = x.iat[0] + 8 * (x.pe.imports[0].symbols.length + 1);
    const iob = first + 8 * 5;
    same(x.references.find(([row]) => row.pc === thunk)[1], iob, 'thunk slot');
    same([byPC.get(thunk).edge, x.symbol(iob, '__imp___iob_func')], ['IAT', 'I'], 'IAT identity');

    const incoming = new Set(x.rows.flatMap(row => row.targets));
    const direct = x.rows.filter(row => row.edge === 'direct' && row.targets.includes(wrapper));
    same(direct.length, 12, 'direct callers');
    for (const row of direct) supplied(x, row.pc, incoming, 5);
    const cellSites = sites.filter(s => +s[5] === cell);
    same(cellSites.length, debug ? 37 : 35, 'cell sites');
    const raw = x.rows.filter(row => row.edge === 'initial-iob');
    same(raw.filter(row => row.op.startsWith('JMP')).map(row => row.pc),
         debug ? [] : [0x1852], 'raw jump');
    same(raw.filter(row => row.op.startsWith('CALL')).map(row => row.pc),
         cellSites.filter(s => s[8] === 'initial-iob').map(s => +s[1]), 'raw cell calls');
    const held = cellSites.filter(s => s[4] === 'cell-held');
    same(held.map(s => [+s[1], +s[7], byPC.get(+s[1]).asm]),
         debug ? [] : [[0x2d85, 0x2c74, 'call r13'], [0x2e8b, 0x2c74, 'call r13']], 'held uses');
    let adjacent = 0;
    for (const s of cellSites) {
        const load = x.references.find(([row]) => row.pc === +s[7]);
        same([load?.[1], byPC.get(+s[1]).op], [cell, s[3]], 'source and operand');
        same(s[6], hex(wrapper), 'cell candidate');
        if (supplied(x, +s[1], incoming, 2) === 1) ++adjacent;
        let row = byPC.get(+s[1]);
        for (let i = 0; i < 10; i++) {
            row = byPC.get(row.asm.startsWith('jmp ') ? row.targets[0] : row.pc + row.size);
            if (/\b(rax|eax|ax|ah|al)\b/.test(row.asm)) break;
            check(!/^(call |ret|j(?!mp))/.test(row.asm), 'unfollowed result path');
        }
        check(/^mov .+, rax$/.test(row.asm), 'result read');
    }
    same(adjacent, debug ? 0 : 28, 'immediately preceding ECX');
    const witness = one(cellSites.filter(s => +s[1] === scalar), 'scalar site');
    same([witness[3], +witness[7], witness[8]], [r.op, producer, r.edge], 'ledger cell form');
    if (!debug) same(byPC.get(0x2880).asm.split(' #')[0], 'lea rax, [rip + 0x18174]', 'literal');

    for (const base of bases) {
        cells.push([build, hex(base), hex(scalar), hex(producer), hex(cell), hex(offset),
                    hex(va(base, cell)), hex(va(base, wrapper)), hex(f.record), hex(f.unwind),
                    hex(thunk), hex(iob), hex(va(base, scalar + r.size)), cellSites.length,
                    adjacent, direct.length]);
    }
}

function tsv(header, rows) {
    return header.split(' ').join('\t') + '\n' + rows.map(row => row.join('\t')).join('\n') + '\n';
}

function evidence(input) {
    const slots = [], entries = [], cells = [], graphs = [], writes = [];
    for (const p of profiles) {
        const x = image(input, p);
        const sites = fields(input['sites.tsv']).filter(line => line[0] === p.build);
        indexed(input, x, p, sites, slots, entries);
        scalar(x, p, sites, cells);
        graphs.push(trace(x, p));
        writes.push(storage(x, p));
    }
    same([slots.length, entries.length, cells.length], [32, 16, 4], 'coverage');

    const parts = input['ledger.txt'].split('candidate at ').slice(1);
    same(parts.length, 2, 'candidate traces');
    for (const [i, part] of parts.entries()) {
        check(part.startsWith(hex(bases[i]) + ' ') &&
              part.includes('first refusal 0x1749c CALL64m block 0x17493 slot 0x18170') &&
              part.includes('saved bound 13 final 13 published 0/13'), 'published outcome');
        same((part.match(/^0x\w+ +0x\w+ +yes +yes +no /gm) || []).length, 13, 'revalidated sites');
    }
    check(input['synthetic.txt'].includes('initial=0x1026 both-missing-slot alternate=0x1045 direct-returning'),
          'replacement witness');
    check(input['audit.txt'].includes('all=(240, 276, 272)'), 'prior predecessor count');

    return {
        'slots.tsv': tsv('build call base index permission dir64_rva file_offset slot_va entry_rva ' +
                         'projected_initial_va continuation_va', slots),
        'entries.tsv': tsv('build index start end_exclusive record_index pdata xdata unwind_bytes ' +
                           'first_line last_line rows reached pushes local_depth byte_sites returns ' +
                           'generated_volatile64 generated_CZSO', entries),
        'cells.tsv': tsv('build base call read dir64_rva file_offset cell_va projected_initial_va ' +
                         'pdata xdata thunk iat continuation_va cell_calls adjacent_ecx direct_calls', cells),
        'graphs.tsv': tsv('build entry read_and_call candidates cut_candidates cut_other unknown ' +
                          'candidate_unknown unknown_jumps loop_states latches indices explicit_arrivals', graphs),
        'storage.tsv': tsv('build rip_operands rip_writes cell_call positions edge_visits distinct_edges ' +
                           'load load_positions load_edge_visits load_distinct_edges', writes)
    };
}

module.exports = {evidence, tsv};
