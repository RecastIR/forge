// Counterfactual edits to observer inputs only. Require the intended gate.
'use strict';

const {same, check, preferred} = require('../a2-rec6/records.cjs');
const {services, table} = require('./listing.cjs');
const {audit, pixels} = require('./bodies.cjs');
const {bounds, geometry} = require('./bounds.cjs');
const {monitor, revision, caller} = require('./settle.cjs');

function challenges(x, p, input, imports, facts, cases) {
    const tests = [['counterfactual', 'observed_gate']];
    function fails(name, gate, f) {
        try { f(); }
        catch (e) {
            check(e.message.startsWith(gate), 'wrong rejection for ' + name + ' ' + e.message);
            tests.push([name, gate]);
            return;
        }
        throw new Error('missed ' + name);
    }
    function edit(pc, asm) {
        const byPC = new Map(x.byPC);
        byPC.set(pc, {...byPC.get(pc), asm});
        return {...x, byPC};
    }
    const leaf = x.entry(0x7550, 'Mask_mask0');
    const args = facts.known.get(0x7550).inputs;
    function changed(pc, asm) {
        return {...leaf, body: leaf.body.map(r => r.pc === pc ? {...r, asm} : r)};
    }
    fails('32-bit source address', 'undefined rdx/64', () =>
        audit(leaf, {...args, rdx: 32}, facts.known));
    fails('different saved register', 'unpaired restore', () =>
        audit(changed(leaf.body.at(-2).pc, 'pop rsi'), args, facts.known));
    fails('unsaved table base write', 'unsaved write', () =>
        audit(changed(0x7570, 'movzx r15d, byte ptr [rdx + rcx]'), args, facts.known));
    fails('destination offset', 'pixel operands', () =>
        pixels(changed(0x7586, 'mov byte ptr [r8 + rcx + 0x1], al').body, 0));
    const altered = new Map(imports);
    altered.set(0x17300, {...imports.get(0x17300), slot: 0x25458});
    fails('neighbor import slot', 'thunk 0x17300', () => services(x, input, altered));
    const swapped = new Map(x.byPC);
    for (const addr of [p.site, p.other]) {
        const r = swapped.get(addr);
        const targets = r.targets.slice();
        [targets[0], targets[1]] = [targets[1], targets[0]];
        swapped.set(addr, {...r, targets});
    }
    fails('both users permuted', 'slot order', () => table({...x, byPC: swapped}, p, input));
    fails('partial comparison', 'operand 0x7f11', () =>
        caller(edit(0x7f11, 'cmp esi, 0x8')));
    fails('lost increment', 'operand 0x7f08', () => caller(edit(0x7f08, 'nop')));
    fails('run array moved', 'operand 0x7aa6', () =>
        bounds(edit(0x7aa6, 'lea r12, [rsp + 0x50]'), input, facts.known.get(0x79f0)));
    fails('one-pixel width', 'format bounds', () => geometry(1));

    const shifted = x.references.map(([r, a]) => [r, r.pc === 0x7e6e ? a + 8 : a]);
    const log = [];
    const wrong = revision({...x, references: shifted}, facts, preferred, 'checked',
                           ['direct', 'copy'], false, 1, log);
    same([wrong.slots, wrong.blocked, log], [[], ['before-load/0'], []], 'base shift');
    tests.push(['RSI zero but R15 points to slot one', 'before-load/0']);

    const late = cases.get('late-nine').log;
    const k = late.findIndex(e => e[0] === 'discard graph');
    const issue = late.find(e => e[0] === 'issue');
    const resume = ['use', issue[1], issue[2]];
    const again = late.findIndex(e => e[0] === 'start' && e[1] === 2);
    fails('retire live graph', 'retire before discard', () =>
        monitor(late.filter((_, i) => i !== k)));
    fails('consume after discard', 'stale use', () =>
        monitor([...late.slice(0, k + 1), resume, ...late.slice(k + 1)]));
    fails('resume old epoch', 'stale generation', () =>
        monitor([...late.slice(0, again + 1), resume, ...late.slice(again + 1)]));
    fails('retain after refusal', 'stale settlement', () =>
        monitor([...late.slice(0, -1), ['finish', 3, [issue[2]]]]));
    return tests;
}

module.exports = challenges;
