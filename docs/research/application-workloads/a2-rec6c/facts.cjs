// Must facts on the retained success slice, conditional on the recorded
// assumptions used along ANY reaching path. A missing key means unknown.
'use strict';

const {check, hex, same} = require('../a2-rec6/records.cjs');
const {expect, call, cut, next} = require('./graph.cjs');
const {stack} = require('./audit.cjs');

const losses = {none: 0, spill: 0x3239, lifetime: 0x34b9, level: 0x34f1};
// A cursor is a family of offsets, never an allocation base for free.
// The counted block partition supplies the ranges and the one-past cases.
const cursors = new Map([
    [0x32b4,'E'], [0x32bc,'D'], [0x32c4,'K'], [0x356d,'E'], [0x3572,'D'], [0x3577,'K']
]);
const bumps = new Map([
    [0x32fc,'D'], [0x32ff,'E'], [0x3309,'K'], [0x336c,'D'], [0x336f,'E'], [0x337a,'K']
]);
const releases = new Map([[0x349d,'D'], [0x34a7,'E'], [0x34b1,'K'], [0x34b9,'R']]);
const word = (offset, bytes) => '@' + offset + '/' + bytes;
const savedQ = word(0xf0, 8), savedV = word(0x44, 4);

function kill(s, a, n) {
    for (const key of Object.keys(s)) {
        if (!key.startsWith('@')) continue;
        const [b, m] = key.slice(1).split('/').map(Number);
        if (a < b + m && b < a + n) delete s[key];
    }
}

function put(s, key, value) {
    if (value) s[key] = value;
    else delete s[key];
}

function need(s, ...premises) {
    for (const item of premises) s['?' + item] = 1;
}

function seed(entry) {
    const q = 'Q/' + hex(entry.site) + '/' + entry.origins.map(hex).join('+');
    const s = {Q: q, rcx: q, prior: entry.ret, stack: 'P', safe: 1};
    s[word(0xe8, 8)] = entry.ret;
    need(s, entry.missing, 'closed-arrivals', 'stack-mapping', 'live-input');
    return s;
}

function meet(states) {
    const s = {...states[0]};
    for (const v of states.slice(1)) {
        for (const k of Object.keys(s))
            if (!k.startsWith('?') && v[k] !== s[k]) delete s[k];
        for (const k of Object.keys(v)) if (k.startsWith('?')) s[k] = 1;
    }
    return s;
}

function anchors(x, g) {
    expect(x, [
        [0x317b, 'mov eax, dword ptr [rcx + 0x18]'], [0x317e, 'mov qword ptr [rsp + 0xf0], rcx'],
        [0x318a, 'test eax, eax'], [0x319a, 'cmp dword ptr [rax], 0x28'],
        [0x31ab, 'cmp dword ptr [rax + 0x4], 0x3'], [0x31b5, 'mov ecx, 0x38'],
        [0x31ba, 0x172f8], [0x31d3, 0x52e0], [0x31ff, 0x64e0], [0x3264, 0x172f8],
        [0x3286, 'mov edx, 0x18'], [0x3290, 0x17270], [0x3310, 0x6a20], [0x337e, 0x6a20],
        [0x32fc, 'add rsi, r15'], [0x32ff, 'add rbp, r12'], [0x3309, 'add rbx, 0x18'],
        [0x330d, 'mov dword ptr [rbx - 0x14], edi'], [0x336c, 'add rsi, r12'],
        [0x336f, 'add r13, r15'], [0x337a, 'add rbx, 0x18'],
        [0x3397, 0x63f0], [0x33a1, 0x65d0], [0x33ff, 0x2fc0], [0x3413, 0x3040],
        [0x3458, 0x2fc0], [0x3463, 0x3040], [0x34c2, 0x6410], [0x34f1, 0x3040],
        [0x33b7, 'lea eax, [r13 - 0x1]'], [0x33c2, 'movd xmm0, eax'],
        [0x33d2, 'mov dword ptr [rsp + 0x80], 0x0'], [0x33dd, 'pshufd xmm0, xmm0, 0xe0'],
        [0x33e2, 'mov qword ptr [rsp + 0x78], rax'], [0x33e7, 'movq qword ptr [rsp + 0x70], xmm0'],
        [0x35bb, 'mov rax, qword ptr [rsp + 0xf0]'], [0x35c9, 'mov r8d, dword ptr [rax + 0x4]'],
        [0x35cd, 0x7e10]
    ]);
    for (const [a, op] of [[0x318c,'jne'],[0x319d,'ja'],[0x31af,'ja'],[0x31c5,'je'],
                          [0x31e4,'je'],[0x327a,'je'],[0x32a1,'je'],[0x33ac,'je']]) {
        const r = x.byPC.get(a);
        same([r.asm.split(' ')[0], g.succ.get(a), cut(g, [a])],
             [op, [next(r)], true], 'successful check ' + hex(a));
    }
    same(g.pred.get(0x35bb), [0x34d1, 0x34e8], 'remainder alternatives');
    same(next(x.byPC.get(g.goal)), 0x35d2, 'inner continuation');
    check(call(x.byPC.get(g.goal)), 'CALL');
}

