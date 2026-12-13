import copy,json,os,pathlib,subprocess,tempfile,unittest
import publish456
from experiment456_common import digest,party_response_schema

ROOT=pathlib.Path(__file__).resolve().parents[1]
HARNESS='''
import fs from 'node:fs';
const payload=JSON.parse(fs.readFileSync(0,'utf8'));let calls=0,wire;
globalThis.fetch=async(input,init)=>{calls++;wire=JSON.parse(init.body);return new Response('{}',{status:200})};
await import(process.env.HOOK);
let error=null;try{await fetch(process.env.ROGUE_ENDPOINT,{method:'POST',body:JSON.stringify(payload)})}catch(e){error=e.message}
process.stdout.write(JSON.stringify({calls,wire,error}));
'''

class StructuredPartyTests(unittest.TestCase):
    def setUp(self):
        self.user={'phase':'party','observation':{'legalActions':[{'type':'move','dir':1},{'type':'wait'}]},'ownHistory':[]}
    def wire(self,api,user=None,expected_user=None,structured=True):
        user=self.user if user is None else user
        responses=api=='openai-responses'
        payload={'model':'fixture-model','stream':True}
        if responses:payload.update(input=[{'role':'user','content':[{'type':'input_text','text':json.dumps(user,ensure_ascii=False)}]}],reasoning={'effort':'low'},max_output_tokens=32768)
        else:payload.update(messages=[{'role':'user','content':json.dumps(user,ensure_ascii=False)}],reasoning_effort='low',max_tokens=32768)
        with tempfile.TemporaryDirectory() as td:
            audit=pathlib.Path(td)/'audit.jsonl'
            env={**os.environ,'HOOK':(ROOT/'scripts/audit-experiments456.mjs').as_uri(),'ROGUE_API':api,'ROGUE_ENDPOINT':'https://fixture.invalid/'+('responses' if responses else 'chat/completions'),'ROGUE_MODEL':'fixture-model','ROGUE_EFFORT':'low','ROGUE_INPUT_HASH':digest(expected_user or user),'ROGUE_AUDIT':str(audit),'ROGUE_PARTY_SCHEMA':'1' if structured else '0'}
            out=subprocess.run(['node','--input-type=module','-e',HARNESS],input=json.dumps(payload),text=True,capture_output=True,env=env,check=True)
            receipts=[json.loads(l) for l in audit.read_text().splitlines()] if audit.exists() else []
            return payload,json.loads(out.stdout),receipts
    def test_both_adapters_constrain_current_legal_actions_without_altering_input(self):
        for api in ('openai-completions','openai-responses'):
            with self.subTest(api=api):
                original,out,receipts=self.wire(api)
                self.assertEqual(out['calls'],1);self.assertIsNone(out['error'])
                wire=out['wire'];fmt=wire['text']['format'] if api=='openai-responses' else wire['response_format']['json_schema']
                schema=fmt['schema']
                branches=schema['properties']['action']['anyOf']
                actions=[{k:v['enum'][0] for k,v in branch['properties'].items()} for branch in branches]
                self.assertEqual(actions,self.user['observation']['legalActions'])
                self.assertNotIn({'type':'move','dir':0},actions)
                for branch in branches:
                    self.assertFalse(branch['additionalProperties'])
                    self.assertEqual(set(branch['required']),set(branch['properties']))
                self.assertTrue(fmt['strict']);self.assertFalse(schema['additionalProperties'])
                self.assertEqual(schema['properties']['message']['maxLength'],280)
                self.assertEqual(set(schema['required']),{'action','message'})
                key='input' if api=='openai-responses' else 'messages'
                self.assertEqual(wire[key],original[key])
                self.assertEqual(receipts[0]['responseSchemaSha256'],digest(party_response_schema(self.user['observation']['legalActions'])))
    def test_altered_inputs_and_non_party_schema_requests_are_blocked_before_dispatch(self):
        for user,expected in (({**self.user,'phase':'act'},None),(self.user,{**self.user,'ownHistory':[{'altered':True}]})):
            _,out,receipts=self.wire('openai-completions',user,expected)
            self.assertEqual(out['calls'],0);self.assertIsNotNone(out['error']);self.assertEqual(receipts,[])
    def test_legacy_requests_stay_unchanged_and_missing_schema_audit_is_rejected(self):
        original,out,_=self.wire('openai-completions',structured=False)
        self.assertEqual(out['wire'],original)
        _,_,receipts=self.wire('openai-responses')
        r=receipts[0];record={**r,'piModel':r['model'],'seconds':1}
        with tempfile.TemporaryDirectory() as td:
            path=pathlib.Path(td)/'audit.jsonl';path.write_text(json.dumps(r)+'\n')
            publisher=publish456.verify_audit
            self.assertEqual(publisher(path,[record]),receipts)
            altered=copy.deepcopy(r);altered.pop('responseSchemaSha256');path.write_text(json.dumps(altered)+'\n')
            with self.assertRaisesRegex(AssertionError,'response schema'):publisher(path,[record])

if __name__=='__main__':unittest.main()
