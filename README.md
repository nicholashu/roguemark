<p><img src="logo.svg" alt="ROGUEM@RK" width="350"></p>

**One dungeon. Different minds.**

RogueMark compares real model actions in the seeded Dungeon Protocol roguelike.

[Watch Experiment 1](https://nicholashu.github.io/roguemark/) · [Scripted baseline](https://nicholashu.github.io/roguemark/baseline.html) · [Method and results](results/experiment-1.md)

## Experiment 1

Three models played independent seed-4172 hard worlds through the same Pi harness with skills and tools disabled. The original engine allows 420 turns.

| Model | Turns | Relics | HP | Stop |
| --- | ---: | ---: | ---: | --- |
| GPT 6 Luna | 420 | 0 | 15 | TIMEOUT |
| DeepSeek V4.1 Flash | 420 | 1 | 16 | TIMEOUT |
| Haiku 5.5 | 420 | 2 | 2 | TIMEOUT |

DeepSeek was rerun directly with audited low-effort requests after OmniRoute was found rewriting its original low requests to high. Luna and Haiku retain their original Pi/OmniRoute runs. The network paths differ. The replay includes measured elapsed time, average seconds per turn/call and weighted Pi-reported output tokens per second. These are averages within one experiment; a single seed does not establish a general model ranking. Timeout means the dungeon objective was not completed. Previous pilots remain in Git history.

## Replay and verify

Serve the repository with a static HTTP server and open `index.html`. `baseline.html` runs the separately labeled scripted policies. Browser playback makes no model calls and needs no API keys.

The [replay JSON](results/experiment-1.json), [method](results/experiment-1.md) and [gateway model verification](results/experiment-1-model-verification.json) document real actions, settings, usage and limitations.

Verify with `node scripts/verify-replay.cjs results/experiment-1.json`, `node scripts/verify.cjs` and `python3 -m unittest discover -s scripts -p 'test_experiment*.py' -v`.
