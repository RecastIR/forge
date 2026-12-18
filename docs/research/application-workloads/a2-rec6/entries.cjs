// A must-definition audit of these 16 leaf listings only. Treat the
// pointer accesses as successful, separate from stack and control data.
// It does not certify the assumption, the bytes, or Forge instruction support.
'use strict';

const {check, same, hex, series} = require('./records.cjs');

function reg(s) {
    if (/^r(?:[89]|1[0-5])[db]?$/.test(s)) {
        return [s.replace(/[db]$/, ''), s.endsWith('b') ? 8 : s.endsWith('d') ? 32 : 64];
    }
    if (/^[acdb]l$/.test(s)) return ['r' + s[0] + 'x', 8];
    check(/^[re](?:[abcd]x|[bs]p|[sd]i)$/.test(s), 'unmodeled register ' + s);
    return ['r' + s.slice(1), s[0] === 'r' ? 64 : 32];
}

const predicates = {jle: 'ZSO', jl: 'SO', js: 'S', jns: 'S', jne: 'Z',
                    cmovns: 'S', sete: 'Z', setbe: 'CZ'};

function transfer(r, facts, needed) {
    const requireBits = (k, width) => {
        if ((facts[k] || 0) < width) needed[k] = Math.max(needed[k] || 0, width);
    };
    function address(s) {
        for (const part of s.match(/\br[a-z0-9]+\b/g) || []) requireBits(...reg(part));
    }
    function read(s) {
        if (/^0x/.test(s)) return;
        if (!s.includes('[')) return requireBits(...reg(s));
        address(s);
        if (s.includes('[rbp ')) requireBits(s, 1);
    }
    function write(s) {
        if (s.includes('[')) {
            address(s);
            if (s.includes('[rbp ')) facts[s] = 1;
            return;
        }
        const [k, width] = reg(s);
        facts[k] = width === 32 ? 64 : Math.max(facts[k] || 0, width);
    }
    function flags(bits) {
        for (const bit of 'CZSO') facts[bit] = Number(bits.includes(bit));
    }

    const [op, operands] = r.asm.split(/ (.*)/);
    const [dst, src, third] = (operands || '').split(', ');
    for (const bit of predicates[op] || '') requireBits(bit, 1);
    if (op === 'nop' || op === 'jmp' || op.startsWith('j') && predicates[op]) return;
    if (op === 'push' || op === 'pop' || op === 'ret') {
        requireBits('rsp', 64);
        // Nonvolatile saves are opaque. The matching pops are checked separately.
        if (op === 'pop') facts[dst] = 0;
        return;
    }
    if (op === 'mov' || op === 'movzx' || op === 'movsxd') {
        read(src);
    } else if (op === 'lea') {
        address(src);
    } else if (op === 'test' || op === 'cmp') {
        read(dst);
        read(src);
        flags('CZSO');
        return;
    } else if (op === 'cmovns') {
        read(src);
        read(dst);
    } else if (op === 'not') {
        read(dst);
    } else if (op === 'imul') {
        if (!third) read(dst);
        read(src);
        if (third) read(third);
        flags('CO');
    } else if (op === 'shr' || op === 'sar') {
        read(dst);
        check(!src || Number(src) > 0 && Number(src) < reg(dst)[1], 'shift profile');
        flags(!src || +src === 1 ? 'CZSO' : 'CZS');
    } else if (['xor', 'add', 'and', 'sub'].includes(op)) {
        if (!(op === 'xor' && src === dst)) {
            read(dst);
            read(src);
        }
        flags('CZSO');
    } else {
        check(op === 'sete' || op === 'setbe', 'unmodeled row ' + r.asm);
    }
    write(dst);
}

