using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using System.Text;
using MarsSurvival.Base;
using MarsSurvival.Interaction;
using MarsSurvival.Simulation;
using MarsSurvival.TimeAndWeather;
using MarsSurvival.Tools;
using MarsSurvival.UI;
using MarsSurvival.Vehicles;
using MarsSurvival.World;
using MarsWeather;
using UnityEngine;

namespace MarsSurvival.Gameplay
{
    /// <summary>
    /// Takes the README pictures: a tour of the game through the astronaut's own eyes. Every picture is the game's
    /// own first-person view; the tour only chooses where to stand, the time of day, the weather and how far the
    /// plants have grown. Pictures ending in "_clean" are the same view with the HUD hidden.
    ///
    /// In the Editor: Mars > Capture README Media. In a build: --media --media-out=&lt;folder&gt;.
    /// </summary>
    public sealed class MissionMediaCapture : MonoBehaviour
    {
        /// <summary>True for a capture run. It keeps its own save, like the QA run.</summary>
        public static bool Requested { get; private set; }
        /// <summary>The Editor menu leaves this file to ask for a capture; its text is the output folder.</summary>
        public static string RequestFile { get { return Path.GetFullPath(Path.Combine(Application.dataPath, "../../Artifacts/media-request.txt")); } }

        private static string outDir;
        private readonly StringBuilder log = new StringBuilder();
        private MarsMissionController mission;
        private MarsAstronautPlayer player;
        private MarsOutpost outpost;
        private MarsTerrain terrain;
        private MarsRover rover;
        private MarsDayNightCycle cycle;
        private WeatherController weather;
        private Vector3 lookAt;
        private bool aiming, showingMenu;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ReadRequest()
        {
            Requested = false; outDir = null;
            foreach (string a in Environment.GetCommandLineArgs())
            {
                if (a == "--media") Requested = true;
                if (a.StartsWith("--media-out=")) outDir = a.Substring("--media-out=".Length);
            }
#if UNITY_EDITOR
            if (File.Exists(RequestFile))
            {
                Requested = true; outDir = File.ReadAllText(RequestFile).Trim();
                File.Delete(RequestFile);
            }
#endif
            if (string.IsNullOrEmpty(outDir)) outDir = Path.Combine(Application.persistentDataPath, "media");
        }

        private MissionState S { get { return mission.Simulation.State; } }
        private MarsToolBelt Belt { get { return MarsExpedition.Instance == null ? null : MarsExpedition.Instance.Belt; } }

        private IEnumerator Start()
        {
            if (!Requested) yield break;
            Application.runInBackground = true;
            Directory.CreateDirectory(outDir);
            Application.logMessageReceived += (message, trace, type) =>
            {
                if (type == LogType.Exception || type == LogType.Error) Note(type + ": " + message + " " + trace.Split('\n')[0]);
            };
            Note("Started, " + Screen.width + " x " + Screen.height);

            float deadline = Time.realtimeSinceStartup + 240f;
            MarsHomeScreen home = null;
            while (home == null && Time.realtimeSinceStartup < deadline) { home = FindObjectOfType<MarsHomeScreen>(); yield return null; }
            yield return new WaitForSecondsRealtime(6f);
            yield return Capture("title_screen");
            if (home != null) home.StartMission();
            mission = GetComponent<MarsMissionController>();
            while ((!mission.Ready || mission.Simulation == null) && Time.realtimeSinceStartup < deadline) yield return null;
            if (mission.Simulation == null) { Note("The mission never started"); Finish(); yield break; }
            player = FindObjectOfType<MarsAstronautPlayer>();
            outpost = FindObjectOfType<MarsOutpost>();
            terrain = FindObjectOfType<MarsTerrain>();
            rover = FindObjectOfType<MarsRover>();
            cycle = FindObjectOfType<MarsDayNightCycle>();
            weather = FindObjectOfType<WeatherController>();
            mission.ClockScale = 1;
            yield return new WaitForSecondsRealtime(2f);

            // Each part runs on its own, so one that fails doesn't stop the rest.
            foreach (IEnumerator part in new[] { Hub(), Greenhouse(), Resources(), Airlock(), Surface(), Weather(), Rover(), Menus() })
                yield return StartCoroutine(Guard(part));
            Finish();
        }

