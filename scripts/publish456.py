"""Verify real E4–6 checkpoints, then publish only completed, evidenced runs.
No model calls, no simulated completion, no provider credentials needed.
"""
import argparse,copy,datetime,json,pathlib
import experiment as e
import experiment2 as two
import experiment45 as independent
import experiment6 as cooperative
from experiment456_common import *

def read(path):return json.loads(path.read_text())
def audit_record(record,user,model,provider,effort):
    expected={'inputHash':digest(user),'model':model,'provider':provider,'reasoningEffort':effort}
    if record.get('error')!='INTERRUPTED':return record
    assert not record.get('piModel') and not record.get('pending'),'Interrupted call claims a response'
    assert not any(record.get(k) for k in ('executedTurns','writtenLog','advice','lessons','action','message','consultRequested','proposedActions')),'Interrupted call claims accepted output'
    assert all(record.get(k,v)==v for k,v in expected.items()),'Interrupted request metadata mismatch'
    # Legacy checkpoints saved the input before dispatch but not its transport metadata.
    # Derive expectations for verification only; never invent response identity or duration.
    return {**record,**expected}
def verify_audit(path,records):
    receipts=[json.loads(l) for l in path.read_text().splitlines()] if path.exists() else []
    valid=[c for c in records if c.get('piModel')]
    assert valid,'No verified model response'
    matched=set()
    for r in receipts:
        matches=[]
        for idx,c in enumerate(records):
            if not all(c.get(k)==r.get(k) for k in ('inputHash','model','reasoningEffort')) or not c.get('startedAt'):continue
            start=datetime.datetime.fromisoformat(c['startedAt']);sent=datetime.datetime.fromisoformat(r['startedAt'])
            if c.get('error')=='INTERRUPTED':
                bounds=[v for v in (c.get('interruptedAt'),records[idx+1].get('startedAt') if idx+1<len(records) else None) if v]
                assert bounds,'Interrupted call has no recorded closure bound'
                end=min(datetime.datetime.fromisoformat(v) for v in bounds)
                within=start<=sent<end
            else:within=0<=(sent-start).total_seconds()<=c.get('seconds',-1)
            if within:matches.append(idx)
        assert len(matches)==1,'Unmatched or ambiguous outbound request'
        expected_schema=records[matches[0]].get('responseSchemaSha256')
        if expected_schema:assert r.get('responseSchemaSha256')==expected_schema,'Missing or altered response schema on wire'
        assert matches[0] not in matched,'Multiple outbound requests for one charged call'
        matched.add(matches[0])
        assert r['maxTokens']==e.MAX_TOKENS
    for idx,c in enumerate(records):
        if not c.get('piModel'):continue
        assert c['model']==c['piModel']
        assert idx in matched,'Missing actual outbound audit'
    return receipts

