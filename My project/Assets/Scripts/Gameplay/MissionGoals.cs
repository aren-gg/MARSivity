using System;
using System.Collections.Generic;
using MarsSurvival.Base;
using MarsSurvival.Interaction;
using MarsSurvival.Simulation;
using MarsSurvival.Tools;
using MarsSurvival.UI;
using MarsSurvival.Vehicles;
using UnityEngine;

namespace MarsSurvival.Gameplay
{
    /// <summary>
    /// What to do next. The first day is a list of small goals, and each one teaches the keys it needs at the moment
    /// they are needed; after that the goal is always the next bigger greenhouse. Progress counts what has really been
    /// done (<see cref="MissionState.done"/>), so doing things early or out of order still counts. A vital running
    /// low takes over the card until it is dealt with.
    /// </summary>
    public sealed class MissionGoals : MonoBehaviour
    {
        public enum Step { Walk, Tools, Plant, Water, Pick, Sell, Buy, Drink, Drive, Sleep, Grow }

        private static readonly string[] Titles =
        {
            "Go to the greenhouse", "Pick up the shovel and sprayer", "Plant 3 lettuce seeds", "Water your 3 seeds", "Pick 3 lettuces",
            "Sell 3 lettuces", "Buy a new seed", "Drink some water", "Drive the rover 100 metres", "Sleep until morning",
        };
        private static readonly int[] Needs = { 1, 2, 3, 3, 3, 3, 1, 1, 100, 1 };
        private const double FoodLow = 30, AirLow = 35;
        private const float RunTipMeters = 14f, StuckSeconds = 40f;

        public string Title { get; private set; } = "";
        public int Have { get; private set; }
        public int Need { get; private set; }
        /// <summary>The key to press now ("" when there is nothing to press) and what it does.</summary>
        public string Key { get; private set; } = "";
        public string How { get; private set; } = "";
        /// <summary>A vital is low: this can't wait.</summary>
        public bool Urgent { get; private set; }
        /// <summary>No progress for a while: the card and the marker ask for attention.</summary>
        public bool Stuck { get; private set; }
        public bool HasTarget { get; private set; }
        public Vector3 Target { get; private set; }
        public string TargetName { get; private set; } = "";
        /// <summary>The goal just finished, and when (unscaled time).</summary>
        public string FinishedTitle { get; private set; } = "";
        public float FinishedAt { get; private set; } = -99f;

        private MarsMissionController mission;
        private MarsAstronautPlayer player;
        private MarsOutpost outpost;
        private MarsRover rover;
        private MissionState state;
        private float turned, lastYaw, sprinted, driven, progressAt;
        private int seenHave = -1, seenSpots;
        private string seenTitle = "";

        public Step Current { get { return state == null ? Step.Walk : (Step)Mathf.Clamp(state.goal, 0, (int)Step.Grow); } }

        /// <summary>The first-day goals in order, and whether each is done (for the pause menu).</summary>
        public List<KeyValuePair<string, bool>> Log()
        {
            var list = new List<KeyValuePair<string, bool>>();
            for (int i = 0; i < Titles.Length; i++) list.Add(new KeyValuePair<string, bool>(Titles[i], (int)Current > i));
            list.Add(new KeyValuePair<string, bool>("Grow your greenhouse to " + MissionSettings.MaxPlots + " spots", state != null && state.unlockedPlots >= MissionSettings.MaxPlots));
            return list;
        }

        private void Start() { mission = GetComponent<MarsMissionController>(); }

        private void Update()
        {
            if (mission == null || mission.Simulation == null || !mission.IsRunning || MarsHomeScreen.IsOpen) return;
            if (player == null) player = FindObjectOfType<MarsAstronautPlayer>();
            if (outpost == null) outpost = FindObjectOfType<MarsOutpost>();
            if (rover == null) rover = FindObjectOfType<MarsRover>();
            if (player == null || outpost == null) return;
            float now = Time.unscaledTime;
            if (state != mission.Simulation.State)
            {
                state = mission.Simulation.State;
                turned = sprinted = 0f; driven = state.done[(int)Deed.Drive]; seenSpots = state.unlockedPlots; progressAt = now; FinishedAt = -99f;
                lastYaw = player.AimTransform.eulerAngles.y;
            }
            Watch();
            Evaluate();
            if (Have != seenHave || Title != seenTitle || mission.Paused || mission.InputBlocked) { seenHave = Have; seenTitle = Title; progressAt = now; }
            Stuck = Key.Length > 0 && now - progressAt > StuckSeconds;
        }

