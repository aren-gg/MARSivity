# Marsivity

**Live at a Mars base in Gale Crater, through your own visor.** Our entry for the NASA Space Apps Challenge 2026 *Junior Astronaut Mission Trainer* challenge.

Marsivity is a first-person survival game made in Unity. You wake up at a small outpost near Curiosity's landing site with three lettuce seeds, 30 coins and a rover in the garage. Grow food, watch your air, water and hunger, and drive out across real Martian terrain, built at 1:1 scale from NASA and USGS elevation data.

![Your gloved hands in front of the glowing hologram of Mars in the middle of the command hub](docs/media/hub_hologram_clean.jpg)

---

## A day on Mars

Everything below is the game's own first-person view, taken by its [capture tour](#taking-new-screenshots). The tour picks the spot, the time of day, the weather and how far the crops have grown.

### Wake up in the hub

You start in front of a hologram of Mars. It isn't solid: walk through it and it breaks up around you, then mends itself. The goal at the top left always tells you what to do next.

| | |
| --- | --- |
| ![Walking into the hologram of Mars as it breaks apart](docs/media/hub_through_hologram_1.jpg) | ![The seed shop, with seeds to buy and crops to sell](docs/media/seed_shop_open.jpg) |
| **Walk through Mars.** The globe scatters where you pass. | **Seed shop.** Buy seeds, sell your harvest and open more planting spots. |

### Grow your food

Plant with the shovel, water with the sprayer, and pick the crop when it says READY. Eat it, or sell it to grow the greenhouse from 6 spots to 24.

![Looking down the greenhouse aisle between two long beds of tomatoes, lettuce and watermelons](docs/media/greenhouse_aisle.jpg)

| | |
| --- | --- |
| ![Watering a young tomato plant with the sprayer](docs/media/greenhouse_watering.jpg) | ![A ripe watermelon marked READY, with a prompt to pick it](docs/media/greenhouse_ripe_watermelon.jpg) |
| **Water it.** One watering lasts until the plant is ripe. | **Pick it.** Lettuce takes 30 seconds, tomatoes 1 minute, watermelons 2. |

### Step outside

Go out through the airlock, which opens one door at a time. Your suit holds about two and a half minutes of air, and less if you run, so keep an eye on the blue bar.

| | |
| --- | --- |
| ![Inside the airlock, with suits and tools on the walls and the exit door ahead](docs/media/airlock_in.jpg) | ![The outpost seen across the red plain](docs/media/base_day_clean.jpg) |
| **Airlock.** The second door waits for the air to change. | **Home.** Five connected modules on the floor of Gale Crater. |

### Take the rover

Climb in with **E** and drive out; the garage door opens by itself. It does 50 km/h, goes 120 km on a full battery and recharges in the garage.

![Driving the rover from the driver's seat, hands on the wheel, with the base ahead](docs/media/rover_home.jpg)

| | |
| --- | --- |
| ![The rover parked in the garage](docs/media/rover_garage.jpg) | ![Standing beside the rover on the plain, with the base behind it](docs/media/rover_tracks_clean.jpg) |
| **Garage.** Look at the rover and press **E** to climb in. | **Out on the plain.** It leaves tyre tracks behind it. |

### Watch the sky

Dust storms roll in as a wall on the horizon. Solar flares light up the sky and make the base's power flicker. On Mars, the sky around the setting Sun turns blue.

![Green and purple aurora over the base at night during a solar flare](docs/media/solar_flare_clean.jpg)

| | |
| --- | --- |
| ![A wall of dust towering behind the outpost](docs/media/storm_over_base_clean.jpg) | ![Dust streaking past the airlock in the middle of a storm](docs/media/dust_storm_thick_clean.jpg) |
| **Storm front.** You can see it coming. | **Inside the storm.** Time to find the door. |
| ![Blue light around the setting Sun](docs/media/sunset_clean.jpg) | ![The base lit up at night under the stars](docs/media/base_night_clean.jpg) |
| **Blue sunset.** Fine dust scatters blue light forward. | **Night.** Sleep in the bunk to skip to morning. |

---

## What's in the game

- **First person throughout.** You see your own sleeves and gloves. They grip the tools, reach for what you use and hold the rover's wheel.
- **Three things keep you alive:** air, water and food. If one runs out, the mission ends.
- **Five modules:** command hub, resources (seed shop, water pump, desk and bunk), garage, greenhouse and airlock.
- **Goals for your first day.** Ten short steps teach you to plant, water, sell, drink, drive and sleep. After that, grow the greenhouse to full size.
- **Real ground.** Gale Crater is streamed at 1:1 scale, with 1 m detail around the outpost. → [docs/data/terrain-data.md](docs/data/terrain-data.md)
- **A Martian sky.** NASA's Mars24 method places the Sun. One sol lasts about 15 real minutes.

## Getting started

**Requirements:** Unity **2022.3.62f3** (URP 14). The packaged build is for Windows.

1. Clone the repository.
2. In Unity Hub, open the `My project/` folder. The first import can take 10 minutes or more.
3. Open `Assets/Scenes/Mars.unity` and press **Play**.
4. Choose **Play** on the title screen and follow the goal at the top left.

To make a standalone Windows build, choose **Mars → Build Survival Game** in Unity. It writes `Artifacts/MarsOutpost/MarsOutpost.exe`; keep the rest of that folder next to it.

## Controls

| Control | Action |
| --- | --- |
| WASD / mouse | Walk / look |
| Shift / Space | Run / jump |
| 1–6 or scroll | Hold a tool or crop |
| Left click / R | Use the tool / change seed |
| E | Pick up, open or use; get in or out of the rover |
| Q / B | Put the selected tool back / put all tools back |
| Tab | Show tool tips again |
| F5 / F9 | Save / load |
| Esc or P | Menu / back |
| In the rover | W / S drive, A / D steer, C sideways, Space brake, E step out |

The pause menu (Esc) lists these too, along with your goals and the settings.

## Taking new screenshots

In Unity, choose **Mars → Capture README Media**. The game plays itself for about five minutes and saves around 70 views at 1920 × 1080 to `Artifacts/media`, most of them with and without the HUD (`_clean`). Don't touch the mouse or keyboard while it runs. It keeps its own save, so yours isn't affected. The tour is in [`MissionMediaCapture.cs`](My%20project/Assets/Scripts/Gameplay/MissionMediaCapture.cs).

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
| `docs/` | Design and data notes, and the pictures on this page (`docs/media/`). Some design notes describe earlier versions. |

### Rebuilding the data

```bash
python3 tools/build_schedule.py
```

```bash
python3 -m unittest discover -s tools/tests
```

Fetching fresh data online (RAD, REMS, DONKI with a `NASA_API_KEY`) is covered in [tools/README.md](tools/README.md) and [tools/SPEC.md](tools/SPEC.md). Without a network connection, the builders fall back to cached inputs.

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

More detail: [mission environment](docs/data/mission-environment.md) and [terrain data](docs/data/terrain-data.md).

## Credits

All datasets, references, libraries and fonts are credited in [CREDITS.md](CREDITS.md). The same credits appear on the in-game Credits screen.

Made for the [NASA Space Apps Challenge 2026](https://www.spaceappschallenge.org/2026/challenges/junior-astronaut-mission-trainer/).
