"""Mutation controls exercise the same acceptance boundary used after native execution."""
import copy
import json
import struct
import unittest

import workspace as w


def lifecycle(count):
    entries = [dict(phase=p, status=0) for p in ('create', 'thread_create', 'register')]
    entries += [dict(phase='image', base=0x140000000, address=0x140008040, size=w.SIZE,
                     descriptor='0x1000', rows=1),
                dict(phase='row', start=0x140008000, size=11616, permissions=3, backing='0x2000')]
    for case in range(count):
        for phase in ('enter', 'validate', 'initialize', 'initialized_read', 'leave',
                      'invoke_begin', 'invoke_return', 'enter', 'readback', 'leave'):
            entries.append(dict(phase=phase, status=0))
            if phase == 'enter':
                entries.append(dict(phase='invocation', token=len(entries)))
    entries += [dict(phase=p, status=0) for p in ('detach', 'thread_destroy', 'destroy')]
    return entries


class Workspace(unittest.TestCase):
    def setUp(self):
        self.inputs = w.fixture_inputs()
        self.expected = w.fixture_expected()
        self.rows = copy.deepcopy(self.expected)
        self.events = lifecycle(4)
        self.process = dict(status='confirmed', direct_reaped=True, group_empty=True, returncode=0, errors=[], exit_observed=True, group=123)
        self.identity = dict(workspace_rva=0x8040, revision='a' * 40, pe='b' * 64, corpus='c' * 64,
                             configuration='Debug', variant='baseline', observer='d' * 64, product='e' * 64)

    def accept(self, stream=None, identity=None):
        return w.accept(w.encode(self.rows) if stream is None else stream, self.inputs,
                        '\n'.join(json.dumps(e) for e in self.events), self.process,
                        self.identity if identity is None else identity, self.identity, self.expected)

    def test_full_observation(self):
        self.assertEqual(self.accept(), self.expected)
        self.assertTrue(all(row[1] >> 32 for row in self.expected))
        self.assertEqual(len(w.request(self.inputs)), 8 + 4 * (4 + w.SIZE))

    def test_each_memory_component(self):
        for offset in (0, 4, 6, 8, 39, 40, 200, 11150, 11151, 11182, 11183):
            with self.subTest(offset=offset):
                self.rows = copy.deepcopy(self.expected)
                case, value, before, after = self.rows[0]
                changed = bytearray(after)
                changed[offset] ^= 1
                self.rows[0] = case, value, before, bytes(changed)
                with self.assertRaises(ValueError):
                    self.accept()

    def test_return_independent_of_storage(self):
        for bit in (0, 16, 32, 63):
            self.rows = copy.deepcopy(self.expected)
            case, value, before, after = self.rows[0]
            self.rows[0] = case, value ^ (1 << bit), before, after
            with self.assertRaises(ValueError):
                self.accept()

    def test_record_set(self):
        stream = w.encode(self.rows)
        for damaged in (stream[:-1], b'', stream + stream, w.encode(self.rows[::-1]),
                        w.encode(self.rows[:1] + self.rows[:1] + self.rows[2:])):
            with self.assertRaises(ValueError):
                self.accept(damaged)

    def test_reordered_lifecycle_metadata(self):
        token = next(e for e in self.events if e['phase'] == 'invocation')
        self.events.remove(token)
        self.events.append(token)
        with self.assertRaises(ValueError):
            self.accept()

    def test_duplicate_json_keys(self):
        receipt = '\n'.join(json.dumps(e) for e in self.events).replace('"status": 0', '"status": 3, "status": 0', 1)
        with self.assertRaises(ValueError):
            w.settled(receipt, 4, self.process)

    def test_stale_snapshot(self):
        case, value, before, after = self.rows[1]
        self.rows[1] = case, value, self.rows[0][2], after
        with self.assertRaises(ValueError):
            self.accept()

    def test_identity(self):
        for key in self.identity:
            wrong = dict(self.identity, **{key: 'wrong'})
            with self.assertRaises(ValueError):
                self.accept(identity=wrong)

    def test_cleanup_and_activation(self):
        for phase in ('initialize', 'invoke_return', 'readback', 'leave', 'detach', 'thread_destroy', 'destroy'):
            self.events = lifecycle(4)
            next(e for e in self.events if e['phase'] == phase)['status'] = 5
            with self.assertRaises(ValueError):
                self.accept()
        self.events = lifecycle(4)
        self.process['group_empty'] = False
        with self.assertRaises(ValueError):
            self.accept()

    def test_missing_and_duplicate_activation(self):
        for phase in ('enter', 'leave', 'readback', 'destroy'):
            self.events = lifecycle(4)
            self.events.remove(next(e for e in self.events if e['phase'] == phase))
            with self.assertRaises(ValueError):
                self.accept()
        self.events = lifecycle(4)
        tokens = [e for e in self.events if e['phase'] == 'invocation']
        tokens[1]['token'] = tokens[0]['token']
        with self.assertRaises(ValueError):
            self.accept()

    def test_incomplete_published_extent(self):
        self.events[4]['size'] = 11183
        with self.assertRaises(ValueError):
            self.accept()

    def test_a1_serialization_is_observed(self):
        inputs = w.a1_inputs()
        rows = [(case, 0, data, struct.pack('<II', 0, 0x98765432) + data[8:]) for case, data in inputs]
        wire = w.a1_wire(rows)
        self.assertEqual(len(wire), 111950)
        self.assertEqual(wire[:20], struct.pack('<4sIIII', b'A1V1', 0, 0, 0, 0x98765432))
        # Arbitrary observed checksum is serialized unchanged; this is not zlib evidence.
        for offset in (8, 40, 11150, 11151, 11183):
            changed = list(rows)
            case, value, before, after = changed[0]
            data = bytearray(after)
            data[offset] ^= 1
            changed[0] = case, value, before, bytes(data)
            with self.assertRaises(ValueError):
                w.a1_wire(changed)
        for returned, stored in ((1, 0), (0, 1)):
            changed = list(rows)
            case, _, before, after = changed[0]
            changed[0] = case, returned, before, struct.pack('<I', stored) + after[4:]
            with self.assertRaises(ValueError):
                w.a1_wire(changed)


if __name__ == '__main__':
    unittest.main()
