'use strict';

const {check, same} = require('../a2-rec6/records.cjs');
const {tsv} = require('./graph.cjs');
const {entries} = require('./entries.cjs');
const {loads} = require('./loads.cjs');
const {conversion} = require('./version.cjs');
const {area, interleave} = require('./bounds.cjs');
const {seed, step, inspect, kill, anchors, savedV} = require('./facts.cjs');
const {revision} = require('./settle.cjs');

// Change only local observations, after authenticating the actual inputs.
function change(x, pc, patch) {
    const copy = {...x.byPC.get(pc), ...patch};
    const byPC = new Map(x.byPC);
    byPC.set(pc, copy);
    return {...x, byPC, rows: x.rows.map(r => r.pc === pc ? copy : r)};
}

function challenges(x, g, cases, support) {
    const rows = [['case','expected_and_observed']];
    function test(name, result, why) {
        check(result, name);
        rows.push([name, why]);
    }
    function reject(name, prefix, attempt) {
        let reason = '';
        try { attempt(); } catch (e) { reason = e.message; }
        test(name, reason.startsWith(prefix), 'reject ' + prefix);
    }
    reject('omit tail', 'six arrivals', () =>
        entries(change(x, 0x3bd0, {targets: []}), g, false));
    reject('interior arrival', 'entry only', () =>
        entries(change(x, 0x3bd0, {targets: [0x316c]}), g, false));
    reject('different receiver', 'full pointer', () =>
        entries(change(x, 0x3c20, {asm: 'mov ecx, ebx'}), g, false));
    reject('mode overwritten', 'operand 0x4579', () =>
        entries(change(x, 0x4579, {asm: 'mov dword ptr [rax + 0x18], 0x0'}), g, false));
    reject('signed guard', 'successful check 0x319d', () =>
        anchors(change(x, 0x319d, {asm: 'jg error'}), g));
    test('mode may change', !conversion(x, false, true).positive, 'zero no longer excluded');
    reject('zero blocks', 'block count', () => interleave(0, 0, 0, 0));
    reject('nonintegral parity', 'block lengths', () => interleave(10, 7, 2, 0));
    reject('different width', 'width', () => area(1, 25, [0,0], 208));
    reject('alignment divisor', 'marker division', () => area(7, 45, [22,22], 1568));
    reject('bad remainder', 'frame capacity', () => area(1, 21, [0,0], 209));

    const input = seed(cases[0]);
    const early = revision(x, g, input, support, false, 'none');
    const baseline = revision(x, g, input, support, false, 'none', early);
    const end = baseline.cache.get(g.goal).out;
    const trial = (image, assumptions = support) => {
        const a = revision(image, g, input, assumptions, false, 'none');
        return revision(image, g, input, assumptions, false, 'none', a).result;
    };
    test('conversion withdrawn', !trial(x, {...support, positive: false}).facts.version,
         'no version link');
    const overlap = change(x, 0x3243, {asm: 'mov dword ptr [rsp + 0x42], eax'});
    test('shift adjacent store by two', !trial(overlap).facts.width, 'width unknown');
    reject('independent byte check', 'inconsistent byte provenance', () => loads(overlap, g));
    const s = {[savedV]: 'V'};
    kill(s, 0x40, 4);
    kill(s, 0x48, 8);
    test('adjacent writes', s[savedV] === 'V', 'preserved');
    kill(s, 0x47, 1);
    test('one byte at upper end', !s[savedV], 'version killed');
    test('free frame instead of raw', !trial(change(x, 0x34b6, {asm: 'mov rcx, r14'})).facts.lifetime,
         'no live source');
    test('second free through old data slot', !trial(change(x, 0x34ac,
        {asm: 'mov rcx, qword ptr [rsp + 0x28]'})).facts.released, 'wrong owner');
    test('break raw restore', !trial(change(x, 0x3324,
        {asm: 'mov rbp, qword ptr [rsp + 0x50]'})).facts.released, 'incompatible first-loop return');
    test('clobber R14 copy', !trial(change(x, 0x35c3, {asm: 'mov rdx, rbp'})).facts.pointer,
         'stale raw pointer');
    const late = {...baseline.cache.get(0x34d1).out};
    kill(late, 0xf7, 1);
    let state = late;
    for (const pc of [0x35bb,0x35c3,0x35c6,0x35c9]) state = step(x.byPC.get(pc), state, support, 'none');
    test('input spill high byte', !inspect(state).facts.level, 'last reload has no proven base');
    const damaged = {...end};
    kill(damaged, 0xef, 1);
    test('return byte', !inspect(damaged).facts.stack, 'continuation unproved');
    reject('reuse previous goal', 'stale consumer 0x35cd', () =>
        revision(x, g, input, support, false, 'level', early, true));

    // Exercise both directions of the observer's verdict rule in isolation.
    const model = Object.fromEntries(Object.entries(end).filter(([k]) => !k.startsWith('?')));
    test('all premises granted in mock only', inspect(model).admitted, 'rule permits complete model');
    const names = Object.keys(end).filter(k => k.startsWith('?'));
    test('restore any single gap', names.length > 0 &&
        names.every(k => !inspect({...model, [k]: 1}).admitted), 'each blocks the model');
    return {table: tsv(rows), count: rows.length - 1};
}

module.exports = {challenges};