        private IEnumerator Guard(IEnumerator part)
        {
            var stack = new Stack<IEnumerator>();
            stack.Push(part);
            while (stack.Count > 0)
            {
                object current;
                try
                {
                    if (!stack.Peek().MoveNext()) { stack.Pop(); continue; }
                    current = stack.Peek().Current;
                }
                catch (Exception e) { Note("FAILED " + part + ": " + e); aiming = false; yield break; }
                IEnumerator inner = current as IEnumerator;
                if (inner != null && !(current is CustomYieldInstruction)) stack.Push(inner);
                else yield return current;
            }
        }

        // ------------------------------------------------------------------ the tour

        private IEnumerator Hub()
        {
            yield return Hour(9f);
            yield return View("hub_hologram", At(0f, 4.4f), Point(0f, 1.75f, 0f), 2f);
            yield return View("hub_hologram_side", At(3.4f, 2.6f), Point(-0.4f, 1.8f, -0.4f), 1.5f);
            yield return View("hub_dome", At(0f, 4.4f), Point(0f, 5.2f, -1f), 1.5f);

            // Run straight through the globe of Mars: it breaks up round you.
            HubHologram globe = FindObjectOfType<HubHologram>();
            Stand(At(0f, 3.8f), Point(0f, 1.6f, -6f));
            yield return Seconds(0.5f);
            MarsAstronautPlayer.SimulatedMove = new Vector2(0f, 1f);
            float until = Time.time + 6f; int shot = 0;
            while (Time.time < until && Local(player.transform.position).z > -2.2f && shot < 4)
            {
                yield return null;
                float z = Local(player.transform.position).z;
                if (z < 1.5f - shot * 0.7f) yield return Capture("hub_through_hologram_" + ++shot);
            }
            MarsAstronautPlayer.SimulatedMove = null;
            if (globe != null) Note("Loose shards: " + globe.CountLoose());
        }

        private IEnumerator Greenhouse()
        {
            yield return Hour(10f);
            S.unlockedPlots = MissionSettings.MaxPlots; S.credits = 145;
            S.goal = (int)MissionGoals.Step.Pick;
            TakeTools();
            Belt.LampOn = false;
            Plant(1f, 0.55f, 1f, 0.2f, 0.75f, 1f);
            Vector3 aisle = At(0f, -7.7f);
            PutAway();
            yield return View("greenhouse_aisle", aisle, Point(0f, 1.05f, -14f), 2f);
            yield return View("greenhouse_plants_left", At(-0.3f, -9.2f), Point(-2.3f, 0.85f, -11.6f), 1.5f);
            yield return View("greenhouse_plants_right", At(0.3f, -9.2f), Point(2.3f, 0.85f, -11.6f), 1.5f);
            yield return View("greenhouse_back", At(0f, -16.4f), Point(0f, 1.2f, -8f), 1.5f);

            // Look at a ripe plant: E picks it.
            MarsTaskTarget ripe = Plot(PlotWhere(p => p.Ripe && p.seed == "tomato"));
            if (ripe != null) yield return View("greenhouse_ripe_plant", Beside(ripe), ripe.transform.position + Vector3.up * 0.3f, 1.5f);
            ripe = Plot(PlotWhere(p => p.Ripe && p.seed == "watermelon"));
            if (ripe != null) yield return View("greenhouse_ripe_watermelon", Beside(ripe), ripe.transform.position + Vector3.up * 0.2f, 1.5f);

            // Dig in a seed.
            S.goal = (int)MissionGoals.Step.Plant; S.seeds[0] = 4; S.seeds[1] = 2; S.seeds[2] = 1;
            for (int i = 0; i < 24; i += 3) { S.plots[i].seed = ""; S.plots[i].growth = 0; S.plots[i].wetUntil = 0; }
            mission.Tools.Hold("regolith_shovel");
            MarsTaskTarget spot = Plot(3);
            yield return View("greenhouse_shovel", Beside(spot), spot.transform.position + Vector3.up * 0.05f, 1.5f);
            yield return Work("greenhouse_planting", 0.22f);

            // Water a dry plant.
            S.goal = (int)MissionGoals.Step.Water;
            for (int i = 0; i < 24; i++) if (S.plots[i].Ripe && Vector3.Distance(Plot(i).transform.position, Plot(13).transform.position) < 3.2f) S.plots[i].growth = 0.8;
            S.plots[13].seed = "tomato"; S.plots[13].growth = 0.75; S.plots[13].wetUntil = 0;
            mission.Tools.Hold("hydro_sprayer");
            spot = Plot(13);
            yield return View("greenhouse_sprayer", Beside(spot), spot.transform.position + Vector3.up * 0.3f, 1.5f);
            yield return Work("greenhouse_watering", 0.5f);

            // The harvest in hand.
            S.basket[0] = 3; S.basket[1] = 2; S.basket[2] = 1; S.astronaut.food = 58;
            S.goal = (int)MissionGoals.Step.Sell;
            foreach (string crop in new[] { "crop_tomato", "crop_watermelon", "crop_lettuce" })
            {
                yield return null; yield return null;   // the hotbar takes a frame to notice the basket
                int item = Array.FindIndex(Belt.Tools, t => t.Id == crop);
                if (!(Belt.Equipped && Belt.Selected == item)) Belt.Select(item);
                yield return View("holding_" + crop.Substring(5), At(0f, -8.4f), Point(0.2f, 1.2f, -14f), 1.5f);
            }
            PutAway();
            mission.Tools.PutAllBack();
            S.goal = (int)MissionGoals.Step.Tools;
            yield return View("tool_shed", At(0.2f, -15.6f), Point(0f, 1.15f, -17.9f), 1.5f);
            TakeTools(); PutAway();

            yield return Hour(21.5f);
            yield return View("greenhouse_night", aisle, Point(0f, 1.05f, -14f), 2f);
        }

