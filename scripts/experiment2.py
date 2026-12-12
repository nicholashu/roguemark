"""Experiment 2: real Pi decisions with each player's complete compact turn history."""
import argparse,concurrent.futures,copy,hashlib,json,os,pathlib,subprocess,tempfile,urllib.request
import experiment as e

CHECKPOINT=e.ROOT/'results/experiment-2.checkpoint.json'
CONTEXT='new ephemeral Pi process per call; shared prompt, current fog-of-war observation, last 8 detailed executed actions/events, complete compact own-turn history, and previous invalid/provider feedback'
PROMPT=e.PROMPT.replace('Each call has this same prompt, current observation and up to 8 recent executed actions/events, with no other conversation context.', 'Each call has this same prompt, current observation, up to 8 recent detailed executed actions/events, and your complete compact history, with no other conversation context. Each history row is [turn,floor,x,y,action,hp,potions,relics,events], recording the observed result after that turn. Action is N/E/S/W/heal/wait. The history contains only your own executed turns and observed events.')
SETTINGS={**copy.deepcopy(e.SETTINGS),'contextPolicy':CONTEXT,'historyPolicy':'all executed own turns; compact rows [turn,floor,x,y,action,hp,potions,relics,events]'}

def compact_history(steps):
    rows=[]
    for step in steps:
        o=step['after'];a=step['action'];action='NESW'[a['dir']] if a['type']=='move' else a['type']
        rows.append([o['turn'],o['floor'],o['x'],o['y'],action,o['hp'],o['potions'],o['relics'],step['events']])
    return rows

class HistoryPlayer(e.Player):
    def user_input(self):
        return {**super().user_input(),'history':compact_history(self.p['steps'])}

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
    meta=json.loads(CHECKPOINT.read_text()) if args.resume else dict(schema='dungeon-pi-v1',experiment=2,seed='4172',difficulty='hard',sourceRevision=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),engineScriptSha256=source,harnessSha256=hashlib.sha256(pathlib.Path(e.__file__).read_bytes()).hexdigest(),experimentRunnerSha256=hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),startedAt=e.utc(),piVersion=subprocess.check_output(['pi','--version'],text=True).strip(),prompt=PROMPT,settings=SETTINGS,players=[])
    assert meta['prompt']==PROMPT and meta['settings']==SETTINGS and meta['engineScriptSha256']==source
    prior={p['id']:p for p in meta['players']}
    with tempfile.TemporaryDirectory(prefix='dungeon-experiment-2-') as td:
        players=[]
        for ident,name,model,cfg in selections:
            player=HistoryPlayer(ident,name,model,cfg,pathlib.Path(td),prior.get(ident))
            transport=cfg.get('provider','omni');player.p['executionProvider']=transport
            player.p['transportSettings']={'reasoningEffort':'low','route':'direct official API' if transport=='deepseek-direct' else 'OmniRoute; same connection as Experiment 1'}
            audit=e.ROOT/f'results/experiment-2-{ident}.audit.checkpoint.json'
            player.env={**os.environ,'NODE_OPTIONS':(os.environ.get('NODE_OPTIONS','')+' --import='+str(e.ROOT/'scripts/audit-game-requests.mjs')).strip(),'DUNGEON_EXPECTED_ENDPOINT':cfg['baseUrl'].rstrip('/')+'/chat/completions','DUNGEON_EXPECTED_MODEL':model,'DUNGEON_TRANSPORT':transport,'DUNGEON_REQUEST_AUDIT':str(audit)}
            players.append(player)
        meta['players']=[p.p for p in players]
        def save():
            with e.LOCK:
                text=json.dumps(meta,separators=(',',':'))
                for secret in [key,omni['apiKey']]:text=text.replace(secret,'[REDACTED]')
                tmp=CHECKPOINT.with_suffix('.tmp');tmp.write_text(text);tmp.chmod(0o600);tmp.replace(CHECKPOINT)
        def play(player):
            while not player.finished():player.call(save)
            with e.LOCK:player.finish();save()
        try:
            save()
            with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:list(pool.map(play,players))
            meta['completedAt']=e.utc();save()
            for player in players:print('RESULT',player.p['id'],player.p['stopReason'],{k:player.obs[k] for k in ['turn','floor','hp','relics']},flush=True)
        finally:
            for player in players:player.game.close()

if __name__=='__main__':main()
