"""Journal boundaries over the real engine; all model responses are test fixtures only."""
import copy,json,pathlib,tempfile,unittest
from types import SimpleNamespace
from unittest.mock import patch
import experiment3 as three

CFG={'baseUrl':'http://test.invalid','apiKey':'test-only','models':[{'id':'test-model'}]}
def fixture(value,model='test-model'):
    return SimpleNamespace(returncode=0,stdout=json.dumps({'type':'message_end','message':{'role':'assistant','model':model,'provider':'omni','stopReason':'stop','content':[{'type':'text','text':json.dumps(value)}],'usage':{}}}))
def player(directory,ident='fixture',prior=None):
    return three.JournalPlayer(ident,'Fixture player','test-model',CFG,pathlib.Path(directory),prior)
def action(p,actions):p.call(execute=lambda user:fixture({'actions':actions}))
def journal(p,text):p.journal(execute=lambda user:fixture({'explorerLog':text}))

class ExplorerLogTests(unittest.TestCase):
    def test_journal_receives_actual_early_stopped_batch_then_carries_note_without_a_turn(self):
        with tempfile.TemporaryDirectory() as td:
            p=player(td)
            try:
                action(p,[{'type':'move','dir':1}]);journal(p,'Prior note')
                start=p.obs['turn']
                action(p,[{'type':'move','dir':1}]*5)
                count=p.obs['turn'];seen=[]
                self.assertGreater(count-start,0);self.assertLess(count-start,5)
                def update(user):
                    seen.append(copy.deepcopy(user));return fixture({'explorerLog':'Saw a goblin; assess before moving.'})
                p.journal(execute=update)
                self.assertEqual((p.obs['turn'],len(p.p['steps'])),(count,count))
                self.assertEqual(seen[0]['batch']['executedTurns'],list(range(start+1,count+1)))
                self.assertEqual((seen[0]['observation'],seen[0]['history']), (p.obs,three.two.compact_history(p.p['steps'])))
                self.assertTrue(seen[0]['batch']['stoppedEarly'])
                received=[]
                p.call(execute=lambda user:received.append(copy.deepcopy(user)) or fixture({'actions':[user['observation']['legalActions'][0]]}))
                self.assertEqual(received[0]['explorerLog'],'Saw a goblin; assess before moving.')
                self.assertEqual(p.p['journals'][-1],{'call':4,'turn':count,'explorerLog':'Saw a goblin; assess before moving.'})
            finally:p.game.close()
    def test_invalid_journal_retains_previous_note_retries_and_shares_total_call_cap(self):
        with tempfile.TemporaryDirectory() as td:
            p=player(td)
            try:
                action(p,[{'type':'wait'}]);journal(p,'Initial note')
                action(p,[{'type':'wait'}]);turn=p.obs['turn']
                p.journal(execute=lambda user:fixture({'explorerLog':'bad','actions':[{'type':'wait'}]}))
                self.assertEqual((p.obs['turn'],p.p['explorerLog'],len(p.p['journals'])),(turn,'Initial note',1))
                with self.assertRaisesRegex(RuntimeError,'current phase'):action(p,[{'type':'wait'}])
                received=[]
                with patch.object(three.e,'CALL_CAP',5):
                    p.journal(execute=lambda user:received.append(copy.deepcopy(user)) or fixture({'explorerLog':'Valid correction'}))
                    self.assertTrue(p.finished())
                    self.assertEqual(p.p['callCounts'],{'act':2,'journal':3})
                self.assertEqual(received[0]['explorerLog'],'Initial note')
                self.assertEqual(received[0]['previousJournalError']['kind'],'validation')
                self.assertEqual((p.obs['turn'],p.p['invalidJournals']),(turn,1))
            finally:p.game.close()
    def test_resume_preserves_pending_journal_and_rejects_note_corruption_and_isolates_players(self):
        with tempfile.TemporaryDirectory() as td:
            p=player(td);restored=other=bad=None
            try:
                action(p,[{'type':'wait'}]);journal(p,'Checked initial tile')
                action(p,[{'type':'wait'}])
                prior=copy.deepcopy(p.p)
                restored=player(td,'restored',copy.deepcopy(prior));other=player(td,'other')
                self.assertTrue(restored.needs_journal())
                self.assertEqual(restored.user_input(),p.user_input())
                self.assertEqual(other.user_input()['explorerLog'],'')
                journal(restored,'Updated note after actual turn 2')
                self.assertFalse(restored.needs_journal())
                prior['explorerLog']='Controller invented note'
                with self.assertRaisesRegex(ValueError,'latest explorer log'):bad=player(td,'bad',prior)
            finally:
                for obj in [p,restored,other,bad]:
                    if obj:obj.game.close()
    def test_interrupted_journal_resumes_without_inventing_output_and_preserves_action_feedback(self):
        with tempfile.TemporaryDirectory() as td:
            p=player(td);restored=None
            try:
                action(p,[{'type':'move','dir':1},{'type':'move','dir':1},{'type':'move','dir':0}])
                self.assertEqual(p.p['calls'][-1]['executedTurns'],[1,2])
                snapshots=[]
                p.journal(save=lambda:snapshots.append(copy.deepcopy(p.p)),execute=lambda user:fixture({'explorerLog':'Will not survive the interrupted checkpoint'}))
                interrupted=snapshots[0]
                restored=player(td,'interrupted',interrupted)
                self.assertTrue(restored.needs_journal())
                self.assertEqual((restored.obs['turn'],restored.p['explorerLog']),(2,''))
                received=[]
                restored.journal(execute=lambda user:received.append(copy.deepcopy(user)) or fixture({'explorerLog':'Actual correction'}))
                self.assertIn('Interrupted Pi call',received[0]['previousJournalError']['message'])
                self.assertEqual(restored.user_input()['previousResponseError']['executedTurns'],[1,2])
                self.assertEqual(restored.p['callCounts'],{'act':1,'journal':2})
            finally:
                for obj in [p,restored]:
                    if obj:obj.game.close()

    def test_unicode_limit_and_repeated_invalid_journal_stop_without_game_actions(self):
        self.assertEqual(len(three.parse_journal(json.dumps({'explorerLog':'🧭'*1200}))),1200)
        with self.assertRaises(ValueError):three.parse_journal(json.dumps({'explorerLog':'🧭'*1201}))
        with tempfile.TemporaryDirectory() as td:
            p=player(td)
            try:
                action(p,[{'type':'wait'}]);turn=p.obs['turn']
                for _ in range(5):p.journal(execute=lambda user:fixture({'actions':[{'type':'wait'}]}))
                self.assertEqual((p.obs['turn'],p.p['explorerLog'],p.fatal),(turn,'','INVALID_JOURNALS'))
                self.assertEqual((p.p['invalidJournals'],p.p['callCounts']), (5,{'act':1,'journal':5}))
                self.assertTrue(p.finished())
            finally:p.game.close()
    def test_terminal_batch_has_no_journal_and_identity_error_never_accepts_a_note(self):
        with tempfile.TemporaryDirectory() as td:
            p=player(td);other=None
            try:
                action(p,[{'type':'wait'}])
                p.journal(execute=lambda user:fixture({'explorerLog':'wrong model'},model='other-model'))
                self.assertEqual((p.p['explorerLog'],p.fatal),('','IDENTITY_ERROR'))
                other=player(td,'terminal')
                with patch.object(three.e,'TURN_CAP',1):
                    action(other,[{'type':'wait'}])
                    self.assertFalse(other.needs_journal())
                    with self.assertRaisesRegex(RuntimeError,'current phase'):journal(other,'No terminal note')
            finally:
                for obj in [p,other]:
                    if obj:obj.game.close()

if __name__=='__main__':unittest.main()
