// Projection on the original caller rows. No machine or guest execution.
'use strict';

const {same, check, hex, bases} = require('../a2-rec6/records.cjs');
const {anchors} = require('./bounds.cjs');

function caller(x) {
    anchors(x, [
        [0x7e20, 'mov r12d, ecx'], [0x7e23, 'mov ebp, ecx'],
        [0x7e25, 'mov dword ptr [rsp + 0x90], r8d'], [0x7e2d, 'mov r14, rdx'],
        [0x7e30, 'imul r12d, ecx'], [0x7e34, 'movsxd rsi, r12d'],
        [0x7e3a, 'mov qword ptr [rsp + 0x28], rsi'], [0x7e3f, 'call 0x1400172f8'],
        [0x7e44, 'mov rdi, rax'], [0x7e4a, 'je 0x140007f41'], [0x7e53, 'call 0x1400172f8'],
        [0x7e58, 'mov qword ptr [rsp + 0x20], rax'], [0x7e60, 'je 0x140007f39'],
        [0x7e66, 'xor esi, esi'], [0x7e6e, 'lea r15, [rip + 0x144ab]'], [0x7e75, 'jmp 0x140007e8e'],
        [0x7e80, 'add rsi, 0x1'], [0x7e84, 'cmp rsi, 0x8'], [0x7e88, 'je 0x140007f1b'],
        [0x7e8e, 'mov r8, rdi'], [0x7e91, 'mov rdx, r14'], [0x7e94, 'mov ecx, ebp'],
        [0x7e96, 'call qword ptr [r15 + 8*rsi]'], [0x7e9a, 'mov r8d, esi'],
        [0x7ea2, 'mov r9d, dword ptr [rsp + 0x90]'], [0x7eaa, 'mov ebx, eax'],
        [0x7eac, 'call 0x140007c80'], [0x7eea, 'call 0x1400079f0'],
        [0x7ef8, 'mov r8, qword ptr [rsp + 0x28]'], [0x7efd, 'mov rcx, qword ptr [rsp + 0x20]'],
        [0x7f02, 'mov rdx, rdi'], [0x7f05, 'mov r13d, ebx'], [0x7f08, 'add rsi, 0x1'],
        [0x7f0c, 'call 0x140017300'], [0x7f11, 'cmp rsi, 0x8'], [0x7f15, 'jne 0x140007e8e']
    ]);
    const loop = x.rows.filter(r => r.pc >= 0x7e66 && r.pc < 0x7f1b);
    same(loop.filter(r => /\b(?:[re]si|si|sil|r15[dwb]?)\b/.test(r.asm)).map(r => r.pc),
        [0x7e66, 0x7e6e, 0x7e80, 0x7e84, 0x7e96, 0x7e9a, 0x7f08, 0x7f11], 'live index/base');
    same(loop.filter(r => r.targets.length).map(r => r.pc),
        [0x7e75, 0x7e88, 0x7e96, 0x7eac, 0x7eea, 0x7ef6, 0x7f0c, 0x7f15], 'loop transfers');
    same(x.byPC.get(0x7e94).op, 'MOV32rr', 'actual prefix');
}

// Rebuild from the seed. The complete address is checked before indexing
// any projected slot. A token authorizes exactly one current continuation.
function revision(x, facts, base, kind, arms, late, epoch, log) {
    const table = base + facts.table;
    const resolved = base + x.references.find(([r]) => r.pc === 0x7e6e)[1];
    const forceCopy = kind === 'first-copy' || kind === 'first-no-copy';
    const seen = new Set(), edges = new Set(), blocked = new Set(), slots = new Set();
    const live = new Set();
    const work = [[0x7e66, null, null, null, null]];
    const key = (pc, i, b, z) => [hex(pc), i, b === null ? '-' : hex(b - base), z].join('/');
    const stop = (what, i) => blocked.add(what + '/' + i);
    while (work.length) {
        let [pc, i, b, z, token] = work.pop();
        if (token) log.push(['use', epoch, token]);
        const here = key(pc, i, b, z);
        if (seen.has(here)) continue;
        seen.add(here);
        check(seen.size <= 600, 'loop work');
        if (pc === 0x7f1b) {
            same(i, 8, 'exit');
            continue;
        }
        const r = x.byPC.get(pc);
        const next = pc + r.size;
        function go(to, n = i, flag = null, permit = null) {
            edges.add(here + '>' + key(to, n, b, flag));
            work.push([to, n, b, flag, permit]);
        }
        if (pc === 0x7e66) i = 0;
        if (pc === 0x7e6e) b = resolved;
        if (pc === 0x7e80 || pc === 0x7f08) {
            check(i >= 0 && i < 8, 'increment range');
            ++i;
        }
        if (pc === 0x7e84 || pc === 0x7f11) {
            go(next, i, i === 8);
        } else if (pc === 0x7e88 || pc === 0x7f15) {
            check(typeof z === 'boolean', 'missing comparison');
            go((pc === 0x7e88 ? z : !z) ? r.targets[0] : next);
        } else if (pc === 0x7ef6) {
            for (const arm of arms) {
                if (arm === 'copy') go(next);
                else if (!forceCopy || i !== 0) go(r.targets[0]);
            }
        } else if (r.op.startsWith('CALL')) {
            let t = r.targets[0];
            if (pc === 0x7e96) {
                const address = b + 8 * i;
                if (b !== table || !Number.isSafeInteger(address) ||
                    address % 8 || address < table || address + 8 > table + 64) {
                    stop('before-load', i);
                    continue;
                }
                const q = facts.slots.find(row => row[0] === hex(base) && row[1] === i);
                check(q && +q[4] === address && +q[7] === base + next, 'slot or continuation');
                t = +q[6] - base;
                same(t, r.targets[i], 'destination');
                slots.add(i);
            }
            check(facts.known.get(t)?.result, 'missing return result');
            if (['no-copy-proof', 'first-no-copy'].includes(kind) && pc === 0x7f0c) {
                stop('copy', i);
                continue;
            }
            if (kind === 'no-score-bound' && pc === 0x7eea) {
                stop('score', i);
                continue;
            }
            const id = [hex(pc), hex(t), hex(next), i].join('/');
            check(!live.has(id), 'duplicate authorization');
            live.add(id);
            log.push(['issue', epoch, id]);
            go(next, i, null, id);
            if (late && pc === 0x7f0c) go(next, 9, null, id);
        } else if (pc === 0x7e75) go(r.targets[0]);
        else {
            check(!r.targets.length && !r.edge, 'unmodelled transfer');
            go(next);
        }
    }
    const sorted = s => [...s].sort();
    return {seen: sorted(seen), edges: sorted(edges), blocked: sorted(blocked),
            slots: sorted(slots), live: sorted(live)};
}

