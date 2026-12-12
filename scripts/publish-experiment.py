"""Export game-only Experiment 1 records after actual model execution finishes."""
import copy, json, pathlib
from experiment_metrics import summarize_timing
ROOT=pathlib.Path(__file__).resolve().parents[1]
j=json.loads((ROOT/'results/experiment-1.checkpoint.json').read_text())
assert j.get('completedAt'),'Real execution is still running'
assert j['experiment']==1 and j['settings']['turnCap']==420
j=copy.deepcopy(j)
for p in j['players']:
    assert not any(c.get('pending') for c in p['calls']),'An inference call is still pending'
    assert p['steps'] or p['stopReason'] in {'IDENTITY_ERROR','PROVIDER_ERROR','OUTPUT_BUDGET','INVALID_RESPONSES','CALL_CAP'}
    p['settings']=j['settings'];p['executedModel']=p['requestedModel'] if p['steps'] else 'none'
    p['errorCounts']={}
    for c in p['calls']:
        c.pop('response',None);c.pop('text',None)
        if c.get('error'):
            raw=c['error'].lower();kind='REQUEST_REJECTED' if 'flagged' in raw or 'usage policy' in raw else 'TIMEOUT' if 'timed out' in raw else 'PROVIDER_ERROR'
            c['errorKind']=kind;p['errorCounts'][kind]=p['errorCounts'].get(kind,0)+1;c['error']='Provider request failed; no substitute action executed'
        for key in ['previousResponseError','nextFeedback']:
            if c.get(key) and c[key].get('kind')=='provider':
                c[key]['message']='Provider request failed; return an explicit action if service is available';c['providerFeedbackSanitized']=True
    for error in p['errors']:error['error']='Provider request failed; see call metadata'
    p['timing']=summarize_timing(p['calls'],p['result']['turn'])
    p['callElapsedSeconds']=sum(c.get('seconds',0) for c in p['calls'])
    p['usageRecorded']={k:sum((c.get('usage') or {}).get(k,0) for c in p['calls']) for k in ['input','output','cacheRead','cacheWrite','totalTokens']}
    p['completedFloors']=max(0,p['result']['floor']-1)+(1 if p['result']['status']=='ESCAPED' else 0)
    p['stopDetail']={'OUTPUT_BUDGET':'Five consecutive output-budget failures','INVALID_RESPONSES':'Five consecutive invalid responses','PROVIDER_ERROR':'Three consecutive provider errors','IDENTITY_ERROR':'Exact model identity check failed','CALL_CAP':'Model-call limit reached'}.get(p['stopReason'],'')
j.update(recordedAt=j['completedAt'],contextPolicy=j['settings']['contextPolicy'],turnCap=j['settings']['turnCap'],replayTurns=max(p['result']['turn'] for p in j['players']),enginePublishedSource='baseline.html')
finished=all(p['result']['status'] in {'DEAD','ESCAPED','TIMEOUT'} for p in j['players'])
j['executionComplete']=finished
j['notice']='Experiment 1 · Seed 4172, hard · '+('All three runs reached an engine ending' if finished else 'Execution finished with the incomplete runs marked below')
j['limits']=[
    'All players used Pi '+j['piVersion']+' with the same built-in OpenAI-completions adapter, low reasoning, 32,768-token output limit, omitted temperature and disabled automatic retries.',
    'Each player had an independent world from seed 4172 on hard, with the unchanged engine limit of 420 turns and a separate 420-call ceiling. Death is permanent; escape requires three relics and all three floors.',
    'Each response proposed 1–5 explicit actions. The harness stopped sequences on visible threats, blocked/illegal actions, floor changes or engine endings. Invalid responses were logged without inventing a move.',
    'Every model received the same prompt, its fog-of-war observation, up to eight recent executed actions/events, and feedback on its immediately previous invalid/provider response. No hidden map, seed, source code or opponent state was supplied.',
    'Skills, tools, MCP, extensions, context files, prompt templates and persistent sessions were disabled. Every Pi call started in an empty directory with only its exact requested model configured; no fallback was configured.',
    'Five consecutive invalid structured responses or three consecutive provider errors stop that player explicitly. Such a stop or a call-cap result is incomplete, never a fabricated dungeon finish.',
    'Model routing is verified against the gateway records for this run. Upstream identity and billing are not independently attested; no cost estimate is claimed.',
    'Elapsed call times include Pi startup and provider response. Usage is Pi-reported. Revisited moves count successful movement onto an already-entered tile; stationary attacks do not count.',
    'Playback draws recorded observations directly. It makes no model calls and executes no scripted policy. The separate scripted baseline remains labeled as such.'
]
verification=ROOT/'results/experiment-1-model-verification.json'
assert verification.exists(),'Gateway identity evidence is required before publication'
j['modelVerification']=json.loads(verification.read_text())
(ROOT/'results/experiment-1.json').write_text(json.dumps(j,separators=(',',':'))+'\n')
rows=[]
for p in j['players']:
    o=p['result'];rows.append(f"| {p['name']} | {p['stopReason']} | {o['turn']} | {o['floor']} | {p['completedFloors']} | {o['relics']} | {o['hp']} | {o['kills']} | {int(o['status']=='DEAD')} | {p['repeatedMoves']} | {p['invalidActions']} | {len(p['errors'])} | {len(p['calls'])} |")
