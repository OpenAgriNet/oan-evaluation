import unittest
import json
import os
from unittest.mock import patch
from data_transformation import transform_capability_sessions as exporter
from data_transformation.transform_capability_sessions import calls_for, transform


class CapabilityEvidenceTests(unittest.TestCase):
    def test_interrupted_use_cases_keep_replies_and_context_separate(self):
        fixture = [dict(session_id='901', question_id=f'901-{n}', question_english=f'Question {n}',
                        judge_group='jg-901-1' if n != 2 else 'jg-901-2') for n in (1, 2, 3)]
        def turn(qid, order, planned=None):
            return dict(session_id='901', question_id=qid, planned_question_id=planned or qid, turn=order,
                        question=qid, answer='answer', language='English', retries=[],
                        calls=[dict(tool_call_id=qid, tool_name='lookup', args={})],
                        returns=[dict(tool_call_id=qid, content='evidence for ' + qid)])
        records = [turn('901-1', 1), turn('901-1.r1', 2, '901-1'), turn('901-2', 3), turn('901-3', 4)]
        with patch.object(exporter, 'JUDGE_GROUPS', {'jg-901-1': {}, 'jg-901-2': {}}):
            rows = transform(records, fixture, [], {'901': 'contract'}, 'text')
        by_id = {r['judge_group']: r for r in rows}
        first = by_id['jg-901-1']
        self.assertEqual(first['inference_session'], '901')
        self.assertEqual(first['session_id'], 'jg-901-1')
        self.assertEqual([t['question_id'] for t in json.loads(first['conversation_history'])],
                         ['901-1', '901-1.r1', '901-3'])
        self.assertEqual({c['question_id'] for c in first['tool_calls_raw']}, {'901-1', '901-1.r1', '901-3'})
        context = json.loads(first['earlier_context'])
        self.assertEqual([t['question_id'] for t in context], ['901-2'])
        self.assertEqual(context[0]['calls'][0]['output'], 'evidence for 901-2')
        self.assertEqual(context[0]['turn'], 3)
        # A later group's results never leak into the earlier weather turn.
        second_context = json.loads(by_id['jg-901-2']['earlier_context'])
        self.assertEqual([t['question_id'] for t in second_context], ['901-1', '901-1.r1'])

    def test_stale_group_metadata_is_rejected(self):
        fixture = [dict(session_id='901', question_id='901-1', question_english='q', judge_group='jg-901-1')]
        with patch.object(exporter, 'JUDGE_GROUPS', {'901-mandi': {}}):
            with self.assertRaisesRegex(ValueError, 'does not match the fixture'):
                transform([], fixture, [], {}, 'text')

    def test_context_outputs_share_the_evidence_budget(self):
        fixture = [dict(session_id='1', question_id=f'1-{n}', question_english='q', judge_group=f'jg-1-{n}')
                   for n in (1, 2)]
        records = [dict(session_id='1', question_id=f'1-{n}', turn=n, question='q', answer='a', language='English',
                        calls=[dict(tool_call_id=str(n), tool_name='lookup', args={})],
                        returns=[dict(tool_call_id=str(n), content='x' * 10000)], retries=[]) for n in (1, 2)]
        with patch.dict(os.environ, {'JUDGE_EVIDENCE_TOKENS': '100', 'JUDGE_TOTAL_TOKENS': ''}), \
                patch.object(exporter, 'JUDGE_GROUPS', {}):
            rows = transform(records, fixture, [], {'1': 'contract'}, 'text')
        second = rows[1]
        self.assertIn('evidence trimmed', second['tool_calls_raw'][0]['output'])
        self.assertIn('evidence trimmed', json.loads(second['earlier_context'])[0]['calls'][0]['output'])

    def test_return_and_retry_are_bound_by_call_id_not_name(self):
        turn = dict(question_id='1001-1', calls=[
            dict(tool_call_id='a', tool_name='verify', args='{"otp":"000000"}'),
            dict(tool_call_id='b', tool_name='verify', args='{"otp":"111111"}')],
            returns=[dict(tool_call_id='b', content='verified')],
            retries=[dict(tool_call_id='a', content='invalid')])
        first, second = calls_for(turn)
        self.assertIsNone(first['output'])
        self.assertEqual(first['retry'], 'invalid')
        self.assertEqual(second['output'], 'verified')

    def test_all_answers_preserved_and_english_outputs_not_shared(self):
        turn = dict(session_id='1001', question_id='1001-1', question='local question',
            answer='local answer', language='hi', calls=[], returns=[], retries=[])
        rows = transform([turn], [dict(session_id='1001', question_id='1001-1', question_english='English question')],
                         [turn], {'1001':'contract'}, 'text')
        self.assertIn('local answer', rows[0]['conversation_history'])
        self.assertEqual(rows[0]['tool_calls_evidence'], '[]')
        self.assertEqual(rows[0]['english_reference'], [dict(question_id='1001-1', calls=[])])
        with self.assertRaises(AssertionError):
            transform([turn,turn], [dict(session_id='1001', question_id='1001-1', question_english='q')],
                      [turn], {'1001':'contract'}, 'text')


if __name__ == '__main__':
    unittest.main()
