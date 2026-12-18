// Arithmetic over source domains and fixed listing offsets. No input pixels.
'use strict';

const {check, same, hex} = require('../a2-rec6/records.cjs');

function anchors(x, pairs) {
    for (const [pc, s] of pairs)
        same(x.byPC.get(pc)?.asm.split(' #')[0].split(' <')[0], s, 'operand ' + hex(pc));
}

function dimensions(x, input) {
    const table = input.qrspec.split('qrspecCapacity[QRSPEC_VERSION_MAX + 1] = {')[1].split('};')[0];
    const widths = [...table.matchAll(/^\s*\{\s*(\d+),\s*\d+,\s*\d+,\s*\{/gm)].map(m => +m[1]);
    same(widths, [0, ...Array.from({length: 40}, (_, i) => 21 + 4 * i)], 'source widths');
    check(input.qrspec_h.includes('#define QRSPEC_WIDTH_MAX 177') &&
          input.mask.includes('int runLength[QRSPEC_WIDTH_MAX + 1]') &&
          input.qrencode.includes('Mask_mask(width, frame, input->level)') &&
          input.qrspec.includes('formatInfo[4][8]'), 'source shapes');
    for (const [a, n, name] of [[0x1b6c0, 128, 'formatInfo'], [0x1bea0, 41 * 28, 'qrspecCapacity']]) {
        same(x.symbol(a, name), 'r', 'constant');
        x.object('.rdata', a, n, 'qrspec.c.obj');
        check(x.pe.sections.some(s => s.name === '.rdata' && s.permissions === 'r--' &&
              +s.rva <= a && a + n <= +s.rva + Math.min(s.raw_size, s.virtual_size)), 'extent');
        check(!x.pe.relocations.flatMap(b => b.entries).some(e =>
              e.type && +e.rva < a + n && +e.rva + 8 > a), 'unexpected constant relocation');
    }
    same(x.references.filter(([r]) => [0x63f0, 0x65bc, 0x65f1].includes(r.pc)).map(([, a]) => a),
         [0x1bea0, 0x1b6c0, 0x1bea0], 'constant references');
    anchors(x, [
        [0x319a, 'cmp dword ptr [rax], 0x28'], [0x31ab, 'cmp dword ptr [rax + 0x4], 0x3'],
        [0x31d3, 'call 0x1400052e0'], [0x3220, 'mov ecx, dword ptr [rax]'],
        [0x3239, 'mov dword ptr [rsp + 0x44], ecx'], [0x338a, 'mov esi, dword ptr [rsp + 0x44]'],
        [0x3395, 'mov ecx, esi'], [0x3397, 'call 0x1400063f0'], [0x339c, 'mov ecx, esi'],
        [0x339e, 'mov r13d, eax'], [0x33a1, 'call 0x1400065d0'], [0x33a6, 'mov r14, rax'],
        [0x33a9, 'test rax, rax'], [0x33ac, 'je 0x140003593'],
        [0x35c3, 'mov rdx, r14'], [0x35c6, 'mov ecx, r13d'],
        [0x35c9, 'mov r8d, dword ptr [rax + 0x4]'], [0x35cd, 'call 0x140007e10'],
        [0x63f7, 'movsxd rcx, ecx'], [0x63fa, 'lea rax, [8*rcx]'], [0x6402, 'sub rax, rcx'],
        [0x6405, 'mov eax, dword ptr [rdx + 4*rax]'], [0x65e0, 'lea eax, [rcx - 0x1]'],
        [0x65e5, 'cmp eax, 0x27'], [0x65e8, 'ja 0x1400069b9'], [0x69b9, 'xor r10d, r10d'],
        [0x69bc, 'jmp 0x14000692b'], [0x692b, 'mov rax, r10'], [0x6613, 'call 0x140017270'],
        [0x6603, 'mov ebx, dword ptr [rdx + 4*rax]'], [0x660d, 'imul ecx, ebx'],
        [0x6618, 'mov r10, rax'], [0x65b2, 'cmp ecx, 0x7'], [0x65b5, 'ja 0x1400065ca'],
        [0x65c3, 'lea rdx, [rcx + 8*rdx]'], [0x65c7, 'mov eax, dword ptr [rax + 4*rdx]']
    ]);
    return widths.slice(1);
}

function scoreAnchors(x) {
    anchors(x, [
        [0x7ca0, 'lea edi, [8*rsi]'], [0x7ca7, 'lea r11d, [rdi + rsi]'],
        [0x7cc9, 'mov byte ptr [r11 + r9 - 0x1], cl'], [0x7cce, 'cmp rdx, 0x5'],
        [0x7cdd, 'add r8d, esi'], [0x7cf0, 'add r8d, esi'], [0x7cfd, 'cmp rdx, 0x7'],
        [0x7d10, 'lea edx, [rsi - 0x7]'], [0x7d1c, 'imul edx, esi'],
        [0x7d27, 'lea r8, [rbx + rdx + 0x8]'], [0x7d57, 'cmp edx, 0x7'],
        [0x7a11, 'lea r12, [rdx + rdi + 0x1]'], [0x7a80, 'add rcx, 0x1'],
        [0x7a8d, 'add r12, r14'], [0x7a93, 'cmp ebp, r13d'],
        [0x7aa6, 'lea r12, [rsp + 0x30]'], [0x7ab3, 'lea rax, [rsp + 0x34]'],
        [0x7ada, 'mov ecx, 0x1'], [0x7b7c, 'xor ecx, ecx'], [0x7b00, 'add ecx, 0x1'],
        [0x7b0d, 'mov dword ptr [rsp + 4*r8 + 0x30], 0x1'],
        [0x7b31, 'add dword ptr [r12 + 4*rdx], 0x1'], [0x7b3b, 'lea eax, [rcx + 0x1]'],
        [0x7b41, 'mov ecx, eax'], [0x7b4c, 'call 0x140007940'], [0x7b56, 'add rsi, rdi'],
        [0x7b90, 'lea rbp, [rsp + 0x34]'], [0x7bbe, 'mov r9d, 0x1'], [0x7c60, 'xor r9d, r9d'],
        [0x7be0, 'add r9d, 0x1'], [0x7bf0, 'mov dword ptr [rsp + 4*r10 + 0x30], 0x1'],
        [0x7c15, 'add dword ptr [r12 + 4*rcx], 0x1'], [0x7c22, 'lea ecx, [r9 + 0x1]'],
        [0x7c29, 'add r15, 0x1'], [0x7c2d, 'call 0x140007940'],
        [0x794c, 'lea r11d, [rcx - 0x2]'], [0x795e, 'cmp eax, 0x2'], [0x7967, 'cmp r11d, eax'],
        [0x79c2, 'cmp eax, 0x3'], [0x79d1, 'lea ecx, [rax + 0x4]'], [0x79d4, 'cmp r10d, ecx'],
        [0x7e68, 'mov r13d, 0x7fffffff'], [0x7eb8, 'imul eax, eax, 0xc8'],
        [0x7ebe, 'add eax, r12d'], [0x7ec1, 'cdq'], [0x7ec2, 'idiv r12d'],
        [0x7ef3, 'cmp r13d, ebx'], [0x7ef6, 'jle 0x140007e80']
    ]);
}

// w by w mask, 2 by 2 windows, and the two format strips.
function geometry(w) {
    const n = w * w;
    const strip = [];
    for (let i = 0; i < 8; ++i) strip.push(9 * w - 1 - i, (i < 6 ? i : i + 1) * w + 8);
    for (let i = 0; i < 7; ++i) strip.push((w - 7 + i) * w + 8, 8 * w + (i ? 6 - i : 7));
    check(new Set(strip).size === 30 && strip.every(j => j >= 0 && j < n), 'format bounds');
    let windows = 0;
    for (let j = 0; j < w; ++j) {
        // Within a line, these affine offsets increase monotonically.
        check(j * w + w - 1 < n && j + (w - 1) * w < n, 'row or column');
        if (!j) continue;
        const first = j * w + 1;
        check(first - w - 1 >= 0 && first + w - 2 < n, 'window');
        windows += w - 1;
    }
    return {n, windows, lastFormat: Math.max(...strip)};
}

// Either initial color, then arbitrary transitions. All heads in [0,k]
// are possible after k pixels. The helper receives length = head + 1.
function lines(max) {
    let checked = 0;
    for (let len = 1; len <= max + 1; ++len) {
        for (let j = 0; j < len; ++j) {
            const reads = [j];
            if (j > 2 && (j & 1) && j < len - 2) {
                reads.push(j - 2, j - 1, j + 1, j + 2);
                if (j !== 3) {
                    reads.push(j - 3);
                    if (j + 4 < len) reads.push(j + 3);
                }
            }
            check(reads.every(i => i >= 0 && i < len), 'run neighbor');
            ++checked;
        }
    }
    return checked;
}

function bounds(x, input, score) {
    const widths = dimensions(x, input);
    scoreAnchors(x);
    const base = 0x30;
    const count = (a) => (score.peak + a - base) / 4;
    const edges = [score.at('rbx'), score.at('rsi'), score.at('r15'), -8].map(count);
    same(edges, [182, 184, 196, 198], 'first overlapping dwords');
    const rows = [['version', 'width', 'bytes', 'last_format_index', 'windows', 'max_head',
        'end_exclusive', 'gap_to_rbx', 'max_dividend', 'quotient_bound', 'score_bound']];
    let ceiling = 0;
    for (const [i, w] of widths.entries()) {
        const {n, windows, lastFormat} = geometry(w);
        const end = base + 4 * (w + 1);
        const gap = score.peak + score.at('rbx') - end;
        check(gap >= 0, 'run hits saves');
        const dividend = 200 * (n + 30) + n;
        const q = Math.floor(dividend / n);
        check(n > 0 && dividend < 2 ** 31 && q <= 214, 'signed division');
        const n4 = 10 * Math.floor(Math.max(50, Math.floor(q / 2) - 50) / 5);
        const upper = n4 + 3 * windows + 2 * w * (w + 40 * (w + 1));
        ceiling = Math.max(ceiling, upper);
        rows.push([i + 1, w, n, lastFormat, windows, w, hex(end), gap, dividend, q, upper]);
    }
    for (let d = 0; d <= 57; ++d)
        same(Math.floor(d * 0xcccccccd / 2 ** 34), Math.floor(d / 5), 'ratio reduction');
    const neighbors = lines(Math.max(...widths));
    check(ceiling < 0x7fffffff, 'first copy');
    return {rows, edges, neighbors, ceiling};
}

module.exports = {bounds, anchors, geometry, lines};