// Registers are named at the width actually consumed. Subregister writes
// invalidate the entire tracked family. Arithmetic is never a pointer copy.
const families = ['rax eax ax al','rbx ebx bx bl','rcx ecx cx cl','rdx edx dx dl',
    'rsi esi si sil','rdi edi di dil','rbp ebp bp bpl',
    ...Array.from({length: 8}, (_, i) => {
        const r = 'r' + (i + 8);
        return [r, r + 'd', r + 'w', r + 'b'].join(' ');
    })].map(s => s.split(' '));

function clear(s, reg) {
    const names = families.find(f => f.includes(reg));
    check(names, 'unknown GPR ' + reg);
    for (const name of names) delete s[name];
}

function returns(a, before, s, support) {
    need(s, 'normal-effects');
    for (const r of ['rax','rcx','rdx','r8','r9','r10','r11']) clear(s, r);
    kill(s, 0, 32); // outgoing home, including the two RSECC stores
    if (a === 0x31ba || a === 0x3264 || a === 0x3290) {
        need(s, 'allocation-identities');
        s.rax = a === 0x31ba ? 'R' : a === 0x3264 ? 'E' : 'K';
    } else if (a === 0x31d3) {
        need(s, 'conversion', 'no-alias', 'image-values', 'level-preserved');
        if (before.rcx === before.Q && s.mode && s.initial && s.level && support.positive) {
            s.version = 'V';
            s.rax = 'D';
        }
    } else if (a === 0x31ff) {
        need(s, 'image-values', 'ecc-spec');
        if (before.r8 === 'G') kill(s, 0x60, 20);
        if (before.r8 === 'G' && before.ecx === 'V' && before.edx === 'L' && support.pairs === 160)
            s.spec = 'valid';
    } else if (a === 0x3310 || a === 0x337e) {
        need(s, 'rs-effects');
        if (before.r8 !== 'D*' || before.r9 !== 'E*' || before.rbx !== 'K*' ||
            !s.liveD || !s.liveE || !s.liveK || !s.spec) delete s.safe;
    } else if (a === 0x3397) {
        if (before.ecx === 'V') s.eax = 'W';
    } else if (a === 0x33a1) {
        need(s, 'frame-writes');
        s.rax = 'F';
        if (before.ecx === 'V' && s.r13d === 'W') s.extent = 'W2';
    } else if (a === 0x33ff || a === 0x3458) {
        need(s, 'raw-reads');
        if (before.rcx !== 'R' || !s.spec || !s.liveR) delete s.safe;
    } else if ([0x3413,0x3463,0x34f1].includes(a)) {
        need(s, 'filler-state');
        if (before.rcx === 'G') {
            kill(s, 0x70, 16);
            if (s[word(0x60,4)] === 'W' && s[word(0x68,8)] === 'F' && s.liveF && s.extent)
                s.rax = 'cell';
        } else delete s.safe;
    } else if (releases.has(a)) {
        const id = releases.get(a);
        if (before.rcx === id && s['live' + id]) {
            s['freed' + id] = 1;
            delete s['live' + id];
        } else {
            delete s.safe;
            delete s.liveF;
        }
    } else if (a === 0x34c2) {
        if (before.ecx !== 'V') delete s.safe;
    } else throw new Error('unclassified call ' + hex(a));
}

