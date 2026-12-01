"""Offline checks of explicit farmer challenges; no model calls."""
import asyncio
import csv
import json
import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

os.environ.setdefault('SCENARIO_GEMMA_BASE_URL','http://127.0.0.1:8867/v1')
os.environ.setdefault('SCENARIO_GEMMA_MODEL','openai/google/gemma-4-31b-it')
from inference import run_simulated_scenario as runner

ROOT=Path(__file__).resolve().parents[1]


class FarmerPlanTest(unittest.IsolatedAsyncioTestCase):
    async def test_scenario_instructions_reach_farmer_without_changing_default_prompt(self):
        response=SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content='{"action":"next"}'))])
        with patch.object(runner.litellm,'acompletion',new=AsyncMock(return_value=response)) as model:
            result=await runner.decide_farmer_turn('Hindi',{}, {},'Resend the OTP',[],instructions='Wait for the OTP question.')
            self.assertEqual(result,{'action':'next'})
            prompt=model.call_args.kwargs['messages'][0]['content']
            self.assertIn('Wait for the OTP question.',prompt)
            self.assertIn('even when it answers or interrupts',prompt)
            await runner.decide_farmer_turn('English',{}, {},'Weather',[])
            self.assertNotIn('SCENARIO PLAN:',model.call_args.kwargs['messages'][0]['content'])

    async def test_all_new_plans_keep_planned_and_generated_turn_identity(self):
        specs=json.loads((ROOT/'data/combined_20261123/sim_specs.json').read_text())
        with (ROOT/'data/combined_20261123/text.csv').open() as stream:
            fixture=list(csv.DictReader(stream))
        for sid in map(str,range(4007,4012)):
            with self.subTest(session=sid):
                rows=[dict(r,question=r['question_english']) for r in fixture if r['session_id']==sid]
                spec=specs[sid]
                bot=SimpleNamespace(turns=[])
                async def call(message):
                    bot.turns.append(runner.TurnResult('Please give the next detail.',0,0))
                    return bot.turns[-1].text
                bot.call=call
                decisions=[{'action':'answer','message':spec['facts']['farmer_id'],'used':['farmer_id']}]
                decisions += [{'action':'next'} for _ in spec['user_messages'][1:]]
                decisions += [{'action':'stop'}]
                with patch.dict(runner.SIM_SPECS,{sid:spec}), patch.object(runner,'decide_farmer_turn',
                        new=AsyncMock(side_effect=decisions)) as decide:
                    output=await runner.run_goal_session(sid,rows,bot_agent=bot,language='English',sem=asyncio.Semaphore(1))
                self.assertEqual([r['question_id'] for r in output if r['kind']=='planned'],spec['user_messages'])
                reply=next(r for r in output if r['kind']=='reply')
                self.assertEqual(reply['planned_question_id'],spec['user_messages'][0])
                self.assertTrue(all(c.kwargs['instructions']==spec['instructions'] for c in decide.call_args_list))
                self.assertFalse(any(r['answer'].startswith('ERROR') for r in output))


if __name__=='__main__':
    unittest.main()
