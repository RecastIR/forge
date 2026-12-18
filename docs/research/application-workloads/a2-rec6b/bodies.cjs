// Only the committed Release intervals. Check register/flag availability and
// frame shape on successful paths. Memory obligations are separate in bounds.cjs.
'use strict';

const {check, same, hex, series} = require('../a2-rec6/records.cjs');

const nv = new Set('rbx rbp rdi rsi r12 r13 r14 r15'.split(' '));
const volatile = 'rax rcx rdx r8 r9 r10 r11'.split(' ');
const flags = {je: 'Z', jne: 'Z', js: 'S', jle: 'ZSO', ja: 'CZ', jge: 'SO', jg: 'ZSO',
               cmovs: 'S', cmovns: 'S', cmovne: 'Z', cmovg: 'ZSO', sete: 'Z', setbe: 'CZ'};

function reg(s) {
    if (/^r([89]|1[0-5])[db]?$/.test(s))
        return [s.replace(/[db]$/, ''), s.endsWith('b') ? 8 : s.endsWith('d') ? 32 : 64];
    if (/^[acdb]l$/.test(s)) return ['r' + s[0] + 'x', 8];
    check(/^[re]([abcd]x|[bs]p|[sd]i)$/.test(s), 'unknown register ' + s);
    return ['r' + s.slice(1), s[0] === 'e' ? 32 : 64];
}

// bits counts defined low bits. Save tokens are opaque, never data inputs.
// Equal stack shape is required at joins. Definitions meet by intersection.
function step(r, state, known) {
    const {bits, saved} = state;
    const [op, args = ''] = r.asm.split(/ (.*)/);
    const [a, b, c] = args.split(', ');
    const need = (k, n) => check(bits[k] >= n, 'undefined ' + k + '/' + n + ' at ' + hex(r.pc));
    const spilled = s => /^(qword|dword) ptr \[rsp \+ 0x[\da-f]+\]$/.test(s);
    function address(s) {
        for (const name of s.split(' #')[0].match(/\br(?!ip\b)[a-z0-9]+\b/g) || [])
            need(...reg(name));
    }
    function read(s) {
        if (/^-?0x[\da-f]+$/.test(s)) return;
        if (!s.includes('[')) return need(...reg(s));
        address(s);
        if (spilled(s)) need(s, 1);
    }
    function write(s) {
        if (s.includes('[')) {
            address(s);
            if (spilled(s)) bits[s] = 1;
            return;
        }
        const [key, n] = reg(s);
        check(key !== 'rsp' && (!nv.has(key) || saved.includes(key)), 'unsaved write ' + hex(r.pc));
        bits[key] = n === 32 ? 64 : Math.max(n, bits[key] || 0);
    }
    function setFlags(s) {
        for (const k of 'CZSO') bits[k] = Number(s.includes(k));
    }
    for (const k of flags[op] || '') need(k, 1);
    need('rsp', 64);
    if (op === 'nop' || op === 'jmp' || (op.startsWith('j') && flags[op])) return;
    if (op === 'push') {
        check(nv.has(a) && !saved.includes(a) && !state.local, 'push shape');
        saved.push(a);
        return;
    }
    if (op === 'pop') {
        check(!state.local && saved.pop() === a, 'unpaired restore ' + hex(r.pc));
        delete bits[a];
        return;
    }
    if (a === 'rsp') {
        if (op === 'sub' && !state.local && +b > 0) state.local = +b;
        else {
            check(op === 'add' && +b === state.local, 'unpaired stack adjustment');
            state.local = 0;
        }
        setFlags('CZSO');
        return;
    }
    if (op === 'ret') {
        same([saved, state.local], [[], 0], 'frame on return');
        need('rax', 64);
        return;
    }
    if (op === 'call') {
        if (a.includes('[')) address(a);
        check(state.local >= 32 && (8 + saved.length * 8 + state.local) % 16 === 0, 'home');
        check(r.targets.length, 'unknown callee');
        let value = true;
        for (const t of r.targets) {
            const f = known.get(t);
            check(f, 'no independent body or import at ' + hex(t));
            for (const [k, n] of Object.entries(f.inputs)) need(k, n);
            value = value && f.result;
        }
        for (const key of volatile) delete bits[key];
        if (value) bits.rax = 64;
        setFlags('');
        return;
    }
    if (op === 'cdq') {
        need('rax', 32);
        return write('edx');
    }
    if (op === 'idiv') {
        read(a);
        need('rax', 32);
        need('rdx', 32);
        setFlags('');
        write('eax');
        return write('edx');
    }
    if (['mov', 'movzx', 'movsxd'].includes(op)) read(b);
    else if (op === 'lea') address(b);
    else if (op === 'test' || op === 'cmp') {
        read(a);
        read(b);
        return setFlags('CZSO');
    } else if (op.startsWith('cmov') && flags[op]) {
        read(a);
        read(b);
    } else if (op === 'not' || op === 'neg') {
        read(a);
        if (op === 'neg') setFlags('CZSO');
    } else if (op === 'imul') {
        if (!c) read(a);
        else read(c);
        read(b);
        setFlags('CO');
    } else if (['shl', 'shr', 'sar'].includes(op)) {
        read(a);
        check(!b || (+b > 0 && +b < reg(a)[1]), 'shift profile');
        setFlags(!b || +b === 1 ? 'CZSO' : 'CZS');
    } else if (['add', 'sub', 'and', 'or', 'xor'].includes(op)) {
        if (op !== 'xor' || a !== b) {
            read(a);
            read(b);
        }
        setFlags('CZSO');
    } else check(op === 'sete' || op === 'setbe', 'unmodelled ' + r.asm);
    write(a);
}

