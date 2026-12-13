import json,pathlib,stat,tempfile,unittest
from unittest.mock import patch
import experiment6 as c

class ProtocolDamageTests(unittest.TestCase):
    def test_invalid_replies_kill_actor_and_survivors_keep_turning(self):
        game=c.PartyGame('4172',2)
        try:
            for _ in range(40):
                obs=game.state['observation'];ident=obs['id']
                request={'id':ident,'action':None,'message':'','failure':'invalid_response'} if ident=='deepseek' else {'id':ident,'action':{'type':'wait'},'message':''}
                out=game.step(request)
                deepseek=next(p for p in out['frame']['party'] if p['id']=='deepseek')
                if ident=='deepseek':self.assertEqual(deepseek['hp'],max(0,obs['hp']-2))
                if deepseek['status']=='DEAD':break
            self.assertEqual((deepseek['hp'],deepseek['actions'],deepseek['status']),(0,0,'DEAD'))
            self.assertFalse(game.state['ended'])
            for _ in range(6):
                ident=game.state['observation']['id'];self.assertNotEqual(ident,'deepseek')
                game.step({'id':ident,'action':{'type':'wait'},'message':''})
            with self.assertRaisesRegex(ValueError,'Out of order'):game.step({'id':'deepseek','action':{'type':'wait'}})
        finally:game.close()
    def test_provider_failures_have_no_hp_penalty_and_markers_cannot_accompany_actions(self):
        game=c.PartyGame('4172',2)
        try:
            for failure in ('provider_error','interrupted'):
                obs=game.state['observation'];ident=obs['id']
                out=game.step({'id':ident,'action':None,'message':'','failure':failure})
                actor=next(p for p in out['frame']['party'] if p['id']==ident)
                self.assertEqual(actor['hp'],obs['hp'])
                self.assertFalse(any('HP for invalid response' in e for e in out['frame']['events']))
            obs=game.state['observation'];before=game.state
            with self.assertRaisesRegex(ValueError,'failure marker'):game.step({'id':obs['id'],'action':{'type':'wait'},'failure':'invalid_response'})
            self.assertEqual(game.state,before)
        finally:game.close()
    def test_all_invalid_players_die_and_trial_ends_without_a_global_validation_abort(self):
        game=c.PartyGame('4172',2);calls=0
        try:
            while not game.state['ended'] and calls<40:
                game.step({'id':game.state['observation']['id'],'action':None,'message':'','failure':'invalid_response'});calls+=1
            self.assertTrue(game.state['ended'])
            self.assertEqual(game.state['frame']['stopReason'],'DEAD')
            self.assertEqual(calls,30)
            self.assertTrue(all(p['hp']==0 and p['status']=='DEAD' for p in game.state['frame']['party']))
        finally:game.close()
    def test_feedback_distinguishes_message_limit_from_provider_failure(self):
        legal=[{'type':'wait'}]
        c.parse_party(json.dumps({'action':legal[0],'message':'😀'*280}),legal)
        with self.assertRaisesRegex(ValueError,'MESSAGE_TOO_LONG: 281'):c.parse_party(json.dumps({'action':legal[0],'message':'😀'*281}),legal)
        obs={'round':1,'floor':1,'x':1,'y':1}
        prior={'input':{'observation':obs},'validationError':'Invalid party action or message','validationFeedback':'MESSAGE_TOO_LONG: 281 characters; maximum 280','action':None,'events':[]}
        user=c.party_input(obs,[prior],True)
        self.assertEqual(user['previousResponseError']['hpPenalty'],2)
        self.assertEqual(user['ownHistory'][-1]['error'],prior['validationFeedback'])
        self.assertEqual(c.response_failure(prior),'invalid_response')
        provider={'input':{'observation':obs},'error':'PROVIDER_ERROR','action':None,'events':[]}
        self.assertEqual(c.party_input(obs,[provider],True)['previousResponseError']['hpPenalty'],0)
        with self.assertRaises(ValueError):c.response_failure({**prior,'error':'PROVIDER_ERROR'})
    def test_invalid_reply_diagnostics_are_private_redacted_and_never_overwritten(self):
        with tempfile.TemporaryDirectory() as td,patch.object(c.e,'ROOT',pathlib.Path(td)/'repo'):
            c.save_invalid_reply('experiment-6c','deepseek',7,'fixture-secret \ud800','INVALID_JSON',['fixture-secret'])
            folder=pathlib.Path(td)/'private-experiment-6c-invalid-replies';path=folder/'deepseek-007.json'
            record=json.loads(path.read_text())
            self.assertNotIn('fixture-secret',record['response'])
            self.assertEqual(stat.S_IMODE(path.stat().st_mode),0o600)
            self.assertEqual(stat.S_IMODE(folder.stat().st_mode),0o700)
            with self.assertRaises(FileExistsError):c.save_invalid_reply('experiment-6c','deepseek',7,'replacement','INVALID_JSON',[])

if __name__=='__main__':unittest.main()
