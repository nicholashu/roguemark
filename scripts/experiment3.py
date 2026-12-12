"""Experiment 3: actual Pi actions plus player-written post-batch explorer logs."""
import argparse,concurrent.futures,copy,hashlib,json,os,pathlib,subprocess,tempfile,time,urllib.request
import experiment as e
import experiment2 as two

CHECKPOINT=e.ROOT/'results/experiment-3.checkpoint.json'
LOG_LIMIT=1200
CONTEXT=two.CONTEXT+'; plus a model-written explorer log updated from actual post-batch observations in a separate journal phase'
PROMPT=two.PROMPT.replace('Respond with ONLY JSON: {"actions":[{"type":"move","dir":0}]} or heal/wait objects without dir.', 'Input phase determines the required JSON response. In phase "act", respond with ONLY JSON: {"actions":[{"type":"move","dir":0}]} or heal/wait objects without dir.').replace('Choose 1 to 5 explicit actions;', 'In phase "act", choose 1 to 5 explicit actions;').replace('Keep reasoning concise enough to return an action within the output budget.', 'Keep reasoning concise enough to return the required JSON within the output budget.').replace('Correct the reported problem and return an explicit action;', 'In phase "act", correct the reported problem and return an explicit action;').replace('No code, tools, policy or explanation.', 'No code, tools or executable policies. In phase "act", provide actions only.').replace('previousResponseError, when present, reports a validation or provider failure in your last response.', 'previousResponseError, when present, reports a validation or provider failure in your last action response.')+''' Explorer-log protocol: explorerLog is your own previous note, initially empty. After a non-terminal executed action batch, phase "journal" supplies the actual resulting observation and batch (source actionCall, executedTurns, actual actions/events, and stoppedEarly). In phase "journal", respond with ONLY JSON {"explorerLog":"your updated note"}, at most 1200 Unicode characters. You may record your current goal, next waypoint, checked areas, or why you changed course. Base the note on actual observations and executed turns; never assume an unexecuted proposed action happened. No game action is executed during this phase. Your accepted note is carried unchanged to your next decision. previousJournalError reports a failed journal response; correct it using the same actual state. Journal and action responses both count toward the same 420-call budget; only actual game actions consume turns. There is no journal update after terminal state or exhausted call budget.'''
SETTINGS={**copy.deepcopy(two.SETTINGS),'contextPolicy':CONTEXT,'explorerLogPolicy':{'maxCharacters':LOG_LIMIT,'update':'separate model journal call after each executed non-terminal action batch; based on actual resulting observation','callBudget':'action, journal, invalid and provider-error calls all share callCap','terminalUpdate':False}}

def parse_journal(text):
    result=json.loads(text)
    if not isinstance(result,dict) or set(result)!={'explorerLog'} or not isinstance(result['explorerLog'],str) or len(result['explorerLog'])>LOG_LIMIT:
        raise ValueError('Expected only explorerLog string of at most 1200 Unicode characters')
    result['explorerLog'].encode('utf-8')  # Reject unpaired surrogates; hashes use actual UTF-8.
    return result['explorerLog']