        /// <summary>Notices the things that aren't mission commands: looking round, running, driving.</summary>
        private void Watch()
        {
            float yaw = player.AimTransform.eulerAngles.y;
            turned += Mathf.Abs(Mathf.DeltaAngle(lastYaw, yaw)); lastYaw = yaw;
            if (player.IsSprinting) sprinted += Time.deltaTime;
            if (rover != null && rover.IsDriven)
            {
                driven += Mathf.Abs(rover.SpeedKmh) / 3.6f * Time.deltaTime;
                state.done[(int)Deed.Drive] = (int)driven;
            }
        }

        private int Progress(Step step)
        {
            switch (step)
            {
                case Step.Walk: return mission.Context.station == "greenhouse" ? 1 : 0;
                case Step.Tools: return (mission.Tools.Has("regolith_shovel") ? 1 : 0) + (mission.Tools.Has("hydro_sprayer") ? 1 : 0);
                case Step.Plant: return Did(Deed.Plant);
                case Step.Water: return Did(Deed.Water);
                case Step.Pick: return Did(Deed.Pick);
                case Step.Sell: return Did(Deed.Sell);
                case Step.Buy: return Did(Deed.BuySeed);
                case Step.Drink: return Did(Deed.Drink);
                case Step.Drive: return Did(Deed.Drive);
                case Step.Sleep: return Did(Deed.Sleep);
                default: return 0;
            }
        }

        private int Did(Deed deed) { return state.done[(int)deed]; }

        private void Evaluate()
        {
            HasTarget = Urgent = false; Key = How = TargetName = "";
            Step step = Current;
            if (step < Step.Grow && Time.unscaledTime - FinishedAt > 2f && Progress(step) >= Needs[(int)step])
            {
                Finish(Titles[(int)step]);
                state.goal++;
                step = Current;
            }
            if (state.unlockedPlots > seenSpots) { seenSpots = state.unlockedPlots; if (step == Step.Grow) Finish("You grew your greenhouse"); }

            AstronautState a = state.astronaut;
            bool outside = mission.Context.zone == PlayerZone.Outdoors, driving = rover != null && rover.IsDriven;
            if (outside && a.oxygen < AirLow) { Emergency("Go inside for air!"); GoTo(Door, "Air"); How = "You breathe safely inside the base"; }
            else if (a.water < MissionSettings.WaterLow) { Emergency("You are thirsty! Drink water"); GuideDrink(); }
            else if (a.food < FoodLow) { Emergency("You are hungry! Eat something"); GuideEat(); }
            else
            {
                Title = step < Step.Grow ? Titles[(int)step] : "";
                Need = step < Step.Grow ? Needs[(int)step] : 0;
                Have = step < Step.Grow ? Mathf.Min(Progress(step), Need) : 0;
                Guide(step);
            }

            // Out on the surface, everything else is through the airlock.
            if (HasTarget && outside && !(step == Step.Drive && !Urgent)) GoTo(Door, driving ? "Base" : "Go in here");
            if (driving && (step != Step.Drive || Urgent)) { Key = "E"; How = "Stop by the base, then step out"; }
            else if (HasTarget && !driving && !mission.ShopOpen && sprinted < 1f && step > Step.Walk && Meters(Target) > RunTipMeters) { Key = "Shift"; How = "Hold it while you walk to run"; }
        }

        private void Finish(string title)
        {
            FinishedTitle = title; FinishedAt = Time.unscaledTime;
            MarsSfx.Play(MarsSfx.Sound.Success);
        }

        private void Emergency(string title) { Urgent = true; Title = title; Have = Need = 0; }

        // ------------------------------------------------------------------ guidance

