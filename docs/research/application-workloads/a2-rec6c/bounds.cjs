// Arithmetic witnesses over the committed source tables. No guest code or payload.
'use strict';

const {check, same} = require('../a2-rec6/records.cjs');
const {tsv} = require('./graph.cjs');

function numbers(src, name, columns) {
    const at = src.indexOf(' ' + name + '['), stop = src.indexOf('};', at);
    check(at > 0 && stop > at, 'declaration ' + name);
    const body = src.slice(src.indexOf('= {', at) + 3, stop).replace(/\/\/[^\n]*/g, '');
    check(/^[\s\d{},]+$/.test(body), name + ' initializer');
    const rows = [];
    const values = body.match(/\d+/g).map(Number);
    same(values.length, 41 * columns, 'extent ' + name);
    for (let i = 0; i < values.length; i += columns) rows.push(values.slice(i, i + columns));
    return rows;
}

// Count reserved rectangles independently of the data traversal. The scan
// skips the timing column and a reserved nine-row corner in the pair at 5.
function area(v, w, alignment, required) {
    same(w, 17 + 4 * v, 'width');
    const reserved = new Set(), touched = new Set();
    function rect(x, y, dx, dy) {
        check(x >= 0 && y >= 0 && x + dx <= w && y + dy <= w, 'frame write');
        for (let j = y; j < y + dy; j++)
            for (let i = x; i < x + dx; i++) reserved.add(j * w + i);
    }
    rect(0, 0, 9, 9);
    rect(w - 8, 0, 8, 9);
    rect(0, w - 8, 9, 8);
    rect(8, 6, w - 16, 1);
    rect(6, 8, 1, w - 16);
    if (v >= 7) {
        rect(0, w - 11, 6, 3);
        rect(w - 11, 0, 3, 6);
    }
    if (v >= 2) {
        const [second, third] = alignment, d = third - second;
        check(d !== 0, 'marker division');
        const count = d < 0 ? 2 : Math.floor((w - second) / d) + 2;
        const centers = [6];
        for (let i = 1; i < count; i++) centers.push(second + (i - 1) * d);
        same(centers.at(-1), w - 7, 'last marker');
        for (const y of centers) for (const x of centers) {
            if (x === 6 && (y === 6 || y === w - 7) || y === 6 && x === w - 7) continue;
            rect(x - 2, y - 2, 5, 5);
        }
    }

    check(!reserved.has(w * w - 1), 'first cell');
    let open = 0, step = -1;
    for (let right = w - 1; right > 0; right -= 2) {
        if (right === 6) {
            right--;
            same(step, 1, 'upper adjustment');
        }
        const start = right === 5 ? 9 : step < 0 ? w - 1 : 0;
        for (let y = start; y >= 0 && y < w; y += step) {
            for (const x of [right, right - 1]) {
                const i = w * y + x;
                check(x >= 0 && x < w && i < w * w && !touched.has(i), 'scan');
                touched.add(i);
                if (!reserved.has(i)) open++;
            }
        }
        step = -step;
    }
    same([open, open + reserved.size], [required, w * w], 'frame capacity');
    return [w * w, reserved.size, touched.size, open];
}

function interleave(data, ecc, short, long) {
    const blocks = short + long;
    check(short > 0 && long >= 0 && blocks <= 255, 'block count');
    const d = Math.floor(data / blocks), e = ecc / blocks;
    check(d > 0 && d * blocks + long === data && Number.isInteger(e) &&
          e >= 2 && e <= 30 && d + Number(long > 0) + e <= 255, 'block lengths');
    const seen = new Set();
    for (let i = 0; i < data + ecc; i++) {
        const parity = i >= data;
        const j = parity ? i - data : i;
        const col = Math.floor(j / blocks);
        const row = j % blocks + (!parity && col >= d ? short : 0);
        const size = parity ? e : d + Number(row >= short);
        const start = parity ? data + e * row : d * row + Math.max(0, row - short);
        const addr = start + col;
        check(row < blocks && col < size && addr < (parity ? data + ecc : data) &&
              !seen.has(addr), 'interleave bounds');
        seen.add(addr);
    }
    same(seen.size, data + ecc, 'full coverage');
    return [d, long ? d + 1 : 0, e, 24 * blocks];
}

function bounds(input) {
    const spec = input.qrspec;
    const cap = numbers(spec, 'qrspecCapacity', 7), ecc = numbers(spec, 'eccTable', 8);
    const centers = numbers(spec, 'alignmentPattern', 2);
    same(cap[0].concat(ecc[0]), Array(15).fill(0), 'zero is not a usable block spec');
    const rows = [['v','l','w','w2','reserved','scan_positions','open','rem','D','E','short',
                   'long','d1','d2','e','K_bytes','needs_growth']];
    let scan = 0, raw = 0, multiple = 0, growth = 0, pad = 0;
    for (let v = 1; v <= 40; v++) {
        const [w, words, rem, ...parity] = cap[v];
        check(words >= 1 && words < 4096 && rem <= 7, 'source lengths');
        const sizes = area(v, w, centers[v], 8 * words + rem);
        scan += sizes[2];
        for (let l = 0; l < 4; l++) {
            const e = parity[l], d = words - e;
            const [a, b] = ecc[v].slice(2 * l, 2 * l + 2);
            const detail = interleave(d, e, a, b);
            const target = d * 8;
            // QR padding success conditional on an intact nonnegative size.
            for (let n = 0; n <= target; n++) {
                const aligned = target - n <= 4 ? target : Math.floor((n + 11) / 8) * 8;
                check(n <= aligned && aligned <= target && aligned - n <= 11 &&
                      (target - aligned) % 8 === 0, 'padding');
                pad++;
            }
            raw += words;
            if (b) multiple++;
            if (target > 128) growth++;
            rows.push([v, l, w, ...sizes, rem, d, e, a, b, ...detail, target > 128]);
        }
    }
    return {table: tsv(rows), counts: {pairs: rows.length - 1, scan, raw, multiple, growth, pad}};
}

module.exports = {bounds, interleave, area};
