"""Bounded checked-function workspace input and observation adapter.

Owns no guest memory or processes. The native harness uses the public checked-copy
ABI; native.py and the existing reference lifecycle own execution and retirement.
"""
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import struct

from manifests import unique_keys

SIZE = 11184
ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / 'tests/differential/workloads/zlib-adler32'
CORPUS_SHA256 = '36d3dbc9397752b857d2b61dfca6a391bbaa3ff79c1200fda5ab7727cefc8bf6'
RECORD = re.compile(rb'WSV1 (0|[1-9][0-9]*) ([0-9a-f]{16}) ([0-9a-f]{22368}) ([0-9a-f]{22368})\n')


def fixture_inputs():
    return [(case, bytes((37 * i + 53 * case + 17) & 255 for i in range(SIZE))) for case in range(4)]


def fixture_expected():
    rows = []
    for case, initial in fixture_inputs():
        word = lambda offset, width: int.from_bytes(initial[offset:offset + width], 'little')
        returned = word(40, 8) ^ word(4030, 8) ^ word(8125, 8)
        returned += word(0, 4) + word(4, 4) + sum(initial[i] for i in (8, 39, 40, 11150, 11151, 11182, 11183))
        returned = (returned & ((1 << 64) - 1)) ^ case
        output = struct.pack('<II', 0x13579bdf ^ case, word(40, 4) ^ 0x2468ace0) + initial[8:]
        rows.append((case, returned, initial, output))
    return rows


def encode(rows):
    return ''.join(f'WSV1 {case} {value:016x} {before.hex()} {after.hex()}\n'
                   for case, value, before, after in rows).encode('ascii')


def request(inputs):
    if not 0 < len(inputs) <= 16 or len({case for case, _ in inputs}) != len(inputs):
        raise ValueError('workspace input count or duplicate case')
    if any(type(case) is not int or not 0 <= case <= 0xffffffff or len(data) != SIZE for case, data in inputs):
        raise ValueError('workspace input ID or extent')
    return b'WSI1' + struct.pack('<I', len(inputs)) + b''.join(struct.pack('<I', case) + data for case, data in inputs)


def decode(stream, inputs):
    rows, offset = [], 0
    for case, initial in inputs:
        match = RECORD.match(stream, offset)
        if not match or int(match[1]) != case:
            raise ValueError('missing, truncated, duplicate, reordered or malformed workspace record')
        before, after = (bytes.fromhex(match[i].decode('ascii')) for i in (3, 4))
        if before != initial:
            raise ValueError('initialization snapshot differs from the owned input')
        rows.append((case, int(match[2], 16), before, after))
        offset = match.end()
    if offset != len(stream):
        raise ValueError('unexpected trailing workspace record or bytes')
    return rows


def settled(receipt, count, process):
    if process.get('status') != 'confirmed' or process.get('errors') or not process.get('direct_reaped') or not process.get('group_empty') or process.get('returncode') != 0 or not process.get('exit_observed') or type(process.get('group')) is not int or process['group'] <= 0:
        raise ValueError('native process retirement unconfirmed')
    entries = [json.loads(line, object_pairs_hook=unique_keys) for line in receipt.splitlines()]
    phases = [entry['phase'] for entry in entries]
    cycle = ['enter', 'invocation', 'validate', 'initialize', 'initialized_read', 'leave', 'invoke_begin',
             'invoke_return', 'enter', 'invocation', 'readback', 'leave']
    if phases != ['create', 'thread_create', 'register', 'image'] + ['row'] * sum(e['phase'] == 'row' for e in entries) + cycle * count + ['detach', 'thread_destroy', 'destroy']:
        raise ValueError('incomplete or conflicting workspace lifecycle')
    if any(entry.get('status', 0) != 0 for entry in entries):
        raise ValueError('workspace lifecycle failed')
    tokens = [entry['token'] for entry in entries if entry['phase'] == 'invocation']
    if len(tokens) != 2 * count or any(type(token) is not int or token <= 0 for token in tokens) or len(set(tokens)) != len(tokens):
        raise ValueError('retired or duplicated observer invocation')
    images = [entry for entry in entries if entry['phase'] == 'image']
    if len(images) != 1 or images[0]['size'] != SIZE:
        raise ValueError('missing image occurrence binding')
    image = images[0]
    rows = [entry for entry in entries if entry['phase'] == 'row']
    if len(rows) != image['rows'] or not re.fullmatch(r'0x[0-9a-fA-F]+', image['descriptor']):
        raise ValueError('incomplete image descriptor')
    cursor, end = image['address'], image['address'] + SIZE
    previous_end = 0
    for row in rows:
        if (row['start'] < previous_end or row['size'] <= 0 or
                not re.fullmatch(r'0x[0-9a-fA-F]+', row['backing'])):
            raise ValueError('invalid or overlapping descriptor rows')
        previous_end = row['start'] + row['size']
        if row['start'] <= cursor < row['start'] + row['size']:
            if row['permissions'] & 3 != 3:
                raise ValueError('workspace row lacks read/write access')
            cursor = min(end, row['start'] + row['size'])
    if cursor != end:
        raise ValueError('workspace is not completely published')
    return image