        private void Guide(Step step)
        {
            if (mission.ShopOpen && step != Step.Sell && step != Step.Buy && step != Step.Grow) { Say("Esc", "Close the shop"); return; }
            switch (step)
            {
                case Step.Walk:
                    GoTo(MarsWorldTasks.World(new Vector3(0f, 1.5f, -9f)), "Greenhouse");
                    if (turned < 60f) Say("Mouse", "Move it to look around"); else Say("W A S D", "Walk to the marker");
                    break;
                case Step.Tools: GuideTool(!mission.Tools.Has("regolith_shovel") ? "regolith_shovel" : "hydro_sprayer"); break;
                case Step.Plant: GuidePlant(); break;
                case Step.Water: if (!GuideWater()) GuidePlant(); break;
                case Step.Pick: GuideCrop(); break;
                case Step.Sell: GuideSell(); break;
                case Step.Buy: GuideBuy(); break;
                case Step.Drink: GuideDrink(); break;
                case Step.Drive:
                    if (rover == null) return;
                    if (rover.IsDriven) Say("W A S D", "Drive out. The big door opens itself");
                    else { GoTo(rover.transform.position + Vector3.up * 2.6f, "Rover"); Say("E", "Climb into the rover"); }
                    break;
                case Step.Sleep: GoToUse(MarsTaskTarget.Kind.Bunk, "Bed"); Say("E", "Go to bed. Your plants grow while you sleep"); break;
                default: GuideGrow(); break;
            }
        }

        private void GuideGrow()
        {
            if (!mission.Simulation.CanExpand) { Title = "Your greenhouse is full size!"; How = "Keep growing, or explore Mars"; return; }
            int price = mission.Simulation.ExpansionPrice;
            Have = Mathf.Min(state.credits, price); Need = price;
            if (state.credits >= price)
            {
                Title = "Buy 2 more planting spots";
                if (mission.ShopOpen) Say("Click", "Buy 2 spots in the shop"); else Shop();
                return;
            }
            Title = "Save " + price + " coins for more spots";
            int crops = Total(state.basket);
            if (mission.ShopOpen) { if (crops > 0) GuideSell(); else if (Total(state.seeds) == 0) GuideBuy(); else Say("Esc", "Close the shop and plant your seeds"); }
            else if (NearestPlot(p => p.Ripe, out _) || Total(state.seeds) > 0 || NearestPlot(p => p.seed != "" && !Wet(p) && !p.Ripe, out _)) GuideCrop();
            else if (crops > 0) GuideSell();
            else if (NearestPlot(p => p.seed != "", out _)) GuideCrop();
            else GuideBuy();
        }

        private void GuideTool(string id)
        {
            foreach (MarsBaseTool t in MarsBaseTool.All)
                if (t != null && t.toolId == id && !t.Carried) { GoTo(t.Centre + Vector3.up * 0.7f, MarsBaseTool.NameOf(id)); break; }
            Say("E", "Look at the " + MarsBaseTool.NameOf(id).ToLowerInvariant() + " and pick it up");
        }

        /// <summary>Fetch the tool, then hold it; true once it is in hand.</summary>
        private bool Holding(string id)
        {
            if (!mission.Tools.Has(id)) { GuideTool(id); return false; }
            MarsToolBelt belt = MarsExpedition.Instance == null ? null : MarsExpedition.Instance.Belt;
            if (belt == null || belt.CurrentCarried && belt.Current.Id == id) return true;
            Say(MarsTool.KeyOf(id), "Hold the " + MarsBaseTool.NameOf(id).ToLowerInvariant());
            return false;
        }

        private void GuidePlant()
        {
            if (Total(state.seeds) == 0) { GuideBuy(); return; }
            Vector3 at;
            if (!NearestPlot(p => p.seed == "", out at)) { How = "Every spot is full. Wait for your plants"; return; }
            GoTo(at, "Plant here");
            if (Holding("regolith_shovel")) Say("Click", "Point at the empty spot to plant a seed");
        }

        /// <summary>False when no plant needs water.</summary>
        private bool GuideWater()
        {
            Vector3 at;
            if (!NearestPlot(p => p.seed != "" && !p.Ripe && !Wet(p), out at)) return false;
            GoTo(at, "Water this");
            if (Holding("hydro_sprayer")) Say("Click", "Point at the dry plant to water it");
            return true;
        }

