"""Real-engine history isolation checks; model responses are synthetic test fixtures only."""
import copy,json,pathlib,tempfile,unittest
from types import SimpleNamespace
import experiment2 as two

class FullHistoryTests(unittest.TestCase):
    def test_full_history_survives_recent_window_and_restore_without_cross_player_state(self):
        cfg={'baseUrl':'http://test.invalid','apiKey':'test-only','models':[{'id':'test-model'}]}
        with tempfile.TemporaryDirectory() as td:
            p=two.HistoryPlayer('fixture','Fixture player','test-model',cfg,pathlib.Path(td))
            other=restored=None
            try:
                for i in range(13):
                    action={'type':'heal'} if i==0 else {'type':'move','dir':0 if i%2 else 2}
                    response=SimpleNamespace(returncode=0,stdout=json.dumps({'type':'message_end','message':{'role':'assistant','model':'test-model','provider':'omni','stopReason':'stop','content':[{'type':'text','text':json.dumps({'actions':[action]})}],'usage':{}}}))
                    p.call(execute=lambda user,r=response:r)
                user=p.user_input()
                self.assertEqual([r[0] for r in user['history']],list(range(1,14)))
                self.assertEqual((len(user['recent']),len(p.p['calls'][-1]['history'])),(8,12))
                self.assertEqual(user['history'][0],[1,1,3,3,'heal',20,0,0,p.p['steps'][0]['events']])
                other=two.HistoryPlayer('other','Other fixture','test-model',cfg,pathlib.Path(td))
                self.assertEqual(other.user_input()['history'],[])
                restored=two.HistoryPlayer('restored','Restored fixture','test-model',cfg,pathlib.Path(td),copy.deepcopy(p.p))
                self.assertEqual(restored.user_input(),user)
            finally:
                for player in [p,other,restored]:
                    if player:player.game.close()

if __name__=='__main__':unittest.main()
