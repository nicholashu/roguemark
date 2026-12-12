"""Fair no-skills Pi pilots. Only the lead owns the engine; players receive JSON observations."""
import concurrent.futures,datetime,hashlib,importlib.util,json,os,pathlib,subprocess,tempfile,time,urllib.request
ROOT=pathlib.Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('battle',ROOT/'scripts/battle.py');battle=importlib.util.module_from_spec(spec);spec.loader.exec_module(battle)
PROMPT=battle.PROMPT
MODELS=[('luna','codex/gpt-6-luna'),('deepseek','deepseek/deepseek-flash'),('haiku','claude/claude-haiku-5-5')]
FLAGS=['--no-tools','--no-skills','--no-context-files','--no-extensions','--no-mcp','--no-prompt-templates','--no-themes','--no-session','--offline']
OUTPUT=ROOT/'results/pi-4172.checkpoint.json'

def parse_output(stdout,model):
 messages=[]
 for line in stdout.splitlines():
  try:event=json.loads(line)
  except ValueError:continue
  if event.get('type')=='message_end' and event.get('message',{}).get('role')=='assistant':messages.append(event['message'])
 if len(messages)!=1:raise ValueError('Expected exactly one assistant message; no action executed')
 m=messages[0]
 if m.get('model')!=model or m.get('provider')!='omni':raise ValueError('Pi selected unexpected model/provider')
 if any(x.get('type')=='toolCall' for x in m.get('content',[])):raise ValueError('Unexpected tool request')
 text=''.join(x.get('text','') for x in m.get('content',[]) if x.get('type')=='text')
 return {'piModel':m.get('model'),'api':m.get('api'),'provider':m.get('provider'),'stopReason':m.get('stopReason'),'error':m.get('errorMessage'),'usage':{k:v for k,v in (m.get('usage') or {}).items() if k!='cost'},'response':text}

def actions(text):
 result=json.loads(text)
 if not isinstance(result,dict) or set(result)!= {'actions'} or not isinstance(result['actions'],list) or not 1<=len(result['actions'])<=5:raise ValueError('Invalid action envelope')
 for a in result['actions']:
  if not isinstance(a,dict) or a.get('type') not in ['move','heal','wait'] or set(a)!=({'type','dir'} if a['type']=='move' else {'type'}):raise ValueError('Invalid action object')
  if a['type']=='move' and (type(a['dir']) is not int or not 0<=a['dir']<=3):raise ValueError('Invalid direction')
 return result['actions']

