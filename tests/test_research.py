"""Regression cases for the research workflow, all examples local."""
import datetime as dt
import json
import sys
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from common import ROOT, load_json
from test_mcp import converse
from tools import build, gedcom, tree, check_links
from tools.plan import plan

TODAY = dt.date(2026, 12, 30)


def example():
    return load_json(ROOT / 'exemplos' / 'familia.json')


class Integrity(unittest.TestCase):
    def bad(self, data, message):
        for module in (tree, gedcom):
            with self.subTest(module=module.__name__):
                self.assertIn(message, ' '.join(module.validate(data)))

    def test_conflicting_pointers(self):
        data = example()
        data['sources'] += [{'id': 'A-1'}, {'id': 'A1'}]
        self.bad(data, 'pointer')

    def test_duplicate_family(self):
        d = example()
        d['families'][1]['id'] = 'F-0001'
        self.bad(d, 'duplicate family')

    def test_cycle(self):
        d = example()
        d['families'].append({'id': 'F-0003', 'husband_id': 'P-0001', 'children': ['P-0002']})
        self.bad(d, 'cycle')

    def test_pedigree_collapse_is_valid(self):
        d = example()
        d['families'].append({'id': 'F-0003', 'wife_id': 'P-0005',
                              'children': ['P-0002', 'P-0003']})
        self.assertEqual([], tree.validate(d))

    def test_marriage_checks(self):
        d = example()
        d['families'][0]['marriage'] = {'date': '1900-02-29', 'source': 'absent'}
        self.bad(d, 'invalid day')
        self.bad(d, 'absent')

    def test_bad_event_or_date(self):
        d = example()
        d['people'][0]['events'][0].update(gedcom='DEAT', date='1901-1900')
        self.bad(d, 'must agree')
        self.bad(d, 'reversed')

    def test_invalid_claim(self):
        d = example()
        d['families'][0]['parentage'][0]['parent'] = 'P-0005'
        self.bad(d, 'outside this family')

    def test_shape_errors(self):
        self.bad([], 'expected a family object')
        for invalid in ({'people': [None]}, {'people': [{'id': []}]},
                        {'families': None}, {'sources': ['A']}):
            self.bad(invalid, 'no people')

    def test_preserve_marriage_location_and_qualifier(self):
        d = example()
        d['families'][0]['marriage'] = {'date': '1874', 'qualifier': 'before',
                                         'source': '1', 'page': 'teste'}
        self.assertIn('1 MARR\r\n2 DATE BEF 1874\r\n2 SOUR @S1@\r\n3 PAGE teste', gedcom.generate(d))

    def test_explicit_marriage_survives_strict_export(self):
        d = example()
        d['families'][0]['marriage'] = dict(source='1', page='teste')
        text = gedcom.generate(d, confirmed_only=True)
        self.assertIn('0 @F0001@ FAM', text)
        self.assertNotIn('1 CHIL @P0001@', text)

    def test_hardlinked_output_cannot_replace_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / 'family.json'
            out = Path(tmp) / 'output'
            src.write_text(json.dumps(example()), encoding='utf-8')
            out.hardlink_to(src)
            for module, option in ((tree, '-o'), (gedcom, '--out')):
                with self.assertRaises(SystemExit) as exc:
                    module.main([str(src), option, str(out)])
                self.assertEqual(2, exc.exception.code)
                self.assertEqual(example(), load_json(src))

    def test_strict_export(self):
        d = example()
        text = gedcom.generate(d, confirmed_only=True)
        self.assertNotIn('1 CHIL @P0001@', text)
        self.assertNotIn('@F0001@', text)
        self.assertIn('1 CHIL @P0004@', text)
        self.assertEqual(example(), d)


