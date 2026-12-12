"""Real DeepSeek low-effort correction, using Pi directly against the official API."""
import argparse,hashlib,json,os,pathlib,subprocess,tempfile,urllib.request
import experiment as e
CHECKPOINT=e.ROOT/'results/experiment-1-deepseek-direct-low.checkpoint.json'
AUDIT=e.ROOT/'results/experiment-1-deepseek-direct-low.audit.checkpoint.json'
MODEL='deepseek-flash'

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--resume',action='store_true');args=parser.parse_args()
    key=pathlib.Path('/tmp/dungeon-deepseek-direct.key').read_text().strip()
    req=urllib.request.Request('https://api.deepseek.com/models',headers={'Authorization':'Bearer '+key})
    assert MODEL in {m['id'] for m in json.load(urllib.request.urlopen(req,timeout=20))['data']}
    original=json.loads((pathlib.Path.home()/'.pi/agent/models.json').read_text())['providers']['omni']
    model=next(m for m in original['models'] if m['id']=='deepseek/deepseek-flash-low')
    model={**model,'id':MODEL,'compat':{**model.get('compat',{}),'supportsDeveloperRole':False}}
    cfg={'provider':'deepseek-direct','baseUrl':'https://api.deepseek.com','apiKey':key,'models':[model]}
    source=hashlib.sha256(e.engine_source().encode()).hexdigest()
    if CHECKPOINT.exists() and not args.resume:raise RuntimeError('Existing real checkpoint; use --resume')
    meta=json.loads(CHECKPOINT.read_text()) if args.resume else dict(schema='dungeon-pi-v1',experiment=1,correction='Direct API rerun: original OmniRoute request was normalized from low to high',seed='4172',difficulty='hard',sourceRevision=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),engineScriptSha256=source,harnessSha256=hashlib.sha256(pathlib.Path(e.__file__).read_bytes()).hexdigest(),correctionRunnerSha256=hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),startedAt=e.utc(),piVersion=subprocess.check_output(['pi','--version'],text=True).strip(),prompt=e.PROMPT,settings=e.SETTINGS,players=[])
    assert meta['settings']==e.SETTINGS and meta['prompt']==e.PROMPT and meta['engineScriptSha256']==source
    os.environ['DUNGEON_DIRECT_AUDIT']=str(AUDIT)
    os.environ['NODE_OPTIONS']=(os.environ.get('NODE_OPTIONS','')+' --import='+str(e.ROOT/'scripts/audit-direct-deepseek.mjs')).strip()
    with tempfile.TemporaryDirectory(prefix='dungeon-deepseek-direct-low-') as td:
        player=e.Player('deepseek','DeepSeek V4.1 Flash',MODEL,cfg,pathlib.Path(td),meta['players'][0] if meta['players'] else None)
        player.p['executionProvider']='deepseek-direct';player.p['endpoint']='https://api.deepseek.com/chat/completions';player.p['sourceRevision']=meta['sourceRevision']
        player.p['transportSettings']={'supportsDeveloperRole':False,'reasoningEffort':'low','gateway':'bypassed'}
        meta['players']=[player.p]
        def save():
            with e.LOCK:
                tmp=CHECKPOINT.with_suffix('.tmp');tmp.write_text(json.dumps(meta,separators=(',',':')).replace(key,'[REDACTED]'));tmp.chmod(0o600);tmp.replace(CHECKPOINT)
        try:
            save()
            while not player.finished():player.call(save)
            player.finish();meta['completedAt']=e.utc();save()
            print('RESULT',player.p['stopReason'],{k:player.obs[k] for k in ['turn','floor','hp','relics']},flush=True)
        finally:player.game.close()

if __name__=='__main__':main()