def verify_independent(data,tag):
    assert len(data['players'])==3 and {p['id'] for p in data['players']}=={'luna','deepseek','haiku'}
    assert all(p['initialObservation']==data['players'][0]['initialObservation'] for p in data['players'])
    evidence={}
    for p in data['players']:
        assert p['steps'] and len(p['calls'])<=420 and len(p['steps'])<=420
        assert p['executedModel']==p['requestedModel']
        assert not any(c.get('pending') for c in p['calls']+p['consultations'])
        game=independent.SeedGame(data['seed'])
        try:
            game.restore(p['initialObservation'],p['steps']);assert game.observation==p['result']
        finally:game.close()
        observation=p['initialObservation'];steps=[];note='';batch=None;journals=[];advice=[];used=set();audit_records=[]
        for idx,c in enumerate(p['calls'],1):
            assert c['number']==idx and c['observation']==observation
            assert c['explorerLog']==note and c['history']==two.compact_history(steps)
            state={'steps':steps,'result':observation,'explorerLog':note}
            expected=independent.input_state(state,c['phase'])
            assert c['recent']==expected['recent']
            if data['experiment']==4:
                assert c['navi']=={'available':observation['floor'] not in used,'usesRemaining':3-len(used),'advice':advice}
            else:assert c['retrospective']==p['retrospective']
            original={k:v for k,v in c.items() if k in {'phase','observation','recent','history','explorerLog','navi','retrospective','previousResponseError','batch','previousJournalError'}}
            audit_records.append(audit_record(c,original,p['requestedModel'],p['executionProvider'],'low'))
            if c.get('piModel'):
                assert c['inputHash']==digest(original) and c['piModel']==p['requestedModel'] and c['provider']==p['executionProvider'] and c['reasoningEffort']=='low'
            actual=[s for s in p['steps'] if s['call']==idx]
            assert c['executedTurns']==[s['after']['turn'] for s in actual]
            if c['phase']=='journal':
                assert batch is not None and c['batch']==batch and not actual
                if 'writtenLog' in c:
                    assert not c.get('error') and not c.get('journalValidationError')
                    note=independent.three.parse_journal(canonical({'explorerLog':c['writtenLog']}))
                    journals.append({'call':idx,'turn':observation['turn'],'explorerLog':note});batch=None
                continue
            assert c['phase']=='act' and batch is None
            if c.get('consultRequested'):
                assert data['experiment']==4 and observation['floor'] not in used and not actual
                a=next(x for x in p['consultations'] if x['requestCall']==idx)
                assert (a['floor'],a['turn'])==(observation['floor'],observation['turn'])
                assert a['input']=={**independent.input_state(state,'advisor'),'priorAdvice':advice}
                if a.get('piModel'):assert a['inputHash']==digest(a['input']) and a['reasoningEffort']=='max' and a['piModel']==data['settings']['fairy']['model']
                used.add(a['floor'])
                if 'advice' in a:advice.append({'floor':a['floor'],'turn':a['turn'],'advice':a['advice']})
            else:
                assert [s['action'] for s in actual]==c.get('proposedActions',[])[:len(actual)]
                for s in actual:
                    assert s['before']==observation;steps.append(s);observation=s['after']
                if actual and observation['status'] not in e.TERMINAL:
                    batch={'actionCall':idx,'executedTurns':c['executedTurns'],'actions':[{'turn':s['after']['turn'],'action':s['action'],'events':s['events']} for s in actual],'stoppedEarly':len(actual)<len(c['proposedActions'])}
        assert observation==p['result'] and steps==p['steps'] and journals==p['journals'] and note==p['explorerLog']
        assert len(used)==len(p['consultations'])<=3
        evidence[p['id']]={'requests':verify_audit(e.ROOT/f'results/{tag}-{p["id"]}.audit.checkpoint.json',audit_records)}
        extra=p['consultations'][:]
        if data['experiment']==5 and data['arm']=='treatment':
            r=p['retrospectiveRecord'];assert r['input']=={'phase':'retrospective','facts':independent.previous_facts(p['id'])}
            assert r['lessons']==p['retrospective'] and r['inputHash']==digest(r['input']) and r['piModel']==data['settings']['retrospective']['model'] and r['reasoningEffort']=='max'
            extra.append(r)
        if extra:
            audit=e.ROOT/f'results/{tag}-{p["id"]}-sol.audit.checkpoint.json'
            model=data['settings']['fairy' if data['experiment']==4 else 'retrospective']['model']
            extra=[audit_record(c,c['input'],model,'omni','max') for c in extra]
            if any(c.get('piModel') for c in extra):evidence[p['id']]['advisorRequests']=verify_audit(audit,extra)
    return evidence

def verify_party(data,tag):
    penalties=data['experiment']=='6c'
    if data['experiment'] in ('6b','6c'):
        assert data['settings']['responseContract']=={'format':'json_schema','strict':True,'legalActionEnum':True,'messageCharacters':280,'schemaTemplateSha256':hashlib.sha256((e.ROOT/'scripts/party-response.schema.json').read_bytes()).hexdigest()}
    if penalties:assert data['settings']['invalidResponseDamage']==2 and data['settings']['providerErrorDamage']==0 and data['settings']['invalidResponseStop'] is None and data['settings']['deadPlayersReceiveCalls'] is False
    game=cooperative.PartyGame(data['seed'],2 if penalties else 0);calls={p['id']:[] for p in data['players']}
    try:
        assert data['initial']==game.state['frame']
        for t in data['turns']:
            ident=t['id'];obs=game.state['observation']
            assert ident==obs['id'] and t['input']==cooperative.party_input(obs,calls[ident],penalties)
            assert t['number']==len(calls[ident])+1<=420
            if t.get('piModel'):assert t['inputHash']==digest(t['input'])
            if data['experiment'] in ('6b','6c'):
                assert t['responseSchemaSha256']==digest(party_response_schema(obs['legalActions']))
                if t.get('piModel'):assert t['api']==('openai-responses' if t['provider']=='deepseek-direct' else 'openai-completions') and t['reasoningEffort']=='low'
            if t.get('action') is not None:assert t['action'] in obs['legalActions'] and t.get('piModel') and not t.get('error') and not t.get('validationError')
            else:assert not t.get('message')
            request={'id':ident,'action':t.get('action'),'message':t.get('message','')}
            if penalties:
                assert t['failure']==cooperative.response_failure(t)
                if t.get('validationError'):assert t['validationFeedback']==t['validationDetail']
                request['failure']=t['failure']
            out=game.step(request)
            assert out['frame']==t['frame'] and t['events']==out['frame']['events']
            calls[ident].append({k:v for k,v in t.items() if k!='frame'})
        assert game.state['ended'] and game.state['frame']==data['result']
    finally:game.close()
    evidence={}
    for p in data['players']:
        assert p['calls']==calls[p['id']] and p['calls']
        assert any(c.get('action') for c in p['calls']) or (penalties and p['result']['status']=='DEAD' and p['result']['hp']==0),'No accepted action or verified death'
        assert all(c.get('piModel') in (None,p['requestedModel']) and (not c.get('piModel') or c['provider']==p['executionProvider']) for c in p['calls'])
        records=[audit_record(c,c['input'],p['requestedModel'],p['executionProvider'],'low') for c in p['calls']]
        evidence[p['id']]={'requests':verify_audit(e.ROOT/f'results/{tag}-{p["id"]}.audit.checkpoint.json',records)}
    return evidence

