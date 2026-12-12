"""Replace the mis-normalized DeepSeek entry using the explicit low-effort route.

First invocation executes one real gameplay call for gateway inspection. --resume
continues its exact world and history, including the first call, to an engine ending.
"""
import argparse, hashlib, json, pathlib, subprocess, tempfile, urllib.request
import experiment as e

CHECKPOINT=e.ROOT/'results/experiment-1-deepseek-low.checkpoint.json'
MODEL='deepseek/deepseek-flash-low'

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--resume',action='store_true');args=parser.parse_args()
    cfg=json.loads((pathlib.Path.home()/'.pi/agent/models.json').read_text())['providers']['omni']
    req=urllib.request.Request(cfg['baseUrl']+'/v1/models',headers={'Authorization':'Bearer '+cfg['apiKey']})
    assert MODEL in {m['id'] for m in json.load(urllib.request.urlopen(req,timeout=20))['data']}
    source=hashlib.sha256(e.engine_source().encode()).hexdigest()
    if CHECKPOINT.exists() and not args.resume:raise RuntimeError('Existing real checkpoint; use --resume')
    meta=json.loads(CHECKPOINT.read_text()) if args.resume else dict(schema='dungeon-pi-v1',experiment=1,correction='Explicit low-effort DeepSeek rerun; original route was normalized to high',seed='4172',difficulty='hard',sourceRevision=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),engineScriptSha256=source,harnessSha256=hashlib.sha256(pathlib.Path(e.__file__).read_bytes()).hexdigest(),correctionRunnerSha256=hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),startedAt=e.utc(),piVersion=subprocess.check_output(['pi','--version'],text=True).strip(),prompt=e.PROMPT,settings=e.SETTINGS,players=[])
    assert meta['settings']==e.SETTINGS and meta['prompt']==e.PROMPT and meta['engineScriptSha256']==source
    with tempfile.TemporaryDirectory(prefix='dungeon-deepseek-low-') as td:
        player=e.Player('deepseek','DeepSeek V4.1 Flash',MODEL,cfg,pathlib.Path(td),meta['players'][0] if meta['players'] else None)
        meta['players']=[player.p]
        def save():
            with e.LOCK:
                tmp=CHECKPOINT.with_suffix('.tmp');tmp.write_text(json.dumps(meta,separators=(',',':')).replace(cfg['apiKey'],'[REDACTED]'));tmp.chmod(0o600);tmp.replace(CHECKPOINT)
        try:
            save()
            if not args.resume:
                player.call(save);meta['firstCallAwaitingGatewayAudit']=True;save()
                print('FIRST CALL RECORDED: verify the explicit low route before --resume',flush=True)
                return
            meta.pop('firstCallAwaitingGatewayAudit',None)
            while not player.finished():player.call(save)
            player.finish();meta['completedAt']=e.utc();save()
            print('RESULT',player.p['stopReason'],{k:player.obs[k] for k in ['turn','floor','hp','relics']},flush=True)
        finally:player.game.close()

if __name__=='__main__':main()
