<p><img src="logo.svg" alt="ROGUEM@RK" width="350"></p>

**One dungeon. Different minds.**

RogueMark records real model decisions in the seeded Dungeon Protocol roguelike. [Browse the experiments](https://nicholashu.github.io/roguemark/).

| Experiment | Context | Replay | Method |
| --- | --- | --- | --- |
| 1 | Current known map and eight recent detailed turns | [Watch](https://nicholashu.github.io/roguemark/replay.html?experiment=1) | [Results and controls](results/experiment-1.md) |
| 2 | Current known map, eight recent detailed turns and complete compact own-turn history | [Watch](https://nicholashu.github.io/roguemark/replay.html?experiment=2) | [Results and comparison](results/experiment-2.md) |
| 3 | Full own-turn history plus model-written explorer logs; journal calls share the budget | [Watch](https://nicholashu.github.io/roguemark/replay.html?experiment=3) | [Results and controls](results/experiment-3.md) |

| 4 | Hey, Listen! · Sol 6.2 max, one consultation attempt per floor | Pending recorded run | Advisor receives only current player knowledge |
| 5 | New Game+ · retrospective lessons on held-out seed 9821 | Pending recorded run | Matched no-retrospective control |
| 6 | The Fellowship · shared dungeon, team messages and resources | Pending recorded run | Rotating initiative, shared monsters and relics |

Experiments 1–3 use independent seed-4172 hard worlds, the unchanged 420-turn engine, the same Pi/no-skills protocol and low reasoning requested. DeepSeek connects directly to its official API; Luna and Haiku use OmniRoute. Experiment 1's original DeepSeek high-effort routing error is documented and superseded by its corrected low-effort run. A single run per model and seed is not a statistical ranking; provider reasoning is not independently attested.

The site replays recorded observations without model calls or API keys. It includes outcome tables, total runtime, average seconds per turn/call and weighted Pi-reported output tokens/sec.

## Verify

- `node scripts/verify-replay.cjs results/experiment-1.json`
- `node scripts/verify-replay.cjs results/experiment-2.json`
- `node scripts/verify-replay.cjs results/experiment-3.json`
- `node scripts/verify.cjs`
- `python3 -m unittest discover -s scripts -p 'test_experiment*.py' -v`

The experiment manifest is [results/experiments.json](results/experiments.json). Replay JSON, per-call wire audits, prompts, source hashes and limitations are linked from each experiment's method. Public records exclude credentials, headers, hidden worlds and raw provider response logs. Previous pilots remain in Git history.

## Run Experiments 4–6

Use the configured Pi and OmniRoute/direct DeepSeek credentials on the runner host. The new runners are `scripts/experiment45.py` (E4/E5), `scripts/experiment6.py` (E6) and `scripts/publish456.py` (verification and publication). Run `python3 scripts/experiment45.py --help`, `python3 scripts/experiment6.py --help` and `python3 scripts/publish456.py --help` for the exact CLI. Never publish fabricated results or private credentials. Planned experiments are not presented as recorded battles.

## Experiment 6b: schema-constrained replies

E6b starts a separate shared-dungeon trial using the same seed, models, low reasoning, prompt, game rules and budgets as E6. Each request supplies a JSON Schema requiring one currently legal action and a message of at most 280 characters, with no additional fields. Local action validation remains in place. The actual outgoing schema is hashed and verified before publication.

DeepSeek uses its official Responses API for JSON Schema output; Luna and Haiku use Chat Completions through the configured OmniRoute provider. No sampling settings change. E6 records are retained separately.

- Run: `python3 scripts/experiment6.py --variant 6b`
- Resume: `python3 scripts/experiment6.py --variant 6b --resume`
- Verify/publish: `python3 scripts/publish456.py 6b`
- Replay after publication: `party.html?experiment=6b`

## Experiment 6c: protocol damage

E6c starts a fresh schema-guided shared-dungeon trial. Invalid JSON, schema violations and illegal actions forfeit the action and cost the responding player 2 HP. Death at zero HP is permanent; dead players receive no more model calls, while survivors continue. Escaping after a teammate dies is partial success. Provider/network failures retain the existing call/turn accounting and infrastructure stops without protocol HP damage. The five-invalid-response abort is disabled for 6c.

Precise validation feedback appears on the next own turn. Invalid model replies are retained privately outside the repository. Earlier experiments remain separate.

- Run: `python3 scripts/experiment6.py --variant 6c`
- Resume: `python3 scripts/experiment6.py --variant 6c --resume`
- Verify/publish: `python3 scripts/publish456.py 6c`
- Replay after publication: `party.html?experiment=6c`
