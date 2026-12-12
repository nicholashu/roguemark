> Historical run. The Codex storage setting was subsequently fixed. See the [current all-Pi pilot](pi-pilot-summary.md).

# Real model pilot — seed 4172, hard

The requested three-model battle could not complete. Haiku 5.5 completed its 60-turn pilot, not the dungeon. DeepSeek was stopped during the preliminary setup. GPT 6 Luna never executed an action. There is no winner.

| Player | Stop | Turns | Floor | Relics | HP | Kills | Repeated moves | Invalid responses/actions | Recorded calls |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Haiku 5.5 | PILOT_CAP | 60 | 1 | 0 | 12 | 4 | 6 | 0 | 27 |
| DeepSeek V4.1 Flash · preliminary | STOPPED_PRELIMINARY | 7 | 1 | 0 | 18 | 0 | 0 | 5 | 8 |
| GPT 6 Luna | BLOCKED: HTTP 400 | 0 | — | — | — | — | — | — | 0 executable |

## Execution and isolation

Calls used the configured OmniRoute gateway. Requested / returned identifiers: `claude/claude-haiku-5-5` / `claude-haiku-5-5`; `deepseek/deepseek-flash` / `deepseek-flash`. The gateway catalog named these Haiku 5.5 and DeepSeek V4.1 Flash. Identifiers were checked before executing actions. No fallback model or scripted action replacement was used. Gateway identity cannot independently attest an upstream model.

The model received only the shared gameplay prompt, current fog-of-war observation and last eight actions/events. No seed, hidden map, game source, opponent state, tools or skills were provided. Each JSON response proposed 1–5 actions, checked for structure and legality. Sequences stopped on visible monsters, changed floor, blocked action, terminal status or pilot cap. Engine `act`, combat, world generation and visibility ran from the original index script, with only `decide` replaced by the validated supplied action. The original site remains an accurately labeled scripted baseline.

Haiku used low reasoning, 8,192 output tokens and no explicit temperature. DeepSeek's preliminary run used low reasoning, temperature 0 and 2,048 output tokens. Five responses exhausted the output budget in reasoning and provided no action; they consumed no game turn. The lead stopped the run to avoid spending more while Luna was blocked. Eight completed DeepSeek calls are checkpointed; a canceled in-flight call is excluded. These settings and unequal run lengths preclude a fair comparison.

## Luna blocker and retries

`codex/gpt-6-luna` was present in the live catalog. Chat completions and native Responses calls returned HTTP 400. A separate clean Pi attempt disabled tools, skills, extensions, MCP, context-file discovery, prompt templates and session persistence, from an empty working directory with only the exact model configured. Pi exposed the upstream error: `Store must be set to false`. Further streaming and native Responses retries containing `store:false` still failed. No Luna action was executed. Fixing the gateway is outside this game's results publication; the battle remains incomplete.

## Measured usage

- Haiku 5.5: 72.647 summed inference seconds; 37,650 prompt tokens; 6,658 completion tokens; 44,308 total tokens.
- DeepSeek V4.1 Flash · preliminary: 107.356 summed inference seconds; 6,914 prompt tokens; 14,276 completion tokens; 21,190 total tokens.

Usage is gateway-reported. No billing data or cost estimate is claimed. Repeated moves count successful moves into already-entered tiles; stationary attacks do not count. Both recorded runs have zero deaths.

## Replay and proof

[Watch recorded observations](../replay.html). [Download sanitized replay](pilot-4172.json). Public records include prompt, settings, observations, proposed structured actions, executed actions, events, outcomes, model identifiers, elapsed inference and usage. They exclude credentials, raw provider logs, private diagnostics and hidden worlds.

Source engine revision: `dbc9813d2e988e76dd89e9aa532acaa2aa2c78ea`. Original index SHA-256: `d18b81c1f776eb283ba7505d794ff3126d838f150e8f1e6a00e9e5a319f98541`.

Verification: `node scripts/verify.cjs` compares original-policy outcomes with injected actions, rejects invalid input without consuming a turn and checks fog-of-war boundaries. `node scripts/verify-replay.cjs` re-executes every recorded action through the original engine and compares the complete resulting observation and events. The browser replay uses snapshots directly, including pause/reset/seek, so it makes no provider calls and invokes no policy.
