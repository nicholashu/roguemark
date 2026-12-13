# RogueMark · Experiment 5: New Game+

Experiment 5 · New Game+ · Seed 9821 · Recorded real model actions

| Model | Result | Turns | Floor | Relics | HP | Revisits | Player calls | Fairy calls |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| GPT 6 Luna | ESCAPED | 373 | 3 | 3 | 10 | 107 | 377 | 0 |
| DeepSeek V4.1 Flash | ESCAPED | 272 | 3 | 3 | 7 | 62 | 236 | 0 |
| Haiku 5.5 | ESCAPED | 272 | 3 | 3 | 9 | 61 | 266 | 0 |

## Protocol and limitations

- Actual model calls only; no substitute actions. Pi low reasoning requested for players; tools, skills, MCP and session persistence disabled. DeepSeek uses direct API; Luna and Haiku use configured OmniRoute. No verified billing claims. One seed per condition; exploratory, not a statistical ranking.
- Held-out seed 9821 by default; E1–3 aggregate facts only, no map coordinates or routes. Sol-written model-specific retrospective, fixed 1200-character cap, no fairy. Matched control is run separately with no retrospective.

## Matched no-retrospective control

- GPT 6 Luna: TIMEOUT, 420 turns, 0 relics.
- DeepSeek V4.1 Flash: ESCAPED, 271 turns, 3 relics.
- Haiku 5.5: ESCAPED, 247 turns, 3 relics.

[Control replay JSON](experiment-5-control.json) · [Control method](experiment-5-control.md)

Source revision: df7d7c891fe5a4ada85d4ea8f494d2c07303885f. Recorded 2026-12-13T04:21:41.144846+00:00. Verify via python3 scripts/publish456.py 5 --verify-only (local checkpoints and request audits required).