        private IEnumerator Resources()
        {
            yield return Hour(15f);
            S.basket[0] = 3; S.basket[1] = 2; S.basket[2] = 1;
            S.goal = (int)MissionGoals.Step.Sell;
            yield return View("resources_room", At(-8.1f, -0.2f), Point(-14.5f, 1.25f, 0.3f), 1.5f);
            yield return View("seed_shop", At(-10.6f, 0.5f), Point(-10.6f, 1.35f, 3.2f), 1.5f);
            mission.SetShopOpen(true);
            yield return Seconds(1f);
            yield return Capture("seed_shop_open");
            mission.SetShopOpen(false);
            S.goal = (int)MissionGoals.Step.Drink; S.astronaut.water = 46;
            yield return View("water_pump", At(-12.2f, -0.9f), Point(-12.5f, 1.2f, -3.2f), 1.5f);

            S.goal = (int)MissionGoals.Step.Grow;
            Stand(At(-13.6f, 0.6f), Point(-16f, 1.1f, 0.15f));
            yield return Seconds(0.5f);
            player.Sit();
            yield return Seconds(1.6f);
            player.AimAt(Point(-16.2f, 1.15f, 0.15f));
            yield return null;
            yield return Capture("console_chair");
            yield return Clean("console_chair");
            player.Sit();
            yield return Seconds(1.4f);

            yield return Hour(20.5f);
            S.goal = (int)MissionGoals.Step.Sleep;
            yield return View("bunk", At(-13.9f, 0.9f), Point(-14.8f, 0.8f, 3.4f), 1.5f);
        }

        private IEnumerator Airlock()
        {
            yield return Hour(16.5f);
            S.goal = (int)MissionGoals.Step.Drive;
            PutAway();
            yield return View("airlock_in", At(0f, 11.6f), Point(0f, 1.4f, 16f), 2f);
            yield return View("airlock_out", At(0f, 15.2f), Point(0f, 1.45f, 22f), AirlockSequence.Seconds + 2.5f);
            yield return View("first_step_outside", At(0f, 17.6f), Point(0f, 1.5f, 60f), 2f);
            yield return View("back_to_airlock", Ground(1.5f, 27f), Point(0f, 1.8f, 14f), 2f);
        }