def accept(stream, inputs, receipt, process, identity, expected_identity, expected_rows=None):
    if identity != expected_identity:
        raise ValueError('workspace producer identity differs')
    rows = decode(stream, inputs)
    image = settled(receipt, len(inputs), process)
    if image['address'] != image['base'] + identity['workspace_rva']:
        raise ValueError('workspace guest address binding differs')
    if expected_rows is not None and rows != expected_rows:
        raise ValueError('workspace return or complete memory observation differs')
    return rows


def fixture_rva(inspection):
    module = inspection['modules'][0]
    exports = [entry for entry in module['exports'] if 'workspace_bytes' in entry['names']]
    if len(exports) != 1 or 'forwarder' in exports[0]:
        raise ValueError('workspace requires exactly one local data export')
    return int(exports[0]['rva'], 16)


def prepare(work):
    source = work / 'workspace-input.bin'
    source.write_bytes(request(fixture_inputs()))
    return source.resolve(), (work / 'workspace-lifecycle.jsonl').resolve()


def a1_inputs():
    if hashlib.sha256((CORPUS / 'corpus.json').read_bytes()).hexdigest() != CORPUS_SHA256:
        raise ValueError('frozen A1 corpus identity differs')
    spec = importlib.util.spec_from_file_location('a1_corpus', CORPUS / 'corpus.py')
    corpus = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(corpus)
    inputs = []
    for row in json.loads((CORPUS / 'corpus.json').read_bytes())['cases']:
        data = corpus.case_bytes(row['length'], row['pattern']).ljust(11111, b'\xcc')
        if hashlib.sha256(data).hexdigest() != row['payload_sha256']:
            raise ValueError('frozen payload reconstruction differs')
        inputs.append((row['id'], b'\xff' * 8 + b'\xa5' * 32 + data + b'\x5a' * 32 + b'\xcc'))
    return inputs


def a1_wire(rows):
    inputs = a1_inputs()
    if len(rows) != len(inputs):
        raise ValueError('incomplete A1 observation')
    stream = bytearray()
    for (case, returned, before, after), (wanted, initial) in zip(rows, inputs):
        if case != wanted or before != initial or len(after) != SIZE:
            raise ValueError('A1 input or readback identity differs')
        if after[8:] != initial[8:]:
            raise ValueError('A1 payload, guard or reserved byte changed')
        stored, checksum = struct.unpack_from('<II', after)
        if returned & 0xffffffff or stored:
            raise ValueError('A1 returned or stored driver status rejected')
        stream.extend(struct.pack('<4sIIII', b'A1V1', case, returned & 0xffffffff, stored, checksum))
        stream.extend(after[8:11183])
    return bytes(stream)