        /// <summary>The next job in the greenhouse: pick, water, plant, or wait.</summary>
        private void GuideCrop()
        {
            Vector3 at;
            if (NearestPlot(p => p.Ripe, out at)) { GoTo(at, "Ready!"); Say("E", "Look at the plant and pick it"); return; }
            if (GuideWater()) return;
            if (Total(state.seeds) > 0 && NearestPlot(p => p.seed == "", out at)) { GuidePlant(); return; }
            double soonest = double.MaxValue;
            foreach (PlotState p in state.plots) if (p.seed != "") soonest = Math.Min(soonest, p.SecondsLeft);
            if (soonest < double.MaxValue) How = "Growing... ready in " + Math.Ceiling(soonest) + " seconds";
            else GuidePlant();
        }

        private void GuideSell()
        {
            if (Total(state.basket) == 0) { if (mission.ShopOpen) Say("Esc", "Close the shop and pick more plants"); else GuideCrop(); return; }
            if (mission.ShopOpen) Say("Click", "Press Sell all, next to your crop"); else Shop();
        }

        private void GuideBuy()
        {
            if (state.credits < SeedKind.All[0].price && Total(state.basket) > 0) { GuideSell(); return; }
            if (mission.ShopOpen) Say("Click", "Press a price button to buy a seed"); else Shop();
        }

        private void Shop() { GoToUse(MarsTaskTarget.Kind.Shop, "Seed shop"); Say("E", "Open the seed shop"); }

        private void GuideDrink()
        {
            if (mission.ShopOpen) { Say("Esc", "Close the shop"); return; }
            GoToUse(MarsTaskTarget.Kind.Water, "Water pump"); Say("E", "Drink at the water pump");
        }

        private void GuideEat()
        {
            if (mission.ShopOpen) { Say("Esc", "Close the shop"); return; }
            for (int i = 0; i < SeedKind.All.Length; i++)
            {
                if (state.basket[i] <= 0) continue;
                MarsToolBelt belt = MarsExpedition.Instance == null ? null : MarsExpedition.Instance.Belt;
                string id = "crop_" + SeedKind.All[i].id, name = SeedKind.All[i].name.ToLowerInvariant();
                if (belt != null && belt.CurrentCarried && belt.Current.Id == id) Say("Click", "Eat the " + name); else Say(MarsTool.KeyOf(id), "Hold a " + name + ", then click to eat it");
                return;
            }
            GuideCrop();
        }

        // ------------------------------------------------------------------ helpers

        private void Say(string key, string how) { Key = key; How = how; }

        private void GoTo(Vector3 at, string name) { HasTarget = true; Target = at; TargetName = name; }

        private void GoToUse(MarsTaskTarget.Kind kind, string name)
        {
            foreach (MarsTaskTarget t in MarsTaskTarget.Usables)
                if (t != null && t.kind == kind)
                {
                    Bounds b = t.GetComponent<Collider>().bounds;
                    GoTo(new Vector3(b.center.x, b.max.y + 0.15f, b.center.z), name);
                    return;
                }
        }

        private bool NearestPlot(Predicate<PlotState> match, out Vector3 at)
        {
            at = Vector3.zero;
            float best = float.MaxValue;
            foreach (MarsTaskTarget t in MarsTaskTarget.Usables)
            {
                if (t == null || t.kind != MarsTaskTarget.Kind.Plant || !mission.Simulation.Unlocked(t.index)) continue;
                if (!match(mission.Simulation.Plot(t.index))) continue;
                float d = (t.transform.position - player.transform.position).sqrMagnitude;
                if (d < best) { best = d; at = t.transform.position + Vector3.up * 0.75f; }
            }
            return best < float.MaxValue;
        }

        private bool Wet(PlotState p) { return p.wetUntil > state.elapsedSeconds; }
        private static int Total(int[] counts) { int n = 0; foreach (int c in counts) n += c; return n; }
        private Vector3 Door { get { return outpost.DoorPosition + Vector3.up * 2.4f; } }

        private float Meters(Vector3 at)
        {
            float units = MarsExpedition.FlatDistance(player.transform.position, at);
            return MarsExpedition.Instance == null ? units : MarsExpedition.Instance.Meters(units);
        }
    }
}