class JournalPlayer(two.HistoryPlayer):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.journal_feedback=None
        self.journal_invalid_streak=0
        latest='';journals=[];last_action=None
        self.invalid_streak=0
        self.feedback=None
        # Rebuild journal carryover from accepted model outputs, never controller-authored notes.
        try:
            for c in self.p['calls']:
                if c.get('phase') not in {'act','journal'} or c.get('explorerLog')!=latest:
                    raise ValueError('Checkpoint explorer-log input mismatch')
                if c['phase']=='act':
                    if last_action and last_action.get('executedTurns') and not any(j['call']>last_action['number'] for j in journals):
                        raise ValueError('Checkpoint skipped a required journal')
                    last_action=c
                    fallback={'kind':'provider','message':c['error'],'executedTurns':c['executedTurns']} if c.get('error') else ({'kind':'validation','message':c['validationError'],'executedTurns':c['executedTurns']} if c.get('validationError') else None)
                    self.feedback=c.get('nextFeedback',fallback)
                    self.invalid_streak=(self.invalid_streak+1 if c.get('validationError') and not c.get('proposedActions') else 0)
                    self.journal_feedback=None;self.journal_invalid_streak=0
                else:
                    if not last_action or not last_action.get('executedTurns') or c.get('executedTurns') or c.get('batch')!=self.batch_for(last_action):
                        raise ValueError('Checkpoint journal batch mismatch')
                    if any(j['call']>last_action['number'] for j in journals):
                        raise ValueError('Checkpoint duplicated a completed journal')
                    self.journal_feedback=c.get('nextJournalFeedback')
                    if 'writtenLog' in c:
                        latest=parse_journal(json.dumps({'explorerLog':c['writtenLog']}))
                        journals.append({'call':c['number'],'turn':c['observation']['turn'],'explorerLog':latest})
                        self.journal_invalid_streak=0
                    elif c.get('journalValidationError'):
                        self.journal_invalid_streak+=1
                    if c.get('error') and self.journal_feedback is None:
                        self.journal_feedback={'kind':'provider','message':c['error']}
            if 'explorerLog' in self.p and self.p['explorerLog']!=latest:
                raise ValueError('Checkpoint latest explorer log differs from accepted output')
            if 'journals' in self.p and self.p['journals']!=journals:
                raise ValueError('Checkpoint journal entries differ from accepted output')
            self.p['explorerLog']=latest;self.p['journals']=journals
            self.p.setdefault('invalidJournals',0)
            self.refresh_counts()
            if self.provider_streak>=SETTINGS['consecutiveProviderErrorStop'] and not self.fatal:self.fatal='PROVIDER_ERROR'
        except Exception:
            self.game.close()
            raise
    def refresh_counts(self):
        self.p['callCounts']={phase:sum(c.get('phase')==phase for c in self.p['calls']) for phase in ['act','journal']}
    def user_input(self):
        return {**super().user_input(),'phase':'act','explorerLog':self.p['explorerLog']}
    def batch_for(self,action_call):
        steps=[s for s in self.p['steps'] if s['call']==action_call['number']]
        return {'actionCall':action_call['number'],'executedTurns':[s['after']['turn'] for s in steps],'actions':[{'turn':s['after']['turn'],'action':s['action'],'events':s['events']} for s in steps],'stoppedEarly':len(steps)<len(action_call.get('proposedActions',[]))}
    def pending_action(self):
        for c in reversed(self.p['calls']):
            if c['phase']=='act':
                if not c['executedTurns']:return None
                return None if any(j['call']>c['number'] for j in self.p['journals']) else c
        return None
    def needs_journal(self):
        return self.obs['status'] not in e.TERMINAL and self.obs['turn']<e.TURN_CAP and self.pending_action() is not None
    def call(self,save=lambda:None,execute=None):
        if self.finished() or self.needs_journal():
            raise RuntimeError('Action call is not permitted in the current phase')
        def save_with_counts():self.refresh_counts();save()
        super().call(save_with_counts,execute)
    def journal(self,save=lambda:None,execute=None):
        if self.finished() or not self.needs_journal():
            raise RuntimeError('Journal call is not permitted in the current phase')
        batch=self.batch_for(self.pending_action())
        user={**self.user_input(),'phase':'journal','batch':batch}
        if self.journal_feedback:user['previousJournalError']=self.journal_feedback
        entry={**user,'number':len(self.p['calls'])+1,'startedAt':e.utc(),'executedTurns':[],'pending':True}
        with e.LOCK:
            self.p['calls'].append(entry);self.refresh_counts();save()
        start=time.monotonic()
        try:
            raw=(execute or self.cli)(user)
            answer=e.parse_pi(raw.stdout,self.model,self.provider)
            with e.LOCK:
                text=answer.pop('text');entry.update(answer);entry['processExitCode']=raw.returncode
                if entry.get('error') or entry.get('stopReason')=='error':
                    raise RuntimeError(entry.get('error') or 'Pi provider error')
                self.provider_streak=0
                try:written=parse_journal(text)
                except (ValueError,TypeError) as error:
                    self.p['invalidJournals']+=1;self.journal_invalid_streak+=1
                    entry['journalValidationError']=str(error)
                    self.journal_feedback={'kind':'validation','message':str(error)+'; return only the required explorerLog JSON'}
                    if self.journal_invalid_streak>=SETTINGS['invalidResponseStop']:self.fatal='INVALID_JOURNALS'
                    return
                self.journal_invalid_streak=0;self.journal_feedback=None
                entry['writtenLog']=written
                self.p['explorerLog']=written
                self.p['journals'].append({'call':entry['number'],'turn':self.obs['turn'],'explorerLog':written})
                print(f"{self.p['id']} journal {entry['number']} turn {self.obs['turn']} chars {len(written)}",flush=True)
        except Exception as error:
            with e.LOCK:
                message=f'Pi timed out at {e.TIMEOUT} seconds' if isinstance(error,subprocess.TimeoutExpired) else str(error)
                entry['error']=message;self.p['errors'].append({'call':entry['number'],'error':message})
                self.provider_streak+=1;self.journal_feedback={'kind':'provider','message':message}
                if isinstance(error,ValueError) and ('Unexpected Pi model' in message or 'tool request' in message):self.fatal='IDENTITY_ERROR'
                elif self.provider_streak>=SETTINGS['consecutiveProviderErrorStop']:self.fatal='PROVIDER_ERROR'
        finally:
            with e.LOCK:
                entry.pop('pending',None);entry['seconds']=time.monotonic()-start
                entry['nextJournalFeedback']=self.journal_feedback
                self.p['fatal']=self.fatal;self.p['result']=self.obs
                save()
    def finish(self):
        self.refresh_counts();self.p['journalPendingAtEnd']=self.needs_journal()
        super().finish()

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--resume',action='store_true');args=parser.parse_args()
    e.PROMPT=PROMPT;e.SETTINGS=SETTINGS
    omni=json.loads((pathlib.Path.home()/'.pi/agent/models.json').read_text())['providers']['omni']
    key=pathlib.Path('/tmp/dungeon-deepseek-direct.key').read_text().strip()
    req=urllib.request.Request(omni['baseUrl']+'/v1/models',headers={'Authorization':'Bearer '+omni['apiKey']})
    available={m['id'] for m in json.load(urllib.request.urlopen(req,timeout=20))['data']}
    assert {'codex/gpt-6-luna','claude/claude-haiku-5-5'}<=available
    req=urllib.request.Request('https://api.deepseek.com/models',headers={'Authorization':'Bearer '+key})
    assert 'deepseek-flash' in {m['id'] for m in json.load(urllib.request.urlopen(req,timeout=20))['data']}
    model=next(m for m in omni['models'] if m['id']=='deepseek/deepseek-flash-low')
    model={**model,'id':'deepseek-flash','compat':{**model.get('compat',{}),'supportsDeveloperRole':False}}
    direct={'provider':'deepseek-direct','baseUrl':'https://api.deepseek.com','apiKey':key,'models':[model]}
    selections=[('luna','GPT 6 Luna','codex/gpt-6-luna',omni),('deepseek','DeepSeek V4.1 Flash','deepseek-flash',direct),('haiku','Haiku 5.5','claude/claude-haiku-5-5',omni)]
    source=hashlib.sha256(e.engine_source().encode()).hexdigest()
    if CHECKPOINT.exists() and not args.resume:raise RuntimeError('Existing real checkpoint; use --resume')
    meta=json.loads(CHECKPOINT.read_text()) if args.resume else dict(schema='dungeon-pi-v1',experiment=3,seed='4172',difficulty='hard',sourceRevision=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),engineScriptSha256=source,harnessSha256=hashlib.sha256(pathlib.Path(e.__file__).read_bytes()).hexdigest(),experimentRunnerSha256=hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),startedAt=e.utc(),piVersion=subprocess.check_output(['pi','--version'],text=True).strip(),prompt=PROMPT,settings=SETTINGS,players=[])
    assert meta['prompt']==PROMPT and meta['settings']==SETTINGS and meta['engineScriptSha256']==source
    prior={p['id']:p for p in meta['players']}
    with tempfile.TemporaryDirectory(prefix='dungeon-experiment-3-') as td:
        players=[]
        for ident,name,model,cfg in selections:
            player=JournalPlayer(ident,name,model,cfg,pathlib.Path(td),prior.get(ident))
            transport=cfg.get('provider','omni');player.p['executionProvider']=transport
            player.p['transportSettings']={'reasoningEffort':'low','route':'direct official API' if transport=='deepseek-direct' else 'OmniRoute; same connection as Experiment 1'}
            audit=e.ROOT/f'results/experiment-3-{ident}.audit.checkpoint.json'
            player.env={**os.environ,'NODE_OPTIONS':(os.environ.get('NODE_OPTIONS','')+' --import='+str(e.ROOT/'scripts/audit-explorer-requests.mjs')).strip(),'DUNGEON_EXPECTED_ENDPOINT':cfg['baseUrl'].rstrip('/')+'/chat/completions','DUNGEON_EXPECTED_MODEL':model,'DUNGEON_TRANSPORT':transport,'DUNGEON_REQUEST_AUDIT':str(audit)}
            players.append(player)
        meta['players']=[p.p for p in players]
        def save():
            with e.LOCK:
                text=json.dumps(meta,separators=(',',':'))
                for secret in [key,omni['apiKey']]:text=text.replace(secret,'[REDACTED]')
                tmp=CHECKPOINT.with_suffix('.tmp');tmp.write_text(text);tmp.chmod(0o600);tmp.replace(CHECKPOINT)
        def play(player):
            while not player.finished():
                if player.needs_journal():player.journal(save)
                else:player.call(save)
            with e.LOCK:player.finish();save()
        try:
            save()
            with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:list(pool.map(play,players))
            meta['completedAt']=e.utc();save()
            for player in players:print('RESULT',player.p['id'],player.p['stopReason'],{k:player.obs[k] for k in ['turn','floor','hp','relics']},flush=True)
        finally:
            for player in players:player.game.close()

if __name__=='__main__':main()
