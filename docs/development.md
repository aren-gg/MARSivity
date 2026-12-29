# Development notes

How the project is laid out, how to build it, and where its data comes from. For what the game is, see the [README](../README.md).

## Building the Windows game

In Unity **2022.3.62f3**, choose **Mars → Build Survival Game**. It writes `Artifacts/MarsOutpost/MarsOutpost.exe`; keep the rest of that folder next to it.

## Taking new screenshots

In Unity, choose **Mars → Capture README Media**. The game plays itself for about five minutes and saves around 70 views at 1920 × 1080 to `Artifacts/media`, most of them with and without the HUD (`_clean`). Don't touch the mouse or keyboard while it runs. It keeps its own save, so yours isn't affected. The tour is in [`MissionMediaCapture.cs`](../My%20project/Assets/Scripts/Gameplay/MissionMediaCapture.cs).

A separate play-through check walks every door, uses every tool and drives the rover, then writes a pass/fail report. Build the game first, then run:

```bash
.\Artifacts\MarsOutpost\MarsOutpost.exe --qa --qa-out="$PWD\Artifacts\qa"
```

## Repository layout

| Path | Contents |
| --- | --- |
| `My project/` | The Unity project: scenes, C# scripts (`Assets/Scripts/`) and bundled data (`Assets/StreamingAssets/`) |
| `tools/` | Python scripts that fetch and build the data (RAD, REMS, DONKI, heightmaps), Blender scripts for the models, and UI mockups |
| `Task_assets/` | Low-poly tool models (OBJ), previews and the script that generates them |
| `Base_assets/` | Habitat module models and previews |
| `docs/` | Design and data notes, and the README pictures (`docs/media/`). Some design notes describe earlier versions. |

### Rebuilding the data

```bash
python3 tools/build_schedule.py
```

```bash
python3 -m unittest discover -s tools/tests
```

Fetching fresh data online (RAD, REMS, DONKI with a `NASA_API_KEY`) is covered in [tools/README.md](../tools/README.md) and [tools/SPEC.md](../tools/SPEC.md). Without a network connection, the builders fall back to cached inputs.

## What's real and what's modelled

| Part of the game | Where it comes from |
| --- | --- |
| Gale Crater terrain, 200 m | **Measured.** USGS HRSC/MOLA blended elevation model |
| Ground around the outpost, 1 m | **Measured.** USGS MSL Gale merged elevation model (HiRISE) |
| Sun position and Mars time | **Calculated** with NASA's Mars24 method |
| Shape of the daily temperature curve | **Measured** by Curiosity REMS on sol 224 |
| Each sol's temperature range, dust, radiation and flare level | **Modelled.** The bundled schedule is synthetic. The scripts in `tools/` can rebuild it from REMS, RAD and DONKI data. |
| When storms and flares happen | **Simulated** for play; not a forecast |
| Crop times, prices and suit air | **Game rules** |

More detail: [mission environment](data/mission-environment.md) and [terrain data](data/terrain-data.md).
