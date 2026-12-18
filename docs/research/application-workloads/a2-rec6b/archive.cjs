// From the repository root, in one offline workspace. Read only named text
// members to memory. No paths are extracted and no dependencies are installed.
'use strict';

const {execFileSync} = require('node:child_process');
const {createHash} = require('node:crypto');
const {readFileSync} = require('node:fs');

const start = Date.now();
function remaining() {
    const ms = 28000 - (Date.now() - start);
    if (ms <= 0) throw new Error('observer limit');
    return ms;
}
const local = name => readFileSync(__dirname + '/' + name, 'utf8');
const sha = data => createHash('sha256').update(data).digest('hex');
const pins = JSON.parse(local('pins.json'));
if (sha(local('../a2-rec6/records.cjs')) !== pins.records) throw new Error('records.cjs pin');
const {same, check} = require('../a2-rec6/records.cjs');

function read(command, args, input) {
    return execFileSync(command, args, {
        input, timeout: remaining(), maxBuffer: 4 * 1024 * 1024,
        env: {PATH: process.env.PATH, LC_ALL: 'C', GIT_NO_LAZY_FETCH: '1', GIT_ALLOW_PROTOCOL: ''}
    });
}

function loadRecords() {
    same(pins.commit, '1e8854cc04bb43bbf8135111134e9787d9ce0c73', 'base');
    function blob(path, hash) {
        const bytes = read('git', ['--no-replace-objects', 'cat-file', 'blob', pins.commit + ':' + path]);
        same(sha(bytes), hash, 'blob ' + path);
        return bytes;
    }
    const input = {};
    for (const [id, [path, hash]] of Object.entries(pins.source))
        input[id] = blob(path, hash).toString('utf8');
    check(input.outer.includes(pins.sha256 + '  receipts.tar.xz\n'), 'outer manifest');
    const archive = blob(pins.archive, pins.sha256);
    const member = name => read('tar', ['-xJOf', '-', '--', './' + name], archive);
    const manifest = new Map(member('SHA256SUMS').toString('utf8').trimEnd().split('\n')
        .map(line => line.split('  ./').reverse()));
    same(manifest.size, 209, 'manifest');
    for (const name of pins.members) {
        const bytes = member(name);
        same(sha(bytes), manifest.get(name), 'member ' + name);
        input[name] = bytes.toString('utf8');
    }
    const digest = JSON.parse(input.images).Release;
    same(digest.bytes, 483138, 'image size in pin');
    for (const i of [1, 2])
        same(input['build/Release-' + i + '/pe.sha256'], digest.sha256 + '  bin/qrencode.exe\n',
             'frozen PE digest in receipt');
    check(input['analysis/Release/status.txt'].startsWith('bin/qrencode.exe: OK\n'), 'receipt status');
    for (const name of ['qrspec.c', 'qrspec.h', 'mask.c', 'qrencode.c']) {
        const id = name.replace('.h', '_h').replace('.c', '');
        const hash = sha(input[id]);
        const src = '/workload/upstream/' + name;
        check(input.upstream.split('\n').some(s => s.startsWith(name + '\t') && s.endsWith('\t' + hash))
              && input['build/Release-1/inputs.sha256'].includes(hash + '  ' + src + '\n'),
              'build input ' + name);
        if (name.endsWith('.c'))
            check(input['build/Release-1/compile.txt'].split('\n').some(s =>
                s.includes(' -O2 -DNDEBUG ') && s.includes(' -c ' + src + '"')), 'compile receipt');
    }
    return input;
}

module.exports = {loadRecords, local, sha, remaining};