class Player:
 def __init__(self,ident,model,cfg,directory):
  self.model=model;self.recent=[];self.invalid_streak=0
  self.p={'id':ident,'name':{'luna':'GPT 6 Luna','deepseek':'DeepSeek V4.1 Flash','haiku':'Haiku 5.5'}[ident],'requestedModel':model,'calls':[],'steps':[],'invalidActions':0,'errors':[]}
  self.proc=subprocess.Popen(['node',str(ROOT/'scripts/engine.cjs')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
  self.obs=self.engine()['observation'];self.p['initialObservation']=self.obs
  self.dir=directory/ident;self.dir.mkdir();self.agent=self.dir/'agent';self.agent.mkdir(mode=0o700);self.work=self.dir/'empty';self.work.mkdir()
  m=next(m for m in cfg['models'] if m['id']==model)
  # The same built-in Pi adapter replaces the integration extension for all three.
  m={**m,'api':'openai-completions','maxTokens':8192,'compat':{**m.get('compat',{}),'supportsStore':True,'maxTokensField':'max_tokens'}}
  path=self.agent/'models.json';path.write_text(json.dumps({'providers':{'omni':{'baseUrl':cfg['baseUrl'],'apiKey':cfg['apiKey'],'api':'openai-completions','models':[m]}}}));path.chmod(0o600)
  (self.agent/'settings.json').write_text(json.dumps({'retry':{'enabled':False},'compaction':{'enabled':False}}))
 def engine(self,action=None):
  self.proc.stdin.write(json.dumps({'action':action})+'\n');self.proc.stdin.flush();r=json.loads(self.proc.stdout.readline())
  if 'error' in r:raise ValueError(r['error'])
  return r
 def call(self):
  user={'observation':self.obs,'recent':self.recent[-8:]}
  command=['pi','--agent-dir',str(self.agent),*FLAGS,'--provider','omni','--model',self.model,'--thinking','low','--system-prompt',PROMPT,'--mode','json','--print',json.dumps(user,separators=(',',':'))]
  start=time.monotonic();entry={'number':len(self.p['calls'])+1,'observation':self.obs,'recent':self.recent[-8:],'executedTurns':[]}
  try:
   r=subprocess.run(command,cwd=self.work,capture_output=True,text=True,timeout=90)
   entry.update(parse_output(r.stdout,self.model));entry['processExitCode']=r.returncode
   if entry.get('error') or entry.get('stopReason')=='error':self.p['errors'].append({'call':entry['number'],'error':entry.get('error') or 'Pi provider error'});return
   try:entry['proposedActions']=actions(entry.pop('response'));self.invalid_streak=0
   except (ValueError,TypeError):
    entry['validationError']='Invalid structured action response';self.p['invalidActions']+=1;self.invalid_streak+=1
    if self.invalid_streak>=3:self.p['errors'].append({'call':entry['number'],'error':'Three consecutive invalid responses'})
    return
   for action in entry['proposedActions']:
    if action not in self.obs['legalActions']:
     self.p['invalidActions']+=1;entry['validationError']='Action illegal in current observation';break
    before=self.obs;r=self.engine(action);self.obs=r['observation'];step={'call':entry['number'],'before':before,'action':action,'events':r['event']['events'],'after':self.obs}
    self.p['steps'].append(step);entry['executedTurns'].append(self.obs['turn']);self.recent.append({'turn':self.obs['turn'],'action':action,'events':step['events'],'position':[self.obs['x'],self.obs['y']]})
    print(self.p['id'],'Pi call',entry['number'],'turn',self.obs['turn'],'HP',self.obs['hp'],flush=True)
    if self.finished() or self.obs['floor']!=before['floor'] or before['visibleMonsters'] or self.obs['visibleMonsters'] or 'Hit a wall' in step['events']:break
  except subprocess.TimeoutExpired:self.p['errors'].append({'call':entry['number'],'error':'Pi timed out at 90 seconds'})
  except Exception as e:self.p['errors'].append({'call':entry['number'],'error':str(e)})
  finally:
   entry['seconds']=time.monotonic()-start;self.p['calls'].append(entry)
 def finished(self):return self.obs['turn']>=60 or self.obs['status'] in ['DEAD','ESCAPED','TIMEOUT'] or bool(self.p['errors']) or len(self.p['calls'])>=60
 def finish(self,preflight_failed):
  self.p['result']=self.obs;self.p['stopReason']='ERROR' if self.p['errors'] else 'PREFLIGHT_STOP' if preflight_failed else self.obs['status'] if self.obs['status'] in ['DEAD','ESCAPED','TIMEOUT'] else 'PILOT_CAP' if self.obs['turn']>=60 else 'CALL_CAP'
  positions={(1,self.p['initialObservation']['x'],self.p['initialObservation']['y'])};repeats=0
  for s in self.p['steps']:
   a,b=s['before'],s['after'];pos=(b['floor'],b['x'],b['y'])
   if s['action']['type']=='move' and (a['floor'],a['x'],a['y'])!=pos:repeats+=pos in positions;positions.add(pos)
  self.p['repeatedMoves']=repeats;self.proc.terminate();self.proc.wait()

def main():
 cfg=json.loads((pathlib.Path.home()/'.pi/agent/models.json').read_text())['providers']['omni']
 req=urllib.request.Request(cfg['baseUrl']+'/v1/models',headers={'Authorization':'Bearer '+cfg['apiKey']})
 catalog=json.load(urllib.request.urlopen(req,timeout=20))['data'];available={m['id'] for m in catalog}
 if any(model not in available for _,model in MODELS):raise RuntimeError('Required exact model absent from live gateway catalog')
 meta={'schema':'dungeon-pi-v1','seed':'4172','difficulty':'hard','sourceRevision':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),'engineScriptSha256':hashlib.sha256((ROOT/'index.html').read_text().split('<script>')[1].split('</script>')[0].encode()).hexdigest(),'startedAt':datetime.datetime.now(datetime.timezone.utc).isoformat(),'piVersion':subprocess.check_output(['pi','--version'],text=True).strip(),'prompt':PROMPT,'settings':{'harness':'Pi CLI','api':'openai-completions','thinking':'low','maxTokens':8192,'temperature':'provider default; omitted for all','compat':{'supportsStore':True,'maxTokensField':'max_tokens'},'flags':FLAGS,'contextPolicy':'new ephemeral Pi process per call, supplied prompt and current observation plus last 8 executed actions/events','turnCap':60,'callCap':60,'timeoutSeconds':90,'retry':False},'players':[]}
 with tempfile.TemporaryDirectory(prefix='dungeon-fair-pi-') as td:
  players=[Player(i,m,cfg,pathlib.Path(td)) for i,m in MODELS]
  def save():
   meta['players']=[p.p for p in players];OUTPUT.write_text(json.dumps(meta,indent=2).replace(cfg['apiKey'],'[REDACTED]'))
  try:
   with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:list(pool.map(lambda p:p.call(),players))
   save();failed=any(p.p['errors'] or not p.p['steps'] for p in players)
   if not failed:
    # One concurrent call per active player each round; no player sees another's state.
    while any(not p.finished() for p in players):
     with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:list(pool.map(lambda p:p.call(),[p for p in players if not p.finished()]))
     save()
   for p in players:p.finish(failed)
   meta['completedAt']=datetime.datetime.now(datetime.timezone.utc).isoformat();meta['preflightPassed']=not failed;save()
   for p in players:print(p.p['id'],p.p['stopReason'],p.obs['turn'],p.p['errors'],flush=True)
  finally:
   for p in players:
    if p.proc.poll() is None:p.proc.terminate();p.proc.wait()
if __name__=='__main__':main()
