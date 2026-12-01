"""Offline checks of the real fixture's use-case boundaries and farmer plans."""
import csv
import json
from collections import Counter
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent


class JudgePlanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (HERE / 'text.csv').open() as source:
            cls.rows = list(csv.DictReader(source))
        cls.groups = json.loads((HERE / 'groups.json').read_text())
        cls.specs = json.loads((HERE / 'sim_specs.json').read_text())

    def test_complete_partition_and_stable_neutral_ids(self):
        self.assertEqual(len(self.rows), 569)
        self.assertEqual(len({r['session_id'] for r in self.rows}), 213)
        self.assertEqual(len(self.groups), 308)
        self.assertEqual(set(self.groups), {r['judge_group'] for r in self.rows})
        for gid, group in self.groups.items():
            rows = [r for r in self.rows if r['judge_group'] == gid]
            self.assertEqual({r['session_id'] for r in rows}, {group['session_id']})
            self.assertEqual(group['question_ids'], [r['question_id'] for r in rows])
            self.assertEqual(gid, 'jg-' + rows[0]['question_id'])

    def test_each_group_has_a_message_the_runner_will_send(self):
        counts = Counter(r['session_id'] for r in self.rows)
        for gid, group in self.groups.items():
            sid = group['session_id']
            if counts[sid] > 1:
                self.assertTrue(set(group['question_ids']) & set(self.specs[sid]['user_messages']), gid)

    def test_topic_return_and_prerequisites_stay_together(self):
        self.assertEqual(self.groups['jg-3013-3']['question_ids'], ['3013-3', '3013-5', '3013-9'])
        self.assertEqual(self.groups['jg-901-8']['question_ids'], ['901-8', '901-9'])
        self.assertEqual(self.groups['jg-1001-4']['tools'], ['forward_geocode', 'weather_forecast'])
        self.assertNotIn('weather_forecast', self.groups['jg-1001-1']['tools'])
        self.assertEqual(self.groups['jg-1009-1']['tools'], [])

    def test_mandi_reference_has_no_old_fixture_prices(self):
        for gid in ('jg-3013-3', 'jg-3014-1', 'jg-3015-1', 'jg-3020-1'):
            note = self.groups[gid]['expected_behavior']
            for stale in ('28.57', '5,800', '31 Oct', '4 Nov 2026'):
                self.assertNotIn(stale, note)

    def test_new_ffs_cases_have_translations_and_ordered_challenges(self):
        import re
        new = [r for r in self.rows if r['session_id'] in {str(n) for n in range(4007, 4012)}]
        self.assertEqual(len(new), 42)
        for row in new:
            for key, value in row.items():
                if key.startswith('question_') and key != 'question_id':
                    self.assertTrue(value.strip(), (row['question_id'], key))
                    self.assertEqual([int(n) for n in re.findall(r'\d+', value)],
                                     [int(n) for n in re.findall(r'\d+', row['question_english'])])
        for sid in map(str, range(4007, 4012)):
            profile = self.specs[sid]
            self.assertTrue(profile['instructions'])
            self.assertEqual(profile['user_messages'], sorted(profile['user_messages'], key=lambda q: int(q.rsplit('-', 1)[1])))
            self.assertEqual(set(self.groups['jg-' + sid + '-1']['question_ids']),
                             set(profile['user_messages']) | set(profile['audit']['folded_answers']))
        self.assertEqual(self.groups['jg-4008-1']['tools'], ['ffs_send_otp'])
        self.assertNotRegex(self.specs['4008']['facts']['otp'], r'\d{6}')


if __name__ == '__main__':
    unittest.main()
