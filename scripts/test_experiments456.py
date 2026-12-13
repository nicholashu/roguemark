import copy,json,pathlib,subprocess,unittest
import experiment45 as a
import experiment6 as b

class TestProtocols(unittest.TestCase):
    def test_fairy_quota(self):
        p={'result':{'floor':1},'consultations':[]}
        self.assertTrue(a.fairy_state(p)['available'])
        self.assertIsNone(a.parse_decision('{"consult":true}',True,True))
        p['consultations'].append({'floor':1,'turn':7,'error':'PROVIDER_ERROR'})
        self.assertFalse(a.fairy_state(p)['available'])
        self.assertEqual(a.fairy_state(p)['usesRemaining'],2)
        with self.assertRaises(ValueError):a.parse_decision('{"consult":true}',True,False)
        with self.assertRaises(ValueError):a.parse_decision('{"consult":true}',False,True)
        p['result']['floor']=2
        self.assertTrue(a.fairy_state(p)['available'])
    def test_seed(self):
        games=[a.SeedGame(s) for s in ('4172','4172','9821')]
        try:
            self.assertEqual(games[0].observation,games[1].observation)
            self.assertNotEqual(games[0].observation,games[2].observation)
        finally:
            for g in games:g.close()
    def test_prior_facts(self):
        f=a.previous_facts('luna')
        self.assertEqual([v['experiment'] for v in f],[1,2,3])
        for row in f:self.assertFalse({'map','x','y','seed','steps'}&set(row))
    def test_party_response(self):
        legal=[{'type':'move','dir':1},{'type':'give','to':'haiku'}]
        self.assertEqual(b.parse_party('{"action":{"dir":1,"type":"move"},"message":"follow me"}',legal),(legal[0],'follow me'))
        for x in [{'action':{'type':'move','dir':True},'message':''},{'action':{'type':'give','to':'luna'},'message':''},{'action':legal[0],'message':'x'*281}]:
            with self.assertRaises(ValueError):b.parse_party(json.dumps(x),legal)
    def test_party_real_shared_state(self):
        g=b.PartyGame('4172');h=b.PartyGame('4172')
        try:
            self.assertEqual(g.state,h.state)
            self.assertEqual(g.state['observation']['id'],'luna')
            self.assertIn('?', ''.join(g.state['observation']['map']))
            for request in [{'id':'luna','action':{'type':'give','to':'haiku'},'message':'Haiku take the potion'},{'id':'deepseek','action':{'type':'wait'},'message':'Ready'},{'id':'haiku','action':{'type':'move','dir':1},'message':''}]:
                self.assertEqual(g.step(request),h.step(request))
            frame=g.state['frame'];players={x['id']:x for x in frame['party']}
            self.assertEqual(players['luna']['potions'],0)
            self.assertEqual(players['haiku']['potions'],2)
            self.assertEqual(frame['round'],2)
            self.assertEqual(g.state['observation']['id'],'deepseek')
            self.assertEqual(len(g.state['observation']['messages']),2)
            self.assertEqual(len(frame['map']),19)
            self.assertTrue(all(len(r)==23 for r in frame['map']))
            with self.assertRaises(ValueError):g.step({'id':'luna','action':{'type':'wait'}})
        finally:g.close();h.close()
if __name__=='__main__':unittest.main()
