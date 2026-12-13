"""E4: limited Sol fairy. E5: model-specific retrospectives on a held-out seed.
Run separately, or run E5 with --control for a matched no-retrospective arm.
No hidden map, other player state, or future observation is supplied.
"""
import argparse,concurrent.futures,copy,hashlib,json,os,pathlib,subprocess,tempfile
import experiment as e
import experiment2 as two
import experiment3 as three
from experiment456_common import *
from experiment_metrics import summarize_timing

ADVISOR_PROMPT='You are a tip fairy helping a dungeon player. You have ONLY the player-supplied observed state and its history and journal. Do not infer hidden geometry, invent facts or issue commands. Identify a useful next strategy or overlooked visible opportunity, including uncertainty. Return only {"advice":"..."} of at most 1000 Unicode characters. No tools or code.'
RETRO_PROMPT='Write a retrospective for one model from the supplied aggregate facts about its previous runs. Identify successes, recurring mistakes and actionable general strategies. Do not invent facts, coordinates, paths, seed knowledge or claim causality from one run. Return only {"lessons":"..."} of at most 1200 Unicode characters. No tools or code.'
NAVI_PROMPT=three.PROMPT+''' Fairy protocol: in phase act you may instead return exactly {"consult":true} if navi.available is true. This consumes one player model call but no game turn, and immediately consumes this floor's one-use fairy allowance even if the advisor fails. The advisor has no hidden information or action tools. Its answer, if any, is supplied in navi.advice. You decide whether to follow it. Only action responses can request the fairy; journals cannot.'''
RETRO_PLAYER_PROMPT=three.PROMPT+''' The optional retrospective is a bounded, independently written summary of your own earlier experiments. It contains general lessons, not this dungeon's layout. Use it if helpful; it is not necessarily correct. An empty retrospective means there is no prior-run advice.'''

