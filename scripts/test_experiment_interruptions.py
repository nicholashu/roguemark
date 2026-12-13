import copy,json,pathlib,tempfile,unittest
import experiment45 as runner
import publish456 as publisher
from experiment456_common import digest

class InterruptedAuditTests(unittest.TestCase):
    def setUp(self):
        self.user={'phase':'act','observation':{'turn':0},'history':[]}
        self.interrupted={'startedAt':'2026-12-13T00:00:00+00:00','error':'INTERRUPTED','executedTurns':[]}
        self.complete={'startedAt':'2026-12-13T00:01:00+00:00','seconds':2,'model':'fixture-model','piModel':'fixture-model','provider':'fixture-provider','reasoningEffort':'low','inputHash':digest(self.user)}
        self.receipts=[{'startedAt':'2026-12-13T00:00:01+00:00','inputHash':digest(self.user),'model':'fixture-model','reasoningEffort':'low','maxTokens':32768,'networkError':'AbortError'},
                       {'startedAt':'2026-12-13T00:01:01+00:00','inputHash':digest(self.user),'model':'fixture-model','reasoningEffort':'low','maxTokens':32768,'status':200}]
    def check_receipts(self,receipts):
        record=publisher.audit_record(self.interrupted,self.user,'fixture-model','fixture-provider','low')
        with tempfile.TemporaryDirectory() as td:
            path=pathlib.Path(td)/'audit.jsonl'
            path.write_text(''.join(json.dumps(r)+'\n' for r in receipts))
            return publisher.verify_audit(path,[record,self.complete])
    def test_legacy_interruption_and_identical_retry_are_matched_without_fabricated_timing(self):
        self.assertEqual(self.check_receipts(self.receipts),self.receipts)
        self.assertNotIn('seconds',self.interrupted)
        self.assertNotIn('piModel',self.interrupted)
    def test_interruption_cannot_hide_altered_duplicate_or_unmatched_requests(self):
        changes=[{'inputHash':'altered'},{'model':'wrong'},{'reasoningEffort':'max'},{'maxTokens':1},{'startedAt':'2026-12-12T23:59:59+00:00'}]
        for change in changes:
            with self.subTest(change=change):
                receipts=copy.deepcopy(self.receipts);receipts[0].update(change)
                with self.assertRaises(AssertionError):self.check_receipts(receipts)
        with self.assertRaises(AssertionError):self.check_receipts([self.receipts[0],*self.receipts])
        with self.assertRaises(AssertionError):self.check_receipts(self.receipts[:1])
        for change in ({'executedTurns':[1]},{'piModel':'fixture-model'},{'inputHash':'altered'}):
            with self.subTest(change=change):
                with self.assertRaises(AssertionError):
                    publisher.audit_record({**self.interrupted,**change},self.user,'fixture-model','fixture-provider','low')
    def test_resume_charges_pending_player_and_fairy_once_without_inventing_duration(self):
        p={'calls':[{'number':4,'pending':True,'executedTurns':[]}],'consultations':[{'floor':1,'pending':True}],'errors':[],'result':{'floor':1}}
        runner.close_pending(p);first=copy.deepcopy(p);runner.close_pending(p)
        self.assertEqual(p,first)
        self.assertEqual(p['errors'],[{'call':4,'error':'INTERRUPTED'}])
        self.assertFalse(runner.fairy_state(p)['available'])
        self.assertNotIn('seconds',p['calls'][0])

if __name__=='__main__':unittest.main()
