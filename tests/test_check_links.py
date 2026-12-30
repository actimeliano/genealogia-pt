"""The link checker tells a failure apart from a block, and the network stays out."""

from __future__ import annotations

import contextlib
import io
import unittest

from common import ROOT, all_sources

import tools.check_links as cl

def classify(status, headers=None, body=''):
    return cl.classify(status, headers, body)[0]


class Classification(unittest.TestCase):
    def test_clean_200_opens(self):
        self.assertEqual(('opens', 'HTTP 200'), cl.classify(200, {}, '<h1>Arquivo</h1>'))

    def test_robot_refusal_is_not_a_failure(self):
        for status in (401, 403, 429):
            with self.subTest(status=status):
                self.assertEqual('blocked to robots', classify(status))
        self.assertEqual('blocked to robots', classify(200, {}, 'Just a moment...'))
        self.assertEqual('blocked to robots',
                         classify(503, {'cf-mitigated': 'challenge'}, ''))
        self.assertEqual('blocked to robots',
                         classify(200, {}, 'introduza o código do captcha'))
        self.assertEqual('blocked to robots',
                         classify(200, {}, 'Verificação de segurança em curso'))

    def test_404_is_a_failure(self):
        for status in (404, 410, 400, 451):
            with self.subTest(status=status):
                self.assertEqual('real error', classify(status))
                self.assertIn(str(status), cl.classify(status, {}, '')[1])

    def test_marker_says_what_decided_it(self):
        _, marker = cl.classify(200, {}, 'Please enable JavaScript and cookies')
        self.assertIn('enable javascript and cookies', marker)
        _, marker = cl.classify(403, {}, '')
        self.assertEqual('HTTP 403', marker)

    def test_empty_200_is_not_a_reading(self):
        self.assertEqual('unknown', classify(200, {}, '<p>A atualizar dados</p>'))
        self.assertEqual('unknown', classify(503, {}, ''))

    def test_without_a_response_the_reason_decides(self):
        self.assertEqual(('real error', 'DNS: the name does not resolve'), cl.classify(None, {}, 'dns'))
        self.assertEqual(('unknown', 'timed out'), cl.classify(None, {}, 'timeout'))
        self.assertEqual('unknown', classify(None, {}, 'tls'))
        self.assertEqual('unknown', classify(None, {}, 'motivo inventado'))


class Proposal(unittest.TestCase):
    def test_a_block_proposes_blocked(self):
        self.assertEqual('blocked', cl.propose('blocked to robots', 'image'))
        self.assertEqual('blocked', cl.propose('real error', 'record'))

    def test_an_address_that_opens_does_not_raise_the_level(self):
        for level in ('catalog', 'record', 'image', 'blocked'):
            with self.subTest(level=level):
                self.assertIsNone(cl.propose('opens', level))

    def test_no_proposal_when_nothing_changes(self):
        self.assertIsNone(cl.propose('blocked to robots', 'blocked'))
        self.assertIsNone(cl.propose('unknown', 'image'))


class NoNetwork(unittest.TestCase):
    def test_plan_makes_no_requests_and_does_not_change_data(self):
        before = [dict(source) for source in cl.collect()]
        self.assertEqual(all_sources(), before)
        self.assertTrue(all(source['url'].startswith('http') for source in before))

        fake = lambda url: (403, {}, '')  # noqa: E731
        lines = cl.check(before, fetch=fake, pause=0)
        self.assertEqual(before, cl.collect(), 'the checker changed the source')
        self.assertEqual(len(before), len(lines))
        self.assertEqual(['blocked to robots'], sorted({line['classification'] for line in lines}))

    def test_no_request_without_the_flag(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(0, cl.main([]))
        self.assertIn('No request was made', output.getvalue())


class Report(unittest.TestCase):
    def test_table_says_what_was_seen_and_what_is_proposed(self):
        sources = cl.collect()
        responses = {sources[0]['url']: (404, {}, ''), sources[1]['url']: (200, {}, '<h1>ok</h1>')}
        lines = cl.check(sources[:2], fetch=lambda url: responses[url], pause=0)
        text = cl.report(lines, '2026-12-29')
        self.assertIn('| source | level | classification | status | marker | proposed level |', text)
        self.assertIn('2026-12-29', text)
        self.assertIn('No `checked` and no `level` were changed', text)
        self.assertIn(f"`{sources[0]['id']}`", text)
        self.assertIn('real error', text)

    def test_fails_only_when_a_level_drops(self):
        lines = [
            {'id': 'a', 'level': 'image', 'proposed': 'blocked'},
            {'id': 'b', 'level': 'catalog', 'proposed': 'blocked'},
            {'id': 'c', 'level': 'blocked', 'proposed': None},
        ]
        self.assertEqual(['a'], [line['id'] for line in cl.dropped(lines)])

    def test_report_is_not_in_the_repository(self):
        ignored = (ROOT / '.gitignore').read_text(encoding='utf-8')
        self.assertIn('reports/', ignored)


if __name__ == '__main__':
    unittest.main()
