// Read only the fixed A2.1 text records. No PE reader, guest or compiler.
'use strict';

function check(value, why) {
    if (!value) throw new Error(why);
}

function same(actual, expected, why) {
    check(JSON.stringify(actual) === JSON.stringify(expected),
          why + ' got ' + JSON.stringify(actual) + ' expected ' + JSON.stringify(expected));
}

function one(items, why) {
    same(items.length, 1, why);
    return items[0];
}

const hex = x => '0x' + x.toString(16);
const parseHex = x => Number('0x' + x);
const overlap = (a, n, b, m) => a < b + m && b < a + n;
const preferred = 0x140000000;
const bases = [preferred, 0x143210000];
const fields = s => s.trimEnd().split('\n').map(line => line.split('\t'));
const series = a => a.map(hex).join(',');
const va = (base, rva) => {
    check(Number.isSafeInteger(base + rva) && rva >= 0 && rva <= 0xffffffff, 'VA');
    return base + rva;
};

const profiles = [
    {build: 'Release', site: 0x7e96, read: 0x7e96, other: 0x7dd0, table: 0x1c320,
     cell: 0x18170, scalar: 0x1749c, producer: 0x1749c, wrapper: 0x16cc0, thunk: 0x17208},
    {build: 'Debug', site: 0xb838, read: 0xb824, other: 0xb165, table: 0x1c040,
     cell: 0x1c1e0, scalar: 0x3c88, producer: 0x3c81, wrapper: 0x1aa50, thunk: 0x1af98}
];

function inventory(text) {
    return fields(text).slice(1).map(([pc, size, name, op, , effects, asm, edge, targets, seen], i) => ({
        pc: +pc, size: +size, name, op, asm, effects, edge, line: i + 2,
        targets: targets ? targets.split(',').map(Number) : [], candidate: seen === 'true'
    }));
}

