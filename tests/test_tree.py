"""The single-file tree: one file, no network, with living people left out."""

from __future__ import annotations

import datetime as dt
import json
import re
import tempfile
import unittest
from pathlib import Path

from common import ROOT, load_json, schema

import tools.tree as tree
from jsonschema import Draft202012Validator

EXAMPLE = ROOT / 'exemplos' / 'familia.json'
COMMITTED = ROOT / 'exemplos' / 'arvore.html'
TODAY = dt.date(2026, 12, 29)
NAMES = ('Manuel Augusto', 'Luciano António Crespo', 'Maria do Carmo da Cruz',
         'João', 'Ana de Jesus')


def test_family(people: list[dict] | None = None,
                     families: list[dict] | None = None) -> dict:
    """Bento Jatobá was born in 1880 and has no death record: by the rules, he has died."""
    bento = {'id': 'P-0001', 'name': 'Bento', 'surname': 'Jatobá', 'sex': 'M',
             'events': [{'type': 'birth', 'gedcom': 'BIRT', 'date': '1880-05-02',
                          'qualifier': 'exact'}]}
    return {'people': [bento] + (people or []), 'families': families or []}


class File(unittest.TestCase):
    def test_writes_one_file_and_only_one(self):
        with tempfile.TemporaryDirectory() as folder:
            destination = Path(folder) / 'arvore.html'
            self.assertEqual(0, tree.main([str(EXAMPLE), '-o', str(destination), '--today', '2026-12-29']))
            self.assertEqual(['arvore.html'], sorted(p.name for p in Path(folder).iterdir()))
            self.assertGreater(destination.stat().st_size, 4000)

    def test_opens_without_loading_anything_external(self):
        text = COMMITTED.read_text(encoding='utf-8')
        self.assertNotIn('src=', text, 'the page must not load anything from outside')
        self.assertNotIn('<link', text)
        self.assertNotIn('@import', text)
        external = re.findall(r'<a ([^>]*)href="(https?://[^"]+)"', text)
        self.assertTrue(external, 'the citations should be openable')
        for attributes, link in external:
            with self.subTest(link=link):
                self.assertIn('class="source-link"', attributes)

    def test_is_small_and_repeatable(self):
        data = load_json(EXAMPLE)
        self.assertEqual(tree.generate(data, TODAY), tree.generate(data, TODAY))
        self.assertLess(COMMITTED.stat().st_size, 300_000, 'the file should fit in an email')

    def test_committed_example_is_up_to_date(self):
        """The committed file must be exactly what the program writes."""
        text = COMMITTED.read_text(encoding='utf-8')
        match = re.search(r'Limite aplicado em (\d{4}-\d{2}-\d{2})', text)
        self.assertIsNotNone(match, 'the footer should date the privacy filter')
        expected = tree.generate(load_json(EXAMPLE), dt.date.fromisoformat(match.group(1)))
        self.assertEqual(expected, text, 'corra tools/tree.py outra vez')


