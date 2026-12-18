// Modify in-memory observations after the byte pins have been checked.
// Each rejection must come from the intended structural check.
'use strict';

const {image, profiles, check, same, hex, preferred} = require('./records.cjs');
const {trace} = require('./trace.cjs');
const entryRow = require('./entries.cjs');
const {evidence, tsv} = require('./evidence.cjs');

module.exports = function challenges(input) {
    const rows = [];
    for (const p of profiles) {
        const {build, table, site} = p;
        const debug = build === 'Debug';
        const path = 'analysis/' + build + '/';
        const inspect = path + 'inspect.out';
        const inv = path + 'inventory.tsv';
        function reject(name, reason, run) {
            try {
                run();
            } catch (err) {
                check(err.message.startsWith(reason), name + ' unexpected ' + err.message);
                rows.push([build, name, reason]);
                return;
            }
            throw new Error('accepted ' + name);
        }

        // Move an existing DIR64 in all three listings, conserving the count.
        for (const [name, delta] of [['missing', -8], ['partial-overlap', 4]]) {
            const copy = {...input};
            const gnu = path + 'gnu-image.txt', llvm = path + 'llvm-image.txt';
            const old = hex(delta > 0 ? table + 8 : table), moved = hex(table + delta);
            copy[inspect] = input[inspect].replace('"rva": "' + old + '"', '"rva": "' + moved + '"');
            copy[gnu] = input[gnu].replace('[' + old.slice(2) + '] DIR64', '[' + moved.slice(2) + '] DIR64');
            copy[llvm] = input[llvm].replace('Address: 0x' + old.slice(2).toUpperCase() + '\n  }',
                                             'Address: 0x' + moved.slice(2).toUpperCase() + '\n  }');
            reject(name, 'exact DIR64', () => image(copy, p).field(table, debug ? 'rw-' : 'r--'));
        }
        const pe = JSON.parse(input[inspect]);
        pe.modules[0].tls.index_va = hex(preferred + table + 6);
        reject('tls-overlap', 'field overlap', () =>
            image({...input, [inspect]: JSON.stringify(pe)}, p).field(table, debug ? 'rw-' : 'r--'));

        const x = image(input, p);
        const target = x.byPC.get(site).targets[0];
        reject('interior', 'recorded entry', () => x.entry(target + 1, 'Mask_mask0'));
        const old = x.byPC.get(site).targets.map(hex);
        const changed = [...old];
        [changed[0], changed[1]] = [changed[1], changed[0]];
        reject('ledger-swap', 'secondary site ledger', () => evidence({
            ...input, 'sites.tsv': input['sites.tsv'].replace(old.join(','), changed.join(','))
        }));

        const prior = debug ? 'mov ecx, eax' : 'mov ecx, ebp';
        const replaced = input[inv].replace('\t' + prior + '\t\t\ttrue\n' + hex(site) + '\t',
                                            '\tmov cx, ax\t\t\ttrue\n' + hex(site) + '\t');
        reject('narrow-argument', 'instruction', () => trace(image({...input, [inv]: replaced}, p), p));
        const ret = debug ? 0xab24 : 0x75a6;
        const original = x.byPC.get(ret).asm;
        x.byPC.get(ret).asm = 'mov al, cl';
        reject('partial-result', debug ? 'result producer' : 'EAX result', () => entryRow(x, p, 0, target));
        x.byPC.get(ret).asm = original;

        const latch = x.byPC.get(debug ? 0xab22 : 0x75a4);
        const back = latch.targets;
        latch.targets = [...back, debug ? 0xab27 : 0x75a9];
        reject('skip-result', 'branch past result', () => entryRow(x, p, 0, target));
        latch.targets = back;

        // Add a late edge to an already reachable row. Reachability alone
        // stays unchanged, but this predecessor bypasses the index proof.
        const branch = x.byPC.get(debug ? 0x3beb : 0x17478);
        const edges = branch.targets;
        const duplicate = edges.findIndex((a, i) => edges.indexOf(a) !== i);
        check(duplicate >= 0, 'expected repeated destination');
        branch.targets = [...edges];
        branch.targets[duplicate] = p.read;
        reject('late-predecessor', 'incoming edges', () => trace(x, p));
        branch.targets = edges;
        same(trace(x, p)[0], build, 'restored trace');
    }
    return tsv('build mutation rejection', rows);
};
