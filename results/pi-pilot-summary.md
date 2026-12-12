# Real all-Pi pilot — seed 4172, hard

All three requested models ran fresh independent worlds through the same Pi CLI setup. The pilot has a 60-turn cap per player; a cap is not a dungeon clear. This run supersedes the failed preflight and earlier API pilot.

| Player | Stop | Turns | Floor | Relics | HP | Kills | Deaths | Repeated moves | Invalid | Pi calls |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| GPT 6 Luna | PILOT_CAP | 60 | 1 | 0 | 15 | 1 | 0 | 29 | 4 | 19 |
| DeepSeek V4.1 Flash | OUTPUT_BUDGET | 45 | 1 | 0 | 12 | 3 | 0 | 6 | 7 | 26 |
| Haiku 5.5 | PILOT_CAP | 60 | 1 | 1 | 10 | 5 | 0 | 6 | 0 | 29 |

## Same execution setup

Pi version: `1.9.1`. Each call used a new ephemeral Pi process, an empty working directory and a temporary agent configuration containing only the selected model. All three used the built-in `openai-completions` adapter through the configured OmniRoute gateway. No fallback was configured.

Shared flags: `--no-tools --no-skills --no-context-files --no-extensions --no-mcp --no-prompt-templates --no-themes --no-session --offline`. Shared `--thinking low`, output limit 8,192, temperature omitted, automatic retries and compaction disabled. Identical compatibility settings: `supportsStore: true`, `maxTokensField: max_tokens`. Pi elapsed time includes process startup and provider response, rather than pure inference latency.

Exact selections: `omni/codex/gpt-6-luna`, `omni/deepseek/deepseek-flash`, `omni/claude/claude-haiku-5-5`. The live catalog identified these as GPT 6 Luna, DeepSeek V4.1 Flash and Haiku 5.5. Pi's selected model/provider was checked on every response. [Gateway model verification](pi-model-verification-4172.json) checks the routed identifiers for requests carrying this game's prompt. This is gateway-reported identity, not independent upstream attestation.

The shared prompt and complete observation schema are in the replay JSON. Each model received only its own known ASCII map, visible monsters and HP, remembered items/tiles, current stats, known stairs, legal actions and last eight executed actions/events. No seed, hidden map, game implementation or opponent state was supplied. Skills, tools, MCP, context files, prompt templates, extensions and session persistence were disabled. Each model chose actual actions; no policy was generated and simulated.

Responses were strict JSON arrays of 1–5 explicit actions. Structure and legality were validated before execution. Invalid output consumed a model call, produced no substitute action, and was recorded. Sequences stopped on visible monsters, changed floor, blocked move, death/escape or cap. The game engine's original `act`, combat, seed generation and fog of war remain unchanged; only `decide` is injected with validated model actions.

Repeated moves count successful moves back into a previously entered tile (including the starting tile); stationary attacks are excluded. Each player had a 60-call cap as well as the 60-turn cap. Three consecutive invalid responses stop that player with an error. A single seed and short pilot do not establish a general model ranking.

## Fixed prerequisite

The Codex connection had `openaiStoreEnabled:true`. The gateway executor overwrote incoming `store:false` with `true`, causing HTTP 400: `Store must be set to false`. The setting was changed to false through the supported provider PATCH API, with other provider-specific fields verified unchanged. No gateway code deployment or model substitution was needed. The original failing Pi reproduction then returned four valid Luna actions, and this fresh run began afterward. Diagnostic actions and earlier runs are not included in these results.

## Measured usage

- GPT 6 Luna: 86.140 summed Pi-call seconds; 18,666 input tokens; 1,983 output tokens; 0 cache-read tokens; 20,649 total tokens.
- DeepSeek V4.1 Flash: 470.687 summed Pi-call seconds; 18,030 input tokens; 106,386 output tokens; 11,008 cache-read tokens; 135,424 total tokens.
- Haiku 5.5: 92.016 summed Pi-call seconds; 25,257 input tokens; 6,838 output tokens; 19,124 cache-read tokens; 51,219 total tokens.

DeepSeek V4.1 Flash stopped because: Three consecutive output-budget-exhausted responses without an action. Its saved state is incomplete dungeon progress.

Usage is Pi-reported. No verified cost or billing claim is made. Credentials, temporary configurations, raw provider logs and hidden worlds are excluded from public files.

## Replay and proof

[Watch the pilot](../replay.html) · [Sanitized JSON](pi-pilot-4172.json) · [Failed preflight](../replay.html?run=preflight) · [Earlier API pilot](../replay.html?run=preliminary).

`node scripts/verify-replay.cjs results/pi-pilot-4172.json` re-executes every recorded model action through the unchanged engine and compares full resulting observations/events. Every action must trace to its model's recorded structured proposal. `node scripts/verify.cjs` compares 60 original-policy turns with injected-action outcomes and checks illegal input/fog boundaries. The browser uses snapshots directly and supports play, pause, seek and reset without executing a policy.

Source revision: `63337f8031b3aa7db061f75dffa8342e6e48efb3`. Engine script SHA-256: `999ac234d6fe4fa2a2187e1d677be2602bdde42d8d74ced9744e730e95e7b2ee`.
