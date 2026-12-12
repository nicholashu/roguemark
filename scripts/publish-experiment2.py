"""Publish completed real Experiment 2 records and a data-driven experiment index."""
import bisect,copy,datetime,hashlib,json,pathlib
from experiment_metrics import summarize_timing
ROOT=pathlib.Path(__file__).resolve().parents[1]

def write_json(path,data):
    path.write_text(json.dumps(data,separators=(',',':'),ensure_ascii=False)+'\n')

def main():
    j=json.loads((ROOT/'results/experiment-2.checkpoint.json').read_text())
    assert j.get('completedAt'),'Real Experiment 2 is still running'
    first=json.loads((ROOT/'results/experiment-1.json').read_text())
    assert j['experiment']==2 and j['seed']==first['seed'] and j['difficulty']==first['difficulty'] and j['engineScriptSha256']==first['engineScriptSha256']
    assert j['piVersion']==first['piVersion']
    controls=lambda settings:{k:v for k,v in settings.items() if k not in {'contextPolicy','historyPolicy'}}
    assert controls(j['settings'])==controls(first['settings']),'An unintended common game/harness setting changed'
    j=copy.deepcopy(j);evidence={}
    for p in j['players']:
        baseline=next(q for q in first['players'] if q['id']==p['id'])
        assert p['requestedModel']==baseline['requestedModel'] and p['executionProvider']==baseline.get('executionProvider','omni'),'Model or configured route changed'
        assert not any(c.get('pending') for c in p['calls'])
        p['settings']=j['settings'];p['executedModel']=p['requestedModel'] if p['steps'] else 'none'
        p['runProvenance']={k:j[k] for k in ['sourceRevision','harnessSha256','experimentRunnerSha256','startedAt','completedAt','piVersion']}
        starts=[datetime.datetime.fromisoformat(c['startedAt']) for c in p['calls']]
        requests=[json.loads(line) for line in (ROOT/f"results/experiment-2-{p['id']}.audit.checkpoint.json").read_text().splitlines()]
        for request in requests:
            timestamp=datetime.datetime.fromisoformat(request['startedAt']);index=bisect.bisect_right(starts,timestamp)-1
            assert index>=0
            call=p['calls'][index];request['call']=call['number']
            assert (timestamp-starts[index]).total_seconds()<=call['seconds']
            assert request['model']==p['requestedModel'] and request['reasoningEffort']=='low' and request['maxTokens']==32768
            assert request['historyTurns']==request['observationTurn']==call['observation']['turn']==len(call['history'])
            expected=hashlib.sha256(json.dumps(call['history'],ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
            assert request['historySha256']==expected,'Wire history differs from the recorded model input'
        assert all(any(r['call']==c['number'] for r in requests) for c in p['calls'] if c.get('piModel') and not c.get('error'))
        evidence[p['id']]={'selectedModel':p['requestedModel'],'piProvider':p['executionProvider'],'requestCount':len(requests),'requests':requests}
        p['timing']=summarize_timing(p['calls'],p['result']['turn'])
        p['callElapsedSeconds']=p['timing']['activeCallSeconds']
        p['usageRecorded']={key:sum((c.get('usage') or {}).get(key,0) for c in p['calls']) for key in ['input','output','reasoning','cacheRead','cacheWrite','totalTokens']}
        p['completedFloors']=max(0,p['result']['floor']-1)+int(p['result']['status']=='ESCAPED')
        p['errorCounts']={}
        for call in p['calls']:
            call.pop('text',None);call.pop('response',None)
            if call.get('error'):
                raw=call['error'].lower();kind='REQUEST_REJECTED' if 'flagged' in raw or 'usage policy' in raw else 'TIMEOUT' if 'timed out' in raw else 'PROVIDER_ERROR'
                call['errorKind']=kind;p['errorCounts'][kind]=p['errorCounts'].get(kind,0)+1;call['error']='Provider request failed; no substitute action executed'
            for key in ['previousResponseError','nextFeedback']:
                if call.get(key) and call[key].get('kind')=='provider':call[key]['message']='Provider request failed; return an explicit action if service is available';call['providerFeedbackSanitized']=True
        for error in p['errors']:error['error']='Provider request failed; see call metadata'
        p['stopDetail']={'OUTPUT_BUDGET':'Five consecutive output-budget failures','INVALID_RESPONSES':'Five consecutive invalid responses','PROVIDER_ERROR':'Three consecutive provider errors','IDENTITY_ERROR':'Model identity check failed','CALL_CAP':'Model-call limit reached'}.get(p['stopReason'],'')
    verification={'experiment':2,'method':'Actual Pi outbound fetch audit before TLS; wrong endpoint/model/effort/cap or incomplete own history rejects before sending. Safe settings and full-history hashes are retained; headers, credentials and raw response bodies are not.','players':evidence,'upstreamLimitation':'These records prove requests sent by Pi. DeepSeek connects directly. Luna and Haiku pass through OmniRoute; gateway routing evidence is separate, and no claim of independently attested upstream reasoning is made.'}
    gateway=ROOT/'results/experiment-2-gateway-verification.json'
    assert gateway.exists(),'Run-specific gateway routing evidence is required'
    verification['gateway']=json.loads(gateway.read_text())
    write_json(ROOT/'results/experiment-2-model-verification.json',verification)
    j.update(title='Full turn history',recordedAt=j['completedAt'],contextPolicy=j['settings']['contextPolicy'],turnCap=j['settings']['turnCap'],replayTurns=max(p['result']['turn'] for p in j['players']),enginePublishedSource='baseline.html',modelVerification=verification,executionComplete=all(p['result']['status'] in {'DEAD','ESCAPED','TIMEOUT'} for p in j['players']))
    j['notice']='Experiment 2 · Seed 4172, hard · Complete compact own-turn history · '+('All three runs reached an engine ending' if j['executionComplete'] else 'Incomplete runs are explicitly marked')
    j['limits']=[
        'The only intended context change from corrected Experiment 1 is a complete compact history of each player\'s own executed turns. The current observation and last eight detailed turns remain available.',
        'Every history row is [turn,floor,x,y,action,hp,potions,relics,events], recording the observed result after the turn. N/E/S/W encode movement; heal/wait retain their names. No scripted strategy, hidden map, seed or opponent state is supplied.',
        'All players use Pi '+j['piVersion']+' with skills, tools, MCP, extensions, context files, templates, themes and persistent sessions disabled. Every actual response chooses 1–5 explicit actions in the same JSON format.',
        'Seed 4172 hard, the original 420-turn engine limit, 420 model-call ceiling, low reasoning requested, 32,768 output tokens, omitted temperature, 240-second timeout and failure safeguards match Experiment 1.',
        'Luna and Haiku use the same OmniRoute connections as Experiment 1. DeepSeek uses the same official direct API route as the corrected Experiment 1 entry. Every outgoing Pi request is audited for model, low effort, output cap and complete-history hash.',
        'Gateway-reported routing confirms the recorded model selections. Provider identity and effective reasoning are not independently attested. Historical Haiku reasoning evidence is documented in Experiment 1; its existing run was retained there by request.',
        'Timing includes Pi startup, networking and harness work. Full history increases input/context work. Weighted tokens/sec is total reported output divided by summed call time, including reasoning where reported; it is not pure decode speed.',
        'This is one new run per model on one seed, not a statistical model ranking or proof that memory alone caused a change. Experiment 1 is preserved; no scripted or simulated finish replaces a real outcome.'
    ]
    j['comparison']={'baselineExperiment':1,'baselineReplaySha256':hashlib.sha256((ROOT/'results/experiment-1.json').read_bytes()).hexdigest(),'changedVariable':'complete compact own-turn history','retainedControlsMatch':True,'runsPerModel':1}
    write_json(ROOT/'results/experiment-2.json',j)
    rows=[];comparison=[];timing=[]
    for p in j['players']:
        o=p['result'];b=next(q for q in first['players'] if q['id']==p['id']);bo=b['result'];t=p['timing'];fmt=lambda n:'unavailable' if n is None else f'{n:.3f}'
        rows.append(f"| {p['name']} | {p['stopReason']} | {o['turn']} | {o['floor']} | {o['relics']} | {o['hp']} | {o['kills']} | {p['repeatedMoves']} | {p['invalidActions']} | {len(p['errors'])} | {len(p['calls'])} |")
        comparison.append(f"| {p['name']} | {bo['relics']} → {o['relics']} | {bo['floor']} → {o['floor']} | {b['stopReason']} → {p['stopReason']} | {b['repeatedMoves']} → {p['repeatedMoves']} |")
        timing.append(f"| {p['name']} | {fmt(t['elapsedSeconds'])} | {fmt(t['averageSecondsPerTurn'])} | {fmt(t['averageSecondsPerCall'])} | {fmt(t['averageOutputTokensPerSecond'])} |")
    method=f'''# RogueMark — Experiment 2: full turn history

All three requested models made real decisions in independent seed-4172 hard worlds. Each request includes the current fog-of-war observation, eight recent detailed turns, and a compact record of **every previously executed own turn**. Experiment 1's records remain unchanged.

| Model | Stop | Turns | Floor | Relics | HP | Kills | Revisits | Invalid | Errors | Pi calls |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
'''+ '\n'.join(rows)+'''

## Comparison with corrected Experiment 1

| Model | Relics: E1 → E2 | Final floor: E1 → E2 | Stop: E1 → E2 | Revisits: E1 → E2 |
| --- | --- | --- | --- | --- |
'''+ '\n'.join(comparison)+'''

A single run per model and seed does not establish a causal or general ranking. Revisits count movement onto an already-entered tile, not stationary attacks. The comparison keeps the original game, seed, difficulty, model selections, routes, Pi version, low-effort request, output cap, call/turn ceilings and action/validation rules fixed. The context change is full compact own-turn history and its common schema explanation in the shared prompt. More history also changes input token work and latency.

## Context and isolation

History rows are `[turn,floor,x,y,action,hp,potions,relics,events]`, derived solely from the player's executed action log and resulting observation. Movement is `N/E/S/W`; other actions are `heal/wait`. The log contains no hidden map, ground-truth state, opponent decisions, seed or suggested strategy. Invalid responses advance no turn unless their validated action prefix explicitly executed; history records only actual executed turns.

Every model uses Pi '''+j['piVersion']+''' with `'''+ ' '.join(j['settings']['flags'])+'''`. Each call starts in an empty directory with its one exact model configured. The history is injected through the gameplay JSON interface; models do not receive external tools, skills, persistent sessions or a policy to simulate. Each call still chooses 1–5 explicit actions. Sequences stop on threats, illegal actions, floor changes and terminal states. Five consecutive invalid responses, three consecutive provider failures, 420 game turns or 420 calls stop execution explicitly. Missing or incomplete outcomes are never invented.

Exact selections: `omni/codex/gpt-6-luna`, `deepseek-direct/deepseek-flash`, `omni/claude/claude-haiku-5-5`. Luna and Haiku keep their original OmniRoute route; DeepSeek keeps its corrected direct `https://api.deepseek.com/chat/completions` route. All requested low reasoning and 32,768 output tokens, omitted temperature and used the same 240-second call timeout with automatic retries/compaction disabled.

## Request and replay evidence

[Model/request verification](experiment-2-model-verification.json) links each actual outgoing request to its Pi call. Before sending, the audit checks endpoint, exact model, low reasoning, output cap and that full-history length equals current executed turn. The recorded history hash is verified against the call's complete history. [Gateway evidence](experiment-2-gateway-verification.json) separately matches the experiment-specific prompt to routed Luna/Haiku model records. These are request/routing records, not independent attestation of provider-internal reasoning. No credential, header or raw provider response is published.

The original game script is unchanged in `baseline.html`. `node scripts/verify-replay.cjs results/experiment-2.json` checks identical initial worlds/settings, exact selections, complete private histories, wire history hashes, validated action prefixes, and deterministic reproduction of every observation/event. Focused tests exercise history beyond eight turns, restoration, isolation between players, strict provider/model identity, JSON validation, no-substitution recovery and weighted timing.

## Measured timing

| Model | Run seconds | Seconds/turn | Seconds/call | Weighted output tokens/sec |
| --- | ---: | ---: | ---: | ---: |
'''+ '\n'.join(timing)+'''

Run time spans the first call start through the last measured return; call averages use summed call durations. Output includes reasoning when reported. Rates include startup, request and harness overhead, not just model decoding. No independently verified billing or cost claim is made.

[Watch Experiment 2](../replay.html?experiment=2) · [Replay JSON](experiment-2.json) · [Experiment list](../index.html) · [Experiment 1 method](experiment-1.md).

Source revision: `'''+j['sourceRevision']+'''`. Engine script SHA-256: `'''+j['engineScriptSha256']+'''`. Shared harness SHA-256: `'''+j['harnessSha256']+'''`. Experiment runner SHA-256: `'''+j['experimentRunnerSha256']+'''`.
'''
    (ROOT/'results/experiment-2.md').write_text(method)
    manifest=[]
    for number,record,title,description,context in [
        (1,first,'Eight-turn memory','Baseline context, with the corrected direct-API DeepSeek low run. See the method for reasoning verification limits.','Current known map and eight recent detailed turns'),
        (2,j,'Full turn history','Same dungeon and settings, with a compact log of every prior own turn available at each decision.','Current known map, eight recent detailed turns and complete compact own-turn history')]:
        manifest.append(dict(number=number,title=title,description=description,status='complete',seed=record['seed'],difficulty=record['difficulty'],contextPolicy=context,replayFile=f'results/experiment-{number}.json',methodFile=f'results/experiment-{number}.md',results=[dict(name=p['name'],status=p['stopReason'],**{k:p['result'][k] for k in ['turn','floor','relics','hp']}) for p in record['players']]))
    write_json(ROOT/'results/experiments.json',{'experiments':manifest})
    (ROOT/'README.md').write_text('''<p><img src="logo.svg" alt="ROGUEM@RK" width="350"></p>

**One dungeon. Different minds.**

RogueMark records real model decisions in the seeded Dungeon Protocol roguelike. [Browse the experiments](https://nicholashu.github.io/roguemark/) or open the separate [scripted baseline](https://nicholashu.github.io/roguemark/baseline.html).

| Experiment | Context | Replay | Method |
| --- | --- | --- | --- |
| 1 | Current known map and eight recent detailed turns | [Watch](https://nicholashu.github.io/roguemark/replay.html?experiment=1) | [Results and controls](results/experiment-1.md) |
| 2 | Current known map, eight recent detailed turns and complete compact own-turn history | [Watch](https://nicholashu.github.io/roguemark/replay.html?experiment=2) | [Results and comparison](results/experiment-2.md) |

Both experiments use independent seed-4172 hard worlds, the unchanged 420-turn engine, the same Pi/no-skills protocol and low reasoning requested. DeepSeek connects directly to its official API; Luna and Haiku use OmniRoute. Experiment 1's original DeepSeek high-effort routing error is documented and superseded by its corrected low-effort run. A single run per model and seed is not a statistical ranking; provider reasoning is not independently attested.

The site replays recorded observations without model calls or API keys. It includes outcome tables, total runtime, average seconds per turn/call and weighted Pi-reported output tokens/sec. 

## Verify

- `node scripts/verify-replay.cjs results/experiment-1.json`
- `node scripts/verify-replay.cjs results/experiment-2.json`
- `node scripts/verify.cjs`
- `python3 -m unittest discover -s scripts -p 'test_experiment*.py' -v`

The experiment manifest is [results/experiments.json](results/experiments.json). Replay JSON, per-call wire audits, prompts, source hashes and limitations are linked from each experiment's method. Public records exclude credentials, headers, hidden worlds and raw provider response logs. Previous pilots remain in Git history.
''')
    print('Published real Experiment 2:',[(p['id'],p['stopReason'],p['result']['turn']) for p in j['players']])

if __name__=='__main__':main()
