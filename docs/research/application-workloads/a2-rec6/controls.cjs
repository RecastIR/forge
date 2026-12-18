// Synthetic event traces. No code or addresses from a guest are executed.
'use strict';

const {bases, hex, same, check} = require('./records.cjs');
const {tsv} = require('./evidence.cjs');

const u64 = n => BigInt.asUintN(64, n);
const high = 1n << 32n;

// All addresses and effects below are artificial. A..H and X return
// different results under the same entry contract. Y is legal too,
// but outside both directories. Null and data do not name code.
function fixture(base) {
    const va = BigInt(base);
    const entries = Array.from({length: 8}, (_, i) => va + 0x1000n + 0x20n * BigInt(i));
    const outside = va + 0x4000n;
    const alias = entries[0] + high;
    return {start: va + 0x8000n, entries, outside, alias,
            legal: new Map([...entries, outside, alias].map((a, i) => [a, 'ABCDEFGHXY'[i]]))};
}

function events(f, form, writable, trial, directory) {
    const log = [];
    const {index = 0, fault, before, between, exit} = trial;
    const cells = [...f.entries];
    const address = f.start + BigInt(index) * 8n;
    let target;
    function store(change) {
        if (change === undefined) return true;
        log.push('write');
        if (!writable) return false;
        if (typeof change === 'number') {
            [cells[index], cells[change]] = [cells[change], cells[index]];
        } else {
            cells[index] = change;
        }
        return true;
    }
    function load() {
        log.push('read8');
        if (fault === 'read' || fault === 'read+stack') {
            log.push('denied@' + hex(address + 6n));
            return false;
        }
        target = cells[index];
        return true;
    }
    const stop = reason => [...log, reason].join(' ');
    if (!store(before)) return stop('write-fault');
    if (form === 'register' && !load()) return stop('read-fault');
    if (!store(between)) return stop('write-fault');
    if (fault === 'args') return stop('argument-fault');
    if (form === 'memory' && !load()) return stop('read-fault');

    const label = f.legal.get(target);
    if (!label) return stop('invalid-destination');
    if (!directory.includes(target)) return stop('uncovered-' + label);
    if (fault === 'stack' || fault === 'read+stack') return stop('frame-fault');
    log.push('push', label);
    if (exit === 'terminal' || exit === 'body-fault') return stop(exit);
    if (exit) return stop('bad-' + exit);
    return stop('ret resume');
}

function matched() {
    const result = [];
    for (const base of bases) {
        const f = fixture(base);
        for (const writable of [false, true]) {
            for (const form of ['memory', 'register']) {
                const reg = form === 'register';
                const writeFault = 'write write-fault';
                const mid = reg ? 'read8 write' : 'write read8';
                const success = label => 'push ' + label + ' ret resume';
                const event = (name, trial, want, broader = want) => {
                    const local = events(f, form, writable, trial, f.entries);
                    const wide = events(f, form, writable, trial, [...f.entries, f.outside]);
                    same(local, want, name + ' site trace');
                    same(wide, broader, name + ' broader trace');
                    result.push([hex(base), writable ? 'RW' : 'R', form, name, local, wide]);
                };

                event('initial', {}, 'read8 ' + success('A'));
                event('swap', {before: 1}, writable ? 'write read8 ' + success('B') : writeFault);
                event('outside', {before: f.outside}, writable ? 'write read8 uncovered-X' : writeFault,
                      writable ? 'write read8 ' + success('X') : writeFault);
                event('high-only', {before: f.alias}, writable ? 'write read8 uncovered-Y' : writeFault);
                for (const [name, addr] of [['null', 0n], ['data', f.start]]) {
                    event(name, {before: addr}, writable ? 'write read8 invalid-destination' : writeFault);
                }
                event('swap-between', {between: 1}, writable ? mid + ' ' + success(reg ? 'A' : 'B') :
                      (reg ? 'read8 ' : '') + writeFault);
                event('replace-between', {between: f.outside},
                      writable ? mid + ' ' + (reg ? success('A') : 'uncovered-X') :
                      (reg ? 'read8 ' : '') + writeFault,
                      writable ? mid + ' ' + success(reg ? 'A' : 'X') : (reg ? 'read8 ' : '') + writeFault);
                event('earlier-argument-fault', {fault: 'args'}, (reg ? 'read8 ' : '') + 'argument-fault');
                for (const [name, before] of [['outside-args', f.outside], ['null-args', 0n]]) {
                    event(name, {before, fault: 'args'}, writable ?
                          'write ' + (reg ? 'read8 ' : '') + 'argument-fault' : writeFault);
                }
                event('slot-before-stack', {fault: 'read+stack'},
                      'read8 denied@' + hex(f.start + 6n) + ' read-fault');
                event('bad-frame', {fault: 'stack'}, 'read8 frame-fault');
                for (const exit of ['terminal', 'body-fault', 'rsp', 'return-va', 'mark', 'nonvolatile']) {
                    event(exit, {exit}, 'read8 push A ' +
                          (exit === 'terminal' || exit === 'body-fault' ? exit : 'bad-' + exit));
                }

                // Vary the selected slot and both sides of every transposition.
                for (let index = 0; index < 8; ++index) {
                    for (let peer = 0; peer < 8; ++peer) {
                        const want = 'write read8 ' + success('ABCDEFGH'[peer]);
                        same(events(f, form, writable, {index, before: peer}, f.entries),
                             writable ? want : writeFault, 'ordered swap');
                    }
                }
            }
        }
    }
    same(result.length, 2 * 2 * 2 * 19, 'matched cases');
    return tsv('base permission operand trial site_eight wider_nine', result);
}

function bounds() {
    const rows = [];
    for (const base of bases) {
        const f = fixture(base);
        const bad = f.entries[0] + high;
        check(bad !== f.entries[0] && BigInt.asUintN(32, bad) === BigInt.asUintN(32, f.entries[0]),
              'truncated target counterexample');
        const tests = [
            ['zero', 0n, 0n, true, true],
            ['seven', 7n, 0n, true, true],
            ['mapped-neighbor', 8n, 0n, false, false],
            ['negative', BigInt.asIntN(32, 0xffffffffn), 0n, false, false],
            ['dirty-high', high + 3n, 0n, false, false],
            ['wrapped-scale', (1n << 61n) + 3n, 0n, false, true],
            ['misaligned', 0n, 1n, true, false],
            ['crosses-end', 7n, 1n, true, false],
            ['wrong-base', 0n, 64n, true, false]
        ];
        for (const [test, i, delta, indexOK, slotOK] of tests) {
            const addr = u64(f.start + delta + 8n * i);
            const off = u64(addr - f.start);
            const inTable = off % 8n === 0n && off <= 64n - 8n;
            same([i >= 0n && i < 8n, inTable], [indexOK, slotOK], test);
            rows.push([hex(base), test, String(i), hex(addr), indexOK, inTable]);
        }
        check(BigInt.asIntN(32, 0xffffffffn) <= 7n, 'signed upper bound alone');
        same(Number(BigInt.asUintN(32, high + 3n)), 3, '32-bit producer clears high bits');
        check(u64((1n << 64n) - 4n + 8n) === 4n, 'unrepresentable extent');
    }
    return tsv('base trial mathematical_index effective_va index_in_0_7 aligned_complete_slot', rows);
}

module.exports = {matched, bounds};