        private IEnumerator Surface()
        {
            S.goal = (int)MissionGoals.Step.Grow;
            PutAway();
            yield return Hour(8.2f);
            yield return View("base_morning", Ground(20f, 42f), Point(1f, 2.4f, 0f), 2f);
            yield return Hour(13f);
            yield return View("base_day", Ground(-26f, 36f), Point(0f, 2.6f, 0f), 2f);
            // The land all round, from open ground clear of the base.
            for (int i = 0; i < 8; i += 1)
                yield return View("gale_crater_" + new[] { "n", "ne", "e", "se", "s", "sw", "w", "nw" }[i], Ground(60f, 70f), Away(Ground(60f, 70f), i * 45f, 2f), i == 0 ? 6f : 1f);

            // Walk, then look back at the prints.
            Vector3 from = Ground(38f, 34f), to = Ground(38f, 60f);
            Stand(from, to + Vector3.up);
            yield return Seconds(0.4f);
            MarsAstronautPlayer.SimulatedMove = new Vector2(0f, 1f);
            yield return Seconds(7f);
            yield return Capture("walking");
            MarsAstronautPlayer.SimulatedMove = null;
            yield return Seconds(0.6f);
            Aim((from + player.transform.position) * 0.5f);
            yield return Seconds(1f);
            yield return Capture("boot_prints");
            yield return Clean("boot_prints");
            aiming = false;

            // On Mars the sky round the setting Sun is blue.
            yield return Hour(16.95f);
            yield return Towards("sunset", Ground(34f, 40f), 10f);
            yield return View("base_sunset", Ground(30f, 38f), Point(2f, 2.6f, 0f), 1.5f);
            yield return Hour(17.4f);
            yield return Towards("blue_dusk", Ground(34f, 40f), 8f);
            yield return View("base_dusk", Ground(6f, 38f), Point(0f, 2.8f, 0f), 1.5f);

            yield return Hour(22.5f);
            yield return View("base_night", Ground(14f, 40f), Point(0f, 5.5f, 0f), 2f);
            yield return View("stars", Ground(34f, 44f), Away(Ground(34f, 44f), 200f, 55f), 1.5f);
            mission.Tools.Hold("work_lamp");
            Belt.LampOn = true;
            yield return View("lamp_at_night", Ground(24f, 34f), Ground(16f, 24f) + Vector3.up * 0.6f, 2f);
            Belt.LampOn = false;
            PutAway();
        }

        private IEnumerator Weather()
        {
            PutAway();
            yield return Hour(14.5f);
            MarsStormFront front = FindObjectOfType<MarsStormFront>();
            Vector3 stand = Ground(40f, 46f);
            Vector3 upwind = stand - MarsAir.Wind * 400f;
            foreach (float metres in new[] { 2600f, 1100f })
            {
                Stand(stand, upwind + Vector3.up * 60f);
                yield return Seconds(0.5f);
                front.Send(metres);
                yield return Seconds(1f);
                yield return Capture("storm_front_" + (int)metres + "m");
                yield return Clean("storm_front_" + (int)metres + "m");
            }
            // Keep the base in the picture as the wall comes in behind it.
            Vector3 behind = Lift(outpost.transform.position + MarsAir.Wind * 44f);
            Stand(behind, Point(0f, 9f, 0f));
            yield return Seconds(0.5f);
            front.Send(900f);
            yield return Seconds(1f);
            yield return Capture("storm_over_base"); yield return Clean("storm_over_base");

            weather.Activate(WeatherEvent.DustStorm, 0.55f);
            yield return Seconds(9f);
            yield return View("dust_storm", Ground(8f, 32f), Point(0f, 2.2f, 10f), 2f);
            weather.Activate(WeatherEvent.DustStorm, 1f);
            yield return Seconds(5f);
            yield return View("dust_storm_thick", Ground(3f, 25f), Point(0f, 1.8f, 14f), 2f);
            weather.StopWeather();
            yield return Seconds(5f);

            MarsAir air = MarsAir.Instance;
            stand = Ground(50f, 60f);
            Stand(stand, Away(stand, 60f, 5f));
            yield return Seconds(1f);
            MarsDustDevil devil = air == null ? null : air.Raise(230f, 60f);
            yield return Seconds(12f);
            if (devil != null)
            {
                Aim(devil.transform.position + Vector3.up * 30f);
                yield return Seconds(0.5f);
                yield return Capture("dust_devil"); yield return Clean("dust_devil");
            }

            yield return Hour(19.6f);
            weather.Activate(WeatherEvent.SolarFlare, 1f);
            yield return Seconds(5f);
            yield return View("solar_flare", Ground(14f, 42f), Point(0f, 9f, 0f), 1.5f);
            stand = Ground(40f, 50f);
            yield return View("solar_flare_sky", stand, Away(stand, 330f, 24f), 1.5f);
            weather.StopWeather();
            yield return Seconds(4f);
        }

