<p><img src="logo.svg" alt="ROGUEM@RK" width="350"></p>

**One dungeon. Different minds.**

RogueMark records real model decisions in the seeded Dungeon Protocol roguelike. [Browse the experiments](https://nicholashu.github.io/roguemark/) or open the separate [scripted baseline](https://nicholashu.github.io/roguemark/baseline.html).

| Experiment | Context | Replay | Method |
| --- | --- | --- | --- |
| 1 | Current known map and eight recent detailed turns | [Watch](https://nicholashu.github.io/roguemark/replay.html?experiment=1) | [Results and controls](results/experiment-1.md) |
| 2 | Current known map, eight recent detailed turns and complete compact own-turn history | [Watch](https://nicholashu.github.io/roguemark/replay.html?experiment=2) | [Results and comparison](results/experiment-2.md) |
| 3 | Full own-turn history plus model-written explorer logs; journal calls share the budget | [Watch](https://nicholashu.github.io/roguemark/replay.html?experiment=3) | [Results and controls](results/experiment-3.md) |

All three experiments use independent seed-4172 hard worlds, the unchanged 420-turn engine, the same Pi/no-skills protocol and low reasoning requested. DeepSeek connects directly to its official API; Luna and Haiku use OmniRoute. Experiment 1's original DeepSeek high-effort routing error is documented and superseded by its corrected low-effort run. A single run per model and seed is not a statistical ranking; provider reasoning is not independently attested.

The site replays recorded observations without model calls or API keys. It includes outcome tables, total runtime, average seconds per turn/call and weighted Pi-reported output tokens/sec.

## Verify

- `node scripts/verify-replay.cjs results/experiment-1.json`
- `node scripts/verify-replay.cjs results/experiment-2.json`
- `node scripts/verify-replay.cjs results/experiment-3.json`
- `node scripts/verify.cjs`
- `python3 -m unittest discover -s scripts -p 'test_experiment*.py' -v`

The experiment manifest is [results/experiments.json](results/experiments.json). Replay JSON, per-call wire audits, prompts, source hashes and limitations are linked from each experiment's method. Public records exclude credentials, headers, hidden worlds and raw provider response logs. Previous pilots remain in Git history.
