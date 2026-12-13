"""Shared, auditable real-model transport for RogueMark E4–6. No policy fallback."""
import copy,hashlib,json,os,pathlib,subprocess,tempfile,time,urllib.request
import experiment as base

SOL='codex/gpt-6.2-sol'
MAX_ADVICE=1000
MAX_LESSONS=1200
def digest(x):
    return hashlib.sha256(json.dumps(x,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
def canonical(x):
    return json.dumps(x,ensure_ascii=False,separators=(',',':'))
def party_response_schema(legal):
    if not legal:raise ValueError('No legal party actions')
    schema=json.loads((base.ROOT/'scripts/party-response.schema.json').read_text())
    schema['properties']['action']['anyOf']=[{'type':'object','properties':{k:{'type':'integer' if type(v) is int else 'string','enum':[v]} for k,v in action.items()},'required':list(action),'additionalProperties':False} for action in legal]
    return schema
def load_config():
    omni=json.loads((pathlib.Path.home()/'.pi/agent/models.json').read_text())['providers']['omni']
    key=os.environ.get('DEEPSEEK_API_KEY')
    if not key:
        keyfile=pathlib.Path('/tmp/dungeon-deepseek-direct.key')
        if keyfile.exists():key=keyfile.read_text().strip()
        else:
            auth=json.loads((pathlib.Path.home()/'.pi/agent/auth.json').read_text()).get('deepseek',{})
            if auth.get('type')=='api_key':key=auth.get('key') or auth.get('apiKey')
    if not key or not omni.get('apiKey'):raise RuntimeError('Missing configured provider credentials')
    def catalog(url,key):
        req=urllib.request.Request(url,headers={'Authorization':'Bearer '+key})
        with urllib.request.urlopen(req,timeout=20) as r:return {m['id'] for m in json.load(r)['data']}
    ids=catalog(omni['baseUrl'].rstrip('/')+'/v1/models',omni['apiKey'])
    required={'codex/gpt-6-luna','claude/claude-haiku-5-5'}
    if not required<=ids:raise RuntimeError('Requested OmniRoute player models unavailable')
    if 'deepseek-flash' not in catalog('https://api.deepseek.com/models',key):raise RuntimeError('Direct DeepSeek Flash unavailable')
    m=next(m for m in omni['models'] if m['id']=='deepseek/deepseek-flash-low')
    direct={'provider':'deepseek-direct','baseUrl':'https://api.deepseek.com','apiKey':key,'models':[{**m,'id':'deepseek-flash','compat':{**m.get('compat',{}),'supportsDeveloperRole':False}}]}
    selections=[('luna','GPT 6 Luna','codex/gpt-6-luna',omni),('deepseek','DeepSeek V4.1 Flash','deepseek-flash',direct),('haiku','Haiku 5.5','claude/claude-haiku-5-5',omni)]
    return selections,omni,ids
def sol_model(cfg,ids):
    # Use exact configured model; do not silently substitute a different family.
    for model in [SOL,SOL+'-max']:
        if model in ids and any(m['id']==model for m in cfg['models']):return model
    raise RuntimeError('Sol 6.2 is not configured; no advisor substituted')
class Client:
    def __init__(self,ident,model,cfg,root,prompt,effort='low',audit=None,structured_output=False):
        self.model=model;self.provider=cfg.get('provider','omni');self.prompt=prompt;self.effort=effort
        self.structured_output=structured_output
        self.api='openai-responses' if structured_output and self.provider=='deepseek-direct' else 'openai-completions'
        self.agent=root/ident/'agent';self.agent.mkdir(parents=True,mode=0o700)
        self.work=root/ident/'empty';self.work.mkdir()
        m=next(m for m in cfg['models'] if m['id']==model)
        m={**m,'api':self.api,'maxTokens':base.MAX_TOKENS,'compat':{**m.get('compat',{}),**base.SETTINGS['compat']}}
        f=self.agent/'models.json'
        f.write_text(canonical({'providers':{self.provider:{'baseUrl':cfg['baseUrl'],'apiKey':cfg['apiKey'],'api':self.api,'models':[m]}}}));f.chmod(0o600)
        (self.agent/'settings.json').write_text(canonical({'retry':{'enabled':False},'compaction':{'enabled':False}}))
        self.audit=audit
        self.secrets=[cfg['apiKey']]
        self.env={**os.environ,'NODE_OPTIONS':(os.environ.get('NODE_OPTIONS','')+' --import='+str(base.ROOT/'scripts/audit-experiments456.mjs')).strip(),'ROGUE_ENDPOINT':cfg['baseUrl'].rstrip('/')+'/chat/completions','ROGUE_MODEL':model,'ROGUE_EFFORT':effort,'ROGUE_AUDIT':str(audit)}
        self.env['ROGUE_API']=self.api
        self.env['ROGUE_PARTY_SCHEMA']='1' if structured_output else '0'
        if self.api=='openai-responses':self.env['ROGUE_ENDPOINT']=cfg['baseUrl'].rstrip('/')+'/responses'
    def request_record(self,user):
        record={'startedAt':base.utc(),'inputHash':digest(user),'model':self.model,'provider':self.provider,'reasoningEffort':self.effort}
        if self.structured_output:
            if user.get('phase')!='party':raise ValueError('Party schema is only for party calls')
            record['responseSchemaSha256']=digest(party_response_schema(user['observation']['legalActions']))
        return record
    def call(self,user):
        command=['pi','--agent-dir',str(self.agent),*base.FLAGS,'--provider',self.provider,'--model',self.model,'--thinking',self.effort,'--system-prompt',self.prompt,'--mode','json','--print',canonical(user)]
        start=time.monotonic()
        record=self.request_record(user)
        try:
            # The audit wrapper validates the actual outgoing request, and hashes its user input.
            env={**self.env,'ROGUE_INPUT_HASH':record['inputHash']}
            raw=subprocess.run(command,cwd=self.work,capture_output=True,text=True,timeout=base.TIMEOUT,env=env)
            answer=base.parse_pi(raw.stdout,self.model,self.provider)
            text=answer.pop('text');record.update(answer)
            record['processExitCode']=raw.returncode
            if record.get('error') or record.get('stopReason')=='error' or raw.returncode:raise RuntimeError('Provider or Pi error')
            return text,record
        except Exception as err:
            # No stderr, headers, URLs, or raw provider response in public records.
            record['error']='TIMEOUT' if isinstance(err,subprocess.TimeoutExpired) else 'IDENTITY_ERROR' if 'Unexpected Pi model' in str(err) or 'tool request' in str(err) else 'PROVIDER_ERROR'
            return None,record
        finally:
            record['seconds']=time.monotonic()-start
def atomic(path,value,secrets=()):
    data=canonical(value)
    for secret in secrets:
        if secret:data=data.replace(secret,'[REDACTED]')
    temp=path.with_suffix('.tmp');temp.write_text(data+'\n');temp.chmod(0o600);temp.replace(path)
def strict_text(text,field,limit):
    value=json.loads(text)
    if not isinstance(value,dict) or set(value)!={field} or not isinstance(value[field],str) or not 0<len(value[field])<=limit:raise ValueError('Invalid '+field+' response')
    value[field].encode('utf-8')
    return value[field]
def count_revisits(steps,initial):
    seen={(initial['floor'],initial['x'],initial['y'])};n=0
    for s in steps:
        a,b=s['before'],s['after'];pos=(b['floor'],b['x'],b['y'])
        if s['action']['type']=='move' and pos!=(a['floor'],a['x'],a['y']):
            n+=pos in seen;seen.add(pos)
    return n
