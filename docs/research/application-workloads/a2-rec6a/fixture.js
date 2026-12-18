// Concatenate fixture.js, effects.js, proof.js, reference.js, replay.js in this order.
// Synthetic facts only. All four files use plain ECMAScript and one output stream.
'use strict';

function demand(condition, reason) {
    if (!condition) throw new Error(reason);
}

function equal(left, right, reason) {
    demand(JSON.stringify(left) === JSON.stringify(right), reason);
}

const hex = n => '0x' + n.toString(16);
const addressLimit = 1n << 64n;
const bases = [0x140000000n, 0x143210000n];
const orderings = ['helper-first', 'helper-last'];
const required = ['ordinary', 'late-nine'];
const control = 'missing-footprint';

function immutable(value) {
    if (value && typeof value === 'object') {
        for (const item of Object.values(value)) immutable(item);
        Object.freeze(value);
    }
    return value;
}

// These are effect records for synthetic code, independent of any caller.
// The leaf result is a distinguishable 32-bit tag, not a QR calculation.
function leaf(id, saves) {
    return {
        rva: 0x3000n + 0x40n * BigInt(id),
        ops: ['need ECX32', 'need RDX64', 'need R8_64',
              ...saves.map(r => 'save ' + r), ...saves.map(r => 'scratch ' + r),
              'result ' + (100 + id), ...saves.slice().reverse().map(r => 'restore ' + r),
              'ret']
    };
}

const image = immutable({
    preferred: 0x140000000n,
    code: {lo: 0x2000n, hi: 0x4000n, access: 'rx', stable: true},
    table: {
        lo: 0x6000n, end: 0x6040n, access: 'r', sealed: true,
        stableMapping: true, writableAliases: 0, laterWrites: 0,
        // Stored preferred VAs, ordered by slot. No inferred sorting by entry.
        words: [0x140003140n, 0x140003080n, 0x1400031c0n, 0x140003000n,
                0x140003100n, 0x140003040n, 0x140003180n, 0x1400030c0n],
        dir64: [0x6000n, 0x6008n, 0x6010n, 0x6018n, 0x6020n, 0x6028n, 0x6030n, 0x6038n]
    },
    entries: [
        leaf(0, []), leaf(1, ['RSI']), leaf(2, ['R15']), leaf(3, ['R15', 'RSI']),
        leaf(4, ['RSI', 'R15']), leaf(5, ['RSI']), leaf(6, ['R15']), leaf(7, [])
    ],
    helper: {
        rva: 0x3400n,
        ops: ['save R15', 'save RSI', 'scratch RSI', 'scratch R15',
              'reserve', 'store8', 'release', 'restore RSI', 'restore R15', 'ret']
    },
    // S is the aligned pre-CALL RSP. Independent stack and code/data backing.
    stack: {s: 0x70010000n, low: -64, high: 32},
    site: {rva: 0x2400n, length: 4n},
    helpSite: {rva: 0x2440n, length: 5n}
});

// The two score outcomes are independent choices. The helper always returns.
// Withholding its exact store location leaves only a coarse write envelope.
// No register-preservation Boolean is an input.
function scenario(kind) {
    demand([...required, control].includes(kind), 'unknown case');
    return immutable({
        entry: 'seed', baseRva: 0x6000n, prepared: ['ECX32', 'RDX64', 'R8_64'],
        helperRva: 0x3400n, successors: {post: 0x2404n, returned: 0x2445n},
        store: {lo: -32, end: -16, exact: kind === control ? null : -32},
        blocks: {
            seed: ['zeroAndBase', 'args'],
            args: ['prepare', 'read'],
            read: ['indexedCall', 'post'],
            post: ['consume', 'score'],
            score: ['choice', 'direct', 'copy'],
            direct: ['inc64', 'directTest'],
            directTest: ['eq8', 'exit', 'args'],
            copy: ['inc64', 'help'],
            help: ['helperCall', 'returned'],
            returned: ['choice', 'copyTest', ...(kind === 'late-nine' ? ['extra'] : [])],
            ...(kind === 'late-nine' ? {extra: ['set9', 'copyTest']} : {}),
            copyTest: ['ne8', 'args', 'exit'],
            exit: ['finish']
        }
    });
}

// An entire inspection costs one, even if the result is later discarded.
// The reference pass shares the same limit. No trial inherits a cache.
function meter() {
    const seen = new Set();
    const work = {proof: 0, reference: 0, helpers: 0, hits: 0, visits: 0,
                  transfers: 0, pendingPeak: 0, lookups: 0, helperUses: 0, pathReads: 0};
    function inspect(pass, body, audit) {
        demand(pass === 'proof' || pass === 'reference', 'unknown accounting pass');
        const key = pass + ':' + hex(body.rva);
        demand(work.proof + work.reference < 16, 'full target budget');
        demand(!seen.has(key), 'repeat full inspection in one pass');
        seen.add(key);
        ++work[pass];
        return audit(body);
    }
    return {work, inspect};
}
