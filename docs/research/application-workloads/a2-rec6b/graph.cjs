// Finite path sensitivities of this inventory. No transfer is added to Forge.
'use strict';

const {check, same, hex, preferred, series} = require('../a2-rec6/records.cjs');

function imports(x, signature) {
    const names = new Set([...signature.matchAll(/"(msvcrt\.dll|kernel32\.dll)",\s*"([^"]+)"/gi)]
        .map(m => m[1].toLowerCase() + '/' + m[2]));
    const entries = new Map();
    let slot = x.iat[0];
    for (const dll of x.pe.imports) {
        for (const {name} of dll.symbols) {
            entries.set(slot, {name, listed: names.has(dll.name.toLowerCase() + '/' + name)});
            slot += 8;
        }
        slot += 8;
    }
    same([names.size, entries.size, [...entries.values()].filter(s => s.listed).length,
          slot], [49, 74, 36, x.iat[0] + x.iat[1]], 'catalogue name matches');
    const byPC = new Map();
    for (const [r, a] of x.references) {
        if (r.edge !== 'IAT') continue;
        const info = entries.get(a);
        check(info, 'invalid import slot');
        byPC.set(r.pc, {...info, slot: a});
    }
    same(byPC.size, x.rows.filter(r => r.edge === 'IAT').length, 'IAT coverage');
    return byPC;
}

