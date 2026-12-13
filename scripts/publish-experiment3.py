"""Export completed actual E3 calls; never generate or substitute model actions."""
import bisect,copy,datetime,hashlib,json,pathlib
from experiment_metrics import summarize_timing
ROOT=pathlib.Path(__file__).resolve().parents[1]
def sha(value):return hashlib.sha256(value).hexdigest()
def json_bytes(value):return json.dumps(value,ensure_ascii=False,separators=(',',':')).encode()
def write(path,value):path.write_bytes(json_bytes(value)+b'\n')
def main():
    prior=[json.loads((ROOT/f'results/experiment-{n}.json').read_text()) for n in (1,2)]
    j=copy.deepcopy(json.loads((ROOT/'results/experiment-3.checkpoint.json').read_text()))
    assert j.get('completedAt'),'Real run is not complete'
    b=prior[1]
    for key in ['seed','difficulty','engineScriptSha256','piVersion']:assert j[key]==b[key],key
    excluded={'contextPolicy','historyPolicy','explorerLogPolicy'}
    assert {k:v for k,v in j['settings'].items() if k not in excluded}=={k:v for k,v in b['settings'].items() if k not in excluded},'Controls changed'
    evidence={}
    for p in j['players']:
        base=next(q for q in b['players'] if q['id']==p['id'])
        assert (p['requestedModel'],p['executionProvider'])==(base['requestedModel'],base['executionProvider'])
        assert not any(c.get('pending') for c in p['calls'])
        assert all(c.get('phase') in {'act','journal'} for c in p['calls'])
        p['settings']=j['settings'];p['executedModel']=p['requestedModel'] if any(c.get('piModel') for c in p['calls']) else 'none'
        p['runProvenance']={k:j[k] for k in ['sourceRevision','harnessSha256','experimentRunnerSha256','startedAt','completedAt','piVersion']}
        starts=[datetime.datetime.fromisoformat(c['startedAt']) for c in p['calls']]
        receipts=[json.loads(line) for line in (ROOT/f"results/experiment-3-{p['id']}.audit.checkpoint.json").read_text().splitlines()]
        for r in receipts:
            stamp=datetime.datetime.fromisoformat(r['startedAt']);index=bisect.bisect_right(starts,stamp)-1
            assert index>=0;c=p['calls'][index];r['call']=c['number']
            assert 0<=(stamp-starts[index]).total_seconds()<=c['seconds']
            assert r['model']==p['requestedModel'] and r['reasoningEffort']=='low' and r['maxTokens']==32768
            assert r['historyTurns']==r['observationTurn']==c['observation']['turn']==len(c['history'])
            assert r['historySha256']==sha(json_bytes(c['history']))
            assert r['phase']==c['phase'] and r['explorerLogSha256']==sha(c['explorerLog'].encode())
            if c['phase']=='journal':assert r['journalForCall']==c['batch']['actionCall']
        assert all(any(r['call']==c['number'] for r in receipts) for c in p['calls'] if c.get('piModel'))
        evidence[p['id']]={'selectedModel':p['requestedModel'],'piProvider':p['executionProvider'],'requestCount':len(receipts),'requests':receipts}
        p['timing']=summarize_timing(p['calls'],p['result']['turn']);p['callElapsedSeconds']=p['timing']['activeCallSeconds']
        p['usageRecorded']={key:(sum(values) if values else None) for key in ['input','output','reasoning','cacheRead','cacheWrite','totalTokens'] for values in [[c['usage'][key] for c in p['calls'] if isinstance((c.get('usage') or {}).get(key),(int,float))]]}
        p['completedFloors']=max(0,p['result']['floor']-1)+int(p['result']['status']=='ESCAPED');p['errorCounts']={}
        for c in p['calls']:
            c.pop('text',None);c.pop('response',None)
            if c.get('error'):
                kind='TIMEOUT' if 'timed out' in c['error'].lower() else 'PROVIDER_ERROR'
                c['errorKind']=kind;p['errorCounts'][kind]=p['errorCounts'].get(kind,0)+1
                c['error']='Provider request failed; no substitute action or note supplied'
            for key in ['previousResponseError','nextFeedback','previousJournalError','nextJournalFeedback']:
                if c.get(key) and c[key].get('kind')=='provider':c[key]['message']='Provider request failed; retry the requested phase if service is available'
        for error in p['errors']:error['error']='Provider request failed; see call metadata'
        p['stopDetail']={'INVALID_JOURNALS':'Five consecutive invalid explorer logs','CALL_CAP':'420 total action and journal calls reached','PROVIDER_ERROR':'Three consecutive provider errors','IDENTITY_ERROR':'Model/provider identity check failed'}.get(p['stopReason'],'')
    gateway=json.loads((ROOT/'results/experiment-3-gateway-verification.json').read_text())
    verification={'experiment':3,'method':'Actual Pi outbound fetch audit before TLS validates exact route/model, low request, token cap, complete own-history and explorer-log hashes, call phase and actual source batch. Headers, credentials and raw responses are excluded.','players':evidence,'gateway':gateway,'upstreamLimitation':'Pi requests and gateway-reported routes are recorded. Provider-internal reasoning is not independently attested; native translated Claude outgoing payload is not retained.'}
    write(ROOT/'results/experiment-3-model-verification.json',verification)
    j.update(title='Explorer logs',recordedAt=j['completedAt'],contextPolicy=j['settings']['contextPolicy'],turnCap=j['settings']['turnCap'],replayTurns=max(p['result']['turn'] for p in j['players']),enginePublishedSource='baseline.html',modelVerification=verification,executionComplete=all(p['result']['status'] in {'DEAD','ESCAPED','TIMEOUT'} for p in j['players']))
    j['notice']='Experiment 3 · Seed 4172, hard · Model-written explorer logs · '+('All three runs reached an engine ending' if j['executionComplete'] else 'Incomplete runs are explicitly marked')
    j['limits']=[
        'Experiment 2 context remains: current known map, last eight detailed turns and complete compact own-turn history. E3 adds a model-written explorer log of at most 1,200 Unicode characters.',
        'After each executed nonterminal action batch, a separate journal call sees the actual resulting observation, executed actions/events and prior note. Only a valid model response replaces the note. No controller-written strategy or silent correction is supplied.',
        'All action, journal and failed calls count toward the same 420-call ceiling. Only game actions consume the unchanged 420-turn engine limit. A journal is omitted after terminal states or exhausted call budget. This extra phase adds inference work and may reduce available action calls.',
        'All players use the same Pi version with tools, skills, MCP, extensions, context files, templates, themes and persistent sessions disabled. Low reasoning is requested, max output is 32,768 tokens, temperature omitted and call timeout 240 seconds.',
        'Luna and Haiku use their existing OmniRoute connections; DeepSeek V4.1 Flash uses its official direct API. Outgoing request settings and input hashes are audited. Gateway-reported routes are checked separately; provider-internal reasoning is not independently attested.',
        'Invalid responses and provider failures execute no substitute actions or notes. A valid action prefix can execute before a later blocked action. Invalid logs preserve the previous accepted note and retry with explicit feedback.',
        'Timing and weighted output tokens/sec include both phases, startup, networking and harness overhead; reported output may include reasoning. No verified billing or cost claim is made.',
        'One run per model on one seed is exploratory evidence, not a statistical ranking or proof that logs caused an outcome. Prior experiments are preserved; no simulated ending is published.'
    ]
    j['comparison']={'baselineExperiment':2,'baselineReplaySha256':sha((ROOT/'results/experiment-2.json').read_bytes()),'changedVariable':'model-written explorer log with separate post-batch journal calls','retainedControlsMatch':True,'runsPerModel':1}
    write(ROOT/'results/experiment-3.json',j)
    rows=[];timing=[]
    for p in j['players']:
        o=p['result'];t=p['timing'];fmt=lambda v:'unavailable' if v is None else f'{v:.3f}'
        rows.append(f"| {p['name']} | {p['stopReason']} | {o['turn']} | {o['floor']} | {o['relics']} | {o['hp']} | {p['repeatedMoves']} | {p['invalidActions']} | {p.get('invalidJournals',0)} | {len(p['errors'])} | {p['callCounts']['act']} | {p['callCounts']['journal']} |")
        timing.append(f"| {p['name']} | {fmt(t['elapsedSeconds'])} | {fmt(t['averageSecondsPerTurn'])} | {fmt(t['averageSecondsPerCall'])} | {fmt(t['averageOutputTokensPerSecond'])} |")
    method='# RogueMark — Experiment 3: explorer logs\n\nReal model decisions in independent seed-4172 hard worlds, using the unchanged original game. Each model writes and carries its own bounded explorer log.\n\n| Model | Stop | Turns | Floor | Relics | HP | Revisits | Invalid actions | Invalid logs | Errors | Action calls | Journal calls |\n| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |\n'+'\n'.join(rows)+'\n\n## Protocol and limitations\n\n'+'\n\n'.join(j['limits'])+'\n\nJournal output must be exactly `{"explorerLog":"..."}` with at most 1,200 Unicode characters. It advances no game turn. Successful entries appear in the replay only at or after their actual batch-ending turn. Action output remains `{"actions":[...]}` with one to five explicit legal actions. Both phases receive the same shared prompt, current observation, complete compact own-history and last eight detailed turns. Sequence interruption, strict validation, no fallback and failure safeguards remain.\n\nExact routes: `omni/codex/gpt-6-luna`, `deepseek-direct/deepseek-flash`, `omni/claude/claude-haiku-5-5`.\n\n## Measured timing, including journal calls\n\n| Model | Run seconds | Seconds/turn | Seconds/call | Weighted output tokens/sec |\n| --- | ---: | ---: | ---: | ---: |\n'+'\n'.join(timing)+'\n\n## Evidence\n\n[Request verification](experiment-3-model-verification.json) and [gateway routing](experiment-3-gateway-verification.json) retain sanitized settings and hashes. `node scripts/verify-replay.cjs results/experiment-3.json` verifies every actual action/observation/event, complete own-history, model-authored log carryover, journal phases and outgoing hashes. No raw provider response or credential is published. The exact shared prompt and settings are included in [Replay JSON](experiment-3.json).\n\n[Watch Experiment 3](../replay.html?experiment=3) · [Experiment list](../index.html).\n\nSource revision: `'+j['sourceRevision']+'`. Engine SHA-256: `'+j['engineScriptSha256']+'`. Harness SHA-256: `'+j['harnessSha256']+'`. Runner SHA-256: `'+j['experimentRunnerSha256']+'`.\n'
    (ROOT/'results/experiment-3.md').write_text(method)
    manifest=json.loads((ROOT/'results/experiments.json').read_text());assert {r['number'] for r in manifest['experiments']} in ({1,2},{1,2,3})
    manifest['experiments']=[r for r in manifest['experiments'] if r['number']!=3]
    manifest['experiments'].append(dict(number=3,title='Explorer logs',description='Each model keeps its own notes after actual action batches. Journal calls share the model-call budget.',status='complete',seed=j['seed'],difficulty=j['difficulty'],contextPolicy='Current map, full own-turn history and model-written explorer log',replayFile='results/experiment-3.json',methodFile='results/experiment-3.md',results=[dict(name=p['name'],status=p['stopReason'],**{k:p['result'][k] for k in ['turn','floor','relics','hp']}) for p in j['players']]))
    write(ROOT/'results/experiments.json',manifest)
    readme=(ROOT/'README.md').read_text().replace('Both experiments use','All three experiments use')
    marker='\n\nAll three experiments use'
    readme='\n'.join(line for line in readme.split('\n') if not line.startswith('| 3 |') and line!='- `node scripts/verify-replay.cjs results/experiment-3.json`')
    readme=readme.replace(marker,'\n| 3 | Full own-turn history plus model-written explorer logs; journal calls share the budget | [Watch](https://nicholashu.github.io/roguemark/replay.html?experiment=3) | [Results and controls](results/experiment-3.md) |'+marker)
    readme=readme.replace('- `node scripts/verify.cjs`','- `node scripts/verify-replay.cjs results/experiment-3.json`\n- `node scripts/verify.cjs`')
    (ROOT/'README.md').write_text(readme)
    print('Exported actual Experiment 3:',[(p['id'],p['stopReason'],p['result']['turn']) for p in j['players']])
if __name__=='__main__':main()