class Views(unittest.TestCase):
    def test_the_five_people_of_the_example(self):
        text = COMMITTED.read_text(encoding='utf-8')
        for name in NAMES:
            with self.subTest(name=name):
                self.assertIn(name, text)

    def test_legend_names_the_three_statuses(self):
        text = COMMITTED.read_text(encoding='utf-8')
        for status_ in ('documentado', 'provável', 'hipótese'):
            with self.subTest(status=status_):
                self.assertIn(f'<b>{status_}</b>', text)

    def test_status_comes_from_the_source_level(self):
        family = tree.model(load_json(EXAMPLE))
        statuses = {person: tree.status(family['people'][person], family['sources'])
                   for person in ('P-0001', 'P-0002', 'P-0004')}
        self.assertEqual({'P-0001': 'hypothesis', 'P-0002': 'hypothesis', 'P-0004': 'documented'},
                         statuses)

    def test_fan_centres_on_the_chosen_person(self):
        data = load_json(EXAMPLE)
        family = tree.model(data)
        slots = tree.ancestors(family, 'P-0004')
        self.assertEqual('P-0004', slots[1])
        self.assertEqual('P-0005', slots[3], 'the mother is slot 3')
        self.assertNotIn(2, slots, 'the father is not named in the entry')

    def test_fan_root_can_change_person(self):
        text = tree.generate(load_json(EXAMPLE), TODAY, root='P-0004')
        self.assertIn('Leque dos ascendentes de João', text)
        self.assertIn('Ana de Jesus — ligação documentado', text)

    def test_timeline_has_a_year_control(self):
        text = COMMITTED.read_text(encoding='utf-8')
        self.assertRegex(text, r'<input type="range" id="year" min="\d{4}" max="\d{4}"')
        self.assertIn('data-birth="1875"', text)

    def test_no_map_because_there_are_no_coordinates(self):
        """There is no map view: the schema does not store coordinates."""
        family_schema = json.dumps(schema('familia.schema.json'), ensure_ascii=False)
        self.assertNotRegex(family_schema, r'"(lat|lon|latitude|longitude|coordenadas)"')
        self.assertNotIn('vista-mapa', COMMITTED.read_text(encoding='utf-8'))


class Privacy(unittest.TestCase):
    def test_living_people_are_left_out(self):
        data = test_family([{'id': 'P-0002', 'name': 'Rita', 'surname': 'Curió',
                                   'sex': 'F', 'events': [
                                       {'type': 'birth', 'gedcom': 'BIRT',
                                        'date': '1990-01-09', 'qualifier': 'exact'}]}])
        text = tree.generate(data, TODAY)
        self.assertIn('Bento', text)
        self.assertNotIn('Rita', text)
        self.assertIn('1 ficha(s) reservada(s)', text)
        with_living = tree.generate(data, TODAY, include_living=True)
        self.assertIn('Rita', with_living)

    def test_parent_of_someone_born_over_the_limit_counts_as_deceased(self):
        data = test_family([{'id': 'P-0002', 'name': 'Rita', 'sex': 'F', 'historical': True, 'events': []}],
                                 [{'id': 'F-0001', 'wife_id': 'P-0002', 'children': ['P-0001']}])
        family = tree.model(data)
        self.assertTrue(tree.deceased(family['people']['P-0002'], family, TODAY))

    def test_footer_states_the_limit_and_the_date(self):
        text = COMMITTED.read_text(encoding='utf-8')
        self.assertIn(f'mais de {tree.LIVING_LIMIT} anos', text)
        self.assertRegex(text, r'Limite aplicado em \d{4}-\d{2}-\d{2}')


class Data(unittest.TestCase):
    def test_example_validates_against_the_schema(self):
        validator = Draft202012Validator(schema('familia.schema.json'))
        errors = sorted(validator.iter_errors(load_json(EXAMPLE)), key=lambda e: list(e.path))
        self.assertEqual([], [f'{list(e.path)}: {e.message}' for e in errors])

    def test_dates_in_the_schema_formats(self):
        self.assertEqual((1875, 1875, '20/03/1875'), tree.read_date('1875-03-20'))
        self.assertEqual((1899, 1899, '26/11/1899'), tree.read_date('26/11/1899'))
        self.assertEqual((1866, 1866, 'cerca de 1866'), tree.read_date('1866', 'approximate'))
        self.assertEqual((1893, 1895, '1893–1895'), tree.read_date('1893-1895'))
        self.assertEqual((None, None, ''), tree.read_date(''))

    def test_reference_to_missing_source_is_an_error(self):
        data = {'people': [{'id': 'P-0001', 'name': 'Bento', 'events': [
            {'type': 'birth', 'gedcom': 'BIRT', 'date': '1880', 'source': '99'}]}],
            'families': []}
        self.assertTrue(any('99' in problem for problem in tree.validate(data)))


if __name__ == '__main__':
    unittest.main()