function graph(x, p, byPC) {
    const roots = [+x.pe.entry_point_rva, 0x1010, 0x1130,
                   ...x.pe.tls.callback_vas.map(a => +a - preferred)];
    same(roots, [0x14d0, 0x1010, 0x1130, 0x87b0, 0x8780], 'survey roots');
    const calls = r => r.op.startsWith('CALL');
    const falls = r => !r.op.startsWith('JMP') && r.edge !== 'return';
    const stop = r => r.pc === p.site || r.pc === p.other;
    const after = r => r.pc + r.size;
    const users = new Map();
    for (const r of x.rows) {
        for (const pc of [...r.targets, ...(falls(r) ? [after(r)] : [])]) {
            if (!users.has(pc)) users.set(pc, []);
            users.get(pc).push(r);
        }
    }

    // Least solution for *possible* local returns, with both sites cut.
    // An ordinary call needs a returning target AND a returning suffix.
    // Assumptions about unresolved calls only add a summary, never an entry.
    function solve(externals, unknown = false, cells = false, narrow = false, attach = false) {
        const fall = r => falls(r) && !(narrow && r.pc === 0x87f1) &&
            !(attach && r.pc === 0x87d0);
        const ret = new Set();
        const work = x.rows.slice();
        const inactive = new Set([0x8787, 0x878b, 0x87cb, 0x9208, 0x920e, 0x9212]);
        const granted = narrow ? new Set(unknown) : new Set();
        function edges(r) {
            if (!cells && r.edge === 'initial-iob') return [];
            if (attach && inactive.has(r.pc)) return [];
            return r.targets;
        }
        function may(r) {
            if (r.edge === 'IAT') return externals(byPC.get(r.pc));
            if (r.edge === 'unknown') return calls(r) && (unknown === true || granted.has(r.pc));
            return edges(r).some(t => ret.has(t));
        }

        let tests = 0;
        while (work.length) {
            const r = work.pop();
            if (stop(r) || ret.has(r.pc)) continue;
            ++tests;
            const suffix = fall(r) && ret.has(after(r));
            if (r.edge === 'return' || (calls(r) ? may(r) && suffix : may(r) || suffix)) {
                ret.add(r.pc);
                work.push(...(users.get(r.pc) || []));
            }
        }
        return {may, edges, tests, ret, fall, granted};
    }

    const result = [['assumptions', 'rows', 'unknown', 'unknown_rvas', 'caller_35cd',
        'seed_7e66', 'call_7e96', 'resume_7e9a', 'other_7dd0', 'leaves',
        'ret_rows', 'ret_tests', 'min_steps_to_site']];
    function walk(label, cut, summary, starts = roots) {
        const prev = new Map(starts.map(pc => [pc, null]));
        const add = (pc, from) => { if (!prev.has(pc)) prev.set(pc, from); };
        for (const pc of prev.keys()) {
            if (cut && (pc === p.site || pc === p.other)) continue;
            const r = x.byPC.get(pc);
            check(r, 'unlisted destination ' + hex(pc));
            for (const t of summary ? summary.edges(r) : r.targets) add(t, pc);
            const fall = summary ? summary.fall(r) : falls(r);
            if (fall && (!calls(r) || !summary || summary.may(r))) add(after(r), pc);
        }
        if (!cut) same(x.rows.filter(r => prev.has(r.pc) !== r.candidate).length, 0, 'survey');
        const unknown = x.rows.filter(r => prev.has(r.pc) && r.edge === 'unknown' &&
            !summary?.granted.has(r.pc));
        const path = [];
        if (prev.has(p.site)) {
            for (let v = p.site; v !== null; v = prev.get(v)) path.push(v);
        }
        const count = x.byPC.get(p.site).targets.filter(t => prev.has(t)).length;
        if (cut) same([prev.has(0x7e9a), count], [false, 0], 'circular entry');
        result.push([label, prev.size, unknown.length, series(unknown.map(r => r.pc)) || '-',
            ...[0x35cd, 0x7e66, p.site, 0x7e9a, p.other].map(pc => Number(prev.has(pc))),
            count, summary?.ret.size ?? '-', summary?.tests ?? '-', path.length ? path.length - 1 : '-']);
        return path.reverse();
    }
    walk('survey', false);
    const path = walk('cut both', true);
    const returns = s => !['_amsg_exit', 'abort', 'exit', 'ExitProcess'].includes(s.name);
    const local = solve(() => false);
    const matched = solve(s => s.listed && returns(s));
    const iat = solve(returns);
    const cell = solve(returns, false, true);
    const liberal = solve(returns, true, true);
    walk('cut + RET only', true, local);
    const filtered = walk('cut + RET + catalogue names', true, matched);
    const iatPath = walk('cut + RET + IAT', true, iat);
    walk('cut + RET + IAT + cell', true, cell);
    const chain = walk('cut + RET + IAT + cell + unknown calls', true, liberal);
    walk('Mask_mask + RET only', true, local, [0x7e10]);
    walk('Mask_mask + RET + IAT', true, iat, [0x7e10]);
    // Deliberately optimistic sensitivity. Withhold the real edges, but
    // allow local returns for named guesses. Preserve later frontiers.
    const grants = new Set();
    for (const [load, site, slot, reg] of [
        [0x11c8, 0x11e6, 0x252f0, 'r12'], [0x8d0e, 0x8d3d, 0x25300, 'rsi'],
        [0x90b6, 0x90ca, 0x252f8, 'rbp'], [0x90bd, 0x90cf, 0x252b8, 'rdi'],
        [0x174d1, 0x174dd, 0x253b0, 'rax']
    ]) {
        same(x.references.find(([r]) => r.pc === load)[1], slot, 'possible IAT source');
        check(x.byPC.get(load).asm.startsWith('mov ' + reg + ', qword ptr [rip') &&
              x.byPC.get(site).asm === 'call ' + reg, 'import register');
        grants.add(site);
    }
    same(x.references.filter(([r]) => [0x87e0, 0x87e7].includes(r.pc)).map(([, a]) => a),
        [0x26058, 0x26058], 'TLS endpoints');
    same([x.byPC.get(0x87ee).asm, x.byPC.get(0x87f1).targets],
         ['cmp rsi, rbx', [0x87d2]], 'empty range');
    x.field(0x1d230, 'r--');
    x.field(0x1c540, 'r--');
    same(x.symbol(0x1c540, '__dyn_tls_init_callback'), 'R', 'callback object');
    walk('optimistic IAT register returns + empty TLS range', true,
        solve(s => s.listed && returns(s), grants, false, true));
    grants.add(0x124a);
    const saved = x.rows.filter(r => r.edge === 'unknown' && r.name === 'main' &&
        x.rows[r.line - 3].asm === 'mov rax, qword ptr [rsp + 0x38]');
    same(saved.length, 13, 'hypothetical saved returns');
    for (const r of saved) grants.add(r.pc);
    walk('also grant 124a + saved calls', true, solve(s => s.listed && returns(s), grants, false, true));
    same(x.rows.filter(r => r.targets.includes(0x9200)).map(r => r.pc),
         [0x87a0, 0x8820], 'TLS dispatch callers');
    same(x.rows.filter(r => r.targets.includes(0x9090)).map(r => r.pc),
         [0x924f, 0x92d0], 'destructor callers');
    same(x.references.filter(([, a]) => a === 0x23e80).map(([r]) => [r.pc, r.candidate]),
        [[0x90aa, true], [0x914d, false], [0x9157, false], [0x91a0, false],
         [0x91e8, false], [0x9275, true], [0x92a0, true]], 'key list references');
    walk('also restrict TLS roots to reason 1', true,
        solve(s => s.listed && returns(s), grants, false, true, true));
    walk('attach grants + other IAT + cell', true, solve(returns, grants, true, true, true));
    same(x.references.filter(([r]) => [0x2c74, 0x12b31, 0x12b7e].includes(r.pc))
        .map(([, a]) => a), [0x18170, 0x252f0, 0x252c8], 'other likely sources');
    for (const r of [0x12b45, 0x12b88, 0x12b8e]) grants.add(r);
    walk('also grant dtoa register calls', true, solve(returns, grants, true, true, true));
    grants.add(0x2d85);
    grants.add(0x2e8b);
    walk('also grant writable R13 calls', true, solve(returns, grants, true, true, true));
    for (const PCs of [path, chain, filtered, iatPath]) {
        check(PCs.includes(0x35cd) && PCs.includes(0x7e66) && PCs.at(-1) === p.site, 'structural path');
    }
    // Even the filtered shortest path is not a feasibility witness.
    const bypass = filtered.slice(filtered.indexOf(0x17413), filtered.indexOf(0x1778e) + 1);
    same(bypass.filter(v => /\br14/.test(x.byPC.get(v).asm)).map(v => x.byPC.get(v).asm),
         ['xor r14d, r14d', 'test r14, r14'], 'path value');
    same(bypass.slice(-3), [0x17785, 0x17788, 0x1778e], 'inconsistent branch');
    same(x.byPC.get(0x17788).targets, [0x17b07], 'zero branch');
    const frontier = result.find(r => r[0] === 'cut + RET + catalogue names');
    same(frontier[2], 6, 'filtered unknown transfers');
    return {result, filtered, unresolved: frontier[3].split(',')};
}

