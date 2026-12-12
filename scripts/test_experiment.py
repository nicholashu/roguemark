"""Focused protocol/restore tests. Synthetic responses here are test fixtures, never published runs."""
import copy, importlib.util, json, pathlib, subprocess, tempfile, unittest
from types import SimpleNamespace
spec=importlib.util.spec_from_file_location('experiment',pathlib.Path(__file__).with_name('experiment.py'));e=importlib.util.module_from_spec(spec);spec.loader.exec_module(e)

def fixture(text, model='test-model', stop='stop'):
    return SimpleNamespace(returncode=0,stdout=json.dumps({'type':'message_end','message':{'role':'assistant','model':model,'provider':'omni','stopReason':stop,'content':[{'type':'text','text':text}],'usage':{}}}))

class ExperimentTests(unittest.TestCase):
    def test_invalid_direction_and_extra_fields_are_rejected(self):
        for text in ['{"actions":[{"type":"move","dir":true}]}','{"actions":[{"type":"move","dir":4}]}','{"actions":[{"type":"wait","code":"x"}]}']:
            with self.assertRaises(ValueError):e.parse_actions(text)
    def test_wrong_model_is_rejected_before_action_parsing(self):
        with self.assertRaisesRegex(ValueError,'Unexpected Pi model'):
            e.parse_pi(fixture('{"actions":[{"type":"wait"}]}',model='other-model').stdout,'test-model')
    def test_exact_provider_is_required_for_direct_execution(self):
        response=json.loads(fixture('{"actions":[{"type":"wait"}]}').stdout)
        response['message']['provider']='deepseek-direct'
        text=json.dumps(response)
        self.assertEqual(e.parse_pi(text,'test-model','deepseek-direct')['provider'],'deepseek-direct')
        with self.assertRaisesRegex(ValueError,'Unexpected Pi model'):
            e.parse_pi(text,'test-model','omni')
    def test_failed_response_never_moves_and_feedback_allows_recovery(self):
        cfg={'baseUrl':'http://test.invalid','apiKey':'test-only','models':[{'id':'test-model'}]}
        with tempfile.TemporaryDirectory() as td:
            p=e.Player('fixture','Fixture player','test-model',cfg,pathlib.Path(td))
            try:
                p.call(execute=lambda user:fixture('',stop='length'))
                self.assertEqual(p.obs['turn'],0)
                received=[]
                def next_call(user):
                    received.append(user)
                    return fixture(json.dumps({'actions':[user['observation']['legalActions'][0]]}))
                p.call(execute=next_call)
                self.assertEqual(p.obs['turn'],1)
                self.assertEqual(received[0]['previousResponseError']['executedTurns'],[])
            finally:p.game.close()
    def test_restore_replays_actual_engine_and_rejects_corruption(self):
        g=e.Game();initial=copy.deepcopy(g.observation);a=g.observation['legalActions'][0];r=g.step(a);steps=[{'before':initial,'action':a,'after':r['observation'],'events':r['event']['events']}];g.close()
        restored=e.Game()
        try:restored.restore(initial,steps);self.assertEqual(restored.observation,r['observation'])
        finally:restored.close()
        steps[0]['after']=dict(steps[0]['after'],hp=-1);bad=e.Game()
        try:
            with self.assertRaisesRegex(ValueError,'replay mismatch'):bad.restore(initial,steps)
        finally:bad.close()

if __name__=='__main__':unittest.main()