notes='''# RogueMark — Experiment 1

Three real models, independent worlds, seed 4172, hard. Every model ran through the same no-skills Pi harness. The original engine permits 420 turns; models stop on death, escape, the engine limit, or the explicit protocol/provider safeguards below. No finish is invented for an incomplete run.

| Model | Stop | Turns | Floor | Floors cleared | Relics | HP | Kills | Deaths | Revisits | Invalid | Errors | Pi calls |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
'''+ '\n'.join(rows)+'''

## Controlled execution

Exact selections: `omni/codex/gpt-6-luna`, `omni/deepseek/deepseek-flash`, `omni/claude/claude-haiku-5-5`. Live catalog names: GPT 6 Luna, DeepSeek V4.1 Flash and Haiku 5.5. Pi reports its exact selected model/provider on every response. [Gateway verification](experiment-1-model-verification.json) matches this game's requests to the routed model identifiers. This is gateway-reported identity, not independent upstream attestation.

Each model used Pi `'''+j['piVersion']+'''`, low reasoning, 32,768 output tokens, omitted temperature, 240-second call timeout, a 420-turn cap and 420-call ceiling. All had the same system prompt, observation schema, context policy, JSON validation and sequence stop rules. Automatic retries and compaction were disabled.

Isolation flags: `'''+ ' '.join(j['settings']['flags'])+'''`. Calls ran in independent empty directories with restricted temporary configurations containing only the selected model. There was no fallback. Models could not use tools, skills, MCP or context files to inspect the engine, hidden map, seed or opponents. The lead alone owned the game engine and executed validated model actions.

Each request contained the shared prompt, the current known ASCII map, visible monsters/HP, remembered items/tiles, stats, known stairs, visits, legal actions and up to eight recent executed actions/events. Each model also received validation/provider feedback when its immediately previous response failed, including the turns actually executed by a partially valid sequence. No heuristic or scripted action replaced invalid output.

Responses contained 1–5 explicit actions. Sequences stopped on visible threats, blocked/illegal actions, changed floor, death, escape or engine limit. Five consecutive invalid structured responses or three consecutive provider errors stop that player; every such incomplete outcome is reported. Model-call caps include invalid, failed and interrupted calls. Interrupted calls whose completion/usage is unknown are not silently replayed or assigned invented token counts.

The original game script was moved intact to `baseline.html`; rules, seed generation, combat and fog of war are unchanged. Restart/resume reconstructs each world by replaying and verifying saved actions through that same engine before any new model call. The models themselves never receive replay implementation or hidden engine state.

## Measured usage

'''
for p in j['players']:
    u=p['usageRecorded'];notes+=f"- {p['name']}: {p['callElapsedSeconds']:.3f} summed call seconds; {u['input']:,} input, {u['output']:,} output, {u['cacheRead']:,} cache-read, {u['totalTokens']:,} total Pi-reported tokens.\n"