class Research(unittest.TestCase):
    def setUp(self):
        self.data = example()
        self.citations = self.data['families'][0]['parentage'][0]['citations']

    def status(self, parent='P-0002'):
        return tree.link_status(tree.model(self.data), 'P-0001', parent)

    def test_image_of_death_is_not_proof_of_parentage(self):
        self.data['people'][0]['events'].append(dict(type='death', gedcom='DEAT', source='2'))
        self.assertEqual('hypothesis', self.status())
        self.assertEqual('hypothesis', self.status('P-0003'))

    def test_two_copies_of_one_origin(self):
        self.citations.append(dict(self.citations[0], source='2'))
        self.assertEqual('hypothesis', self.status())
        self.citations[-1]['origin'] = 'outro documento'
        self.assertEqual('probable', self.status())

    def test_same_document_despite_case_and_whitespace(self):
        copy = dict(self.citations[0], origin='  ' + self.citations[0]['origin'].lower())
        self.citations.append(copy)
        self.assertEqual('hypothesis', self.status())

    def test_co_parents_are_not_automatically_spouses(self):
        self.assertNotIn('Cônjuge', tree.generate(self.data, TODAY))
        self.data['families'][0]['marriage'] = dict(date='1874')
        self.assertIn('Cônjuge', tree.generate(self.data, TODAY))

    def test_conflict_overrides_direct(self):
        self.citations[0].update(source='2', kind='direct')
        self.assertEqual('documented', self.status())
        self.assertEqual('hypothesis', self.status('P-0003'))
        self.citations.append(dict(self.citations[0], kind='against'))
        self.assertEqual('conflict', self.status())
        self.assertEqual('conflict', plan(self.data, ['P-0001'])[0]['status'])

    def test_relabelled_copy_at_same_location(self):
        first = self.citations[0]
        self.citations.append(dict(first, origin='B', page='  ' + first['page'].upper()))
        self.assertEqual('hypothesis', self.status())
        self.assertIn('conflicting origins', ' '.join(tree.validate(self.data)))

    def test_cli_with_two_roots(self):
        result = subprocess.run([sys.executable, 'tools/plan.py', 'exemplos/familia.json',
                                 '--root', 'P-0001', '--root', 'P-0004', '--json'],
                                cwd=ROOT, capture_output=True, check=True, timeout=15)
        tasks = json.loads(result.stdout)
        self.assertEqual(5, len(tasks))
        self.assertEqual({'P-0001', 'P-0004', 'P-0005'}, {t['child'] for t in tasks})

    def test_stops_at_first_gap(self):
        tasks = plan(self.data, ['P-0001'])
        self.assertEqual(2, len(tasks))
        self.assertEqual({'P-0001'}, {t['child'] for t in tasks})

    def test_common_gaps_appear_once(self):
        d = self.data
        d['people'].append({'id': 'P-0006', 'name': 'Teste'})
        family = d['families'][1]
        family['children'].append('P-0006')
        family['parentage'].append(dict(family['parentage'][0], child='P-0006'))
        tasks = plan(d, ['P-0004', 'P-0006'])
        self.assertEqual(4, len(tasks))
        self.assertEqual({'P-0004': 2, 'P-0006': 2}, tasks[-1]['roots'])
        self.assertEqual(1, len(plan(d, ['P-0004'], depth=1)))

    def test_unknown_root(self):
        with self.assertRaises(ValueError):
            plan(self.data, ['P-9999'])


