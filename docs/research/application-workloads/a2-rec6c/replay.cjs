'use strict';

const {loadRecords, local, remaining, sha} = require('./archive.cjs');
const {image, profiles, same, check} = require('../a2-rec6/records.cjs');
const {graph, tsv} = require('./graph.cjs');
const {entries} = require('./entries.cjs');
const {audit} = require('./audit.cjs');
const {anchors} = require('./facts.cjs');
const {loads} = require('./loads.cjs');
const {conversion} = require('./version.cjs');
const {bounds} = require('./bounds.cjs');
const {matrix} = require('./settle.cjs');
const {challenges} = require('./challenges.cjs');
const {dominators, capacity} = require('./crosscheck.cjs');

const input = loadRecords();
const x = image(input, profiles.find(p => p.build === 'Release'));
const prefix = graph(x, 0x3160, 0x35cd);
anchors(x, prefix);
const scan = audit(x, prefix, input);
const arrivals = entries(x, prefix, false);
same(entries(x, prefix, true), arrivals, 'incoming provenance order');
const slots = loads(x, prefix);
const stream = conversion(x, false);
same(conversion(x, true), stream, 'version order');
const domain = bounds(input);
const mandatory = dominators(x, prefix, scan.frees);
capacity(domain.table);
const support = {positive: stream.positive, pairs: domain.counts.pairs};
same(support, {positive: true, pairs: 160}, 'conditional source range');

const result = matrix(x, prefix, arrivals.cases, support);
const probes = challenges(x, prefix, arrivals.cases, support);
const totals = result.totals;
const visits = totals.first + totals.second + totals.third + totals.repair_visits;
same([visits, totals.cold_visits, totals.stale, probes.count], [35412, 458808, 0, 25], 'work');
const work = tsv([
    ['scope','measure','value'],
    ['prefix','retained_rows',prefix.nodes.length],
    ['prefix','join_addresses',prefix.joins.length],
    ['prefix','mandatory_rows',mandatory],
    ['entry','pointer_slice_visits_per_order',arrivals.cases.reduce((n, item) => n + item.visits, 0)],
    ['inventory','helper_ranges',scan.functions],
    ['inventory','helper_rows',scan.rows],
    ['constructor','nonnull_slice_rows',scan.constructorRows],
    ['RS','nonempty_success_slice_rows',scan.nonemptyRows],
    ['stack','backward_byte_visits',slots.visits],
    ['stream','success_rows_before_assumptions',stream.allRows],
    ['stream','QR_success_rows',stream.rows],
    ['stream','QR_joins',stream.joins],
    ['stream','positivity_visits_per_order',stream.visits],
    ...Object.entries(domain.counts).map(([k, v]) => ['source',k,v]),
    ...Object.entries(totals).map(([k, v]) => ['matrix',k,v]),
    ['matrix','incremental_visits',visits],
    ['challenges','cases',probes.count]
]);

const outputs = {
    'entries.tsv': arrivals.table, 'helpers.tsv': scan.helpers, 'services.tsv': scan.services,
    'loads.tsv': slots.table, 'frees.tsv': scan.frees, 'bounds.tsv': domain.table,
    'trials.tsv': result.trials, 'joins.tsv': result.joins, 'challenges.tsv': probes.table,
    'work.tsv': work
};
for (const [name, text] of Object.entries(outputs)) {
    check(local(name) === text, 'output mismatch ' + name);
    console.log(name, text.trimEnd().split('\n').length - 1, sha(text));
}
remaining();
console.log('six entries open / 12 baselines / 36 withdrawals / zero stale uses');
