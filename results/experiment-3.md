# RogueMark — Experiment 3: explorer logs

Real model decisions in independent seed-4172 hard worlds, using the unchanged original game. Each model writes and carries its own bounded explorer log.

| Model | Stop | Turns | Floor | Relics | HP | Revisits | Invalid actions | Invalid logs | Errors | Action calls | Journal calls |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| GPT 6 Luna | TIMEOUT | 420 | 3 | 3 | 13 | 152 | 46 | 1 | 0 | 186 | 174 |
| DeepSeek V4.1 Flash | ESCAPED | 276 | 3 | 3 | 11 | 57 | 2 | 16 | 0 | 117 | 132 |
| Haiku 5.5 | ESCAPED | 227 | 3 | 3 | 8 | 19 | 5 | 2 | 0 | 119 | 116 |

## Protocol and limitations

Experiment 2 context remains: current known map, last eight detailed turns and complete compact own-turn history. E3 adds a model-written explorer log of at most 1,200 Unicode characters.

After each executed nonterminal action batch, a separate journal call sees the actual resulting observation, executed actions/events and prior note. Only a valid model response replaces the note. No controller-written strategy or silent correction is supplied.

All action, journal and failed calls count toward the same 420-call ceiling. Only game actions consume the unchanged 420-turn engine limit. A journal is omitted after terminal states or exhausted call budget. This extra phase adds inference work and may reduce available action calls.

All players use the same Pi version with tools, skills, MCP, extensions, context files, templates, themes and persistent sessions disabled. Low reasoning is requested, max output is 32,768 tokens, temperature omitted and call timeout 240 seconds.

Luna and Haiku use their existing OmniRoute connections; DeepSeek V4.1 Flash uses its official direct API. Outgoing request settings and input hashes are audited. Gateway-reported routes are checked separately; provider-internal reasoning is not independently attested.

Invalid responses and provider failures execute no substitute actions or notes. A valid action prefix can execute before a later blocked action. Invalid logs preserve the previous accepted note and retry with explicit feedback.

Timing and weighted output tokens/sec include both phases, startup, networking and harness overhead; reported output may include reasoning. No verified billing or cost claim is made.

One run per model on one seed is exploratory evidence, not a statistical ranking or proof that logs caused an outcome. Prior experiments are preserved; no simulated ending is published.

Journal output must be exactly `{"explorerLog":"..."}` with at most 1,200 Unicode characters. It advances no game turn. Successful entries appear in the replay only at or after their actual batch-ending turn. Action output remains `{"actions":[...]}` with one to five explicit legal actions. Both phases receive the same shared prompt, current observation, complete compact own-history and last eight detailed turns. Sequence interruption, strict validation, no fallback and failure safeguards remain.

Exact routes: `omni/codex/gpt-6-luna`, `deepseek-direct/deepseek-flash`, `omni/claude/claude-haiku-5-5`.

## Measured timing, including journal calls

| Model | Run seconds | Seconds/turn | Seconds/call | Weighted output tokens/sec |
| --- | ---: | ---: | ---: | ---: |
| GPT 6 Luna | 1597.097 | 3.803 | 4.366 | 21.130 |
| DeepSeek V4.1 Flash | 1054.309 | 3.820 | 4.185 | 207.248 |
| Haiku 5.5 | 555.652 | 2.448 | 2.336 | 132.445 |

## Evidence

[Request verification](experiment-3-model-verification.json) and [gateway routing](experiment-3-gateway-verification.json) retain sanitized settings and hashes. `node scripts/verify-replay.cjs results/experiment-3.json` verifies every actual action/observation/event, complete own-history, model-authored log carryover, journal phases and outgoing hashes. No raw provider response or credential is published. The exact shared prompt and settings are included in [Replay JSON](experiment-3.json).

[Watch Experiment 3](../replay.html?experiment=3) · [Experiment list](../index.html).

Source revision: `cc8efbd21ef7319ab1990ba7a220f130122c0f66`. Engine SHA-256: `999ac234d6fe4fa2a2187e1d677be2602bdde42d8d74ced9744e730e95e7b2ee`. Harness SHA-256: `5270f936f86bb28a368e2cc6730d998d8de23fc6d3e159e581000538792d8a94`. Runner SHA-256: `789f0894ca61dbff1ba5912bc6e240ec5b42326807b01735d42b038d1b9c5a03`.