function store(r, dst, src, before, s) {
    const slot = stack(dst);
    if (slot) {
        const [a, n] = slot;
        kill(s, a, n);
        if (r.asm.startsWith('mov ')) put(s, word(a, n), before[src]);
        return;
    }
    need(s, 'no-alias');
    if (dst.includes('[rbp')) {
        if (before.rbp !== 'R' || !s.liveR) delete s.safe;
    } else if (dst.includes('[rbx')) {
        if (!s.spec || !s.liveK || before.rbx !== 'K*') delete s.safe;
    } else {
        check([0x3424,0x3484,0x34e3].includes(r.pc) && dst === 'byte ptr [rax]', 'cell store');
        if (before.rax !== 'cell') delete s.safe;
    }
}

// The slice has one fallthrough at each checked guard. Losses remove
// evidence only. They do not replace a guest value or remove a guest edge.
function step(r, before, support, loss) {
    const a = r.pc, s = {...before};
    if (a === 0x35cd) return s;
    const [op, ...words] = r.asm.split(' #')[0].split(' ');
    const [dst, src] = words.join(' ').split(', ');
    if (call(r)) returns(a, before, s, support);
    else if (a === 0x318c && before.eax === 'mode') s.mode = 'QR';
    else if (a === 0x319d && before.rax === before.Q) s.initial = '0..40';
    else if (a === 0x31af && before.rax === before.Q) s.level = 'L';
    else if ([0x31c5,0x31e4,0x327a,0x32a1,0x33ac].includes(a)) {
        if (before.rax) s['live' + before.rax] = 1;
    } else if (op === 'push' || op === 'nop' || op.startsWith('j') ||
               ['cmp','test'].includes(op) || dst === 'rsp') return s;
    else if (r.effects[1] === 'W') store(r, dst, src, before, s);
    else if (!dst.startsWith('xmm')) {
        check(['mov','lea','movsxd','add','sub','imul','xor','shr','and','sbb'].includes(op),
              'unclassified ' + r.asm);
        clear(s, dst);
        if (op === 'lea' && src === '[rsp + 0x60]') s[dst] = 'G';
        if (op === 'mov') {
            const slot = stack(src);
            if (slot) put(s, dst, before[word(...slot)]);
            else if (src === 'dword ptr [rcx + 0x18]' && before.rcx === before.Q) s[dst] = 'mode';
            else if (src === 'dword ptr [rax]' && before.rax === before.Q) put(s, dst, before.version);
            else if (src === 'dword ptr [rax + 0x4]' && before.rax === before.Q) put(s, dst, before.level);
            else put(s, dst, before[src]);
        }
    }

    if (a === 0x33cb) s.rax = 'dir+bit';
    if (a === 0x33e2 && s[word(0x78, 8)] !== 'dir+bit') delete s.safe;
    if (cursors.has(a)) {
        const id = cursors.get(a);
        if (s[dst] === id) s[dst] = id + '*';
        else delete s.safe;
    }
    if (bumps.has(a)) {
        const tag = bumps.get(a) + '*';
        if (before[dst] === tag) s[dst] = tag;
        else delete s.safe;
    }
    if (a === losses[loss]) {
        if (loss === 'spill') kill(s, 0x44, 4);
        if (loss === 'lifetime') delete s.liveF;
        if (loss === 'level') delete s.level;
        need(s, 'withdraw-' + loss);
    }
    return s;
}

function inspect(s) {
    const facts = {
        version: s.version === 'V' && s[savedV] === 'V',
        width: s.ecx === 'W',
        pointer: s.rdx === 'F',
        lifetime: !!s.liveF,
        initialized: s.extent === 'W2' && !!s.safe && !!s.liveF,
        level: s[savedQ] === s.Q && s.r8d === 'L',
        released: [...releases.values()].every(id => s['freed' + id] && !s['live' + id]),
        stack: s.stack === 'P' && !!s.prior && s[word(0xe8, 8)] === s.prior
    };
    const missing = Object.keys(s).filter(k => k.startsWith('?')).map(k => k.slice(1)).sort();
    const lost = Object.keys(facts).filter(k => !facts[k]);
    const conditional = lost.length === 0;
    return {facts, lost, missing, conditional, admitted: conditional && !missing.length};
}

module.exports = {anchors, seed, meet, step, inspect, losses, kill, savedV, savedQ, word};