notes+='\n| Model | Run seconds | Avg seconds/turn | Avg seconds/call | Avg output tokens/sec |\n| --- | ---: | ---: | ---: | ---: |\n'
for p in j['players']:
    t=p['timing'];fmt=lambda value:'unavailable' if value is None else f'{value:.3f}'
    notes+=f"| {p['name']} | {fmt(t['elapsedSeconds'])} | {fmt(t['averageSecondsPerTurn'])} | {fmt(t['averageSecondsPerCall'])} | {fmt(t['averageOutputTokensPerSecond'])} |\n"
notes+='''
Rates are weighted by call time, not an unweighted mean of each call's rate. Output tokens include reasoning when the provider reports it there. Seconds/turn include validation/request overhead and are averages within this single experiment, not across multiple independent runs. Unknown token usage is not counted as zero.

Call seconds include Pi startup and provider response. No verified cost/billing claim is made. Public records exclude credentials, temporary configurations, raw provider diagnostics and hidden worlds. Provider-error feedback is sanitized for publication and marked; the unmodified gameplay prompt, actions, observations and validation feedback are retained. Previous trial records are retained in Git history, not in this experiment or the live results directory.

## Replay and verification

[Watch Experiment 1](../index.html) · [Download replay JSON](experiment-1.json) · [Scripted baseline](../baseline.html).

`node scripts/verify-replay.cjs results/experiment-1.json` verifies identical starting observations/settings, exact Pi model selections, every action's structured proposal, and deterministic reproduction of every saved observation/event. `node scripts/verify.cjs` checks original-policy parity, illegal input and fog boundaries. `python3 -m unittest discover -s scripts -p 'test_experiment.py' -v` checks model identity, JSON validation, no-substitution recovery feedback and checkpoint reconstruction/corruption detection.

Source revision: `'''+j['sourceRevision']+'''`. Original engine script SHA-256: `'''+j['engineScriptSha256']+'''`. Runner SHA-256: `'''+j['harnessSha256']+'''`.
'''
(ROOT/'results/experiment-1.md').write_text(notes)
print('Exported Experiment 1:',[(p['id'],p['stopReason'],p['result']['turn']) for p in j['players']])

readme="""<p><img src="logo.svg" alt="ROGUEM@RK" width="350"></p>

**One dungeon. Different minds.**

RogueMark compares real model actions in the seeded Dungeon Protocol roguelike.

[Watch Experiment 1](https://nicholashu.github.io/roguemark/) · [Scripted baseline](https://nicholashu.github.io/roguemark/baseline.html) · [Method and results](results/experiment-1.md)

## Experiment 1

Three models played independent seed-4172 hard worlds through the same Pi harness with skills and tools disabled. The original engine allows 420 turns.

| Model | Turns | Relics | HP | Stop |
| --- | ---: | ---: | ---: | --- |
"""
for p in j['players']:
    o=p['result'];readme+=f"| {p['name']} | {o['turn']} | {o['relics']} | {o['hp']} | {p['stopReason']} |\n"
readme+="""
The replay includes measured elapsed time, average seconds per turn/call and weighted Pi-reported output tokens per second. These are averages within one experiment; a single seed does not establish a general model ranking. Timeout means the dungeon objective was not completed. Previous pilots remain in Git history.

## Replay and verify

Serve the repository with a static HTTP server and open `index.html`. `baseline.html` runs the separately labeled scripted policies. Browser playback makes no model calls and needs no API keys.

The [replay JSON](results/experiment-1.json), [method](results/experiment-1.md) and [gateway model verification](results/experiment-1-model-verification.json) document real actions, settings, usage and limitations.

Verify with `node scripts/verify-replay.cjs results/experiment-1.json`, `node scripts/verify.cjs` and `python3 -m unittest discover -s scripts -p 'test_experiment*.py' -v`.
"""
(ROOT/'README.md').write_text(readme)
