'use strict';

const {loadRecords, local, remaining, sha} = require('./archive.cjs');
const {image, profiles, same, check, hex} = require('../a2-rec6/records.cjs');
const {graph, imports, prefixes} = require('./graph.cjs');
const {listing, limits} = require('./listing.cjs');
const {bounds} = require('./bounds.cjs');
const {matrix} = require('./settle.cjs');
const challenges = require('./challenges.cjs');

const input = loadRecords();
const p = profiles.find(v => v.build === 'Release');
const x = image(input, p);
const thunks = imports(x, input.signature);
limits(x, input);
const facts = listing(x, p, input, thunks);
const survey = graph(x, p, thunks);
const range = bounds(x, input, facts.known.get(0x79f0));
const {cases, rows} = matrix(x, facts, survey.unresolved);
const totals = rows.slice(1).reduce((a, row) => a.map((n, j) => n + row[12 + j]), [0, 0, 0]);
same([range.neighbors, range.ceiling], [15931, 2676166], 'domain');
same(totals, [1236, 980, 256], 'issued, retired, retained');
same([...cases.values()].map(t => t.settled.verdict),
     ['open', 'conditional', 'conditional', 'refuse', 'refuse', 'refuse', 'refuse'], 'judgments');
const probes = challenges(x, p, input, thunks, facts, cases);
const outputs = {
    'prefixes.tsv': prefixes(x),
    'slots.tsv': facts.slots, 'frames.tsv': facts.records, 'graph.tsv': survey.result,
    'widths.tsv': range.rows, 'trials.tsv': rows, 'challenges.tsv': probes,
    'route.txt': survey.filtered.map(pc => [hex(pc), x.byPC.get(pc).asm])
};
for (const [name, data] of Object.entries(outputs)) {
    const text = data.map(row => row.join('\t') + '\n').join('');
    check(local(name) === text, 'output mismatch ' + name);
    console.log(name, data.length, sha(text));
}
remaining();
console.log('records open / no guest edge / 28 trials / 15 challenges');
