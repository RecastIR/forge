"""Independent mathematical checks for the IMUL32rri fixture's exact projections."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parent
CORPUS = ROOT / 'fixtures/arithmetic/imul_vectors.json'
MANIFEST = ROOT / 'manifests/arithmetic_imul_immediate.json'


def signed(value, width):
    return value - (1 << width) if value & (1 << (width - 1)) else value


def projections(corpus, vector):
    state = {name: int(value, 16) for name, value in corpus['initial_registers'].items()}
    source = int(vector['source_value'], 16)
    immediate = int(vector['immediate'], 16)
    full = signed(source & 0xffffffff, 32) * signed(immediate, 32)
    result = full & 0xffffffff
    overflow = not -(1 << 31) <= full < 1 << 31
    if result != int(vector['result'], 16) or overflow != vector['overflow']:
        raise ValueError(f"incorrect independent expectation: {vector['id']}")
    state[vector['source']] = source
    state[vector['destination']] = result
    state['cf-of'] = 257 * overflow
    state['stack-preserved'] = 1
    return [signed(state[name], 64) for name in corpus['projections']]


class ImulObservations(unittest.TestCase):
    def test_complete_ordered_projections(self):
        corpus = json.loads(CORPUS.read_bytes())
        manifest = json.loads(MANIFEST.read_bytes())
        args, values = [], []
        for index, vector in enumerate(corpus['vectors']):
            for projection, value in enumerate(projections(corpus, vector)):
                args.extend((str(index), str(projection)))
                values.append(str(value))
        self.assertEqual(manifest['args'], args)
        self.assertEqual(manifest['expected'],
                         dict(exit_code=0, stdout='\n'.join(values) + '\n', stderr=''))
        self.assertEqual(len(values), 340)
        self.assertEqual(len({v['id'] for v in corpus['vectors']}), 20)

    def test_high_bits_and_overflow_are_required(self):
        corpus = json.loads(CORPUS.read_bytes())
        for field, replacement in (('result', '00000000'), ('overflow', True)):
            changed = dict(corpus['vectors'][2], **{field: replacement})
            with self.assertRaises(ValueError):
                projections(corpus, changed)
        self.assertEqual(set(corpus['projections']),
                         set(corpus['initial_registers']) | {'cf-of', 'stack-preserved'})


if __name__ == '__main__':
    unittest.main()
