"""Publish game-only all-Pi records, retaining the earlier API pilot separately."""
import json,pathlib
ROOT=pathlib.Path(__file__).resolve().parents[1]
j=json.loads((ROOT/'results/pi-4172.checkpoint.json').read_text())
for p in j['players']:
 p['settings']=j['settings'];p['executedModel']=p['requestedModel'] if p['steps'] else 'none · request rejected'
 for c in p['calls']:
  c.pop('response',None)
  if c.get('error'):c['error']='HTTP 400: Store must be set to false'
 for e in p['errors']:
  if 'Store must be set to false' in e['error']:e['error']='HTTP 400: Store must be set to false'
 p['callElapsedSeconds']=sum(c['seconds'] for c in p['calls'])
 p['usageRecorded']={k:sum(c.get('usage',{}).get(k,0) for c in p['calls']) for k in ['input','output','cacheRead','cacheWrite','totalTokens']}
j.update(recordedAt=j['completedAt'],contextPolicy=j['settings']['contextPolicy'],turnCap=60,replayTurns=max(p['result']['turn'] for p in j['players']),notice='All-Pi preflight: identical Pi CLI, no skills/tools/MCP/extensions/context files. Luna failed with HTTP 400 before an action. DeepSeek executed 5 turns and Haiku 3 from one call each; the group stopped at the failed preflight. No completed battle or winner.',limits=['All players used Pi '+j['piVersion']+' with the same built-in OpenAI-completions adapter, low thinking, 8,192-token limit, omitted temperature and zero automatic retries.','All skills, tools, MCP, extensions, prompt templates, context files and session persistence were disabled. Each call started in its own empty directory with only the selected model configured.','Each player had an independent seed-4172 hard world and received only the shared gameplay prompt, its fog-of-war observation and up to 8 recent actions/events. No seed, source, hidden map or opponent state was sent.','Luna failed before producing an action. The group stopped after one call per player; the planned 60-turn / 60-call pilot did not proceed. Sequence lengths differ because actual model proposals differed.','Pi reports the explicitly selected identifiers; upstream model identity is not independently attested. No fallback was configured. No action substitution was used.','Elapsed time includes Pi process startup and provider response. Usage is Pi-reported; costs and billing are unverified and omitted.','The earlier API runs are preserved separately as preliminary records. They are not part of this all-Pi preflight.','Engine rules, seed generation and fog of war are unchanged. Browser replay displays saved observations and executes no model or policy.'])
(ROOT/'results/pi-preflight-4172.json').write_text(json.dumps(j,indent=2)+'\n')
rows=[]
for p in j['players']:
 o=p['result'];rows.append(f"| {p['name']} | {p['stopReason']} | {o['turn']} | {o['floor']} | {o['relics']} | {o['hp']} | {p['invalidActions']} | {len(p['calls'])} |")
notes='''# All-Pi preflight — seed 4172, hard

This supersedes the earlier API execution as the current experiment. All three players were attempted through Pi with the same no-skills setup. Luna failed before an action; the group stopped after one call each. The planned 60-turn pilot did not start beyond preflight. No winner or completed three-model battle is claimed.

| Player | Stop | Executed turns | Floor | Relics | HP | Invalid actions | Pi calls |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
'''+ '\n'.join(rows)+'''

## Identical execution setup

Pi version: `'''+j['piVersion']+'''`. Each call used a new ephemeral Pi CLI process, an empty working directory and a restricted temporary agent configuration containing only the exact selected model. Every player used the same built-in `openai-completions` adapter through the existing configured OmniRoute gateway. The provider integration extension was disabled for every player. No fallback model was configured.

Shared flags: `'''+ ' '.join(j['settings']['flags'])+'''`. Shared `--thinking low`, model output limit 8,192, temperature omitted, automatic retries disabled and automatic compaction disabled. The adapter compatibility settings were identical: `supportsStore: true`, `maxTokensField: max_tokens`.

The exact model selections were `omni/codex/gpt-6-luna`, `omni/deepseek/deepseek-flash`, and `omni/claude/claude-haiku-5-5`. The live gateway catalog contained all three; Pi reported these selections in its assistant messages. Pi's selected identifier is not independent attestation of the upstream model. DeepSeek and Haiku returned real structured actions; Luna returned an error. No simulated model labels or heuristic replacements were used.

The shared system prompt and observation schema are in the replay JSON. The model received only its own fog-of-war map, visible monsters/HP, remembered items and tiles, stats, known stairs, legal actions and up to eight prior executed actions/events. No hidden map, seed, game implementation or other player's state was supplied. Tools, MCP, skills, context files, prompt templates, extensions and session persistence were disabled. Player processes had no gameplay-independent tool interface.

Each response was checked for a strict JSON action array, with at most five explicit actions and legal directions. No invalid output silently became a move. Sequences stopped on visible monsters, blocked moves, changed floor, terminal state or the pilot cap. Every player had an independent world generated by the original engine from seed 4172, hard. The engine's original `act`, seed generation and observation code was unchanged.

## Preflight blocker

Luna's clean Pi request returned HTTP 400: `Store must be set to false`. Its adapter was configured to emit `store:false`; the same gateway failure persisted. No Luna game action was executed. DeepSeek's first response supplied five valid moves; Haiku's supplied three. The lead stopped the group after this first round rather than continue unequal availability or substitute another model.

The setup is aligned, but this is only a failed availability preflight. A fair three-model battle still requires Luna to execute successfully through this gateway. Gateway repair is outside the published game results.

## Recorded usage

'''
for p in j['players']:notes+=f"- {p['name']}: {p['callElapsedSeconds']:.3f} seconds elapsed including Pi startup; {p['usageRecorded']['totalTokens']:,} Pi-reported tokens.\n"
notes+='''
No verified cost or billing claim is made. Failed calls' zero token reports do not establish zero billing. Credentials, temporary configurations, raw JSONL/provider diagnostics and hidden worlds are excluded from public records.

## Artifacts and proof

[All-Pi replay](../replay.html), [sanitized JSON](pi-preflight-4172.json). [Earlier API pilot](../replay.html?run=preliminary) and [its method notes](summary.md) remain accurately labeled preliminary.

`node scripts/verify-replay.cjs results/pi-preflight-4172.json` re-executes every actual saved action through the unchanged game engine and compares complete observations and events. It also checks that every executed action came from the corresponding model's structured proposal, including the zero-action blocked player. `node scripts/verify.cjs` independently compares 60 original-policy turns with the injected-action engine and checks invalid input/fog boundaries.

Source revision: `'''+j['sourceRevision']+'''`. Engine script SHA-256: `'''+j['engineScriptSha256']+'''`.
'''
(ROOT/'results/pi-summary.md').write_text(notes)
