// Finite reductions over eight independent, synthetic target contracts.
'use strict';

const {check, same} = require('./records.cjs');
const {tsv} = require('./evidence.cjs');

// Return facts use a two-bit must mask (EAX, ZF) and a may set of regions.
// The address consumer in the address case requires region A alone.
const eax = 1, zf = 2, regionA = 1, regionB = 2;
const returns = {defs: eax | zf, regions: regionA};
const stops = {terminal: true};
const all = value => Array(8).fill(value);
const last = value => [...all(returns).slice(0, 7), value];
const trials = [
    ['uniform', all(returns), 'resume', 0],
    ['one-terminal', last(stops), 'resume', 5040],
    ['all-terminal', all(stops), 'terminal', 0],
    ['late-return', [...all(stops).slice(0, 7), returns], 'resume', 35280],
    ['late-undefined-eax', last({defs: zf, regions: regionA}), 'result', 35280],
    ['late-undefined-zf', last({defs: eax, regions: regionA}), 'flag', 35280],
    ['late-address', last({defs: eax | zf, regions: regionB}), 'widen', 35280],
    ['other-specialization', last({...returns, width: 21}), 'entry', 35280],
    ['late-bypass', last({...returns, bypass: true}), 'index', 35280],
    ['late-unknown-write', last({...returns, newValue: true}), 'coverage', 35280]
];

function permutations(visit, a = [0, 1, 2, 3, 4, 5, 6, 7], n = 0) {
    if (n === a.length) return visit(a);
    for (let i = n; i < a.length; i++) {
        [a[n], a[i]] = [a[i], a[n]];
        permutations(visit, a, n + 1);
        [a[n], a[i]] = [a[i], a[n]];
    }
}

function orders() {
    const rows = [];
    for (const [name, alternatives, want, stale] of trials) {
        const returning = alternatives.filter(t => !t.terminal);
        const closed = [returning.length > 0, returning.every(t => t.defs & eax),
                        returning.every(t => t.defs & zf),
                        [...new Set(returning.map(t => t.regions))].sort().join(',')];
        let runs = 0, wrong = 0, reconsidered = 0;
        permutations(order => {
            let resumes = false, defs = eax | zf, regions = 0;
            let compatible = true, bounded = true, covered = true;
            function verdict() {
                if (!bounded) return 'index';
                if (!covered) return 'coverage';
                if (!compatible) return 'entry';
                if (!resumes) return 'terminal';
                if (!(defs & eax)) return 'result';
                if (!(defs & zf)) return 'flag';
                return regions === regionA ? 'resume' : 'widen';
            }
            for (let k = 0; k < order.length; k++) {
                const target = alternatives[order[k]];
                const before = verdict();
                // Width 25 is supplied independently. No member may supply its own input.
                compatible &&= target.width === undefined || target.width === 25;
                bounded &&= !target.bypass;
                covered &&= !target.newValue;
                if (!target.terminal) {
                    resumes = true;
                    defs &= target.defs;
                    regions |= target.regions;
                }
                if (k === 0 && verdict() !== want) ++wrong;
                if (k > 0 && before !== verdict()) ++reconsidered;
            }
            const actual = [resumes, Boolean(defs & eax), Boolean(defs & zf),
                            [regionA, regionB].filter(bit => regions & bit).join(',')];
            same(actual, closed, 'settled continuation ' + name);
            same(verdict(), want, name);
            ++runs;
        });
        same([runs, wrong], [40320, stale], name + ' order sensitivity');
        rows.push([name, runs, want, wrong, reconsidered, returning.length, closed.slice(1).join('/')]);
    }

    // No independent derivation for either node of a positive cycle.
    // A real caller can seed both. Seeding a candidate would assume the claim.
    for (const seed of [false, true]) {
        for (const order of [[0, 1], [1, 0]]) {
            const facts = [seed, false];
            for (let round = 0; round < 2; round++) {
                for (const i of order) facts[i] ||= facts[1 - i];
            }
            same(facts, [seed, seed], 'independent seed');
        }
    }
    return tsv('trial permutations settled first_only_wrong later_verdict_changes returning ' +
               'must_eax_must_zf_regions', rows);
}

// Work units for explicit schedules, not timing or emitted byte counts.
// One monomorphic body per key. New arrivals dirty a site once per batch.
function costs() {
    const rows = [];
    for (const width of [1, 8, 9, 31, 250, 321]) {
        for (const sites of [1, 2]) {
            let incremental = 0, batch = 0, eager = 0, worst = 0;
            const keys = Array.from({length: width}, (_, i) => i);
            for (const key of [...keys, width]) {
                let lo = 0, hi = width - 1, comparisons = 0;
                while (lo <= hi) {
                    const mid = (lo + hi) >> 1;
                    ++comparisons;
                    if (key === keys[mid]) break;
                    if (key < keys[mid]) hi = mid - 1;
                    else lo = mid + 1;
                }
                worst = Math.max(worst, comparisons);
            }
            for (let site = 0; site < sites; ++site) {
                for (const key of keys) {
                    ++incremental;
                    eager += key + 1;
                }
                batch += keys.length;
            }
            same(incremental, sites * width, 'site edges');
            same(eager, sites * width * (width + 1) / 2, 'prefix rescans');
            same(worst, Math.ceil(Math.log2(width + 1)), 'binary comparisons');
            check(batch === incremental, 'one settled pass');
            rows.push([width, sites, incremental, batch, eager - incremental, eager,
                       width * 16, sites * Math.ceil(width / 8), worst, 2 * sites * width]);
        }
    }
    return tsv('keys sites edges one_full_recheck repeated_visits_eager total_eager ' +
               'shared_pair_bytes site_bitmap_bytes worst_probes two_switch_cases', rows);
}

module.exports = {orders, costs};
