"""Create a game-only public artifact from the private, allowlisted checkpoints."""
import hashlib,json,pathlib,subprocess
root=pathlib.Path(__file__).resolve().parents[1]
h=json.loads((root/'results/battle-4172-haiku.json').read_text());haiku=h['players'][0]
d=json.loads((root/'results/deepseek.checkpoint.json').read_text())
d.update(name='DeepSeek V4.1 Flash · preliminary',executedModel='deepseek-flash',result=d['steps'][-1]['after'],stopReason='STOPPED_PRELIMINARY',settings={'temperature':0,'reasoning_effort':'low','max_tokens':2048,'stream':False})
d['repeatedMoves']=0
positions=set()
for step in d['steps']:
 a,b=step['before'],step['after'];p=(b['floor'],b['x'],b['y'])
 if step['action']['type']=='move' and (a['x'],a['y'])!=(b['x'],b['y']):d['repeatedMoves']+=p in positions;positions.add(p)
haiku.update(name='Haiku 5.5',executedModel='claude-haiku-5-5',settings=h['settings'])
for p in [haiku,d]:
 for c in p['calls']:
  raw=c.pop('response',None)
  try:c['proposedActions']=json.loads(raw)['actions']
  except (TypeError,ValueError,KeyError):c['proposedActions']=None
 for step in p['steps']:step.pop('engineEvent',None)
 p['inferenceSecondsRecorded']=sum(c['seconds'] for c in p['calls'])
 p['usageRecorded']={k:sum((c.get('usage') or {}).get(k,0) for c in p['calls']) for k in ['prompt_tokens','completion_tokens','total_tokens']}
meta={k:h[k] for k in ['schema','seed','difficulty','sourceRevision','engineSha256','prompt','turnCap','contextPolicy']}
meta.update(recordedAt=h['completedAt'],players=[haiku,d],blockedPlayers=[{'name':'GPT 6 Luna','requestedModel':'codex/gpt-6-luna','executedActions':0,'error':'HTTP 400: Store must be set to false, including an explicit store:false native Responses retry.','cleanPiAttempt':{'skills':False,'tools':False,'extensions':False,'contextFiles':False,'mcp':False},'fallbackUsed':False}],notice='Haiku completed a 60-turn pilot. DeepSeek is a stopped 7-turn preliminary run with a smaller output budget. Luna is blocked by HTTP 400. This is not a completed or fair three-model battle.',limits=['Different output budgets: Haiku 8,192; preliminary DeepSeek 2,048. No winner or general ranking is claimed.','DeepSeek records are a checkpoint: 8 completed calls; the canceled in-flight call is not included.','All executed actions came from actual model responses. No heuristic substitution. Model identity is gateway-reported, not independently attested.','No tools, skills, hidden map, seed or other player state were sent in gameplay calls. Identical gameplay prompt and current observation plus up to 8 recent action/event records.','Zero deaths in the recorded runs. Repeated moves count successful moves into an already-entered tile, excluding stationary attacks.','Token usage and elapsed inference are reported only for recorded calls. Billing/costs are unverified and omitted.','Game engine, seed generation, combat and fog of war are unchanged. Replay displays recorded observations; it does not regenerate gameplay.'])
(root/'results/pilot-4172.json').write_text(json.dumps(meta,indent=2)+'\n')
rows=[]
for p in meta['players']:
 o=p['result'];rows.append(f"| {p['name']} | {p['stopReason']} | {o['turn']} | {o['floor']} | {o['relics']} | {o['hp']} | {o['kills']} | {p['repeatedMoves']} | {p['invalidActions']} | {len(p['calls'])} |")
summary='''# Real model pilot — seed 4172, hard

The requested three-model battle could not complete. Haiku 5.5 completed its 60-turn pilot, not the dungeon. DeepSeek was stopped during the preliminary setup. GPT 6 Luna never executed an action. There is no winner.

| Player | Stop | Turns | Floor | Relics | HP | Kills | Repeated moves | Invalid responses/actions | Recorded calls |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
'''+ '\n'.join(rows)+'''
| GPT 6 Luna | BLOCKED: HTTP 400 | 0 | — | — | — | — | — | — | 0 executable |

## Execution and isolation

Calls used the configured OmniRoute gateway. Requested / returned identifiers: `claude/claude-haiku-5-5` / `claude-haiku-5-5`; `deepseek/deepseek-flash` / `deepseek-flash`. The gateway catalog named these Haiku 5.5 and DeepSeek V4.1 Flash. Identifiers were checked before executing actions. No fallback model or scripted action replacement was used. Gateway identity cannot independently attest an upstream model.

The model received only the shared gameplay prompt, current fog-of-war observation and last eight actions/events. No seed, hidden map, game source, opponent state, tools or skills were provided. Each JSON response proposed 1–5 actions, checked for structure and legality. Sequences stopped on visible monsters, changed floor, blocked action, terminal status or pilot cap. Engine `act`, combat, world generation and visibility ran from the original index script, with only `decide` replaced by the validated supplied action. The original site remains an accurately labeled scripted baseline.

Haiku used low reasoning, 8,192 output tokens and no explicit temperature. DeepSeek's preliminary run used low reasoning, temperature 0 and 2,048 output tokens. Five responses exhausted the output budget in reasoning and provided no action; they consumed no game turn. The lead stopped the run to avoid spending more while Luna was blocked. Eight completed DeepSeek calls are checkpointed; a canceled in-flight call is excluded. These settings and unequal run lengths preclude a fair comparison.

## Luna blocker and retries

`codex/gpt-6-luna` was present in the live catalog. Chat completions and native Responses calls returned HTTP 400. A separate clean Pi attempt disabled tools, skills, extensions, MCP, context-file discovery, prompt templates and session persistence, from an empty working directory with only the exact model configured. Pi exposed the upstream error: `Store must be set to false`. Further streaming and native Responses retries containing `store:false` still failed. No Luna action was executed. Fixing the gateway is outside this game's results publication; the battle remains incomplete.

## Measured usage

'''
for p in meta['players']:summary+=f"- {p['name']}: {p['inferenceSecondsRecorded']:.3f} summed inference seconds; {p['usageRecorded']['prompt_tokens']:,} prompt tokens; {p['usageRecorded']['completion_tokens']:,} completion tokens; {p['usageRecorded']['total_tokens']:,} total tokens.\n"
summary+='''
Usage is gateway-reported. No billing data or cost estimate is claimed. Repeated moves count successful moves into already-entered tiles; stationary attacks do not count. Both recorded runs have zero deaths.

## Replay and proof

[Watch recorded observations](../replay.html). [Download sanitized replay](pilot-4172.json). Public records include prompt, settings, observations, proposed structured actions, executed actions, events, outcomes, model identifiers, elapsed inference and usage. They exclude credentials, raw provider logs, private diagnostics and hidden worlds.

Source engine revision: `'''+meta['sourceRevision']+'''`. Original index SHA-256: `'''+meta['engineSha256']+'''`.

Verification: `node scripts/verify.cjs` compares original-policy outcomes with injected actions, rejects invalid input without consuming a turn and checks fog-of-war boundaries. `node scripts/verify-replay.cjs` re-executes every recorded action through the original engine and compares the complete resulting observation and events. The browser replay uses snapshots directly, including pause/reset/seek, so it makes no provider calls and invokes no policy.
'''
(root/'results/summary.md').write_text(summary)
