import unittest
from omega_operation_registry import build_registry, MAX_CREDITS
from omega_operations import OPERATIONS, SIGNATURES, CREDITS
from omega_resources import CREDITS as RESOURCE_CREDITS
from omega_catalog import catalog


def scientific(value, *, scale=1):
    raise AssertionError('registry must not execute functions')


class RegistryTests(unittest.TestCase):
    def test_declaration_and_binding(self):
        ops, signatures, credits = build_registry([('sample', 'CORE', scientific, 2)])
        self.assertEqual(ops['sample'], ('CORE', scientific))
        self.assertEqual(credits['sample'], 2)
        self.assertEqual(signatures['sample'].bind(value=2, scale=3).arguments,
                         {'value': 2, 'scale': 3})
        for mapping in (ops, signatures, credits):
            with self.assertRaises(TypeError):
                mapping['sample'] = None

    def test_duplicate_rejected(self):
        entry = ('sample', 'CORE', scientific, 1)
        with self.assertRaises(ValueError):
            build_registry([entry, entry])

    def test_invalid_metadata(self):
        for entry in (('Invalid', 'CORE', scientific, 1),
                      ('sample', 'core', scientific, 1),
                      ('sample', 'CORE', scientific, True),
                      ('sample', 'CORE', scientific, 0),
                      ('sample', 'CORE', scientific, MAX_CREDITS + 1),
                      ('sample', 'CORE', 'external.module', 1)):
            with self.subTest(entry=entry), self.assertRaises(ValueError):
                build_registry([entry])
        with self.assertRaises(ValueError):
            build_registry([])

    def test_non_explicit_signatures(self):
        def positional(value, /):
            return {}
        def variadic(*args):
            return {}
        def keywords(**kwargs):
            return {}
        async def asynchronous(value):
            return {}
        def generator(value):
            yield value
        async def async_generator(value):
            yield value
        for fn in (positional, variadic, keywords, asynchronous, generator, async_generator):
            with self.subTest(fn=fn.__name__), self.assertRaises(ValueError):
                build_registry([('sample', 'CORE', fn, 1)])

    def test_builtin_registry_contract(self):
        self.assertIs(CREDITS, RESOURCE_CREDITS)
        self.assertEqual(set(OPERATIONS), set(SIGNATURES))
        self.assertEqual(set(OPERATIONS), set(CREDITS))
        self.assertEqual(catalog()['operation_count'], len(OPERATIONS))
        self.assertEqual(CREDITS['ridge_select'], 32)
        self.assertEqual(CREDITS['describe'], 1)