def main():
    ap=argparse.ArgumentParser();ap.add_argument('experiment',choices=['4','5','6','6b','6c']);ap.add_argument('--control',action='store_true');ap.add_argument('--verify-only',action='store_true');args=ap.parse_args()
    n=args.experiment if args.experiment in ('6b','6c') else int(args.experiment)
    if args.control and n!=5:ap.error('Only E5 has control')
    tag=f'experiment-{n}'+('-control' if args.control else '')
    root=e.ROOT/'results';d=read(root/f'{tag}.checkpoint.json')
    assert d.get('completedAt') and d['experiment']==n and not d.get('pending')
    evidence=verify_party(d,tag) if n in (6,'6b','6c') else verify_independent(d,tag)
    print('PASS: recorded actions, observations, history, model identity and outbound request hashes',flush=True)
    if args.verify_only:return
    revisions=[d['sourceRevision']]
    revisions.extend(v['sourceRevision'] for v in d.pop('checkpointUpgrades',[]))
    revisions.extend(v['restartSourceRevision'] for v in d.pop('executionChanges',[]))
    d['sourceRevisions']=list(dict.fromkeys(revisions))
    title={4:'Hey, Listen!',5:'New Game+',6:'The Fellowship','6b':'The Fellowship · Structured replies','6c':'The Fellowship · Protocol damage'}[n]
    d['title']=title;d['recordedAt']=d['completedAt'];d['contextPolicy']=d['settings']['contextPolicy'];d['modelVerification']={'players':evidence,'limitation':'Pi identity and outgoing request audit, not independent provider-internal reasoning attestation.'}
    d['turnCap']=420
    d['limits']=['Actual model calls only; no substitute actions. Pi low reasoning requested for players; tools, skills, MCP and session persistence disabled. DeepSeek uses direct API; Luna and Haiku use configured OmniRoute. No verified billing claims. One seed per condition; exploratory, not a statistical ranking.']
    if n==4:d['limits']+=['Same seed, E3 explorer journals retained. Sol 6.2 max requested, one consultation attempt per floor, zero game turns and one player call for requesting advice; separate advisor calls and usage reported. Advisor sees only the requesting player’s observations/history/journal, not hidden tiles.']
    if n==5:d['limits']+=['Held-out seed 9821 by default; E1–3 aggregate facts only, no map coordinates or routes. Sol-written model-specific retrospective, fixed 1200-character cap, no fairy. Matched control is run separately with no retrospective.']
    if n in (6,'6b','6c'):d['limits']+=['Shared map, items, enemies and team relics. Cooccupancy allowed, rotating initiative, monster phase once per round, optional 280-character broadcasts, adjacent potion transfer. Surviving players descend together. Partial escape is not full success. Different multiplayer rules mean individual turn counts are not directly comparable to solo trials.']
    if n=='6b':d['limits']+=['Fresh E6b trial. Every response requests JSON Schema with an enum of the current legal actions, a message of at most 280 Unicode characters, both fields required and no additional fields. Schema hashes are checked on actual outbound requests. DeepSeek uses the official Responses API; Luna and Haiku use Chat Completions via OmniRoute. Local validation remains mandatory; no substitute actions. Models, low effort, prompt, dungeon seed/rules and budgets match E6.']
    if n=='6c':d['limits']+=['Fresh E6c trial with E6b response schemas. Invalid JSON, schema violations and illegal actions forfeit the action and immediately cost the responding player 2 HP, equally for every model. At zero HP the player dies permanently and receives no further calls; survivors continue. The five-invalid-response abort is disabled. Provider/network failures and interrupted requests cause no protocol HP damage and retain their call/turn accounting and infrastructure stop rules. Precise validation feedback is supplied on the next own turn. Raw invalid replies remain private. DeepSeek uses its official Responses API; Luna and Haiku use Chat Completions via OmniRoute.']
    rows=[];results=[]
    if n in (6,'6b','6c'):
        d['replayTurns']=len(d['turns']);d['notice']=f'Experiment {n} · One shared dungeon · '+d['result']['stopReason']
        for p in d['players']:
            o=p['result'];results.append({'name':p['name'],'status':o['status'],'turn':o['actions'],'floor':d['result']['floor'],'relics':d['result']['relics'],'hp':o['hp']})
            rows.append(f"| {p['name']} | {o['status']} | {o['actions']} | {o['hp']} | {len(p['calls'])} |")
        table='| Model | Result | Actions | HP | Calls |\n| --- | --- | ---: | ---: | ---: |'
    else:
        d['replayTurns']=max(p['result']['turn'] for p in d['players']);d['notice']=f"Experiment {n} · {title} · Seed {d['seed']} · Recorded real model actions"
        for p in d['players']:
            o=p['result'];p['stopDetail']='' if p['stopReason'] in e.TERMINAL else 'Stopped by the recorded call or error limit'
            results.append({'name':p['name'],'status':p['stopReason'],'turn':o['turn'],'floor':o['floor'],'relics':o['relics'],'hp':o['hp']})
            rows.append(f"| {p['name']} | {p['stopReason']} | {o['turn']} | {o['floor']} | {o['relics']} | {o['hp']} | {p['repeatedMoves']} | {len(p['calls'])} | {len(p['consultations'])} |")
        table='| Model | Result | Turns | Floor | Relics | HP | Revisits | Player calls | Fairy calls |\n| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |'
    if n==5 and not args.control:
        control=root/'experiment-5-control.json'
        if not control.exists():raise RuntimeError('Publish verified matched control first')
        c=read(control)
        assert c['arm']=='control' and c['seed']==d['seed'] and c['engineScriptSha256']==d['engineScriptSha256'] and c['piVersion']==d['piVersion']
        assert c['prompt']==d['prompt']
        a,b=copy.deepcopy(c['settings']),copy.deepcopy(d['settings'])
        for s in (a,b):s.pop('retrospective')
        assert a==b
        d['controlResults']=[{'name':p['name'],'result':p['result'],'stopReason':p['stopReason'],'repeatedMoves':p['repeatedMoves'],'calls':len(p['calls'])} for p in c['players']]
    atomic(root/f'{tag}.json',d)
    method=f"# RogueMark · Experiment {n}: {title}"+(' (matched control)' if args.control else '')+'\n\n'+d['notice']+'\n\n'+table+'\n'+'\n'.join(rows)+'\n\n## Protocol and limitations\n\n'+'\n'.join('- '+v for v in d['limits'])+'\n\n'
    if n==4:
        method+='## Fairy consultations\n\n'+'\n'.join(f"- {p['name']}: {len(p['consultations'])} attempts; {sum('advice' in a for a in p['consultations'])} accepted; advisor call seconds {p['advisorTiming']['activeCallSeconds']:.2f}." for p in d['players'])+'\n\n'
    if n==5 and not args.control:
        method+='## Matched no-retrospective control\n\n'+'\n'.join(f"- {p['name']}: {p['stopReason']}, {p['result']['turn']} turns, {p['result']['relics']} relics." for p in d['controlResults'])+'\n\n[Control replay JSON](experiment-5-control.json) · [Control method](experiment-5-control.md)\n\n'
    method+=f"Source revision: {d['sourceRevision']}. Recorded {d['completedAt']}. Verify via python3 scripts/publish456.py {n}"+(' --control' if args.control else '')+" --verify-only (local checkpoints and request audits required).\n"
    (root/f'{tag}.md').write_text(method)
    if not args.control:
        manifest=read(root/'experiments.json')
        manifest['experiments']=[x for x in manifest['experiments'] if x['number']!=n]+[{'number':n,'title':title,'description':{4:'One optional Sol consultation per floor.',5:'Model-specific lessons on an unseen seed, with a matched control.',6:'Three agents share one world and coordinate through messages.','6b':'Shared dungeon with schema-constrained legal actions and bounded messages.','6c':'Invalid replies cost 2 HP; dead agents stop receiving calls and survivors continue.'}[n],'status':'complete','seed':d['seed'],'difficulty':'hard','contextPolicy':d['contextPolicy'],'replayFile':f'results/{tag}.json','methodFile':f'results/{tag}.md','results':results}]
        manifest['experiments'].sort(key=lambda x:(int(str(x['number']).rstrip('bc')),str(x['number'])[-1] if str(x['number'])[-1].isalpha() else ''));atomic(root/'experiments.json',manifest)
    print('PUBLISHED local verified result',tag,flush=True)
if __name__=='__main__':main()