function audit(body, reverse) {
    const first = body[0].pc;
    const rows = new Map(body.map(r => [r.pc, r]));
    const incoming = new Map([[first, {}]]);
    const work = [first];
    const needed = {};
    const exits = new Set();
    let steps = 0;
    while (work.length) {
        check(++steps < 2000, 'entry audit bound');
        const pc = reverse ? work.shift() : work.pop();
        const r = rows.get(pc);
        const out = {...incoming.get(pc)};
        transfer(r, out, needed);
        if (r.asm === 'ret') {
            check(out.rax === 64, 'EAX result is not established at ' + hex(pc));
            exits.add(pc);
            continue;
        }
        const successors = [...r.targets];
        if (!r.asm.startsWith('jmp ')) successors.push(pc + r.size);
        for (const target of successors) {
            check(rows.has(target), 'off-body edge');
            const old = incoming.get(target);
            if (!old) {
                incoming.set(target, {...out});
                work.push(target);
            } else {
                let changed = false;
                for (const [key, value] of Object.entries(old)) {
                    if ((out[key] || 0) >= value) continue;
                    old[key] = out[key] || 0;
                    changed = true;
                }
                if (changed) work.push(target);
            }
        }
    }
    same(Object.keys(needed).sort().map(k => [k, needed[k]]),
         [['r8', 64], ['rcx', 32], ['rdx', 64], ['rsp', 64]], 'entry bits or flags');
    const returns = [...exits].sort((a, b) => a - b);
    const defined = (key, bits) => returns.every(pc => (incoming.get(pc)[key] || 0) >= bits);
    const generated = ['rax', 'rcx', 'rdx', 'r8', 'r9', 'r10', 'r11'].filter(k => defined(k, 64));
    const flags = [...'CZSO'].filter(k => defined(k, 1));
    return {returns, reached: incoming.size, generated: generated.join(','), flags: flags.join('')};
}

function entryRow(x, p, i, target) {
    const f = x.entry(target, 'Mask_mask' + i);
    const {body, detail, end, unwind, length} = f;
    x.object('.text', target, end - target);
    x.object('.xdata', unwind, length);
    const result = audit(body, false);
    same(audit(body, true), result, 'entry traversal order');
    same(result.returns.length, !x.debug && i === 1 ? 2 : 1, 'return count');
    const saves = body.filter(r => r.asm.startsWith('push ')).map(r => r.asm.slice(5));
    same([...detail.matchAll(/PUSH_NONVOL reg=(\w+)/g)].map(m => m[1].toLowerCase()),
         [...saves].reverse(), 'saved registers');
    same(result.reached, body.length, 'unreached leaf rows');
    same(body.slice(0, saves.length).map(r => r.asm), saves.map(k => 'push ' + k), 'save sequence');
    same(body.filter(r => /\brsp\b/.test(r.asm)).map(r => r.asm),
         x.debug ? ['mov rbp, rsp', 'sub rsp, 0x10', 'add rsp, 0x10'] : [], 'explicit stack changes');
    const stack = 8 * saves.length + (x.debug ? 16 : 0);
    if (x.debug) {
        same(body.slice(0, 6).map(r => r.asm), ['push rbp', 'mov rbp, rsp', 'sub rsp, 0x10',
             'mov dword ptr [rbp + 0x10], ecx', 'mov qword ptr [rbp + 0x18], rdx',
             'mov qword ptr [rbp + 0x20], r8'], 'home slots');
        check(detail.includes('ALLOC_SMALL size=16'), 'stack reservation');
    }
    // No listed branch may repeat saves, enter an epilogue after its
    // result producer or bypass any frame setup in these fixed listings.
    const branches = new Set(body.flatMap(r => r.targets));
    const setup = x.debug ? 6 : saves.length;
    check(body.slice(0, setup).every(r => !branches.has(r.pc)), 'branch into prologue');
    const pops = [...saves].reverse().map(k => 'pop ' + k);
    same(body.filter(r => r.asm.startsWith('pop ')).length,
         saves.length * result.returns.length, 'pop count');
    if (x.debug) pops.unshift('add rsp, 0x10');
    const count = x.debug ? 'dword ptr [rbp - 0xc]' : [1, 2, 4].includes(i) ? 'r9d' : 'r10d';
    const zero = x.debug ? 'mov ' + count + ', 0x0' : 'xor ' + count + ', ' + count;
    same(body.filter(r => r.asm === zero).length, result.returns.length, 'counter starts');
    same(body.filter(r => r.asm === 'add ' + count + ', eax').length, 1, 'count update');
    for (const ret of result.returns) {
        const k = body.findIndex(r => r.pc === ret);
        check(body.slice(k - pops.length, k + 1).every(r => !branches.has(r.pc)),
              'branch past result');
        same(body.slice(k - pops.length, k).map(r => r.asm), pops, 'epilogue');
        same(body[k - pops.length - 1].asm, 'mov eax, ' + count, 'result producer');
    }
    const bytes = body.filter(r => r.asm.includes('byte ptr'));
    same(bytes.map(r => r.asm.startsWith('movzx') ? 'R' : 'W').join(''),
         x.debug ? 'RRWRWR' : 'RW', 'static byte sites');
    return [p.build, i, hex(target), hex(end), f.index, hex(f.record), hex(unwind), length,
            body[0].line, body.at(-1).line, body.length, result.reached, saves.join(','), stack,
            series(bytes.map(r => r.pc)), series(result.returns), result.generated, result.flags];
}

module.exports = entryRow;