// Independent path count, without the listing worklist or merging.
function reference(kind) {
    let complete = 0, failures = 0;
    const slots = new Set(), blocked = new Set();
    function walk(i) {
        if (i === 8) {
            ++complete;
            return;
        }
        slots.add(i);
        if (kind === 'no-score-bound') {
            blocked.add('score/' + i);
            ++failures;
            return;
        }
        if (!['first-copy', 'first-no-copy'].includes(kind) || i) walk(i + 1);
        if (kind === 'no-copy-proof' || kind === 'first-no-copy') {
            blocked.add('copy/' + (i + 1));
            ++failures;
            return;
        }
        if (kind === 'late-nine') {
            blocked.add('before-load/9');
            ++failures;
        }
        walk(i + 1);
    }
    walk(0);
    return {complete, failures, slots: [...slots].sort(), blocked: [...blocked].sort()};
}

function monitor(log) {
    const live = new Set(), consumers = new Set();
    let current = 0, issued = 0, retired = 0, finished = false, closing = false;
    for (const [tag, epoch, id] of log) {
        check(!finished, 'event after settlement');
        if (tag === 'start') {
            check(epoch === current + 1 && !live.size && !consumers.size, 'stale start');
            current = epoch;
            closing = false;
            continue;
        }
        check(epoch === current, 'stale generation');
        if (tag === 'issue') {
            check(!closing && !live.has(id), 'duplicate issue');
            live.add(id);
            ++issued;
        } else if (tag === 'use') {
            check(!closing && live.has(id), 'stale use');
            consumers.add(id);
        } else if (tag === 'discard graph') {
            closing = true;
            consumers.clear();
        } else if (tag === 'retire') {
            check(closing && !consumers.has(id) && live.delete(id), 'retire before discard');
            ++retired;
        } else {
            same(tag, 'finish', 'event');
            same([...live].sort(), id, 'stale settlement');
            same([...consumers].sort(), id, 'missing consumer');
            finished = true;
        }
    }
    check(finished && issued === retired + live.size, 'lifetime accounting');
    return [issued, retired, live.size];
}

function trial(x, facts, base, kind, first, open) {
    const stages = [[first], first === 'copy' ? ['copy', 'direct'] : ['direct', 'copy']];
    if (kind === 'late-nine') stages.push(stages[1]);
    const log = [];
    let last, epoch = 0, visits = 0, transfers = 0;
    function clear() {
        log.push(['discard graph', epoch]);
        for (const id of last.live) log.push(['retire', epoch, id]);
    }
    for (const arms of stages) {
        if (last) clear();
        log.push(['start', ++epoch]);
        last = revision(x, facts, base, kind, arms, epoch === 3, epoch, log);
        visits += last.seen.length;
        transfers += last.edges.length;
    }
    const ref = reference(kind);
    same([last.slots, last.blocked], [ref.slots, ref.blocked], 'reference');
    // No outcome of this projection can grant application admission.
    // Widening the corpus would require a fresh review of its premises.
    let verdict = 'conditional';
    if (kind === 'records') {
        check(open.length, 'reassess the records gate');
        verdict = 'open';
    }
    if (last.blocked.length) verdict = 'refuse';
    const retain = verdict === 'conditional';
    if (!retain) clear();
    const final = retain ? last.live : [];
    log.push(['finish', epoch, final]);
    const costs = monitor(log);
    const {live: historical, ...graph} = last;
    const settled = {verdict, ...graph, historical, final};
    const row = [kind, hex(base), first, verdict, last.slots.length, last.blocked.length,
        ref.complete, ref.failures, last.seen.length, last.edges.length, visits, transfers, ...costs];
    return {settled, row, log};
}

function matrix(x, facts, frontier) {
    caller(x);
    const rows = [['case', 'base', 'first_arm', 'judgment', 'slots', 'stops', 'complete_paths',
        'failed_prefixes', 'last_states', 'last_edges', 'all_visits', 'all_edges',
        'issued', 'retired', 'retained']];
    const cases = new Map();
    const kinds = ['records', 'checked', 'first-copy', 'late-nine',
                   'no-copy-proof', 'first-no-copy', 'no-score-bound'];
    for (const kind of kinds) {
        for (const base of bases) {
            for (const first of ['direct', 'copy']) {
                const t = trial(x, facts, base, kind, first, frontier);
                if (cases.has(kind)) same(t.settled, cases.get(kind).settled, 'settlement ' + kind);
                else cases.set(kind, t);
                rows.push(t.row);
            }
        }
    }
    return {cases, rows};
}

module.exports = {matrix, monitor, revision, caller};