class Privacy(unittest.TestCase):
    def test_no_open_ended_birth(self):
        for value, qualifier in [('1916', 'exact'), ('1800', 'after'), ('1850', 'approximate'),
                                 ('1900-1980', 'range'), ('1916-12-30', 'exact')]:
            p = {'events': [dict(type='birth', date=value, qualifier=qualifier)]}
            self.assertFalse(tree.born_before_limit(p, TODAY))
        self.assertTrue(tree.born_before_limit(
            {'events': [dict(type='birth', date='1916-12-29')]}, TODAY))

    def test_unreliable_death(self):
        for value in ('?', '2027', '2026-12-31', '30/02/1900'):
            p = {'id': 'P-0001', 'events': [dict(type='death', date=value, source='2')]}
            self.assertFalse(tree.deceased(p, tree.model(example()), TODAY))

    def test_impossible_birth_and_death_in_same_year(self):
        d = tree.model(example())
        for date, qualifier in [('2026-08-01', 'exact'), ('2026', 'after'), ('2026-01-03', 'after')]:
            p = {'id': 'P-0001', 'events': [
                dict(type='birth', date=date, qualifier=qualifier),
                dict(type='death', date='2026-01-03', source='2')]}
            self.assertFalse(tree.deceased(p, d, TODAY))

    def test_manual_hide_and_free_text(self):
        d = example()
        d['title'] = 'ZZPRIVATE'
        d['people'][1].update(name='ZZPRIVATE', private=True)
        d['sources'][0].update(title='ZZPRIVATE', public=False)
        d['people'][0]['events'][0].update(place='ZZPRIVATE', page='ZZPRIVATE')
        d['families'][0]['parentage'][1]['citations'][0]['transcription'] = '<ZZPRIVATE>'
        self.assertNotIn('ZZPRIVATE', tree.generate(d, TODAY))
        self.assertIn('&lt;ZZPRIVATE&gt;', tree.generate(d, TODAY, include_living=True))

    def test_recent_parent_and_unverified_ancestry(self):
        d = example()
        d['people'][1]['events'] = [dict(type='birth', gedcom='BIRT', date='1999')]
        del d['people'][2]['historical']
        ids, _ = tree.visible(tree.model(d), TODAY)
        self.assertNotIn('P-0002', ids)
        self.assertNotIn('P-0003', ids)

    def test_death_requires_explicit_source_level(self):
        person = {'id': 'P-0001', 'events': [dict(type='death', date='2020', source='2')]}
        d = example()
        self.assertTrue(tree.deceased(person, tree.model(d), TODAY))
        del d['sources'][1]['level']
        self.assertFalse(tree.deceased(person, tree.model(d), TODAY))

    def test_time_axis(self):
        html = tree.generate(example(), TODAY)
        self.assertIn('max="1902"', html)
        self.assertIn('bar--documented"><span style="left:', html)

    def test_build_ignores_private_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            dst = Path(tmp) / 'docs'
            extra = ROOT / 'exemplos' / 'inventado.ged'
            original = Path.glob

            def with_extra(path, pattern):
                yield from original(path, pattern)
                if path == extra.parent and pattern == '*.ged':
                    yield extra

            with patch.object(Path, 'glob', with_extra):
                build.build(dst)
            self.assertFalse((dst / 'exemplos' / extra.name).exists())


class Catalogue(unittest.TestCase):
    @unittest.skipUnless(shutil.which('node'), 'Node.js is optional for local checks')
    def test_catalogue_and_timeline_javascript(self):
        subprocess.run(['node', 'tests/site.test.js'], cwd=ROOT, check=True, timeout=20)

    def test_mcp_recovers(self):
        ping = {'jsonrpc': '2.0', 'method': 'ping'}
        call = dict(ping, id=1, method='tools/call')
        answers = converse([[], ping, dict(call, params=[]),
                            dict(call, params={'name': 'list_cases', 'arguments': {'extra': 'a'}}),
                            dict(ping, id=3)])
        self.assertEqual([-32600, -32602, -32602], [a['error']['code'] for a in answers[:-1]])
        self.assertEqual({}, answers[-1]['result'])

    def test_unaccented_mcp(self):
        results = converse([{'jsonrpc': '2.0', 'method': 'tools/call', 'id': i,
                             'params': {'name': 'search_sources', 'arguments': {'term': term}}}
                            for i, term in enumerate(('acores', 'PT/ADVIS/PRQ/PVIS05/001/0006'))])
        for answer in results:
            self.assertIn('results for', answer['result']['content'][0]['text'])

    def test_secondary_not_primary(self):
        source = {'id': 'a', 'url': 'a', 'level': 'image', 'links': ['a', 'b', 'b']}
        urls = check_links.addresses([source])
        self.assertEqual(2, len(urls))
        result = check_links.check(urls, lambda u: (404, {}, '') if u == 'b'
                                   else (None, {}, 'timeout'), pause=0)
        self.assertEqual([], check_links.dropped(result))
        self.assertIn('Addresses to review', check_links.report(result, '2026-12-30'))
