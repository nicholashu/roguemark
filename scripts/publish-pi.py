"""Publish sanitized completed all-Pi pilots; preserve preliminary records separately."""
import json,pathlib
ROOT=pathlib.Path(__file__).resolve().parents[1]
j=json.loads((ROOT/'results/pi-4172.checkpoint.json').read_text())
assert j.get('completedAt') and j.get('preflightPassed'),'Pilot has not completed its successful preflight'
for p in j['players']:
 p['settings']=j['settings'];p['executedModel']=p['requestedModel'] if p['steps'] else 'none'
 for c in p['calls']:
  c.pop('response',None)
  if c.get('error'):c['error']='Provider request failed; see player error classification'
 for e in p['errors']:
  if 'Store must be set to false' in e.get('error',''):e['error']='HTTP 400: Store must be set to false'
 if p['stopReason']=='ERROR' and len(p['calls'])>=3 and all(c.get('stopReason')=='length' and c.get('validationError') for c in p['calls'][-3:]):
  p['stopReason']='OUTPUT_BUDGET';p['stopDetail']='Three consecutive output-budget-exhausted responses without an action'
 p['callElapsedSeconds']=sum(c['seconds'] for c in p['calls'])
 p['usageRecorded']={k:sum(c.get('usage',{}).get(k,0) for c in p['calls']) for k in ['input','output','cacheRead','cacheWrite','totalTokens']}
j.update(recordedAt=j['completedAt'],contextPolicy=j['settings']['contextPolicy'],turnCap=60,replayTurns=max(p['result']['turn'] for p in j['players']),notice='Real all-Pi pilot: same Pi CLI, no skills/tools/MCP/extensions/context files; seed 4172 hard, independent worlds, 60-turn cap each. Recorded outcomes below are pilot results, not fabricated dungeon finishes.',limits=['All players used Pi '+j['piVersion']+' with the same built-in OpenAI-completions adapter, low thinking, 8,192-token limit, omitted temperature and no automatic retries.','Skills, tools, MCP, extensions, prompt templates, context files and session persistence were disabled. Each call started in its own empty directory with only the selected model configured.','Each model received only the shared gameplay prompt, its fog-of-war observation and up to 8 recent executed actions/events. No seed, source, hidden map or opponent state was sent.','Each player had the same 60-turn / 60-call pilot budget, stopping on death, escape, cap or an explicit error. A capped result is incomplete dungeon progress.','Pi reports the explicitly selected identifiers; the gateway verification file checks gameplay requests against its routed model identifiers. Upstream model identity is not independently attested. No fallback or action substitution was configured.','Elapsed time includes Pi process startup and provider response. Usage is Pi-reported; costs and billing are unverified and omitted.','Earlier failed preflight and API runs are preserved separately and are excluded from this fresh pilot.','Engine rules, seed generation and fog of war are unchanged. Replay displays saved observations and executes no model or scripted policy.'])
verification=ROOT/'results/pi-model-verification-4172.json'
if verification.exists():j['modelVerification']=json.loads(verification.read_text())
(ROOT/'results/pi-pilot-4172.json').write_text(json.dumps(j,indent=2)+'\n')
rows=[]
for p in j['players']:
 o=p['result'];rows.append(f"| {p['name']} | {p['stopReason']} | {o['turn']} | {o['floor']} | {o['relics']} | {o['hp']} | {o['kills']} | {int(o['status']=='DEAD')} | {p['repeatedMoves']} | {p['invalidActions']} | {len(p['calls'])} |")