module.exports = {graph, imports};

// Local necessity, even when every earlier call may return. Stop at first
// arrival. Deleting any one named producer must make the goal unreachable.
function prefixes(x) {
    const rows = [['start', 'goal', 'omitted', 'reaches_goal', 'distinct_rows_including_cut']];
    for (const [start, goal, required, failure] of [
        [0x3160, 0x35cd, [0x319a, 0x31ab, 0x31d3, 0x3220, 0x3239, 0x338a, 0x3395, 0x3397,
            0x339c, 0x339e, 0x33a1, 0x33a6, 0x33a9, 0x33ac, 0x349d, 0x34a7, 0x34b1, 0x34b9,
            0x34c2, 0x35bb, 0x35c3, 0x35c6, 0x35c9], [0x3593]],
        [0x7e10, 0x7e96, [0x7e3f, 0x7e4a, 0x7e53, 0x7e60, 0x7e66, 0x7e6e, 0x7e75, 0x7e8e,
            0x7e91, 0x7e94], [0x7f41, 0x7f39]]
    ]) {
        const end = +x.functions.find(f => +f.start_rva === start).end_rva;
        const arrivals = x.rows.filter(r => r.pc < start || r.pc >= end)
            .flatMap(r => r.targets.filter(t => t >= start && t < end).map(t => [r.pc, t]));
        same(arrivals, (start === 0x3160 ? [0x3b60, 0x3bd0, 0x3c2e, 0x3d2e, 0x3ed7, 0x4070] :
            [0x35cd]).map(pc => [pc, start]), 'incoming transfer');
        function reach(from, cut, expected) {
            const seen = new Set([from]);
            for (const pc of seen) {
                if (pc === cut || pc === goal) continue;
                check(start <= pc && pc < end, 'prefix leaves caller');
                const r = x.byPC.get(pc);
                if (r.edge === 'return') continue;
                if (!r.op.startsWith('CALL')) {
                    check(r.edge !== 'unknown', 'unknown branch in prefix');
                    for (const t of r.targets) seen.add(t);
                }
                if (!r.op.startsWith('JMP')) seen.add(pc + r.size);
            }
            same(seen.has(goal), expected, 'cut ' + hex(cut));
            rows.push([hex(from), hex(goal), cut ? hex(cut) : '-', Number(seen.has(goal)), seen.size]);
        }
        reach(start, 0, true);
        for (const pc of required) reach(start, pc, false);
        for (const pc of failure) reach(pc, 0, false);
    }
    return rows;
}

module.exports.prefixes = prefixes;
