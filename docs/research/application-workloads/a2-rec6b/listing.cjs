'use strict';

const {check, same, fields, series, hex, preferred, va, bases} = require('../a2-rec6/records.cjs');
const {audit, pixels} = require('./bodies.cjs');
const {anchors} = require('./bounds.cjs');

function table(x, p, input) {
    const {table, site, other} = p;
    const slots = [['base', 'index', 'file_offset', 'slot_rva', 'slot_va', 'target_rva',
        'target_va', 'return_va']];
    same(fields(input.tables).filter(r => r[0] === 'Release' && r[2] === '1c320'),
        ['7dd0', '7e96'].map(pc => ['Release', pc, '1c320', '8', 'va64']), 'review inputs');
    same(x.references.filter(([, a]) => a >= table && a < table + 64)
        .map(([r, a]) => [r.pc, a]), [[0x7dc4, table], [0x7e6e, table]], 'RIP users');
    same(x.symbol(table, 'maskMakers'), 'r', 'symbol');
    same(x.symbol(table + 64, 'finder.0'), 'r', 'end');
    const owner = x.object('.rdata', table, 64);
    same([+owner[1] - preferred, +owner[2]], [table, 64], 'table owner');
    const r = x.byPC.get(site);
    const order = input.mask.split('maskMakers[maskNum] = {')[1].split('};')[0].match(/Mask_mask\d/g);
    same(order, Array.from({length: 8}, (_, i) => 'Mask_mask' + i), 'source order');
    for (const pc of [site, other]) {
        const y = x.byPC.get(pc);
        same([y.op, y.edge, y.targets], ['CALL64m', 'initial-va64@' + hex(table), r.targets], 'initial');
    }
    same([r.targets.length, new Set(r.targets).size], [8, 8], 'distinct entries');
    for (const [i, t] of r.targets.entries()) {
        same(x.byPC.get(t).name, order[i], 'slot order');
        const a = table + i * 8;
        const raw = x.field(a, 'r--');
        for (const b of bases) {
            const q = va(preferred, t) + (b - preferred);
            same(q, va(b, t), 'projected qword');
            check(va(b, a) % 8 === 0 && a + 8 <= table + 64, 'slot extent');
            slots.push([hex(b), i, hex(raw), hex(a), hex(va(b, a)), hex(t), hex(q),
                        hex(va(b, r.pc + r.size))]);
        }
    }
    return {slots, targets: r.targets};
}

// These source anchors identify the reviewed rules. They cannot prove that a
// particular image was admitted or that its service arguments are valid.
function services(x, input, imports) {
    const known = new Map();
    for (const [pc, slot, name, inputs] of [
        [0x17270, 0x253d0, 'calloc', {rcx: 64, rdx: 64}],
        [0x172b8, 0x25418, 'free', {rcx: 64}],
        [0x172f8, 0x25458, 'malloc', {rcx: 64}],
        [0x17300, 0x25460, 'memcpy', {rcx: 64, rdx: 64, r8: 64}]
    ]) {
        const r = x.byPC.get(pc);
        same([r.op, r.edge, r.name, imports.get(pc)], ['JMP64m', 'IAT', name,
             {name, listed: true, slot}], 'thunk ' + hex(pc));
        check(input.signature.includes('FORGE_SERVICE_ADAPTER(forge_rt_msvcrt_' + name + ')'),
              'missing service');
        known.set(pc, {inputs, result: name !== 'free'});
    }
    for (const [file, tokens] of [
        ['signature', ['bind<Value::Address, outputBytes, inputBytes, Argument{Value::U64}>']],
        ['adapter', ['guestBuffer<crtMemcpy, 1>', 'guestBuffer<crtMemcpy, 0>',
                     'input.read(0, bytes)', 'output.write(0, bytes)']],
        ['crtHeap', ['forge_rt_msvcrt_calloc(instance, thread, 1, size, outAddress)']],
        ['heap', ['findVacant', 'ReleaseRule::HeapFree']],
        ['context', ['ir.CreateICmpEQ(bits, saved[i].bits)', 'ir.CreateICmpEQ(marks, saved[i].marks)']],
        ['flow', ['result.intersect(flow.returns)', 'std::fill_n(result.carried.begin(), callerSlots, 0)']],
        ['lift', ['write({0, resultWidth}', 'memory.popReturn(', 'x86::checkNonvolatiles(']],
        ['memory', ['ir.CreateICmpEQ(rsp, expectedEntryRsp)', 'verifyReturn(offset, address, mark)']],
        ['observer', ['binary.LittleEndian.Uint64(s.at(base+i*8, 8))', 'sha256.Sum256(data)']]
    ]) for (const t of tokens) check(input[file].includes(t), 'missing ' + t);
    return known;
}

