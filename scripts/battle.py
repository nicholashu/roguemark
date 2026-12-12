"""Bounded, tool-free real model calls. Credentials remain outside this repository."""
import sys, concurrent.futures, datetime, hashlib, json, pathlib, subprocess, time, urllib.request, urllib.error
ROOT=pathlib.Path(__file__).resolve().parents[1]
PROMPT='''You are playing a turn-based dungeon. Retrieve each floor's relic R, then walk onto stairs > to descend; escape floor 3. Permanent death. You attack by moving toward an adjacent monster, dealing 3 damage. Monsters move when within Manhattan distance 4 and attack when adjacent: goblins deal 2, brutes 4 in this hard game. A potion heals up to 9 HP and consumes a turn; traps ^ deal 3. Items are picked up by walking onto them. You start with 20 HP and 1 potion. Every action consumes a turn, including wait and blocked movement. Directions: 0 north (y-1), 1 east (x+1), 2 south (y+1), 3 west (x-1). Coordinates start at (0,0) top left. Map: ? unknown, # wall, . floor, @ you, g goblin, O brute, + potion, R relic, ^ trap, > stairs. Map includes remembered tiles/items; visibleMonsters contains current visible monsters with HP. Stairs are supplied only once observed. No hidden information is available. Maximize escape, then relics, floor and survival. You have a 60-turn pilot budget. Respond with ONLY JSON: {"actions":[{"type":"move","dir":0}]} or heal/wait objects without dir. Choose 1 to 5 explicit actions; each must be legal when executed. Execution stops early on any visible monster, blocked action, terminal state or changed floor. No code, tools, policy or explanation. Each call has the same prompt, current observation and up to 8 recent actions/events; no other conversation context.'''
SETTINGS={'reasoning_effort':'low','max_tokens':8192,'stream':True,'store':False}
MODELS=[('luna','codex/gpt-6-luna','gpt-6-luna'),('deepseek','deepseek/deepseek-flash','deepseek-flash'),('haiku','claude/claude-haiku-5-5','claude-haiku-5-5')]
if len(sys.argv)>1: MODELS=[x for x in MODELS if x[0] in sys.argv[1:]]
def main():
 cfg=json.loads((pathlib.Path.home()/'.pi/agent/models.json').read_text())['providers']['omni']
 headers={'Authorization':'Bearer '+cfg['apiKey'],'Content-Type':'application/json'}
 req=urllib.request.Request(cfg['baseUrl']+'/v1/models',headers=headers)
 catalog=json.load(urllib.request.urlopen(req,timeout=20))['data']
 selected=[m for m in catalog if m['id'] in [x[1] for x in MODELS]]
 if len(selected)!=len(MODELS): raise RuntimeError('Required models unavailable')
 meta={'schema':'dungeon-real-v1','seed':'4172','difficulty':'hard','sourceRevision':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),'engineSha256':hashlib.sha256((ROOT/'index.html').read_bytes()).hexdigest(),'startedAt':datetime.datetime.now(datetime.timezone.utc).isoformat(),'prompt':PROMPT,'settings':SETTINGS,'turnCap':60,'callCap':80,'contextPolicy':'stateless current observation plus last 8 executed actions/events','catalog':selected,'limits':['Upstream model identity is gateway-reported, not independently attested.','No verified billing/cost data.','Single seed and bounded pilot; not a general model ranking.'],'players':[]}
 def play(spec):
  ident,model,expected=spec
  proc=subprocess.Popen(['node',str(ROOT/'scripts/engine.cjs')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
  def engine(action=None):
   proc.stdin.write(json.dumps({'action':action})+'\n');proc.stdin.flush()
   r=json.loads(proc.stdout.readline())
   if 'error' in r: raise RuntimeError(r['error'])
   return r
  player={'id':ident,'requestedModel':model,'calls':[],'steps':[],'invalidActions':0,'errors':[]}
  obs=engine()['observation'];player['initialObservation']=obs;recent=[]
  try:
   for callno in range(80):
    if obs['turn']>=60 or obs['status'] in ['DEAD','ESCAPED','TIMEOUT']:break
    user={'observation':obs,'recent':recent[-8:]}
    body={'model':model,'messages':[{'role':'system','content':PROMPT},{'role':'user','content':json.dumps(user,separators=(',',':'))}],**SETTINGS}
    native=ident=='luna'
    if native:body={'model':model,'instructions':PROMPT,'input':[{'role':'user','content':json.dumps(user,separators=(',',':'))}],'reasoning':{'effort':'low'},'max_output_tokens':8192,'store':False,'stream':True}
    start=time.monotonic()
    try:
     request=urllib.request.Request(cfg['baseUrl']+('/v1/responses' if native else '/v1/chat/completions'),headers=headers,data=json.dumps(body).encode())
     with urllib.request.urlopen(request,timeout=90) as response:
      chunks=[];returned=None;usage=None;finish=None
      for line in response:
       if not line.startswith(b'data: '):continue
       payload=line[6:].strip()
       if payload==b'[DONE]':break
       event=json.loads(payload)
       if event.get('type')=='response.output_text.delta':chunks.append(event.get('delta',''))
       if event.get('response'):
        rr=event['response'];returned=rr.get('model') or returned;usage=rr.get('usage') or usage
        if rr.get('status')=='completed':finish='stop'
       if event.get('error'):raise RuntimeError('Gateway streaming error')
       returned=event.get('model') or returned;usage=event.get('usage') or usage
       for choice in event.get('choices',[]):
        chunks.append(choice.get('delta',{}).get('content') or '')
        finish=choice.get('finish_reason') or finish
      answer={'model':returned,'usage':usage,'choices':[{'message':{'content':''.join(chunks)},'finish_reason':finish}]}
    except urllib.error.HTTPError as e:
     # Do not publish arbitrary upstream error bodies.
     detail={}
     try:
      err=json.loads(e.read()).get('error',{});detail={k:err.get(k) for k in ['message','type','code']}
     except Exception:pass
     player['errors'].append({'call':callno+1,'error':'HTTP '+str(e.code),'detail':detail,'seconds':time.monotonic()-start});break
    except Exception as e:
     player['errors'].append({'call':callno+1,'error':type(e).__name__,'seconds':time.monotonic()-start});break
    content=answer.get('choices',[{}])[0].get('message',{}).get('content')
    call={'number':callno+1,'observation':obs,'recent':recent[-8:],'returnedModel':answer.get('model'),'seconds':time.monotonic()-start,'usage':answer.get('usage'),'finishReason':answer.get('choices',[{}])[0].get('finish_reason'),'response':content,'executedTurns':[]}
    player['calls'].append(call)
    (ROOT/'results'/f'{ident}.checkpoint.json').write_text(json.dumps(player))
    if answer.get('model') not in [model,expected]:
     player['errors'].append({'call':callno+1,'error':'Unexpected model identifier; no action executed'});break
    try:
     result=json.loads(content)
     assert set(result)=={'actions'} and isinstance(result['actions'],list) and 1<=len(result['actions'])<=5
     for a in result['actions']:
      assert isinstance(a,dict) and a.get('type') in ['move','heal','wait']
      assert set(a)==({'type','dir'} if a['type']=='move' else {'type'})
      if a['type']=='move':assert type(a['dir']) is int and 0<=a['dir']<=3
    except (ValueError,TypeError,AssertionError):
     player['invalidActions']+=1;call['validationError']='Invalid structured action response'
     if len(player['calls'])>=3 and all(c.get('validationError') for c in player['calls'][-3:]):
      player['errors'].append({'call':callno+1,'error':'Three consecutive invalid responses; stopped for budget control'});break
     continue
    for action in result['actions']:
     if action not in obs['legalActions']:
      player['invalidActions']+=1;call['validationError']='Action illegal in current observation';break
     before=obs;step=engine(action);obs=step['observation']
     entry={'call':callno+1,'before':before,'action':action,'events':step['event']['events'],'after':obs,'engineEvent':step['event']}
     player['steps'].append(entry);call['executedTurns'].append(obs['turn']);recent.append({'turn':obs['turn'],'action':action,'events':entry['events'],'position':[obs['x'],obs['y']]})
     print(ident,'call',callno+1,'turn',obs['turn'],'HP',obs['hp'],'floor',obs['floor'],flush=True)
     if obs['turn']>=60 or obs['status'] in ['DEAD','ESCAPED','TIMEOUT'] or obs['floor']!=before['floor'] or before['visibleMonsters'] or obs['visibleMonsters'] or 'Hit a wall' in entry['events']:break
    (ROOT/'results'/f'{ident}.checkpoint.json').write_text(json.dumps(player))
  finally:
   proc.terminate();proc.wait()
  player['result']=obs
  player['stopReason']='error' if player['errors'] else obs['status'] if obs['status'] in ['DEAD','ESCAPED','TIMEOUT'] else 'PILOT_CAP'
  positions=set();repeats=0
  for step in player['steps']:
   a,b=step['before'],step['after'];p=(b['floor'],b['x'],b['y'])
   if step['action']['type']=='move' and (a['x'],a['y'],a['floor'])!= (b['x'],b['y'],b['floor']):
    repeats+=p in positions;positions.add(p)
  player['repeatedMoves']=repeats
  (ROOT/'results'/f'{ident}.checkpoint.json').write_text(json.dumps(player))
  return player
 with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:meta['players']=list(pool.map(play,MODELS))
 meta['completedAt']=datetime.datetime.now(datetime.timezone.utc).isoformat()
 (ROOT/('results/battle-4172'+('-'+ '-'.join(x[0] for x in MODELS) if len(MODELS)!=3 else '')+'.json')).write_text(json.dumps(meta,indent=2)+'\n')
 for p in meta['players']:print(p['id'],p['stopReason'],p['result']['turn'],p['errors'],flush=True)
if __name__=='__main__':main()