function fixedReference(row) {
    const match = row.asm.match(/\[rip ([+-]) (0x[\da-f]+)\].*# (0x[\da-f]+)/);
    if (!match) return undefined;
    const addr = row.pc + row.size + (match[1] === '+' ? 1 : -1) * Number(match[2]);
    same(addr, Number(match[3]) - preferred, 'RIP at ' + hex(row.pc));
    return addr;
}

function image(input, config) {
    const {build} = config;
    const get = f => input['analysis/' + build + '/' + f];
    const pe = JSON.parse(get('inspect.out')).modules[0];
    const functions = JSON.parse(get('analyze.out')).functions;
    const gnu = get('gnu-image.txt');
    const llvm = get('llvm-image.txt');
    const symbols = get('symbols.txt').trimEnd().split('\n');
    const map = input['build/' + build + '-1/qr.map'].split('\n');
    const rows = inventory(get('inventory.tsv'));
    const byPC = new Map(rows.map(r => [r.pc, r]));
    const debug = build === 'Debug';
    same([+pe.image_base_va, byPC.size, rows.length, functions.length],
         [preferred, debug ? 28239 : 24556, debug ? 28239 : 24556, debug ? 321 : 250], build);

    const dirs = [...gnu.matchAll(/^Entry [\da-f] ([\da-f]+) ([\da-f]+) /gm)]
        .map(m => [parseHex(m[1]), parseHex(m[2])]);
    same(dirs.length, 16, 'directory count');
    same(dirs.map((d, i) => d[1] ? i : -1).filter(i => i >= 0), [1, 3, 5, 9, 12], 'directories');
    const tlsIndex = Number(pe.tls.index_va) - preferred;
    const iat = dirs[12];
    const fixups = pe.relocations.flatMap(b => b.entries).filter(e => e.type !== 0)
        .map(e => { same(e.type, 10, 'relocation type'); return +e.rva; });
    same(fixups.length, debug ? 99 : 98, 'DIR64 count');
    same([...gnu.matchAll(/\[([\da-f]+)\] DIR64/g)].map(m => parseHex(m[1])), fixups, 'GNU DIR64');
    same([...llvm.matchAll(/Type: DIR64\s+Address: (0x[\dA-F]+)/g)].map(m => +m[1]),
         fixups, 'LLVM DIR64');

    function section(rva, n, permission) {
        const s = one(pe.sections.filter(s => overlap(+s.rva, s.virtual_size, rva, n)), 'section');
        const off = rva - Number(s.rva);
        check(off >= 0 && off + n <= Math.min(s.raw_size, s.virtual_size), 'file extent');
        same(s.permissions, permission, 'permission');
        const detail = one(llvm.split('  Section {').filter(v => v.includes('Name: ' + s.name + ' (')),
                           'LLVM section').split('\n  }')[0];
        check(!/IMAGE_SCN_MEM_(SHARED|DISCARDABLE|NOT_CACHED)/.test(detail), 'section flags');
        same(['READ', 'WRITE', 'EXECUTE'].map(k => detail.includes('IMAGE_SCN_MEM_' + k)),
             [...permission].map(k => k !== '-'), 'LLVM permissions');
        return s.file_offset + off;
    }

    function unmodified(rva, n) {
        check(!fixups.some(x => overlap(x, 8, rva, n)) && !overlap(tlsIndex, 4, rva, n) &&
              !overlap(...iat, rva, n), 'fixup or loader overlap ' + hex(rva));
    }

    function field(rva, permission) {
        same(rva % 8, 0, 'slot alignment');
        const offset = section(rva, 8, permission);
        same(fixups.filter(x => overlap(x, 8, rva, 8)), [rva], 'exact DIR64');
        check(!dirs.some(([a, n]) => n && overlap(a, n, rva, 8)) &&
              !overlap(tlsIndex, 4, rva, 8) &&
              !functions.some(f => overlap(+f.start_rva, f.size, rva, 8)), 'field overlap');
        return offset;
    }

    function symbol(rva, name) {
        const line = one(symbols.filter(l => l.endsWith(' ' + name) &&
            parseHex(l.split(' ')[0]) === preferred + rva), 'symbol ' + name);
        return line.split(' ')[1];
    }

    function object(name, rva, n, owner = 'mask.c.obj') {
        return one(map.filter(l => l.endsWith(' qr/libqrencode.a(' + owner + ')'))
            .map(l => l.trim().split(/\s+/))
            .filter(([s, addr, size]) => s === name && +addr <= preferred + rva &&
                +addr + Number(size) >= preferred + rva + n), owner + ' ' + name);
    }

    function entry(rva, name) {
        const f = one(functions.filter(f => +f.start_rva === rva), 'recorded entry ' + hex(rva));
        const end = +f.end_rva;
        const unwind = +f.unwind_rva;
        const index = one(f.record_indices, 'record index');
        const record = dirs[3][0] + 12 * index;
        same([f.source, f.status, f.size], ['exception_directory', 'valid', end - rva], 'function');
        const ex = pe.exceptions.functions[index];
        same([+ex.begin_rva, +ex.end_rva, +ex.unwind_info_rva], [rva, end, unwind], 'record');
        same(functions.filter(g => overlap(+g.start_rva, g.size, rva, end - rva)).length,
             1, 'body overlap');
        check(record + 12 <= dirs[3][0] + dirs[3][1], 'record extent');
        check(!dirs.some(([a, n]) => n && overlap(a, n, rva, end - rva)), 'code in directory');
        const line = [record, rva, end, unwind].map(x => (preferred + x).toString(16).padStart(16, '0'));
        check(gnu.includes(line[0] + ':\t' + line.slice(1).join(' ')), 'GNU record');
        const detail = one(llvm.split('  RuntimeFunction {').filter(v =>
            v.includes('StartAddress: ' + name + ' (0x' + (preferred + rva).toString(16).toUpperCase() + ')')),
            'LLVM record ' + name).split('\n  }')[0];
        same([...detail.matchAll(/(?:Start|End|UnwindInfo)Address: .*?\((0x[\dA-F]+)\)/g)]
            .map(m => +m[1] - preferred), [rva, end, unwind], 'LLVM range');
        check(detail.includes('Version: 1') && detail.includes('Flags [ (0x0)'), 'unwind profile');
        const count = Number(detail.match(/UnwindCodeCount: (\d+)/)[1]);
        const length = 4 + 4 * Math.ceil(count / 2);
        for (const [a, n, perm] of [[rva, end - rva, 'r-x'], [record, 12, 'r--'], [unwind, length, 'r--']]) {
            section(a, n, perm);
            unmodified(a, n);
        }
        const body = rows.filter(r => r.pc >= rva && r.pc < end);
        let next = rva;
        for (const row of body) {
            same(row.pc, next, 'contiguous instruction rows');
            next += row.size;
        }
        same(next, end, 'function boundary');
        same(body[0].name, name, 'label at entry');
        check(['t', 'T'].includes(symbol(rva, name)), 'code symbol');
        return {body, end, index, record, unwind, length, detail};
    }

    const descriptors = [...gnu.matchAll(/^ [0-9a-f]{8}\s+(?:[0-9a-f]{8} ){4}([0-9a-f]{8})$/gm)]
        .map(m => parseHex(m[1]));
    const crt = iat[0] + 8 * (pe.imports[0].symbols.length + 1);
    same(descriptors, [iat[0], crt, 0], 'IAT bases');
    same(crt + 8 * (pe.imports[1].symbols.length + 1), iat[0] + iat[1], 'IAT end');

    const references = rows.filter(r => r.asm.includes('[rip')).map(r => [r, fixedReference(r)]);
    check(references.every(([, a]) => a !== undefined), 'unparsed RIP operand');
    const pseudo = debug ? 0x21ba0 : 0x1dc00;
    for (const label of ['__RUNTIME_PSEUDO_RELOC_LIST__', '__RUNTIME_PSEUDO_RELOC_LIST_END__']) {
        same(symbol(pseudo, label), 'R', 'pseudo reloc symbol');
    }
    return {rows, byPC, functions, field, symbol, object, entry, debug, references, pe, iat};
}

module.exports = {profiles, image, check, same, one, hex, preferred, va, bases, series, fields};
