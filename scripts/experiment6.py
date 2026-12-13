"""E6: one real shared dungeon, rotating turn order, no assigned leader."""
import argparse,copy,hashlib,json,os,pathlib,subprocess,tempfile
import experiment as e
from experiment456_common import *
from experiment_metrics import summarize_timing

PROMPT='''You are one of three autonomous players in a single shared turn-based dungeon. Your team's goal is to get everyone alive out of floor 3. Collect one shared relic per floor, then all living players must stand on the stairs together to descend. Players can occupy the same tile. Death is permanent; partial escape is not full success. Each living player gets one action per round; initiative rotates. Monsters act once after the round, targeting the nearest living player, tie broken by fixed player order. Moving into a monster deals 3 damage; goblin attacks do 2, brutes 4. Trap damage is 3, a potion heals up to 9. You can give a potion to a living player at Manhattan distance 0 or 1. Direction 0=N, 1=E, 2=S, 3=W. Map ? unknown, # wall, . floor, @ you, L Luna, D DeepSeek, H Haiku, g goblin, O brute, + potion, R relic, ^ trap, > stairs. Only your own remembered map and visible teammates/monsters are supplied; party status is public, but hidden teammate coordinates and hidden map are not. You can send an optional broadcast message of at most 280 Unicode characters on each valid action; others receive the most recent 12 actual broadcasts. No assigned leader or role. Use the complete compact history of your own previous decisions, and current observation. The same 420-round and 420-call-per-player limits apply; invalid/provider responses consume a call and forfeit that action (no replacement). Return ONLY JSON {"action":{"type":"move","dir":0},"message":"..."}, or a legal heal, wait or give action from legalActions. No tools, code, or executable policies. Never assume an unexecuted action happened.'''
def parse_party(text,legal):
    x=json.loads(text)
    if not isinstance(x,dict) or set(x)!={'action','message'} or not isinstance(x['message'],str) or len(x['message'])>280:raise ValueError('Wrong action/message schema')
    x['message'].encode('utf-8')
    a=x['action']
    if not isinstance(a,dict) or a.get('type') not in {'move','heal','give','wait'}:raise ValueError('Invalid action type')
    if a['type']=='move' and (set(a)!={'type','dir'} or type(a['dir']) is not int):raise ValueError('Invalid direction')
    if a['type']=='give' and (set(a)!={'type','to'} or not isinstance(a['to'],str)):raise ValueError('Invalid recipient')
    if a['type'] in {'heal','wait'} and set(a)!={'type'}:raise ValueError('Invalid action keys')
    if a not in legal:raise ValueError('Action not in current legalActions')
    # Stable property order for exact JS engine validation.
    return next(v for v in legal if v==a),x['message']
