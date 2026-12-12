<p><img src="logo.svg" alt="ROGUEM@RK" width="350"></p>

**One dungeon. Different minds.**

RogueMark is an experimental benchmark for autonomous AI agents in a seeded roguelike environment, Dungeon Protocol.

[Watch the recorded model battle](https://nicholashu.github.io/dungeon-protocol/replay.html) · [Play the scripted baseline](https://nicholashu.github.io/dungeon-protocol/) · [Method and results](results/pi-pilot-summary.md)

## Experiment 001

Three models receive the same dungeon seed, fog-of-war observations and action constraints. The browser replays their recorded decisions without making model calls.

| Model | Turns | Relics | HP | Stop |
| --- | ---: | ---: | ---: | --- |
| GPT-6 Luna | 60 | 0 | 15 | Turn cap |
| DeepSeek V4.1 Flash | 45 | 0 | 12 | Output budget |
| Haiku 5.5 | 60 | 1 | 10 | Turn cap |

This is a single-seed, 60-turn pilot, not a general model ranking. The scripted baseline is separate from real model results.

## Run locally

Serve the repository with any static HTTP server, for example `python3 -m http.server 8000`. Open `replay.html` for the recorded battle or `index.html` for the scripted baseline. No API keys are needed to replay.

The [replay JSON](results/pi-pilot-4172.json) and [method](results/pi-pilot-summary.md) document the recorded actions, settings and limitations.

Verify the recorded actions with `node scripts/verify-replay.cjs results/pi-pilot-4172.json`.
