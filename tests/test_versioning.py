import unittest
from types import SimpleNamespace
from neon_core.versioning import component_versions


class ComponentVersionTests(unittest.TestCase):
    def test_optional(self):
        self.assertEqual(component_versions(SimpleNamespace()), [])

    def test_public_contract(self):
        product = SimpleNamespace(COMPONENT_VERSIONS=[{
            'name': 'Renderer', 'version': '1.2.3', 'api': 1,
            'schema_version': 2, 'private': 'not public'}])
        self.assertEqual(component_versions(product), [{
            'name': 'Renderer', 'version': '1.2.3', 'api': 1, 'schema_version': 2}])

    def test_reject_invalid_contract(self):
        for entries in ([{'name': 'Core', 'version': '1'}],
                        [{'name': 'X', 'version': '1', 'api': True}],
                        [{'name': 'X', 'version': ''}],
                        [{'name': 'X', 'version': '1'}, {'name': 'x', 'version': '2'}]):
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                component_versions(SimpleNamespace(COMPONENT_VERSIONS=entries))
