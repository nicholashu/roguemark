# RogueMark · Experiment 4: Hey, Listen!

Experiment 4 · Hey, Listen! · Seed 4172 · Recorded real model actions

| Model | Result | Turns | Floor | Relics | HP | Revisits | Player calls | Fairy calls |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| GPT 6 Luna | CALL_CAP | 389 | 2 | 1 | 17 | 218 | 420 | 1 |
| DeepSeek V4.1 Flash | ESCAPED | 298 | 3 | 3 | 10 | 46 | 259 | 0 |
| Haiku 5.5 | PROVIDER_ERROR | 127 | 3 | 2 | 20 | 11 | 141 | 0 |

## Protocol and limitations

- Actual model calls only; no substitute actions. Pi low reasoning requested for players; tools, skills, MCP and session persistence disabled. DeepSeek uses direct API; Luna and Haiku use configured OmniRoute. No verified billing claims. One seed per condition; exploratory, not a statistical ranking.
- Same seed, E3 explorer journals retained. Sol 6.2 max requested, one consultation attempt per floor, zero game turns and one player call for requesting advice; separate advisor calls and usage reported. Advisor sees only the requesting player’s observations/history/journal, not hidden tiles.

## Fairy consultations

- GPT 6 Luna: 1 attempts; 1 accepted; advisor call seconds 21.63.
- DeepSeek V4.1 Flash: 0 attempts; 0 accepted; advisor call seconds 0.00.
- Haiku 5.5: 0 attempts; 0 accepted; advisor call seconds 0.00.

Source revision: ea0830f4f0a81d4953622d98aef9106d44874da4. Recorded 2026-12-13T03:17:57.780221+00:00. Verify via python3 scripts/publish456.py 4 --verify-only (local checkpoints and request audits required).
