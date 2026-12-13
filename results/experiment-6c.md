# RogueMark · Experiment 6c: The Fellowship · Protocol damage

Experiment 6c · One shared dungeon · ESCAPED

| Model | Result | Actions | HP | Calls |
| --- | --- | ---: | ---: | ---: |
| GPT 6 Luna | ESCAPED | 192 | 8 | 198 |
| DeepSeek V4.1 Flash | ESCAPED | 198 | 16 | 198 |
| Haiku 5.5 | ESCAPED | 196 | 20 | 198 |

## Protocol and limitations

- Actual model calls only; no substitute actions. Pi low reasoning requested for players; tools, skills, MCP and session persistence disabled. DeepSeek uses direct API; Luna and Haiku use configured OmniRoute. No verified billing claims. One seed per condition; exploratory, not a statistical ranking.
- Shared map, items, enemies and team relics. Cooccupancy allowed, rotating initiative, monster phase once per round, optional 280-character broadcasts, adjacent potion transfer. Surviving players descend together. Partial escape is not full success. Different multiplayer rules mean individual turn counts are not directly comparable to solo trials.
- Fresh E6c trial with E6b response schemas. Invalid JSON, schema violations and illegal actions forfeit the action and immediately cost the responding player 2 HP, equally for every model. At zero HP the player dies permanently and receives no further calls; survivors continue. The five-invalid-response abort is disabled. Provider/network failures and interrupted requests cause no protocol HP damage and retain their call/turn accounting and infrastructure stop rules. Precise validation feedback is supplied on the next own turn. Raw invalid replies remain private. DeepSeek uses its official Responses API; Luna and Haiku use Chat Completions via OmniRoute.

Source revision: c5e4a60c4c05d76d0f350739450d36ab301bc9ce. Recorded 2026-12-13T07:21:26.910824+00:00. Verify via python3 scripts/publish456.py 6c --verify-only (local checkpoints and request audits required).