function listing(x, p, input, imports) {
    const {slots, targets} = table(x, p, input);
    const known = services(x, input, imports);
    const records = [['function', 'rva', 'exclusive_end', 'first_line', 'last_line', 'rows',
        'reached', 'visits', 'ret', 'bytes_below_pre_call', 'rsi_save', 'r15_save', 'outside_sites',
        'read', 'write', 'inner_jne', 'outer_jne']];
    const counts = {indexed: 0, helper: 0, caller: 0};
    function examine(start, name, inputs, callers, writes, index) {
        const f = x.entry(start, name);
        const {body, end, unwind, length} = f;
        const owner = start === 0x65b0 ? 'qrspec.c.obj' : 'mask.c.obj';
        x.object('.text', start, end - start, owner);
        x.object('.xdata', unwind, length, owner);
        const outside = x.rows.filter(r => (r.pc < start || r.pc >= end) &&
            r.targets.some(t => t >= start && t < end));
        same(outside.map(r => r.pc), callers, 'arrivals ' + name);
        for (const r of outside)
            same(r.targets.filter(t => t >= start && t < end), [start], 'interior arrival');
        const prev = x.rows[body[0].line - 3];
        check(!prev.candidate && prev.asm.startsWith('nop'), 'survey fallthrough at ' + name);
        const summary = audit(f, inputs, known);
        known.set(start, summary);
        let loops = ['-', '-', '-', '-'];
        if (index !== undefined) {
            ++counts.indexed;
            loops = pixels(body, index);
            ++counts.indexed;
        } else {
            same(body.filter(r => r.effects[1] === 'W' && !/^(call|push)/.test(r.asm))
                .map(r => r.pc), writes, 'non-push writes ' + name);
            counts[start === 0x7e10 ? 'caller' : 'helper'] += 1;
        }
        records.push([name, hex(start), hex(end), body[0].line, body.at(-1).line, body.length,
            summary.seen, summary.visits, summary.exits, summary.peak, summary.at('rsi'),
            summary.at('r15'), series(callers), ...loops]);
    }
    targets.forEach((a, i) => examine(a, 'Mask_mask' + i, {rcx: 32, rdx: 64, r8: 64},
        [p.other, p.site], [], i));
    examine(0x65b0, 'QRspec_getFormatInfo', {rcx: 32, rdx: 32}, [0x7c93], []);
    examine(0x7c80, 'Mask_writeFormatInformation', {rcx: 32, rdx: 64, r8: 32, r9: 32},
        [0x7ddf, 0x7eac], [0x7cc9, 0x7ce0, 0x7cf8, 0x7d40, 0x7d53, 0x7d6a, 0x7d71]);
    examine(0x7940, 'Mask_calcN1N3', {rcx: 64, rdx: 64}, [0x7b4c, 0x7c2d], []);
    examine(0x79f0, 'Mask_evaluateSymbol', {rcx: 32, rdx: 64}, [0x7eea],
        [0x7a06, 0x7abc, 0x7adf, 0x7ae7, 0x7b0d, 0x7b31, 0x7b43, 0x7bae, 0x7bc4, 0x7bf0, 0x7c15]);
    examine(0x7e10, 'Mask_mask', {rcx: 32, rdx: 64, r8: 32}, [0x35cd],
        [0x7e25, 0x7e3a, 0x7e58, 0x7f43]);
    same(counts, {indexed: 16, helper: 4, caller: 1}, 'body work');
    return {table: p.table, slots, targets, records, known, counts};
}

module.exports = {listing, table, services};

// Scope of the existing recognizer and two later instruction forms.
// This source comparison makes no claim about the first runtime diagnostic.
function limits(x, input) {
    const selected = [...input.signature.matchAll(/inline constexpr auto (\w+) =/g)].map(m => m[1]);
    const active = input.signature.split('ServiceBinding services[] = {')[1].split('};')[0]
        .trim().split(',').map(s => s.trim()).filter(Boolean);
    same(selected.sort(), active.sort(), 'service registration');
    const cells = [...input.executable.matchAll(/\{"(\w+)", FORGE_RT_CRT_\w+\}/g)].map(m => m[1]);
    same(cells, ['_acmdln', '__initenv', '_fmode', '_commode', '__argv'], 'data names');
    same(x.pe.imports[1].symbols.filter(s => cells.includes(s.name)).length, 5, 'data imports');
    check(input.cfg.includes('boundedCalls.insert(s.rva)') &&
          input.recovery.includes('auto table = recoverTableCall(') &&
          input.recognizer.includes('table = reverseLoop(seq, ops, image, init)') &&
          input.recognizer.includes('const auto &limitAddress = seq.expect("LEA64r")') &&
          input.analysis.includes('facts.spills = {}'), 'recovery anchors');
    same([0x7e94, 0x7e96, 0x7ec1, 0x7ec2].map(v => x.byPC.get(v).op),
         ['MOV32rr', 'CALL64m', 'CDQ', 'IDIV32r'], 'recognizer and lowering');
    const lowering = input.integer + input.operands + input.lift;
    check(!/"(?:CDQ|IDIV(?:32r)?)"/.test(lowering), 'recheck signed division support');
}

module.exports.limits = limits;