function audit(f, inputs, known) {
    const {body, detail} = f;
    const rows = new Map(body.map(r => [r.pc, r]));
    const start = body[0].pc;
    const queue = [start];
    const seen = new Map([[start, {bits: {...inputs, rsp: 64}, saved: [], local: 0}]]);
    const exits = new Set();
    const saves = body.filter(r => r.asm.startsWith('push ')).map(r => r.asm.slice(5));
    const alloc = [...detail.matchAll(/ALLOC_(?:SMALL|LARGE) size=(\d+)/g)].map(m => +m[1]);
    same([...detail.matchAll(/PUSH_NONVOL reg=(\w+)/g)].map(m => m[1].toLowerCase()),
         [...saves].reverse(), 'unwind registers');
    same(body.slice(0, saves.length).map(r => r.asm), saves.map(k => 'push ' + k), 'push order');
    same(body.filter(r => r.asm.startsWith('sub rsp, ')).map(r => +r.asm.slice(9)), alloc, 'alloc');
    let peak = 8;
    let visits = 0;
    while (queue.length) {
        check(++visits < 2500, 'body work bound');
        const pc = queue.pop();
        const r = rows.get(pc);
        const prev = seen.get(pc);
        const out = {bits: {...prev.bits}, saved: prev.saved.slice(), local: prev.local};
        step(r, out, known);
        peak = Math.max(peak, 8 + 8 * out.saved.length + out.local);
        if (r.asm === 'ret') {
            exits.add(pc);
            continue;
        }
        const next = r.op.startsWith('CALL') ? [] : [...r.targets];
        if (!r.op.startsWith('JMP')) next.push(pc + r.size);
        check(next.length, 'unknown exit');
        for (const t of next) {
            check(rows.has(t), 'external successor ' + hex(t));
            const old = seen.get(t);
            if (!old) {
                seen.set(t, {bits: {...out.bits}, saved: out.saved.slice(), local: out.local});
                queue.push(t);
                continue;
            }
            same([old.saved, old.local], [out.saved, out.local], 'stack join ' + hex(t));
            let changed = false;
            for (const key of Object.keys(old.bits)) {
                if ((out.bits[key] || 0) >= old.bits[key]) continue;
                old.bits[key] = out.bits[key] || 0;
                changed = true;
            }
            if (changed) queue.push(t);
        }
    }
    check(exits.size && body.every(r => seen.has(r.pc) || r.asm.startsWith('nop')), 'uncovered row');
    same(peak, 8 + saves.length * 8 + (alloc[0] || 0), 'local frame');
    const at = key => saves.includes(key) ? -16 - saves.indexOf(key) * 8 : '-';
    return {inputs, result: true, visits, peak, seen: seen.size, at,
            exits: series([...exits].sort((a, b) => a - b))};
}