        private IEnumerator Rover()
        {
            if (rover == null) { Note("No rover"); yield break; }
            PutAway();
            yield return Hour(11f);
            S.goal = (int)MissionGoals.Step.Drive; S.done[(int)Deed.Drive] = 0;
            float facing = outpost.transform.eulerAngles.y;
            yield return View("rover_garage", At(8.4f, 3.6f), Point(15.5f, 1.3f, -0.3f), 2f);
            yield return View("rover_boarding", At(12.6f, 3.9f), Point(15.6f, 1.5f, 0f), 1.5f);

            // Aboard in the garage, then out across the plain.
            aiming = false;
            rover.RestoreDriving();
            yield return Seconds(3f);
            yield return Capture("rover_cabin_garage"); yield return Clean("rover_cabin_garage");
            yield return Drive("rover_driving", new Vector3(46f, 0f, 20f), facing + 70f, 11f, 3.5f, 4f, 0f);
            yield return Drive("rover_home", new Vector3(75f, 0f, 14f), facing - 95f, 8f, 2.5f, 4f, 0f);
            yield return Drive("rover_side_window", new Vector3(50f, 0f, 30f), facing + 20f, 9f, 2f, 6f, -70f);
            yield return Hour(17f);
            yield return Drive("rover_sunset", new Vector3(75f, 0f, 60f), SunHeading(), 7f, 1.5f, 3f, 0f);
            yield return Hour(21f);
            yield return Drive("rover_night", new Vector3(46f, 0f, 20f), facing + 70f, 8f, 2.5f, 5f, 0f);
            yield return Drive("rover_night_home", new Vector3(70f, 0f, 14f), facing - 95f, 7f, 1.6f, 4f, 0f);

            // Out of the rover again, beside its tracks.
            yield return Hour(16.2f);
            Vector3 begin = new Vector3(40f, 0f, 30f);
            for (int k = 0; k <= 40; k++)
            {
                rover.RestoreMissionPose(Ground(begin.x + k * 0.5f, begin.z), facing + 90f, 1.2f);
                yield return null; yield return null;
            }
            S.goal = (int)MissionGoals.Step.Grow;
            yield return View("rover_tracks", Ground(63.5f, 34.5f), Lift(World(57f, 0f, 30f)) + Vector3.up * 1.2f, 2f);
            yield return View("rover_and_base", Ground(66f, 36f), Lift(World(54f, 0f, 27f)) + Vector3.up * 1.6f, 1.5f);
            rover.RestoreMissionPose(MarsWorldTasks.World(MarsOutpostBuilder.RoverParking + Vector3.up * 0.05f), facing + MarsOutpostBuilder.RoverParkingYaw, 0);
        }

        private IEnumerator Menus()
        {
            yield return Hour(9f);
            Stand(At(0f, 4.4f), Point(0f, 1.75f, 0f));
            yield return Seconds(1f);
            MarsTrainer.UI.PauseMenu pause = FindObjectOfType<MarsTrainer.UI.PauseMenu>(true);
            if (pause == null) yield break;
            showingMenu = true;
            mission.SetPaused(true); pause.Open();
            yield return new WaitForSecondsRealtime(1f);
            yield return Capture("pause_menu");
            pause.Close();
        }

