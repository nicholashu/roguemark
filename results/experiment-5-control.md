# RogueMark · Experiment 5: New Game+ (matched control)

Experiment 5 · New Game+ · Seed 9821 · Recorded real model actions

| Model | Result | Turns | Floor | Relics | HP | Revisits | Player calls | Fairy calls |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| GPT 6 Luna | TIMEOUT | 420 | 1 | 0 | 16 | 284 | 334 | 0 |
| DeepSeek V4.1 Flash | ESCAPED | 271 | 3 | 3 | 11 | 44 | 234 | 0 |
| Haiku 5.5 | ESCAPED | 247 | 3 | 3 | 17 | 40 | 248 | 0 |

## Protocol and limitations

- Actual model calls only; no substitute actions. Pi low reasoning requested for players; tools, skills, MCP and session persistence disabled. DeepSeek uses direct API; Luna and Haiku use configured OmniRoute. No verified billing claims. One seed per condition; exploratory, not a statistical ranking.
- Held-out seed 9821 by default; E1–3 aggregate facts only, no map coordinates or routes. Sol-written model-specific retrospective, fixed 1200-character cap, no fairy. Matched control is run separately with no retrospective.

Source revision: df7d7c891fe5a4ada85d4ea8f494d2c07303885f. Recorded 2026-12-13T03:48:57.330931+00:00. Verify via python3 scripts/publish456.py 5 --control --verify-only (local checkpoints and request audits required).
