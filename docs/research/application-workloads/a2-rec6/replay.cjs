// Run from the repository root in an offline, non-Mac workspace.
// Read pinned blobs and named text members to memory. Never extract a tree.
'use strict';

const {execFileSync} = require('node:child_process');
const {createHash} = require('node:crypto');
const {readFileSync} = require('node:fs');
const {check, same} = require('./records.cjs');
const {evidence} = require('./evidence.cjs');
const {matched, bounds} = require('./controls.cjs');
const {orders, costs} = require('./orders.cjs');
const challenges = require('./challenges.cjs');

const start = Date.now();
function remaining() {
    const ms = 28000 - (Date.now() - start);
    check(ms > 0, 'observer time limit');
    return ms;
}

function read(command, args, input) {
    return execFileSync(command, args, {
        input, timeout: remaining(), maxBuffer: 4 * 1024 * 1024,
        env: {PATH: process.env.PATH, LC_ALL: 'C', GIT_NO_LAZY_FETCH: '1', GIT_ALLOW_PROTOCOL: ''}
    });
}

function verify(data, hash, label) {
    same(createHash('sha256').update(data).digest('hex'), hash, 'digest ' + label);
}

const local = file => readFileSync(__dirname + '/' + file, 'utf8');
const pins = JSON.parse(local('pins.json'));
const input = {};
let archive, count = 0;
const selected = new Set(['tables.tsv', 'sites.tsv', 'ledger.txt', 'audit.txt', 'synthetic.txt']);
for (const {commit, files} of Object.values(pins)) {
    check(/^[0-9a-f]{40}$/.test(commit), 'commit pin');
    for (const [path, hash] of Object.entries(files)) {
        const data = read('git', ['--no-replace-objects', 'cat-file', 'blob', commit + ':' + path]);
        verify(data, hash, path);
        ++count;
        const name = path.split('/').at(-1);
        if (name === 'receipts.tar.xz') archive = data;
        if (selected.has(name)) input[name] = data.toString('utf8');
    }
}
same([count, Object.keys(input).length], [41, selected.size], 'pinned sources');

const member = name => read('tar', ['-xJOf', '-', '--', './' + name], archive);
const hashes = new Map(member('SHA256SUMS').toString('utf8').trimEnd().split('\n').map(line => {
    const [hash, name] = line.split('  ./');
    return [name, hash];
}));
same(hashes.size, 209, 'receipt manifest');
for (const build of ['Debug', 'Release']) {
    const files = ['analyze.out', 'inspect.out', 'gnu-image.txt', 'llvm-image.txt', 'symbols.txt',
                   'inventory.tsv'].map(f => 'analysis/' + build + '/' + f);
    files.push('build/' + build + '-1/qr.map');
    for (const name of files) {
        const data = member(name);
        verify(data, hashes.get(name), name);
        input[name] = data.toString('utf8');
    }
}

const outputs = {
    ...evidence(input), 'events.tsv': matched(), 'bounds.tsv': bounds(),
    'orders.tsv': orders(), 'costs.tsv': costs(), 'challenges.tsv': challenges(input)
};
const expected = {slots: 32, entries: 16, cells: 4, graphs: 2, storage: 2,
                  events: 152, bounds: 18, orders: 10, costs: 12, challenges: 18};
same(Object.keys(outputs).sort(), Object.keys(expected).map(k => k + '.tsv').sort(), 'output set');
for (const [name, text] of Object.entries(outputs)) {
    check(text === local(name), 'changed projection ' + name);
    const [header, ...rows] = text.trimEnd().split('\n');
    same(rows.length, expected[name.slice(0, -4)], 'row count ' + name);
    const width = header.split('\t').length;
    check(rows.every(r => r.split('\t').length === width), 'column count ' + name);
    console.log(name, rows.length, 'rows OK');
}
remaining();
console.log('41 pinned blobs, 14 receipt members and 10 projections OK');