CONTROL_PHASES = {'busy_detach', 'busy_enter', 'capacity', 'bad_access', 'diagnostic_unchanged',
                'zero_length', 'initial_bss', 'zero_filled', 'write_capacity', 'crossing_write', 'failed_write_readback', 'unchanged_guest', 'overflow', 'overflow_detail', 'unmapped', 'readonly', 'crossing',
                'first_failure', 'wrong_invocation', 'foreign_thread', 'foreign_claim',
                'foreign_destroy', 'set_last_error', 'get_last_error', 'last_error_preserved', 'detached_enter', 'retired_invocation', 'repeated_leave', 'control_detach',
                'retired_claim', 'repeated_detach', 'thread_destroy', 'destroy'}


def run_controls(native, executable, args, work):
    controls = work / 'workspace-controls'
    controls.mkdir()
    receipt = controls / 'lifecycle.jsonl'
    process = {}
    observed = native.execute(executable, [*args[:2], str(receipt.resolve()), '--controls'], controls,
                              retirement=process)
    events = [json.loads(line, object_pairs_hook=unique_keys) for line in receipt.read_bytes().splitlines()]

    if (not CONTROL_PHASES <= {e['phase'] for e in events} or any(e.get('status', 0) or e.get('actual') != e.get('expected') for e in events)
            or observed.stdout or observed.stderr or not native.confirmed_cleanup(process, 0)):
        raise ValueError('workspace adverse controls incomplete')
    for name, source, rva in (('truncated', Path(args[1]).read_bytes()[:-1], args[0]),
                              ('alignment', Path(args[1]).read_bytes(), str(int(args[0]) + 1))):
        rejected = work / ('workspace-' + name)
        rejected.mkdir()
        source_path = rejected / 'input.bin'
        source_path.write_bytes(source)
        retirement = {}
        result = native.execute(executable, [rva, str(source_path.resolve()),
                                str((rejected / 'lifecycle.jsonl').resolve())], rejected,
                                require_zero=False, retirement=retirement)
        if result.exit_code != 2 or result.stdout or not native.confirmed_cleanup(retirement, 2):
            raise ValueError('invalid initialization or alignment was accepted')
        (rejected / 'retirement.json').write_text(json.dumps(retirement) + '\n')
    trap = work / 'workspace-trap'
    trap.mkdir()
    try:
        native.execute(executable, [*args[:2], str((trap / 'lifecycle.jsonl').resolve()), '--trap'], trap)
    except native.ExecutionFailure as error:
        if (error.outcome != 'signaled' or not native.confirmed_cleanup(error.cleanup, error.status)
                or (trap / 'stdout.bin').read_bytes()):
            raise
        return dict(controls=process, trap=native.failure_facts(error))
    raise ValueError('workspace guard trap did not terminate the process')


def validate_controls(work):
    for name in ('truncated', 'alignment'):
        folder = work / ('workspace-' + name)
        retirement = json.loads((folder / 'retirement.json').read_bytes(), object_pairs_hook=unique_keys)
        if (retirement.get('status') != 'confirmed' or retirement.get('returncode') != 2 or
                not retirement.get('direct_reaped') or not retirement.get('group_empty') or retirement.get('errors') or
                not retirement.get('exit_observed') or type(retirement.get('group')) is not int or retirement['group'] <= 0 or
                (folder / 'stdout.bin').read_bytes()):
            raise ValueError('invalid-input rejection lacks confirmed retirement')
    events = [json.loads(line, object_pairs_hook=unique_keys) for line in (work / 'workspace-controls/lifecycle.jsonl').read_bytes().splitlines()]

    if not CONTROL_PHASES <= {e['phase'] for e in events} or any(e.get('status', 0) or e.get('actual') != e.get('expected') for e in events):
        raise ValueError('workspace control receipt differs')
    trap = [json.loads(line, object_pairs_hook=unique_keys) for line in (work / 'workspace-trap/lifecycle.jsonl').read_bytes().splitlines()]
    if trap[-1] != dict(phase='invoke_begin', status=0) or any(e.get('status', 0) for e in trap):
        raise ValueError('terminal trap lifecycle differs')
    if (work / 'workspace-trap/stdout.bin').read_bytes():
        raise ValueError('terminal trap published a semantic observation')
