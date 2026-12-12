# RogueMark — Experiment 2: full turn history

All three requested models made real decisions in independent seed-4172 hard worlds. Each request includes the current fog-of-war observation, eight recent detailed turns, and a compact record of **every previously executed own turn**. Experiment 1's records remain unchanged.

| Model | Stop | Turns | Floor | Relics | HP | Kills | Revisits | Invalid | Errors | Pi calls |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| GPT 6 Luna | TIMEOUT | 420 | 2 | 2 | 16 | 9 | 239 | 38 | 2 | 159 |
| DeepSeek V4.1 Flash | ESCAPED | 320 | 3 | 3 | 8 | 17 | 83 | 3 | 0 | 129 |
| Haiku 5.5 | ESCAPED | 262 | 3 | 3 | 9 | 15 | 41 | 0 | 0 | 121 |

## Comparison with corrected Experiment 1

| Model | Relics: E1 → E2 | Final floor: E1 → E2 | Stop: E1 → E2 | Revisits: E1 → E2 |
| --- | --- | --- | --- | --- |
| GPT 6 Luna | 0 → 2 | 1 → 2 | TIMEOUT → TIMEOUT | 378 → 239 |
| DeepSeek V4.1 Flash | 1 → 3 | 2 → 3 | TIMEOUT → ESCAPED | 245 → 83 |
| Haiku 5.5 | 2 → 3 | 3 → 3 | TIMEOUT → ESCAPED | 185 → 41 |

A single run per model and seed does not establish a causal or general ranking. Revisits count movement onto an already-entered tile, not stationary attacks. The comparison keeps the original game, seed, difficulty, model selections, routes, Pi version, low-effort request, output cap, call/turn ceilings and action/validation rules fixed. The context change is full compact own-turn history and its common schema explanation in the shared prompt. More history also changes input token work and latency.

## Context and isolation

History rows are `[turn,floor,x,y,action,hp,potions,relics,events]`, derived solely from the player's executed action log and resulting observation. Movement is `N/E/S/W`; other actions are `heal/wait`. The log contains no hidden map, ground-truth state, opponent decisions, seed or suggested strategy. Invalid responses advance no turn unless their validated action prefix explicitly executed; history records only actual executed turns.

Every model uses Pi 1.9.1 with `--no-tools --no-skills --no-context-files --no-extensions --no-mcp --no-prompt-templates --no-themes --no-session --offline`. Each call starts in an empty directory with its one exact model configured. The history is injected through the gameplay JSON interface; models do not receive external tools, skills, persistent sessions or a policy to simulate. Each call still chooses 1–5 explicit actions. Sequences stop on threats, illegal actions, floor changes and terminal states. Five consecutive invalid responses, three consecutive provider failures, 420 game turns or 420 calls stop execution explicitly. Missing or incomplete outcomes are never invented.

Exact selections: `omni/codex/gpt-6-luna`, `deepseek-direct/deepseek-flash`, `omni/claude/claude-haiku-5-5`. Luna and Haiku keep their original OmniRoute route; DeepSeek keeps its corrected direct `https://api.deepseek.com/chat/completions` route. All requested low reasoning and 32,768 output tokens, omitted temperature and used the same 240-second call timeout with automatic retries/compaction disabled.

## Request and replay evidence

[Model/request verification](experiment-2-model-verification.json) links each actual outgoing request to its Pi call. Before sending, the audit checks endpoint, exact model, low reasoning, output cap and that full-history length equals current executed turn. The recorded history hash is verified against the call's complete history. [Gateway evidence](experiment-2-gateway-verification.json) separately matches the experiment-specific prompt to routed Luna/Haiku model records. These are request/routing records, not independent attestation of provider-internal reasoning. No credential, header or raw provider response is published.

The original game script is unchanged in `baseline.html`. `node scripts/verify-replay.cjs results/experiment-2.json` checks identical initial worlds/settings, exact selections, complete private histories, wire history hashes, validated action prefixes, and deterministic reproduction of every observation/event. Focused tests exercise history beyond eight turns, restoration, isolation between players, strict provider/model identity, JSON validation, no-substitution recovery and weighted timing.

## Measured timing

| Model | Run seconds | Seconds/turn | Seconds/call | Weighted output tokens/sec |
| --- | ---: | ---: | ---: | ---: |
| GPT 6 Luna | 720.729 | 1.716 | 4.494 | 20.089 |
| DeepSeek V4.1 Flash | 905.944 | 2.831 | 6.983 | 231.737 |
| Haiku 5.5 | 385.635 | 1.472 | 3.168 | 109.886 |

Run time spans the first call start through the last measured return; call averages use summed call durations. Output includes reasoning when reported. Rates include startup, request and harness overhead, not just model decoding. No independently verified billing or cost claim is made.

[Watch Experiment 2](../replay.html?experiment=2) · [Replay JSON](experiment-2.json) · [Experiment list](../index.html) · [Experiment 1 method](experiment-1.md).

Source revision: `8b4161210bf11fc1c3143dcad5a141351c724a5f`. Engine script SHA-256: `999ac234d6fe4fa2a2187e1d677be2602bdde42d8d74ced9744e730e95e7b2ee`. Shared harness SHA-256: `31be0d530864b70fee3bde200950e73bc3d47c631c9c0a8c3e5a196ef443edff`. Experiment runner SHA-256: `2283c1b0f98764bedd0b434ccd726eb8a425c0927205ceb6864913f344c5f2c3`.