        // ------------------------------------------------------------------ taking pictures

        /// <summary>Stands somewhere, looks at a point until the scene settles, and takes the view with and without the HUD.</summary>
        private IEnumerator View(string name, Vector3 position, Vector3 look, float settle)
        {
            Stand(position, look);
            yield return Seconds(settle);
            yield return Capture(name);
            yield return Clean(name);
            aiming = false;
        }

        /// <summary>Faces the Sun, a little to the side and with the horizon low in the picture.</summary>
        private IEnumerator Towards(string name, Vector3 position, float up)
        {
            yield return View(name, position, Away(position, SunHeading(), up), 1.5f);
        }

        /// <summary>Starts the held tool on what it points at, and catches it part of the way through.</summary>
        private IEnumerator Work(string name, float after)
        {
            Belt.GetType().GetProperty("Working").SetValue(Belt, Belt.Plan);
            Belt.GetType().GetProperty("Progress").SetValue(Belt, 0f);
            Set(Belt, "workTime", 0f); Set(Belt, "lostFor", 0f);
            aiming = true;
            yield return Seconds(after);
            yield return Capture(name);
            yield return Seconds(1f);
            aiming = false;
        }

        private IEnumerator Drive(string name, Vector3 local, float heading, float metresPerSecond, float seconds, float pitch, float yaw)
        {
            aiming = false;
            Fit();
            rover.RestoreMissionPose(Ground(local.x, local.z), heading, 1.2);
            yield return null;
            rover.RestoreDriving();
            yield return Seconds(1f);
            RoverDriverView seat = player.GetComponent<RoverDriverView>();
            float until = Time.time + seconds;
            while (Time.time < until)
            {
                Set(rover, "speed", metresPerSecond);
                if (seat != null) { Set(seat, "pitch", pitch); Set(seat, "yaw", yaw); }
                yield return null;
            }
            yield return Capture(name);
            yield return Clean(name);
            Set(rover, "speed", 0f);
        }

        private IEnumerator Clean(string name)
        {
            // The HUD switches its own canvases on every frame, so send them to a display nobody sees instead.
            var hidden = new List<Canvas>();
            foreach (Canvas c in FindObjectsOfType<Canvas>())
                if (c.isRootCanvas && c.renderMode == RenderMode.ScreenSpaceOverlay && c.targetDisplay == 0) { c.targetDisplay = 7; hidden.Add(c); }
            yield return null;
            yield return Capture(name + "_clean");
            foreach (Canvas c in hidden) if (c != null) c.targetDisplay = 0;
        }

        private IEnumerator Capture(string name)
        {
            if (aiming) player.AimAt(lookAt);
            yield return new WaitForEndOfFrame();
            Texture2D seen = ScreenCapture.CaptureScreenshotAsTexture();
            var flat = new Texture2D(seen.width, seen.height, TextureFormat.RGB24, false);
            flat.SetPixels32(seen.GetPixels32());
            File.WriteAllBytes(Path.Combine(outDir, name + ".png"), flat.EncodeToPNG());
            Note(name + "  " + seen.width + " x " + seen.height);
            Destroy(seen); Destroy(flat);
        }

        // ------------------------------------------------------------------ setting the scene

        private void Stand(Vector3 position, Vector3 look)
        {
            Fit();
            mission.SetShopOpen(false);
            player.RestoreMissionPose(position, 0f);
            Aim(look);
        }

        private void Aim(Vector3 look) { lookAt = look; aiming = true; player.AimAt(look); }

        /// <summary>Waits, holding the view still whatever the mouse does.</summary>
        private IEnumerator Seconds(float seconds)
        {
            float until = Time.time + seconds;
            while (Time.time < until)
            {
                yield return null;
                if (aiming && !player.IsSeated && !player.IsDriving && MarsAstronautPlayer.SimulatedMove == null) player.AimAt(lookAt);
                S.astronaut.oxygen = Math.Max(S.astronaut.oxygen, 82);
                KeepPlaying();
            }
        }