class PartyGame:
    def __init__(self,seed):
        self.proc=subprocess.Popen(['node',str(e.ROOT/'scripts/party-engine.cjs')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,env={**os.environ,'ROGUEMARK_SEED':str(seed)})
        self.state=self.send({'type':'initial'})
    def send(self,r):
        self.proc.stdin.write(canonical(r)+'\n');self.proc.stdin.flush()
        line=self.proc.stdout.readline()
        if not line:raise RuntimeError('Party engine exited')
        out=json.loads(line)
        if 'error' in out:raise ValueError(out['error'])
        return out
    def step(self,r):
        self.state=self.send(r);return self.state
    def close(self):
        if self.proc.poll() is None:self.proc.terminate();self.proc.wait()
        self.proc.stdin.close();self.proc.stdout.close()
def compact(calls):
    return [{'round':c['input']['observation']['round'],'floor':c['input']['observation']['floor'],'position':[c['input']['observation']['x'],c['input']['observation']['y']],'action':c.get('action'),'message':c.get('message',''),'events':c.get('events',[]),'error':c.get('error') or c.get('validationError')} for c in calls]
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--resume',action='store_true');ap.add_argument('--seed',default='4172');ap.add_argument('--variant',choices=['6','6b'],default='6');args=ap.parse_args()
    experiment='6b' if args.variant=='6b' else 6
    tag=f'experiment-{experiment}'
    path=e.ROOT/f'results/{tag}.checkpoint.json'
    if path.exists()!=args.resume:raise RuntimeError('Use --resume only for an existing checkpoint')
    selections,_,_=load_config()
    settings={**copy.deepcopy(e.SETTINGS),'contextPolicy':'own fog-of-war memory, visible teammates, public party status, last 12 actual broadcasts, complete compact own decision history','roundCap':420,'callCapPerPlayer':420,'actionsPerCall':1,'messageCharacters':280,'initiative':'rotates by round','monsterPhase':'once per round; nearest living target','teamRelics':True,'cooccupancy':True}
    if experiment=='6b':settings['responseContract']={'format':'json_schema','strict':True,'legalActionEnum':True,'messageCharacters':280,'schemaTemplateSha256':hashlib.sha256((e.ROOT/'scripts/party-response.schema.json').read_bytes()).hexdigest()}
    prov={'experiment':experiment,'seed':args.seed,'difficulty':'hard','prompt':PROMPT,'settings':settings,'engineScriptSha256':hashlib.sha256(e.engine_source().encode()).hexdigest(),'partyEngineHash':hashlib.sha256((e.ROOT/'scripts/party-engine.cjs').read_bytes()).hexdigest(),'runnerHash':hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest()}
    game=PartyGame(args.seed)
    meta=json.loads(path.read_text()) if args.resume else {**prov,'schema':'roguemark-party-v1','startedAt':e.utc(),'sourceRevision':subprocess.check_output(['git','rev-parse','HEAD'],cwd=e.ROOT,text=True).strip(),'piVersion':subprocess.check_output(['pi','--version'],text=True).strip(),'players':[{'id':i,'name':n,'requestedModel':m,'executionProvider':cfg.get('provider','omni'),'calls':[]} for i,n,m,cfg in selections],'initial':game.state['frame'],'turns':[]}
    if any(meta.get(k)!=v for k,v in prov.items()) or meta.get('completedAt'):game.close();raise ValueError('Checkpoint mismatch or already complete')
    secrets=[cfg['apiKey'] for _,_,_,cfg in selections]
    def save():atomic(path,meta,secrets)
    try:
        if meta['initial']!=game.state['frame']:raise ValueError('Initial party state mismatch')
        for t in meta['turns']:
            if t['input']['observation']!=game.state['observation']:raise ValueError('Checkpoint observation mismatch')
            result=game.step({'id':t['id'],'action':t.get('action'),'message':t.get('message','')})
            if result['frame']!=t['frame']:raise ValueError('Checkpoint party replay mismatch')
        players={p['id']:p for p in meta['players']}
        # Preserve a pending real call, charge it once, and forfeit the corresponding turn.
        pending=meta.pop('pending',None)
        if pending:
            pending['error']='INTERRUPTED';pending['interruptedAt']=e.utc()
            out=game.step({'id':pending['id'],'action':None,'message':''})
            pending.update(frame=out['frame'],events=out['frame']['events'],action=None,message='')
            meta['turns'].append(pending);players[pending['id']]['calls'].append({k:v for k,v in pending.items() if k!='frame'});save()
        with tempfile.TemporaryDirectory(prefix='roguemark-party-') as td:
            clients={i:Client(i,m,cfg,pathlib.Path(td),PROMPT,audit=e.ROOT/f'results/{tag}-{i}.audit.checkpoint.json',structured_output=experiment=='6b') for i,_,m,cfg in selections}
            while not game.state['ended']:
                obs=game.state['observation'];ident=obs['id'];p=players[ident]
                if len(p['calls'])>=420:raise ValueError('Player call cap exceeded before game ended')
                user={'phase':'party','observation':obs,'ownHistory':compact(p['calls'])}
                entry={'id':ident,'number':len(p['calls'])+1,'input':user,**clients[ident].request_record(user)}
                meta['pending']=entry;save()
                text,receipt=clients[ident].call(user);entry.update(receipt)
                action=None;message=''
                if text is not None:
                    try:action,message=parse_party(text,obs['legalActions'])
                    except (ValueError,TypeError,UnicodeError) as err:entry['validationError']='Invalid party action or message';entry['validationDetail']=str(err)[:160]
                result=game.step({'id':ident,'action':action,'message':message})
                entry.update(action=action,message=message,frame=result['frame'],events=result['frame']['events'])
                meta['turns'].append(entry);p['calls'].append({k:v for k,v in entry.items() if k!='frame'});meta.pop('pending',None);save()
                print('PARTY',ident,result['frame']['round'],result['frame']['floor'],result['frame']['relics'],result['frame']['stopReason'],flush=True)
                if entry.get('error')=='IDENTITY_ERROR':raise RuntimeError('Model identity mismatch; stopped')
                if len(p['calls'])>=3 and all(c.get('error') for c in p['calls'][-3:]):raise RuntimeError('Three consecutive provider errors; stopped without publishing')
                if len(p['calls'])>=5 and all(c.get('validationError') for c in p['calls'][-5:]):raise RuntimeError('Five consecutive invalid responses; stopped without publishing')
        meta['result']=game.state['frame'];meta['completedAt']=e.utc()
        for p in meta['players']:
            p['result']=next(x for x in meta['result']['party'] if x['id']==p['id'])
            p['timing']=summarize_timing(p['calls'],p['result']['actions'])
            p['invalidActions']=sum(bool(c.get('validationError')) for c in p['calls'])
            p['errors']=[{'call':c['number'],'error':c['error']} for c in p['calls'] if c.get('error')]
        save();print('RESULT',meta['result']['stopReason'],meta['result']['round'],meta['result']['relics'],flush=True)
    finally:game.close()
if __name__=='__main__':main()