// Independent of definition bits. Compare all writers of the address and
// induction registers against the two nested loop recurrences. Only slot 1
// counts the row down from -1 to ~w. All other rows count up from zero.
function pixels(body, i) {
    const src = i < 4 ? 'rdx' : i === 4 ? 'r10' : 'rbx';
    const col = i < 5 ? 'rcx' : 'rdx';
    const stride = i < 4 ? 'rdi' : 'r12';
    const lim = i === 1 ? 'rbx' : i < 5 ? 'r11' : 'rsi';
    const row = ['esi', 'esi', 'ebx', 'esi', 'ebp', 'r11d', 'r11d', 'r11d'][i];
    const end = ['ebx', 'ebp', 'esi', 'ebx', 'edi', 'edi', 'edi', 'edi'][i];
    const sum = [1, 2, 4].includes(i) ? 'r9d' : 'r10d';
    const ops = body.map(r => r.asm);
    const byPC = new Map(body.map((r, k) => [r.pc, k]));
    const jumps = body.filter(r => r.targets.length);
    same(jumps.map(r => r.asm.split(' ')[0]), i === 1 ? ['jle', 'jne', 'jne'] :
        ['jle', 'js', 'jne', 'jne'], 'leaf branches');
    const [guard, inner, outer] = [jumps[0], jumps.at(-2), jumps.at(-1)].map(r => byPC.get(r.pc));
    const target = r => byPC.get(r.targets[0]);
    const read = target(jumps.at(-2));
    const reset = target(jumps.at(-1));
    const store = ops.indexOf('mov byte ptr [r8 + ' + col + '], al');
    check(store >= 0 && store + 1 < ops.length && read >= 0, 'pixel operands');
    same([ops[guard - 1], ops[read], ops[store + 1]], ['test ecx, ecx',
        'movzx eax, byte ptr [' + src + ' + ' + col + ']', 'and eax, 0x1'], 'pixel');
    same(body.filter(r => r.asm.includes('ptr') && !r.asm.startsWith('nop')).map(r => r.pc),
         [body[read].pc, body[store].pc], 'pixel operands');
    check(guard < reset && reset < read && read < store && store < inner && inner < outer &&
          target(jumps[0]) > outer, 'leaf order');
    if (i !== 1) same(target(jumps[1]), store, 'skip to store');
    function cmp(k, a, b) {
        check([a + ', ' + b, b + ', ' + a].includes(ops[k - 1].slice(4)) &&
              ops[k - 1].startsWith('cmp '), 'latch producer');
    }
    cmp(inner, col, lim);
    cmp(outer, end, row);
    const writers = new Map();
    for (const [k, s] of ops.entries()) {
        if (/^(j|push|pop|ret|test|cmp|nop)|^mov byte/.test(s)) continue;
        const [key] = reg(s.split(/[ ,]/)[1]);
        if (!writers.has(key)) writers.set(key, []);
        writers.get(key).push(k);
    }
    function expect(name, ...patterns) {
        const ks = writers.get(reg(name)[0]) || [];
        same(ks.map(k => ops[k]), patterns.map(p => p[0]), 'writers ' + name);
        for (const [j, k] of ks.entries()) {
            const [, lo, hi] = patterns[j];
            check(lo <= k && k < hi, 'write position ' + name);
        }
    }
    const initial = s => [s, 0, reset];
    const inc = s => [s, inner + 1, outer - 1];
    const c = col === 'rcx' ? 'ecx' : 'edx';
    expect(col, ['xor ' + c + ', ' + c, reset, read], ['add ' + col + ', 0x1', store + 2, inner - 1]);
    const baseCopy = src === 'rdx' ? [] : [initial('mov ' + src + ', rdx')];
    expect(src, ...baseCopy, inc('add ' + src + ', ' + stride));
    expect('r8', inc('add r8, ' + stride));
    expect(stride, initial('mov ' + (i < 4 ? 'edi' : 'r12d') + ', ecx'));
    expect(lim, initial('movsxd ' + lim + ', ecx'));
    expect(end, initial('mov ' + end + ', ecx'), ...(i === 1 ? [initial('not ebp')] : []));
    expect(row, initial(i === 1 ? 'mov esi, 0xffffffff' : 'xor ' + row + ', ' + row),
           inc((i === 1 ? 'sub ' : 'add ') + row + ', 0x1'));
    check((writers.get('rcx') || []).every(k => k >= reset) &&
          (writers.get('rdx') || []).every(k => k >= reset), 'changed source or width');
    check((writers.get('rax') || []).every(k => k <= store + 1 || k > inner), 'masked bit');
    const zero = 'xor ' + sum + ', ' + sum;
    expect(sum, initial(zero), ['add ' + sum + ', eax', store + 2, inner - 1],
           ...(i === 1 ? [[zero, outer + 1, ops.length]] : []));
    same(ops[outer + 1], 'mov eax, ' + sum, 'positive result');
    check(ops.slice(outer + 2, ops.indexOf('ret')).every(s => s.startsWith('pop ')), 'result clobber');
    return [hex(body[read].pc), hex(body[store].pc), hex(body[inner].pc), hex(body[outer].pc)];
}

module.exports = {audit, pixels};