        /// <summary>Closes the pause menu if somebody touched the keyboard during the tour.</summary>
        private void KeepPlaying()
        {
            if (showingMenu || !mission.Paused) return;
            MarsTrainer.UI.PauseMenu pause = FindObjectOfType<MarsTrainer.UI.PauseMenu>(true);
            if (pause != null) pause.Close();
            mission.SetPaused(false);
            Note("Closed the pause menu");
        }

        /// <summary>A time on the first sol, in clear weather.</summary>
        private IEnumerator Hour(float hour)
        {
            S.sleepUntil = 0;
            S.elapsedSeconds = MarsTime.Wrap(hour - MissionSettings.MorningHour, 24) * MissionSettings.HourSeconds;
            Fit();
            yield return Seconds(4.5f);   // the sky takes three seconds to change
            Note("Hour " + mission.Environment.localHour.ToString("0.00") + ", " + mission.Environment.label);
        }

        private void Fit() { S.astronaut.oxygen = 96; S.astronaut.food = 81; S.astronaut.water = 74; }

        private void Plant(params float[] stages)
        {
            for (int i = 0; i < MissionSettings.MaxPlots; i++)
            {
                SeedKind kind = SeedKind.All[(i / 2) % SeedKind.All.Length];
                PlotState p = S.plots[i];
                p.seed = kind.id; p.growth = stages[i % stages.Length];
                p.wetUntil = S.elapsedSeconds + kind.GameSeconds;
            }
        }

        private void TakeTools()
        {
            foreach (MarsBaseTool t in new List<MarsBaseTool>(MarsBaseTool.All))
                if (t != null && !t.Carried && MarsToolPickup.IsHandTool(t.toolId)) mission.Tools.TryPickUp(t);
        }

        private void PutAway() { if (Belt != null && Belt.Equipped) Belt.Select(Belt.Selected); }

        private int PlotWhere(Predicate<PlotState> match) { return S.plots.FindIndex(match); }

        private static MarsTaskTarget Plot(int index)
        {
            foreach (MarsTaskTarget t in FindObjectsOfType<MarsTaskTarget>()) if (t.kind == MarsTaskTarget.Kind.Plant && t.index == index) return t;
            return null;
        }

        /// <summary>In the aisle, next to a plot.</summary>
        private Vector3 Beside(MarsTaskTarget plot)
        {
            Vector3 p = Local(plot.transform.position);
            return At(p.x < 0f ? -0.55f : 0.55f, p.z + 0.25f);
        }

        private float SunHeading()
        {
            Vector3 d = cycle.SunDirection;
            return Mathf.Atan2(d.x, d.z) * Mathf.Rad2Deg;
        }

        private static Vector3 Away(Vector3 from, float heading, float up)
        {
            return from + Vector3.up * 1.7f + Quaternion.Euler(-up, heading, 0f) * Vector3.forward * 1000f;
        }

        private Vector3 World(float x, float y, float z) { return outpost.transform.TransformPoint(new Vector3(x, y, z)); }
        private Vector3 Local(Vector3 world) { return outpost.transform.InverseTransformPoint(world); }
        /// <summary>On the base's floor.</summary>
        private Vector3 At(float x, float z) { return World(x, 0.02f, z); }
        private Vector3 Point(float x, float y, float z) { return World(x, y, z); }
        /// <summary>On the open ground outside.</summary>
        private Vector3 Ground(float x, float z) { return Lift(World(x, 0f, z)); }
        private Vector3 Lift(Vector3 p) { p.y = terrain.GetGroundY(p) + 0.02f; return p; }

        private static void Set(object on, string field, object value)
        {
            FieldInfo f = on.GetType().GetField(field, BindingFlags.Instance | BindingFlags.NonPublic);
            if (f != null) f.SetValue(on, value);
        }

        private void Note(string text)
        {
            log.AppendLine(text);
            File.WriteAllText(Path.Combine(outDir, "media-log.txt"), log.ToString());
        }

        private void Finish()
        {
            Note("Done");
#if UNITY_EDITOR
            UnityEditor.EditorApplication.isPlaying = false;
#else
            Application.Quit();
#endif
        }
    }
}