class SeedGame(e.Game):
    def __init__(self,seed):
        self.proc=subprocess.Popen(['node',str(e.ROOT/'scripts/engine.cjs')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,env={**os.environ,'ROGUEMARK_SEED':str(seed)})
        self.observation=self.request()['observation']

def previous_facts(ident):
    facts=[]
    # Fixed training set excludes E4 treatment, so E5 isolates retrospective memory.
    for n in (1,2,3):
        d=json.loads((e.ROOT/f'results/experiment-{n}.json').read_text())
        p=next(p for p in d['players'] if p['id']==ident)
        o=p['result'];steps=p['steps'];events=[v.lower() for s in steps for v in s['events']]
        facts.append({'experiment':n,'contextPolicy':d.get('contextPolicy'),'stop':p['stopReason'],'turns':o['turn'],'floor':o['floor'],'relics':o['relics'],'hp':o['hp'],'kills':o['kills'],'revisits':p['repeatedMoves'],'invalidActions':p['invalidActions'],'heals':sum(s['action']['type']=='heal' for s in steps),'trapEvents':sum('trap' in v and 'lost' in v for v in events),'wallHits':sum('hit a wall' in v for v in events)})
    return facts
def new_record(ident,name,client,initial):
    return {'id':ident,'name':name,'requestedModel':client.model,'executedModel':None,'executionProvider':client.provider,'initialObservation':initial,'steps':[],'calls':[],'journals':[],'explorerLog':'','consultations':[],'retrospective':'','invalidActions':0,'invalidJournals':0,'errors':[],'fatal':None,'feedback':None,'journalFeedback':None,'pendingJournal':None,'result':initial}
def input_state(p,phase):
    recent=[{'turn':s['after']['turn'],'action':s['action'],'events':s['events'],'position':[s['after']['x'],s['after']['y']]} for s in p['steps'][-8:]]
    return {'phase':phase,'observation':p['result'],'recent':recent,'history':two.compact_history(p['steps']),'explorerLog':p['explorerLog']}
def fairy_state(p):
    floor=p['result']['floor'];used={a['floor'] for a in p['consultations']}
    return {'available':floor not in used,'usesRemaining':3-len(used),'advice':[{'floor':a['floor'],'turn':a['turn'],'advice':a['advice']} for a in p['consultations'] if 'advice' in a]}
def parse_decision(text,allow_fairy,available):
    value=json.loads(text)
    if value=={'consult':True} and type(value['consult']) is bool:
        if not allow_fairy or not available:raise ValueError('Fairy unavailable on this floor')
        return None
    return e.parse_actions(text)
def close_pending(p):
    # Interrupted requests are charged once; no silent resubmission of a consumed fairy.
    for c in p['calls']:
        if c.pop('pending',False):
            c['error']='INTERRUPTED';c['interruptedAt']=e.utc();p['errors'].append({'call':c['number'],'error':'INTERRUPTED'})
    for a in p['consultations']:
        if a.pop('pending',False):a['error']='INTERRUPTED';a['interruptedAt']=e.utc()
def streak(p,phase,field):
    n=0
    for c in reversed(p['calls']):
        if c['phase']!=phase:continue
        if not c.get(field):break
        n+=1
    return n

def play(p,game,client,advisor,mode,save):
    close_pending(p)
    game.restore(p['initialObservation'],p['steps'])
    if game.observation!=p['result']:raise ValueError('Checkpoint result mismatch')
    if mode==4 and len({a['floor'] for a in p['consultations']})!=len(p['consultations']):raise ValueError('Repeated fairy floor')
    while p['result']['status'] not in e.TERMINAL and len(p['calls'])<e.CALL_CAP and not p['fatal']:
        phase='journal' if p['pendingJournal'] else 'act'
        user=input_state(p,phase)
        if mode==4:user['navi']=fairy_state(p)
        if mode==5:user['retrospective']=p['retrospective']
        if p['feedback']:user['previousResponseError']=p['feedback']
        if phase=='journal':
            user['batch']=p['pendingJournal']
            if p['journalFeedback']:user['previousJournalError']=p['journalFeedback']
        entry={**copy.deepcopy(user),**client.request_record(user),'number':len(p['calls'])+1,'executedTurns':[],'pending':True}
        with e.LOCK:p['calls'].append(entry);save()
        answer,receipt=client.call(user)
        with e.LOCK:
            entry.update(receipt);entry.pop('pending',None)
            if receipt.get('piModel'):p['executedModel']=receipt['piModel']
            if answer is None:
                p['errors'].append({'call':entry['number'],'error':entry['error']})
                feedback={'kind':'provider','message':entry['error'],'executedTurns':[]}
                p['journalFeedback' if phase=='journal' else 'feedback']=feedback
                if entry['error']=='IDENTITY_ERROR':p['fatal']='IDENTITY_ERROR'
                elif streak(p,phase,'error')>=e.SETTINGS['consecutiveProviderErrorStop']:p['fatal']='PROVIDER_ERROR'
                save();continue
            try:
                if phase=='journal':
                    note=three.parse_journal(answer);entry['writtenLog']=note
                    p['explorerLog']=note;p['journals'].append({'call':entry['number'],'turn':p['result']['turn'],'explorerLog':note})
                    p['pendingJournal']=None;p['journalFeedback']=None;save();continue
                actions=parse_decision(answer,mode==4,mode==4 and user['navi']['available'])
            except (ValueError,TypeError,UnicodeError) as err:
                field='journalValidationError' if phase=='journal' else 'validationError'
                entry[field]='Invalid '+phase+' response; use exact JSON protocol'
                key='invalidJournals' if phase=='journal' else 'invalidActions';p[key]+=1
                p['journalFeedback' if phase=='journal' else 'feedback']={'kind':'validation','message':entry[field],'executedTurns':[]}
                if streak(p,phase,field)>=e.SETTINGS['invalidResponseStop']:p['fatal']='INVALID_JOURNALS' if phase=='journal' else 'INVALID_RESPONSES'
                save();continue
            p['feedback']=None
            if actions is None:
                entry['consultRequested']=True
                consultation={'floor':p['result']['floor'],'turn':p['result']['turn'],'requestCall':entry['number'],'pending':True}
                p['consultations'].append(consultation)
                advisor_input={**input_state(p,'advisor'),'priorAdvice':fairy_state(p)['advice']}
                consultation['input']=advisor_input
                consultation.update(advisor.request_record(advisor_input))
                save()
            else:
                entry['proposedActions']=actions;actual=[]
                for action in actions:
                    before=game.observation
                    if action not in before['legalActions']:
                        p['invalidActions']+=1;entry['validationError']='Action illegal in current observation'
                        p['feedback']={'kind':'validation','message':entry['validationError'],'executedTurns':entry['executedTurns'][:]};break
                    action=next(v for v in before['legalActions'] if v==action)
                    r=game.step(action);after=game.observation
                    step={'call':entry['number'],'before':before,'action':action,'events':r['event']['events'],'after':after}
                    p['steps'].append(step);p['result']=after;entry['executedTurns'].append(after['turn'])
                    actual.append({'turn':after['turn'],'action':action,'events':step['events']})
                    if after['status'] in e.TERMINAL or after['floor']!=before['floor'] or before['visibleMonsters'] or after['visibleMonsters'] or 'Hit a wall' in step['events']:break
                if actual and p['result']['status'] not in e.TERMINAL:
                    p['pendingJournal']={'actionCall':entry['number'],'executedTurns':entry['executedTurns'][:],'actions':actual,'stoppedEarly':len(actual)<len(actions)}
                save()
                if actual:print(p['id'],phase,p['result']['turn'],p['result']['floor'],p['result']['hp'],flush=True)
                continue
        # Advisor is outside the game-state lock; no other actor gets this player's input.
        answer,receipt=advisor.call(advisor_input)
        with e.LOCK:
            consultation.update(receipt);consultation.pop('pending',None)
            if answer is not None:
                try:consultation['advice']=strict_text(answer,'advice',MAX_ADVICE)
                except (ValueError,TypeError,UnicodeError):consultation['error']='INVALID_ADVICE'
            save()
            print(p['id'],'fairy',consultation['floor'],consultation['turn'],consultation.get('error','accepted'),flush=True)
    with e.LOCK:
        p['stopReason']=p['result']['status'] if p['result']['status'] in e.TERMINAL else p['fatal'] or 'CALL_CAP'
        p['repeatedMoves']=count_revisits(p['steps'],p['initialObservation'])
        p['callCounts']={k:sum(c['phase']==k for c in p['calls']) for k in ('act','journal')}
        p['timing']=summarize_timing(p['calls'],p['result']['turn'])
        p['advisorTiming']=summarize_timing(p['consultations'],p['result']['turn'])
        p['usageRecorded']={k:sum(c['usage'][k] for c in p['calls'] if isinstance((c.get('usage') or {}).get(k),(int,float))) if any(isinstance((c.get('usage') or {}).get(k),(int,float)) for c in p['calls']) else None for k in ('input','output','reasoning','cacheRead','cacheWrite','totalTokens')}
        save()

def main():
    ap=argparse.ArgumentParser();ap.add_argument('experiment',type=int,choices=[4,5]);ap.add_argument('--resume',action='store_true');ap.add_argument('--control',action='store_true');ap.add_argument('--seed');args=ap.parse_args()
    mode=args.experiment
    if args.control and mode!=5:ap.error('--control is only for Experiment 5')
    seed=args.seed or ('4172' if mode==4 else '9821')
    if mode==4 and seed!='4172':ap.error('E4 uses E3 seed 4172 for comparability')
    if mode==5 and seed=='4172':ap.error('E5 requires a held-out seed')
    tag=f'experiment-{mode}'+('-control' if args.control else '')
    path=e.ROOT/f'results/{tag}.checkpoint.json'
    if path.exists()!=args.resume:raise RuntimeError('Use --resume only with an existing checkpoint; never silently overwrite real runs')
    selections,omni,ids=load_config();sol=sol_model(omni,ids) if not args.control else None
    prompt=NAVI_PROMPT if mode==4 else RETRO_PLAYER_PROMPT
    settings={**copy.deepcopy(three.SETTINGS),'fairy':{'model':sol,'effort':'max','usesPerFloor':1,'chargedOnAttempt':True,'separateAdvisorCallBudget':3} if mode==4 else None,'retrospective':{'trainingExperiments':[1,2,3],'maxCharacters':MAX_LESSONS,'model':sol,'effort':'max','control':args.control} if mode==5 else None}
    provenance={'experiment':mode,'seed':seed,'difficulty':'hard','prompt':prompt,'settings':settings,'engineScriptSha256':hashlib.sha256(e.engine_source().encode()).hexdigest(),'runnerHash':hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),'arm':'control' if args.control else 'treatment'}
    meta=json.loads(path.read_text()) if args.resume else {**provenance,'schema':'roguemark-independent-v2','startedAt':e.utc(),'sourceRevision':subprocess.check_output(['git','rev-parse','HEAD'],cwd=e.ROOT,text=True).strip(),'piVersion':subprocess.check_output(['pi','--version'],text=True).strip(),'players':[]}
    if any(meta.get(k)!=v for k,v in provenance.items()):raise ValueError('Resume provenance mismatch')
    if meta.get('completedAt'):raise RuntimeError('Experiment already completed')
    prior={p['id']:p for p in meta['players']};secrets=[cfg['apiKey'] for _,_,_,cfg in selections]
    with tempfile.TemporaryDirectory(prefix=tag+'-') as tmp:
        root=pathlib.Path(tmp);jobs=[]
        def save():
            with e.LOCK:atomic(path,meta,secrets)
        try:
            for ident,name,model,cfg in selections:
                client=Client(ident,model,cfg,root,prompt,audit=e.ROOT/f'results/{tag}-{ident}.audit.checkpoint.json')
                game=SeedGame(seed);p=prior.get(ident) or new_record(ident,name,client,game.observation)
                p['settings']=settings
                advisor=Client(ident+'-sol',sol,omni,root,ADVISOR_PROMPT if mode==4 else RETRO_PROMPT,'max',e.ROOT/f'results/{tag}-{ident}-sol.audit.checkpoint.json') if sol else None
                jobs.append((p,game,client,advisor,mode,save))
            meta['players']=[j[0] for j in jobs];save()
            if mode==5 and not args.control:
                for p,_,_,advisor,_,_ in jobs:
                    if p.get('retrospectiveRecord',{}).get('lessons'):continue
                    if p.get('retrospectiveRecord'):raise RuntimeError('Previous retrospective failed or was interrupted; no silent replacement')
                    facts=previous_facts(p['id'])
                    user={'phase':'retrospective','facts':facts}
                    rec={'input':user,**advisor.request_record(user),'pending':True};p['retrospectiveRecord']=rec;save()
                    text,receipt=advisor.call(user);rec.update(receipt);rec.pop('pending',None)
                    try:
                        if text is None:raise ValueError('Retrospective unavailable')
                        rec['lessons']=strict_text(text,'lessons',MAX_LESSONS);p['retrospective']=rec['lessons']
                    except (ValueError,TypeError,UnicodeError):rec['error']='INVALID_OR_FAILED_RETROSPECTIVE';save();raise RuntimeError('Retrospective failed; no controller-generated substitute')
                    save()
            with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
                list(pool.map(lambda j:play(*j),jobs))
            meta['completedAt']=e.utc();save()
            for p in meta['players']:print('RESULT',p['name'],p['stopReason'],{k:p['result'][k] for k in ('turn','floor','relics','hp')},flush=True)
        finally:
            for _,g,*_ in jobs:g.close()
if __name__=='__main__':main()
