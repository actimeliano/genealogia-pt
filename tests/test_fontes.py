"""Tests of the verified source directory."""

from __future__ import annotations

import datetime as dt
import unittest

from common import ROOT, all_sources, schema, load_json
from jsonschema import Draft202012Validator

TODAY = dt.datetime.now(dt.timezone.utc).date()
LEVELS = {'image', 'record', 'catalog', 'information', 'blocked'}


class SourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.sources = all_sources()
        cls.validator = Draft202012Validator(schema('fonte.schema.json'))

    def test_sources_exist(self):
        self.assertGreaterEqual(len(self.sources), 40, 'the directory should have at least 40 sources')

    def test_all_validate_against_the_schema(self):
        for entry in self.sources:
            with self.subTest(source=entry.get('id')):
                errors = sorted(self.validator.iter_errors(entry), key=lambda e: list(e.path))
                self.assertEqual(
                    [], [f'{list(e.path)}: {e.message}' for e in errors],
                    f'{entry.get("id")} does not validate'
                )

    def test_identifiers_are_unique(self):
        ids = [f['id'] for f in self.sources]
        duplicates = {i for i in ids if ids.count(i) > 1}
        self.assertEqual(set(), duplicates)

    def test_check_dates_are_plausible(self):
        for entry in self.sources:
            with self.subTest(source=entry['id']):
                date = dt.date.fromisoformat(entry['checked'])
                self.assertLessEqual(date, TODAY, 'check date in the future')
                self.assertGreaterEqual(date, dt.date(2020, 1, 1), 'old check date')

    def test_level_agrees_with_the_schema(self):
        for entry in self.sources:
            with self.subTest(source=entry['id']):
                self.assertIn(entry['level'], LEVELS)

    def test_blocked_source_explains_the_error(self):
        """A blocked entry must say what failed, not just that it failed."""
        for entry in self.sources:
            if entry['level'] != 'blocked':
                continue
            with self.subTest(source=entry['id']):
                text = (entry['access'] + ' ' + entry['evidence']).lower()
                hints = ['erro', 'falh', 'não resolv', 'não respondeu', 'tempo', '403', 'desafio',
                            'verificação', 'manutenção', 'certificad', 'não abriu', 'não foi possível',
                            'timeout', 'dns']
                self.assertTrue(
                    any(i in text for i in hints),
                    f'{entry["id"]}: blocked entry without a description of the error'
                )

    def test_links_are_absolute(self):
        for entry in self.sources:
            with self.subTest(source=entry['id']):
                self.assertTrue(entry['url'].startswith('http'), 'url must be absolute')
                for link in entry.get('links', []):
                    self.assertTrue(link.startswith('http'), f'relative link in {entry["id"]}')

    def test_every_region_has_at_least_one_source(self):
        regions = {f['region'] for f in self.sources}
        for expected in ['Portugal', 'Madeira', 'Açores', 'Lisboa', 'Porto']:
            with self.subTest(region=expected):
                self.assertIn(expected, regions)

    def test_sources_exist_at_every_main_level(self):
        levels = {f['level'] for f in self.sources}
        for expected in ['image', 'catalog', 'blocked']:
            with self.subTest(level=expected):
                self.assertIn(expected, levels)

    def test_source_json_files_are_lists(self):
        for file in sorted((ROOT / 'fontes').glob('*.json')):
            with self.subTest(file=file.name):
                self.assertIsInstance(load_json(file), list)


if __name__ == '__main__':
    unittest.main()
