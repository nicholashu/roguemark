# RogueMark — Experiment 1

Three real models, independent worlds, seed 4172, hard. DeepSeek is a corrected direct-API low-effort rerun; Luna and Haiku retain their original runs. Every model ran through the same no-skills Pi harness. The original engine permits 420 turns; models stop on death, escape, the engine limit, or the explicit protocol/provider safeguards below. No finish is invented for an incomplete run.

| Model | Stop | Turns | Floor | Floors cleared | Relics | HP | Kills | Deaths | Revisits | Invalid | Errors | Pi calls |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| GPT 6 Luna | TIMEOUT | 420 | 1 | 0 | 0 | 15 | 1 | 0 | 378 | 38 | 2 | 143 |
| DeepSeek V4.1 Flash | TIMEOUT | 420 | 2 | 1 | 1 | 16 | 12 | 0 | 245 | 0 | 0 | 130 |
| Haiku 5.5 | TIMEOUT | 420 | 3 | 2 | 2 | 2 | 17 | 0 | 185 | 6 | 0 | 216 |

## Controlled execution

Exact selections: `omni/codex/gpt-6-luna`, `deepseek-direct/deepseek-flash`, `omni/claude/claude-haiku-5-5`. Live catalog names: GPT 6 Luna, DeepSeek V4.1 Flash and Haiku 5.5. Pi reports its exact selected model/provider on every response. [Execution verification](experiment-1-model-verification.json) separates retained gateway selections from the [direct DeepSeek request audit](experiment-1-direct-verification.json). This is recorded request/routing evidence, not independent upstream execution attestation.

Each model used Pi `1.9.1`, requested low reasoning, 32,768 output tokens, omitted temperature, 240-second call timeout, a 420-turn cap and 420-call ceiling. All had the same system prompt, observation schema, context policy, JSON validation and sequence stop rules. Automatic retries and compaction were disabled.

Isolation flags: `--no-tools --no-skills --no-context-files --no-extensions --no-mcp --no-prompt-templates --no-themes --no-session --offline`. Calls ran in independent empty directories with restricted temporary configurations containing only the selected model. There was no fallback. Models could not use tools, skills, MCP or context files to inspect the engine, hidden map, seed or opponents. The lead alone owned the game engine and executed validated model actions.

Each request contained the shared prompt, the current known ASCII map, visible monsters/HP, remembered items/tiles, stats, known stairs, visits, legal actions and up to eight recent executed actions/events. Each model also received validation/provider feedback when its immediately previous response failed, including the turns actually executed by a partially valid sequence. No heuristic or scripted action replaced invalid output.

Responses contained 1–5 explicit actions. Sequences stopped on visible threats, blocked/illegal actions, changed floor, death, escape or engine limit. Five consecutive invalid structured responses or three consecutive provider errors stop that player; every such incomplete outcome is reported. Model-call caps include invalid, failed and interrupted calls. Interrupted calls whose completion/usage is unknown are not silently replayed or assigned invented token counts.

The original game script was moved intact to `baseline.html`; rules, seed generation, combat and fog of war are unchanged. Restart/resume reconstructs each world by replaying and verifying saved actions through that same engine before any new model call. The models themselves never receive replay implementation or hidden engine state.

## Reasoning correction and transport limits

[Sanitized OmniRoute application-log evidence](experiment-1-reasoning-correction.json) showed `deepseek/deepseek-flash: normalized reasoning_effort low → high` for all 149 original DeepSeek calls. The explicit `deepseek-flash-low` gateway alias hit the same bug. That result is [superseded](experiment-1-superseded-high.json) and excluded from this comparison. The gateway was not patched or redeployed.

The corrected DeepSeek run starts a fresh seed-4172 hard world and uses the same Pi, no-skills flags, prompt, observation/history policy, output limit and turn/call caps. Pi connects directly to the official `https://api.deepseek.com/chat/completions` endpoint with the existing API key. An outbound audit rejects any other endpoint/model or any effort other than `low` before sending; it stores only safe settings/status metadata. Credentials, headers and raw response logs are excluded.

Luna and Haiku were not rerun. All their incoming requests selected low. No Haiku normalization events were logged; the installed Haiku5.5 translator maps low to native adaptive thinking with `output_config.effort=low`. Historical Claude outgoing payloads were not retained. Claude uses OAuth, not the DeepSeek API key.

Transport paths now differ: retained runs passed through OmniRoute; corrected DeepSeek bypasses it. End-to-end speed figures include their respective paths and cannot isolate provider inference speed. Per-player source revision, runner hash and timestamps are recorded in `runProvenance`.

## Measured usage

- GPT 6 Luna: 580.270 summed call seconds; 158,214 input, 13,085 output, 0 cache-read, 171,299 total Pi-reported tokens.
- DeepSeek V4.1 Flash: 1108.607 summed call seconds; 116,408 input, 260,737 output, 49,920 cache-read, 427,065 total Pi-reported tokens.
- Haiku 5.5: 799.960 summed call seconds; 203,207 input, 87,070 output, 169,635 cache-read, 459,912 total Pi-reported tokens.

| Model | Run seconds | Avg seconds/turn | Avg seconds/call | Avg output tokens/sec |
| --- | ---: | ---: | ---: | ---: |
| GPT 6 Luna | 582.995 | 1.388 | 4.058 | 22.550 |
| DeepSeek V4.1 Flash | 1110.140 | 2.643 | 8.528 | 235.193 |
| Haiku 5.5 | 804.975 | 1.917 | 3.704 | 108.843 |

Rates are weighted by call time, not an unweighted mean of each call's rate. Output tokens include reasoning when the provider reports it there. Seconds/turn include validation/request overhead and are averages within this single experiment, not across multiple independent runs. Unknown token usage is not counted as zero.

Call seconds include Pi startup and provider response. No verified cost/billing claim is made. Public records exclude credentials, temporary configurations, raw provider diagnostics and hidden worlds. Provider-error feedback is sanitized for publication and marked; the unmodified gameplay prompt, actions, observations and validation feedback are retained. Previous trial records are retained in Git history, not in this experiment or the live results directory.

## Replay and verification

[Watch Experiment 1](../replay.html?experiment=1) · [Download replay JSON](experiment-1.json) · [Scripted baseline](../baseline.html).

`node scripts/verify-replay.cjs results/experiment-1.json` verifies identical starting observations/settings, exact Pi model selections, every action's structured proposal, and deterministic reproduction of every saved observation/event. `node scripts/verify.cjs` checks original-policy parity, illegal input and fog boundaries. `python3 -m unittest discover -s scripts -p 'test_experiment.py' -v` checks model identity, JSON validation, no-substitution recovery feedback and checkpoint reconstruction/corruption detection.

Source revision: `0bdb7d87aed84f38e71abfddb7b51ab1743224eb`. Original engine script SHA-256: `999ac234d6fe4fa2a2187e1d677be2602bdde42d8d74ced9744e730e95e7b2ee`. Runner SHA-256: `a019457a468a52768a345b92b10427ab391834eac59928759de25e303d07e321`.
