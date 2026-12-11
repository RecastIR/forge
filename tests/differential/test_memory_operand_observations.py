"""Independent integer/byte expectations for the exact memory-operand corpus."""
import copy
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parent
CORPUS = ROOT / 'fixtures/arithmetic/memory_vectors.json'


def signed(value, width):
    return value - (1 << width) if value & (1 << (width - 1)) else value


def projections(corpus, form, vector, *, zero_extend=False, reverse=False):
    state = {name: int(value, 16) for name, value in corpus['initial_registers'].items()}
    memory = int(vector['memory'], 16)
    state['rax'] = int(vector['rax'], 16)
    width = 64 if form == 'cmp64mi32' else 32
    mask = (1 << width) - 1
    lhs, rhs = memory & mask, int(vector['rhs'], 16)
    if width == 64 and not zero_extend:
        rhs = signed(rhs, 32) & mask
    if reverse:
        lhs, rhs = rhs, lhs
    if form == 'and32mi':
        result = lhs & rhs
        memory = (memory & ~mask) | result
    elif form == 'or32rm':
        result = (state['rax'] & mask) | lhs
        state['rax'] = result
    else:
        result = (lhs - rhs) & mask
    flags = 4 * int(bin(result & 255).count('1') % 2 == 0)
    flags |= 64 * int(result == 0) | 128 * int(bool(result & (1 << (width - 1))))
    if form.startswith('cmp'):
        flags |= int(lhs < rhs) | ((lhs ^ rhs ^ result) & 16)
        flags |= 2048 * int(bool((lhs ^ rhs) & (lhs ^ result) & (1 << (width - 1))))
    if (result, flags, memory) != (int(vector['result'], 16), vector['flags'], int(vector['memory_after'], 16)):
        raise ValueError('incorrect expected observation: ' + vector['id'])
    state.update({'flags': flags, 'stack-preserved': 1, 'memory64': memory,
                  'before': int(corpus['before'], 16), 'after': int(corpus['after'], 16),
                  'unsigned-less': flags & 1,
                  'signed-less': int(bool(flags & 128) != bool(flags & 2048))})
    return [signed(state[name], 64) for name in corpus['projections']]


class MemoryOperandObservations(unittest.TestCase):
    def test_complete_ordered_projections(self):
        corpus = json.loads(CORPUS.read_bytes())
        counts = {'and32mi': 16, 'cmp32mr': 30, 'cmp32mi': 30, 'cmp64mi32': 30, 'or32rm': 24}
        for form, vectors in corpus['forms'].items():
            with self.subTest(form=form):
                args, values = [], []
                for index, vector in enumerate(vectors):
                    for projection, value in enumerate(projections(corpus, form, vector)):
                        args.extend((str(index), str(projection)))
                        values.append(str(value))
                manifest = json.loads((ROOT / f'manifests/arithmetic_memory_{form}.json').read_bytes())
                self.assertEqual(manifest['args'], args)
                self.assertEqual(manifest['expected'], dict(exit_code=0, stdout='\n'.join(values)+'\n', stderr=''))
                self.assertEqual(len({v['id'] for v in vectors}), counts[form])
                self.assertEqual({v['route'] for v in vectors}, {'stack', 'image'} if form=='and32mi' else {'stack', 'image', 'readonly'})
        self.assertEqual(len(corpus['projections']), 22)

    def test_sign_extension_and_operand_order_controls(self):
        corpus = json.loads(CORPUS.read_bytes())
        vector = corpus['forms']['cmp64mi32'][3]
        self.assertEqual(vector['memory'], 'ffffffffffffffff')
        self.assertEqual(vector['rhs'], 'ffffffff')
        with self.assertRaises(ValueError):
            projections(corpus, 'cmp64mi32', vector, zero_extend=True)
        with self.assertRaises(ValueError):
            projections(corpus, 'cmp32mr', corpus['forms']['cmp32mr'][0], reverse=True)

    def test_changed_result_flags_and_bytes_fail(self):
        corpus = json.loads(CORPUS.read_bytes())
        for form, vectors in corpus['forms'].items():
            for field in ('result', 'flags', 'memory_after'):
                vector = copy.deepcopy(vectors[0])
                vector[field] = vector[field] ^ 1 if field == 'flags' else f'{int(vector[field],16)^1:016x}'
                with self.subTest(form=form, field=field), self.assertRaises(ValueError):
                    projections(corpus, form, vector)

    def test_logical_flags_exclude_auxiliary(self):
        corpus = json.loads(CORPUS.read_bytes())
        for form in ('and32mi', 'or32rm'):
            self.assertTrue(all(v['flags'] & (1 | 16 | 2048) == 0 for v in corpus['forms'][form]))
        vector = corpus['forms']['or32rm'][4]
        self.assertGreater(int(vector['rax'],16), 0xffffffff)
        self.assertEqual(projections(corpus,'or32rm',vector)[0], 0x80000000)


if __name__ == '__main__':
    unittest.main()