notes='''# Real all-Pi pilot — seed 4172, hard

All three requested models ran fresh independent worlds through the same Pi CLI setup. The pilot has a 60-turn cap per player; a cap is not a dungeon clear. This run supersedes the failed preflight and earlier API pilot.

| Player | Stop | Turns | Floor | Relics | HP | Kills | Deaths | Repeated moves | Invalid | Pi calls |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
'''+ '\n'.join(rows)+'''

## Same execution setup

Pi version: `'''+j['piVersion']+'''`. Each call used a new ephemeral Pi process, an empty working directory and a temporary agent configuration containing only the selected model. All three used the built-in `openai-completions` adapter through the configured OmniRoute gateway. No fallback was configured.

Shared flags: `'''+ ' '.join(j['settings']['flags'])+'''`. Shared `--thinking low`, output limit 8,192, temperature omitted, automatic retries and compaction disabled. Identical compatibility settings: `supportsStore: true`, `maxTokensField: max_tokens`. Pi elapsed time includes process startup and provider response, rather than pure inference latency.

Exact selections: `omni/codex/gpt-6-luna`, `omni/deepseek/deepseek-flash`, `omni/claude/claude-haiku-5-5`. The live catalog identified these as GPT 6 Luna, DeepSeek V4.1 Flash and Haiku 5.5. Pi's selected model/provider was checked on every response. [Gateway model verification](pi-model-verification-4172.json) checks the routed identifiers for requests carrying this game's prompt. This is gateway-reported identity, not independent upstream attestation.

The shared prompt and complete observation schema are in the replay JSON. Each model received only its own known ASCII map, visible monsters and HP, remembered items/tiles, current stats, known stairs, legal actions and last eight executed actions/events. No seed, hidden map, game implementation or opponent state was supplied. Skills, tools, MCP, context files, prompt templates, extensions and session persistence were disabled. Each model chose actual actions; no policy was generated and simulated.

Responses were strict JSON arrays of 1–5 explicit actions. Structure and legality were validated before execution. Invalid output consumed a model call, produced no substitute action, and was recorded. Sequences stopped on visible monsters, changed floor, blocked move, death/escape or cap. The game engine's original `act`, combat, seed generation and fog of war remain unchanged; only `decide` is injected with validated model actions.

Repeated moves count successful moves back into a previously entered tile (including the starting tile); stationary attacks are excluded. Each player had a 60-call cap as well as the 60-turn cap. Three consecutive invalid responses stop that player with an error. A single seed and short pilot do not establish a general model ranking.

## Fixed prerequisite

The Codex connection had `openaiStoreEnabled:true`. The gateway executor overwrote incoming `store:false` with `true`, causing HTTP 400: `Store must be set to false`. The setting was changed to false through the supported provider PATCH API, with other provider-specific fields verified unchanged. No gateway code deployment or model substitution was needed. The original failing Pi reproduction then returned four valid Luna actions, and this fresh run began afterward. Diagnostic actions and earlier runs are not included in these results.

## Measured usage

'''
for p in j['players']:notes+=f"- {p['name']}: {p['callElapsedSeconds']:.3f} summed Pi-call seconds; {p['usageRecorded']['input']:,} input tokens; {p['usageRecorded']['output']:,} output tokens; {p['usageRecorded']['cacheRead']:,} cache-read tokens; {p['usageRecorded']['totalTokens']:,} total tokens.\n"
for p in j['players']:
 if p.get('stopDetail'):notes+=f"\n{p['name']} stopped because: {p['stopDetail']}. Its saved state is incomplete dungeon progress.\n"
notes+='''
Usage is Pi-reported. No verified cost or billing claim is made. Credentials, temporary configurations, raw provider logs and hidden worlds are excluded from public files.

## Replay and proof

[Watch the pilot](../replay.html) · [Sanitized JSON](pi-pilot-4172.json) · [Failed preflight](../replay.html?run=preflight) · [Earlier API pilot](../replay.html?run=preliminary).

`node scripts/verify-replay.cjs results/pi-pilot-4172.json` re-executes every recorded model action through the unchanged engine and compares full resulting observations/events. Every action must trace to its model's recorded structured proposal. `node scripts/verify.cjs` compares 60 original-policy turns with injected-action outcomes and checks illegal input/fog boundaries. The browser uses snapshots directly and supports play, pause, seek and reset without executing a policy.

Source revision: `'''+j['sourceRevision']+'''`. Engine script SHA-256: `'''+j['engineScriptSha256']+'''`.
'''
(ROOT/'results/pi-pilot-summary.md').write_text(notes)
