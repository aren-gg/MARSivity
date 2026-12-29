using System;
using System.Globalization;
using MarsSurvival.Gameplay;
using MarsSurvival.Simulation;
using MarsSurvival.Tools;
using MarsTrainer.UI;
using MissionSettings = MarsSurvival.Simulation.MissionSettings;
using TMPro;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Ui = MarsTrainer.Sim.GameConstants;

namespace MarsSurvival.UI
{
    /// <summary>
    /// The in-game screen. Everything a player needs stays in view, with its name: the goal top left, the day and
    /// coins top right, and air, water and food bottom left. Messages pass at the top and go. Also the seed shop,
    /// pause and end screens.
    /// The mission starts as soon as the home screen closes.
    /// </summary>
    public sealed class MarsMissionHud : MonoBehaviour
    {
        private const float Low = 25f;
        private MarsMissionController mission;
        private TMP_FontAsset font;
        private Color ink, paper, muted, danger;
        private TMP_Text day, money, plots, notice;
        private readonly TMP_Text[] names = new TMP_Text[3];
        private static readonly string[] VitalNames = { "Air", "Water", "Food" };
        private readonly GameObject[] tracks = new GameObject[3];
        private RectTransform vitals, purse;
        private GoalCard goal;
        private const int Segments = 20;
        private readonly RectTransform[] fills = new RectTransform[3], trails = new RectTransform[3];
        private readonly Image[] fillFaces = new Image[3];
        private readonly ResourceGlyph[] glyphs = new ResourceGlyph[3];
        private readonly float[] trail = { 100f, 100f, 100f };
        private CanvasGroup details, hintGroup, driveHintGroup, noticeGroup;
        private float detailsUntil, driveHintsUntil, noticeUntil;
        private int seenCredits = -1;
        private string lastNotice = "";
        private bool wasDriving;
        // What the display shows on its way to the real numbers (below 0: not shown yet), and each low vital's pulse.
        private float shownCredits = -1f;
        private readonly float[] shownVitals = { -1f, -1f, -1f }, pulse = new float[3];
        private readonly TMP_Text[] values = new TMP_Text[3];
        private readonly Color[] colors = new Color[3];
        private RectTransform shop;
        private TMP_Text shopCredits, expandRow, expandMeta;
        private TMP_Text[] owned, basketRows;
        private Button[] buy, sell, sellAll;
        private Button expand;
        private GameObject gameplay;
        private RectTransform noticePlate;
        private MarsSurvival.Vehicles.MarsRover rover;
        private RectTransform drive, driveKeys, ridePrompt;
        private TMP_Text speed, batteryValue, rangeLabel, rangeValue, rideText;
        private readonly Image[] battery = new Image[Segments];
        private PauseMenu pause;
        private EndScreen end;
        private bool built, ended;

        private void Start() { mission = GetComponent<MarsMissionController>(); }

        private void Update()
        {
            if (mission == null) return;
            if (MarsHomeScreen.IsOpen) { if (gameplay != null) gameplay.SetActive(false); return; }
            if (!built) Build();
            if (mission.Simulation == null && mission.Ready) mission.NewMission();
            if (mission.Simulation == null) return;
            gameplay.SetActive(true);
            HandleKeys();
            Refresh();
            Interfere();
        }

        private CanvasGroup glass;
        private RectTransform noticeShade;
        private float glitchEnds, nextGlitch;

        /// <summary>A solar flare upsets the display: every few seconds it slips sideways and dims for a moment.</summary>
        private void Interfere()
        {
            if (glass == null) glass = gameplay.AddComponent<CanvasGroup>();
            float flare = mission.ReducedMotion || mission.Paused ? 0f : MarsSurvival.World.MarsStormFront.Flare, now = Time.unscaledTime;
            if (flare > 0.1f && now > nextGlitch) { glitchEnds = now + UnityEngine.Random.Range(0.08f, 0.22f); nextGlitch = glitchEnds + UnityEngine.Random.Range(1.2f, 5f) / Mathf.Max(0.3f, flare); }
            bool on = flare > 0.1f && now < glitchEnds;
            glass.alpha = on ? UnityEngine.Random.Range(0.35f, 0.9f) : 1f;
            ((RectTransform)gameplay.transform).anchoredPosition = on ? new Vector2(UnityEngine.Random.Range(-14f, 14f), UnityEngine.Random.value < 0.3f ? UnityEngine.Random.Range(-5f, 5f) : 0f) * flare : Vector2.zero;
        }

        private void HandleKeys()
        {
#if ENABLE_LEGACY_INPUT_MANAGER
            if (Input.GetKeyDown(KeyCode.Escape))
            {
                if (mission.ShopOpen) mission.SetShopOpen(false);
                else if (pause.gameObject.activeSelf) pause.Close();
                else if (mission.IsRunning) { mission.SetPaused(true); pause.Open(); }
            }
            if (Input.GetKeyDown(KeyCode.P) && mission.IsRunning && !mission.ShopOpen)
            {
                if (pause.gameObject.activeSelf) pause.Close(); else { mission.SetPaused(true); pause.Open(); }
            }
            if (Input.GetKeyDown(KeyCode.F5)) mission.SaveMission();
            if (Input.GetKeyDown(KeyCode.F9)) mission.LoadMission();
#endif
        }

        // ------------------------------------------------------------------ build

        private void Build()
        {
            built = true;
            ink = StatBar.ColorOf(Ui.UiSurface);
            paper = StatBar.ColorOf(Ui.UiText);
            muted = UiTheme.Dim;
            danger = StatBar.ColorOf(Ui.UiDanger);
            font = UiTypeface.Font;
            GameObject root = new GameObject("Mission Interface", typeof(RectTransform), typeof(Canvas), typeof(CanvasScaler), typeof(GraphicRaycaster));
            root.transform.SetParent(transform, false);
            Canvas canvas = root.GetComponent<Canvas>();
            canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            canvas.sortingOrder = 100;
            CanvasScaler scaler = root.GetComponent<CanvasScaler>();
            scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            scaler.referenceResolution = new Vector2(Ui.UiWidth, Ui.UiHeight);
            scaler.matchWidthOrHeight = 0.5f;
            if (FindObjectOfType<EventSystem>() == null)
                new GameObject("Mission Event System", typeof(EventSystem), typeof(StandaloneInputModule));
            RectTransform safe = StatBar.Frame(root.transform, "Safe area", 0, 0, 1, 1);
            gameplay = StatBar.Frame(safe, "Mission HUD", 0, 0, 1, 1).gameObject;
            Transform hud = gameplay.transform;

            goal = GoalCard.Create(hud);

            // Top right: the day and time, then the coins; the planting spots under them when they matter.
            purse = Plate(hud, "Day and coins", Vector2.one, new Vector2(-36, -28), new Vector2(400, 68));
            day = Label(Region(purse, 24, 0, 220, 68), "", UiStyle.Body, paper, TextAlignmentOptions.MidlineLeft); UiStyle.Readout(day);
            RectTransform till = NewRect("Coins", purse);
            till.anchorMin = till.anchorMax = till.pivot = new Vector2(1, .5f); till.anchoredPosition = new Vector2(-22, 0); till.sizeDelta = new Vector2(130, 68);
            Coin(till, 0, 34);
            money = Label(Region(till, 44, 0, 86, 68), "", 34, UiTheme.Accent, TextAlignmentOptions.MidlineLeft); UiStyle.Readout(money);
            RectTransform spots = Plate(purse, "Spots", new Vector2(1, 0), new Vector2(0, -56), new Vector2(300, 48));
            details = spots.gameObject.AddComponent<CanvasGroup>();
            plots = Label(spots, "", UiStyle.Label, paper, TextAlignmentOptions.Center);
            RectTransform keys = NewRect("Keys", hud);
            keys.anchorMin = keys.anchorMax = keys.pivot = new Vector2(1, 0); keys.anchoredPosition = new Vector2(-36, 30); keys.sizeDelta = new Vector2(520, 34);
            hintGroup = Keys(keys, true, "Esc", "Menu and help");

            // Bottom left: life support. Each line is an icon, its name, a bar with a slower trail behind it, and a number.
            vitals = Plate(hud, "Vitals", Vector2.zero, new Vector2(36, 30), new Vector2(VitalsWidth, 164));
            ResourceSymbol[] symbols = { ResourceSymbol.Air, ResourceSymbol.Water, ResourceSymbol.Food };
            Color[] tints = { UiTheme.Info, UiTheme.Hex(0x4FA3FF), UiTheme.Hex(0x9AD07A) };
            for (int i = 0; i < 3; i++)
            {
                RectTransform row = Region(vitals, 20, 110 - i * 48, 372, 40);
                colors[i] = tints[i];
                glyphs[i] = ResourceGlyph.Create(row, symbols[i], 30);
                glyphs[i].Plain = true; glyphs[i].Tint = tints[i];
                RectTransform g = glyphs[i].rectTransform; g.anchorMin = g.anchorMax = g.pivot = Vector2.zero; g.anchoredPosition = new Vector2(0, 5); g.sizeDelta = new Vector2(30, 30);
                names[i] = Label(Region(row, 42, 0, 84, 40), VitalNames[i], UiStyle.Body, paper, TextAlignmentOptions.MidlineLeft);
                RectTransform track = Region(row, 128, 11, 170, 18);
                Round(track, WithAlpha(paper, 0.2f)); tracks[i] = track.gameObject;
                trails[i] = Bar(track, WithAlpha(paper, 0.75f)); fills[i] = Bar(track, tints[i]); fillFaces[i] = fills[i].GetComponent<Image>();
                values[i] = Label(Region(row, 298, 0, 70, 40), "100", UiStyle.Heading, paper, TextAlignmentOptions.MidlineRight);
                UiStyle.Readout(values[i]);
            }

            // Bottom centre while driving (the hotbar hides): speed over one long battery line.
            drive = NewRect("Rover", hud);
            drive.anchorMin = drive.anchorMax = drive.pivot = new Vector2(.5f, 0); drive.anchoredPosition = new Vector2(0, 30); drive.sizeDelta = new Vector2(480, 130);
            Shade(drive, new Vector2(.5f, 0), new Vector2(0, -90), new Vector2(820, 330), 0.65f);
            speed = Loose(Region(drive, 90, 52, 160, 78), "0", UiStyle.Display, paper, TextAlignmentOptions.MidlineRight);
            UiStyle.Readout(speed); speed.overflowMode = TextOverflowModes.Overflow;
            TMP_Text kmh = Loose(Region(drive, 264, 62, 120, 30), "km/h", UiStyle.Label, muted, TextAlignmentOptions.MidlineLeft);
            RectTransform cells = Region(drive, 0, 38, 480, 8);
            for (int k = 0; k < Segments; k++) battery[k] = Fill(Region(cells, k * 24f + 1.5f, 0, 21f, 10), WithAlpha(paper, 0.18f));
            batteryValue = Loose(Region(drive, 0, -2, 230, 34), "", UiStyle.Body, paper, TextAlignmentOptions.MidlineLeft); UiStyle.Readout(batteryValue);
            rangeLabel = Loose(Region(drive, 200, -2, 120, 34), "", UiStyle.Label, muted, TextAlignmentOptions.Midline);
            rangeValue = Loose(Region(drive, 250, -2, 230, 34), "", UiStyle.Body, paper, TextAlignmentOptions.MidlineRight); UiStyle.Readout(rangeValue);
            driveKeys = NewRect("Rover keys", hud);
            driveKeys.anchorMin = driveKeys.anchorMax = driveKeys.pivot = new Vector2(.5f, 0); driveKeys.anchoredPosition = new Vector2(0, 190); driveKeys.sizeDelta = new Vector2(960, 40);
            // The cabin screens behind are bright: the keys stand on a plate of their own.
            Plate(driveKeys, "Shade", new Vector2(.5f, .5f), Vector2.zero, new Vector2(860, 56)).gameObject.AddComponent<LayoutElement>().ignoreLayout = true;
            driveHintGroup = Keys(driveKeys, false, "W S", "Drive", "A D", "Steer", "C", "Sideways", "Space", "Brake", "E", "Get out");

            // Walking up to the rover: one prompt.
            ridePrompt = NewRect("Rover prompt", hud);
            ridePrompt.anchorMin = ridePrompt.anchorMax = new Vector2(.5f, .5f); ridePrompt.anchoredPosition = new Vector2(330, 30); ridePrompt.sizeDelta = new Vector2(420, 60);
            Shade(ridePrompt, new Vector2(.5f, .5f), Vector2.zero, new Vector2(620, 170), 0.7f);
            RectTransform cap = UiStyle.KeyCap(ridePrompt, "E", 38);
            cap.anchorMin = cap.anchorMax = new Vector2(0, .5f); cap.pivot = new Vector2(0, .5f); cap.anchoredPosition = new Vector2(30, 0);
            rideText = Loose(Region(ridePrompt, 84, 0, 336, 60), "", UiStyle.Lead, paper, TextAlignmentOptions.MidlineLeft);
            UiEase.On(ridePrompt);

            // Top centre: the latest message, on a soft shade; it passes after a few seconds.
            noticePlate = NewRect("Message", hud);
            noticePlate.anchorMin = noticePlate.anchorMax = noticePlate.pivot = new Vector2(.5f, 1); noticePlate.anchoredPosition = new Vector2(0, -34); noticePlate.sizeDelta = new Vector2(760, 40);
            noticeShade = Shade(noticePlate, new Vector2(.5f, .5f), Vector2.zero, new Vector2(1100, 170), 0.7f);
            notice = Loose(noticePlate, "", UiStyle.Lead, paper, TextAlignmentOptions.Top);
            notice.enableWordWrapping = true; notice.overflowMode = TextOverflowModes.Overflow; notice.lineSpacing = 6;
            noticeGroup = noticePlate.gameObject.AddComponent<CanvasGroup>();

            BuildShop(safe);
            pause = PauseMenu.Create(safe);
            pause.Closed = () => mission.SetPaused(false);
            pause.Save = () => mission.SaveMission();
            pause.Load = () => mission.LoadMission();
            pause.Goals = () => mission.Goals.Log();
            end = EndScreen.Create(safe);
        }

        /// <summary>
        /// The seed shop, signed RESOURCES-02 like the wing it stands in: seeds (crop icon, grow time,
        /// sell price, how many you own and an amber price button), the greenhouse expansion, then the
        /// harvest to sell.
        /// </summary>
        private void BuildShop(Transform parent)
        {
            Color accent = UiTheme.Accent;
            shop = Plate(parent, "Seed shop", new Vector2(1, .5f), new Vector2(-36, 0), new Vector2(720, 0));
            shop.pivot = new Vector2(1, .5f);
            FacetedImage face = shop.GetComponent<FacetedImage>();
            face.Style = FacetedImage.Look.Glass; face.color = WithAlpha(UiTheme.Panel, 0.92f); face.raycastTarget = true;
            shop.gameObject.AddComponent<UiGlass>();
            UiEase.On(shop);
            VerticalLayoutGroup list = shop.gameObject.AddComponent<VerticalLayoutGroup>();
            list.padding = new RectOffset(34, 34, 26, 26);
            list.spacing = 8;
            list.childControlHeight = list.childControlWidth = true;
            list.childForceExpandHeight = false;
            shop.gameObject.AddComponent<ContentSizeFitter>().verticalFit = ContentSizeFitter.FitMode.PreferredSize;

            RectTransform head = Line(shop, 58);
            TMP_Text title = Label(Region(head, 0, 0, 360, 58), "Seed shop", 40, paper, TextAlignmentOptions.MidlineLeft);
            UiStyle.Titled(title);
            Coin(head, 520, 36);
            shopCredits = Label(Region(head, 566, 0, 86, 58), "", 36, accent, TextAlignmentOptions.MidlineLeft);
            UiStyle.Readout(shopCredits);

            // One card per seed: what it costs in time, what it earns, and what is left after paying for the seed.
            Section("Buy seeds");
            int n = SeedKind.All.Length;
            owned = new TMP_Text[n]; basketRows = new TMP_Text[n]; buy = new Button[n]; sell = new Button[n]; sellAll = new Button[n];
            Color[] crop = { UiTheme.Hex(0x8CC65A), UiTheme.Hex(0xE2573B), UiTheme.Hex(0x3FA66B) };
            for (int i = 0; i < n; i++)
            {
                SeedKind k = SeedKind.All[i];
                string id = k.id;
                RectTransform card = Card(shop, 96, crop[i % crop.Length]);
                Icon(card, id, 20, 12, 72);
                TMP_Text name = Label(Region(card, 108, 48, 200, 40), k.name, 30, paper, TextAlignmentOptions.MidlineLeft);
                UiStyle.Titled(name);
                owned[i] = Label(Region(card, 288, 48, 200, 40), "", UiStyle.Label, UiTheme.Info, TextAlignmentOptions.MidlineRight);
                string dim = "<color=#" + ColorUtility.ToHtmlStringRGB(muted) + ">", end = "</color> ";
                Label(Region(card, 108, 10, 390, 34), dim + "Grows in" + end + Duration(k.seconds) + "   " + dim + "Sells for" + end + k.sellPrice, UiStyle.Label, paper, TextAlignmentOptions.MidlineLeft);
                buy[i] = ShopButton(card, "Buy " + k.price, 136, 60, accent, () => Trade("buy", id));
            }
            Section("Greenhouse");
            RectTransform grow = Card(shop, 88, UiTheme.Info);
            expandRow = Label(Region(grow, 24, 44, 460, 38), "", 28, paper, TextAlignmentOptions.MidlineLeft);
            UiStyle.Titled(expandRow);
            expandMeta = Label(Region(grow, 24, 8, 460, 34), "", UiStyle.Label, muted, TextAlignmentOptions.MidlineLeft);
            expand = ShopButton(grow, "", 136, 60, accent, () => Trade("buy", "plots"));

            Section("Sell your crops");
            for (int i = 0; i < n; i++)
            {
                string id = SeedKind.All[i].id;
                RectTransform row = Card(shop, 64, crop[i % crop.Length]);
                Icon(row, id, 20, 8, 48);
                basketRows[i] = Label(Region(row, 84, 0, 250, 64), "", UiStyle.Body, paper, TextAlignmentOptions.MidlineLeft);
                sellAll[i] = ShopButton(row, "Sell all", 176, 48, accent, () => Trade("sell", id));
                sell[i] = ShopButton(row, "Sell 1", 112, 48, Color.clear, () => Trade("sellone", id));
                sell[i].GetComponent<RectTransform>().anchoredPosition = new Vector2(-200, 0);
            }
            RectTransform foot = Line(shop, 50);
            ShopButton(foot, "Close (Esc)", 196, 48, Color.clear, () => mission.SetShopOpen(false));
            shop.gameObject.SetActive(false);
        }

        // ------------------------------------------------------------------ trade feedback

        private struct Pop { public TMP_Text text; public float born; public Vector2 from; }
        private readonly System.Collections.Generic.List<Pop> pops = new System.Collections.Generic.List<Pop>();

        /// <summary>
        /// Runs a shop action and shows what changed as text that rises off the clicked button and fades:
        /// "+1 lettuce seed   −10 coins" on a buy, "+15 coins" on a sale; a refused click shows the reason in red.
        /// </summary>
        private void Trade(string action, string id)
        {
            MissionState s = mission.Simulation.State;
            int credits = s.credits, seeds = Total(s.seeds), plots = s.unlockedPlots;
            mission.Execute(action, id);
            int spent = credits - s.credits;
            SeedKind seed = SeedKind.Find(id);
            string kind = seed == null ? "" : seed.name.ToLowerInvariant();
            string info = "<color=#" + ColorUtility.ToHtmlStringRGB(UiTheme.Info) + ">", cr = "<color=#" + ColorUtility.ToHtmlStringRGB(UiTheme.Accent) + ">";
            string text;
            if (Total(s.seeds) > seeds) text = info + "+1 " + kind + " seed</color>   " + cr + "−" + spent + " coins</color>";
            else if (s.unlockedPlots > plots) text = info + "+" + (s.unlockedPlots - plots) + " spots</color>   " + cr + "−" + spent + " coins</color>";
            else if (spent < 0) text = cr + "+" + (-spent) + " coins</color>";
            else text = "<color=#" + ColorUtility.ToHtmlStringRGB(danger) + ">" + mission.Notice + "</color>";
            // Rises off the button that was clicked (the selected one), over everything in the shop.
            GameObject clicked = EventSystem.current != null ? EventSystem.current.currentSelectedGameObject : null;
            RectTransform button = clicked != null && clicked.transform.IsChildOf(shop) ? (RectTransform)clicked.transform : (RectTransform)buy[0].transform;
            RectTransform holder = NewRect("Pop", shop);
            holder.gameObject.AddComponent<LayoutElement>().ignoreLayout = true;   // the shop is a vertical list
            holder.sizeDelta = new Vector2(440, 30);
            holder.position = button.position;
            Vector2 from = holder.anchoredPosition + new Vector2(-150f, 30f);
            TMP_Text pop = Label(holder, text, 28, paper, TextAlignmentOptions.Center);
            pop.font = UiTypeface.Strong; pop.overflowMode = TextOverflowModes.Overflow;
            UiStyle.Readable(pop);
            pops.Add(new Pop { text = pop, born = Time.unscaledTime, from = from });
            AnimatePops();
        }

        private static int Total(int[] counts) { int n = 0; foreach (int c in counts) n += c; return n; }

        /// <summary>Each pop rises 40 px and fades out over 1.2 s.</summary>
        private void AnimatePops()
        {
            for (int i = pops.Count - 1; i >= 0; i--)
            {
                float t = (Time.unscaledTime - pops[i].born) / 1.2f;
                if (t >= 1f) { Destroy(pops[i].text.transform.parent.gameObject); pops.RemoveAt(i); continue; }
                ((RectTransform)pops[i].text.transform.parent).anchoredPosition = pops[i].from + new Vector2(0, 40f * Mathf.Sqrt(t));
                pops[i].text.alpha = 1f - t * t;
            }
        }

        /// <summary>A section name above a group of cards.</summary>
        private void Section(string name)
        {
            TMP_Text label = Label(Region(Line(shop, 34), 0, 0, 400, 32), name, UiStyle.Body, UiTheme.Info, TextAlignmentOptions.BottomLeft);
            label.font = UiTypeface.Strong;
        }

        /// <summary>A card in the list: a faint plate with a coloured stripe down its left edge.</summary>
        private RectTransform Card(Transform parent, float height, Color stripe)
        {
            RectTransform row = Line(parent, height);
            FacetedImage face = row.gameObject.AddComponent<FacetedImage>();
            face.KeepAlpha = true; face.color = WithAlpha(UiTheme.SteelLight, 0.07f); face.raycastTarget = false;
            Round(Region(row, 6, 12, 6, height - 24), stripe);
            return row;
        }

        /// <summary>Greys out a button you can't use (can't afford, nothing to sell), not by colour alone: it stops clicking too.</summary>
        private void Enable(Button button, bool on, Color fill)
        {
            button.interactable = on;
            bool ghost = fill.a == 0f;
            button.targetGraphic.color = on ? (ghost ? WithAlpha(UiTheme.Accent, 0.12f) : fill) : WithAlpha(paper, 0.06f);
            button.GetComponentInChildren<TMP_Text>().color = on ? (ghost ? UiTheme.Accent : ink) : WithAlpha(paper, 0.5f);
        }

        private static string Duration(double seconds) { return seconds < 60 ? seconds + " sec" : (seconds / 60) + " min"; }

        /// <summary>A full-width row of the shop list.</summary>
        private RectTransform Line(Transform parent, float height)
        {
            RectTransform row = NewRect("Row", parent);
            LayoutElement e = row.gameObject.AddComponent<LayoutElement>();
            e.minHeight = e.preferredHeight = height;
            return row;
        }

        /// <summary>The crop's icon (Resources/Garden/Icons, rendered in Blender) on a dark tile.</summary>
        private void Icon(RectTransform row, string id, float x, float y, float size)
        {
            RectTransform tile = Region(row, x, y, size, size);
            Fill(tile, WithAlpha(paper, 0.04f));
            Image icon = NewRect("Icon", tile).gameObject.AddComponent<Image>();
            icon.rectTransform.anchorMin = Vector2.zero; icon.rectTransform.anchorMax = Vector2.one;
            icon.rectTransform.offsetMin = icon.rectTransform.offsetMax = Vector2.zero;
            icon.sprite = Resources.Load<Sprite>(MarsWorldTasks.GardenFolder + "/Icons/" + id);
            icon.preserveAspect = true;
            icon.raycastTarget = false;
        }

        /// <summary>A button on the right of a row; its label reads in the ink colour on the fill.</summary>
        private Button ShopButton(RectTransform row, string label, float width, float height, Color fill, Action click)
        {
            RectTransform rect = NewRect(label, row);
            rect.anchorMin = rect.anchorMax = rect.pivot = new Vector2(1, .5f);
            rect.anchoredPosition = new Vector2(-12, 0);
            rect.sizeDelta = new Vector2(width, height);
            FacetedImage image = rect.gameObject.AddComponent<FacetedImage>();
            image.KeepAlpha = true;
            image.color = fill.a == 0f ? WithAlpha(UiTheme.Accent, 0.12f) : fill;
            Button button = rect.gameObject.AddComponent<Button>();
            button.targetGraphic = image;
            ColorBlock states = ColorBlock.defaultColorBlock;
            states.highlightedColor = states.selectedColor = new Color(1.25f, 1.25f, 1.25f, 1f);
            states.disabledColor = new Color(0.8f, 0.8f, 0.8f, 0.6f);
            button.colors = states;
            button.onClick.AddListener(() => { click(); MarsSfx.Play(MarsSfx.Sound.Click); });
            TMP_Text text = Label(rect, label, UiStyle.Body, fill.a == 0f ? UiTheme.Accent : ink, TextAlignmentOptions.Center);
            UiStyle.Titled(text);
            return button;
        }

        // ------------------------------------------------------------------ refresh

        private void Refresh()
        {
            MissionState s = mission.Simulation.State;
            AstronautState a = s.astronaut;
            int sols = (int)(s.elapsedSeconds / MissionSettings.SolSeconds) + 1;
            double hour = mission.Environment.localHour;
            float now = Time.unscaledTime, dt = Time.unscaledDeltaTime;
            bool all = Input.GetKey(KeyCode.Tab);
            Fit();
            goal.gameObject.SetActive(!mission.Simulation.Asleep);
            goal.Show(mission.Goals, mission.ReducedMotion);
            day.text = "Day " + sols + "   " + ((int)hour).ToString("00") + ":" + ((int)(hour % 1 * 60)).ToString("00");
            if (seenCredits != s.credits) { if (seenCredits >= 0) detailsUntil = now + 4f; seenCredits = s.credits; }
            Ease(details, !mission.ShopOpen && (all || now < detailsUntil) ? 1f : 0f, dt);
            Ease(hintGroup, !mission.ShopOpen && !(HudPrefs.Scale > 1.3f && drive.gameObject.activeSelf) ? 1f : 0f, dt);
            shownCredits = UiEase.Count(shownCredits < 0f ? s.credits : shownCredits, s.credits);
            money.text = Mathf.RoundToInt(shownCredits).ToString(CultureInfo.InvariantCulture);
            plots.text = s.unlockedPlots + " of " + MissionSettings.MaxPlots + " planting spots";
            double[] v = { a.oxygen, a.water, a.food };
            for (int i = 0; i < 3; i++)
            {
                bool low = v[i] < Low;
                shownVitals[i] = UiEase.Count(shownVitals[i] < 0f ? (float)v[i] : shownVitals[i], (float)v[i]);
                trail[i] = trail[i] < shownVitals[i] ? shownVitals[i] : Mathf.MoveTowards(trail[i], shownVitals[i], dt * 12f);
                fills[i].anchorMax = new Vector2(Mathf.Clamp01(shownVitals[i] / 100f), 1); trails[i].anchorMax = new Vector2(Mathf.Clamp01(trail[i] / 100f), 1);
                // A low vital breathes, faster the lower it is.
                pulse[i] += dt * Mathf.Lerp(1.6f, 0.7f, (float)v[i] / Low);
                Color warn = Color.Lerp(danger, WithAlpha(danger, 0.45f), mission.ReducedMotion ? 0f : 0.5f - 0.5f * Mathf.Cos(pulse[i] * Mathf.PI * 2f));
                fillFaces[i].color = low ? warn : colors[i]; glyphs[i].Tint = low ? danger : colors[i];
                // Low is a mark and a colour, never the colour alone.
                values[i].text = Mathf.CeilToInt(shownVitals[i]).ToString(CultureInfo.InvariantCulture) + (low ? "!" : "");
                names[i].color = low ? danger : paper;
                values[i].color = low ? danger : paper;
            }
            // Messages pass; sleeping, thirst and the rover's own warnings stay for as long as they are true.
            RefreshRover(all);
            bool driven = rover != null && rover.IsDriven && !string.IsNullOrEmpty(rover.Message);
            string latest = mission.Notice ?? "";
            if (latest != lastNotice) { lastNotice = latest; noticeUntil = now + 3.5f + latest.Length * 0.045f; }
            string message = mission.Simulation.Asleep ? "Sleeping until morning..." : driven ? rover.Message
                : latest.Length > 0 && now < noticeUntil ? latest : "";
            if (message.Length > 0 && notice.text != message)
            {
                notice.text = message; noticeGroup.alpha = 0f;
                Vector2 words = notice.GetPreferredValues(message, noticePlate.sizeDelta.x, 0);
                float height = noticeHeight = words.y;
                noticeShade.sizeDelta = new Vector2(Mathf.Min(1100f, words.x + 340f), height * 2f + 90f);
                noticeShade.anchoredPosition = new Vector2(0, 20f - height * 0.5f);
            }
            Ease(noticeGroup, message.Length > 0 && !mission.ShopOpen ? 1f : 0f, dt);
            MessageBottom = noticeGroup.alpha > 0f ? noticeHeight - noticePlate.anchoredPosition.y : 0f;

            AnimatePops();
            bool open = mission.ShopOpen;
            if (shop.gameObject.activeSelf != open) shop.gameObject.SetActive(open);
            if (open)
            {
                MissionSimulation sim = mission.Simulation;
                shopCredits.text = Mathf.RoundToInt(shownCredits).ToString(CultureInfo.InvariantCulture);
                for (int i = 0; i < SeedKind.All.Length; i++)
                {
                    SeedKind k = SeedKind.All[i];
                    bool can = s.credits >= k.price;   // say what is missing, not only that the button is off
                    owned[i].text = can ? "You have " + s.seeds[i] : "Need " + (k.price - s.credits) + " more coins";
                    owned[i].color = !can ? UiTheme.Warn : s.seeds[i] > 0 ? UiTheme.Info : muted;
                    Enable(buy[i], s.credits >= k.price, UiTheme.Accent);
                    basketRows[i].text = s.basket[i] + " " + k.name.ToLowerInvariant() + "  <color=#" + ColorUtility.ToHtmlStringRGB(muted) + ">" + k.sellPrice + " each</color>";
                    sellAll[i].GetComponentInChildren<TMP_Text>().text = s.basket[i] > 0 ? "Sell all +" + s.basket[i] * k.sellPrice : "None yet";
                    Enable(sell[i], s.basket[i] > 0, Color.clear);
                    Enable(sellAll[i], s.basket[i] > 0, UiTheme.Accent);
                }
                expandRow.text = sim.CanExpand ? "Add " + MissionSettings.PlotsPerExpansion + " planting spots" : "Your greenhouse is full size";
                expandMeta.text = s.unlockedPlots + " of " + MissionSettings.MaxPlots + " spots open";
                Enable(expand, sim.CanExpand && s.credits >= sim.ExpansionPrice, UiTheme.Accent);
                expand.GetComponentInChildren<TMP_Text>().text = sim.CanExpand ? "Buy " + sim.ExpansionPrice : "Done";
            }

            if (!mission.IsRunning && !ended)
            {
                ended = true;
                end.Show(s.endingReason, s.elapsedSeconds / MissionSettings.SolSeconds);
            }
            if (mission.IsRunning) ended = false;
        }

        /// <summary>Top edge of the rover's key hints above the screen's bottom, before scaling; 0 while they are hidden.</summary>
        public static float DriveKeysTop { get; private set; }
        /// <summary>Lower edge of the passing message below the screen's top, before scaling; 0 while there is none.</summary>
        public static float MessageBottom { get; private set; }
        private float noticeHeight;

        /// <summary>The driving panel while at the wheel, the E prompt when standing by the rover.</summary>
        private void RefreshRover(bool all)
        {
            DriveKeysTop = 0f;
            if (rover == null) rover = FindObjectOfType<MarsSurvival.Vehicles.MarsRover>();
            bool driving = rover != null && rover.IsDriven, near = rover != null && rover.PlayerNear;
            bool dials = driving && !MarsSurvival.Vehicles.RoverCockpit.Shown;     // in the cabin the rover's own instruments tell it
            if (drive.gameObject.activeSelf != dials) drive.gameObject.SetActive(dials);
            if (driveKeys.gameObject.activeSelf != driving) driveKeys.gameObject.SetActive(driving);
            if (ridePrompt.gameObject.activeSelf != near) ridePrompt.gameObject.SetActive(near);
            if (driving && !wasDriving) driveHintsUntil = Time.unscaledTime + 9f;
            wasDriving = driving;
            if (rover == null) return;
            float pct = rover.BatteryPercent;
            if (near) rideText.text = "Drive the rover   <color=#" + ColorUtility.ToHtmlStringRGB(muted) + ">" + pct.ToString("F0") + "%" + (rover.IsCharging ? ", charging" : "") + "</color>";
            if (!driving) return;
            Ease(driveHintGroup, all || Time.unscaledTime < driveHintsUntil ? 1f : 0f, Time.unscaledDeltaTime);
            if (driveHintGroup.alpha > 0f) DriveKeysTop = driveKeys.anchoredPosition.y + 48f;   // half the row and half its plate
            speed.text = Mathf.Abs(rover.SpeedKmh).ToString("F0");
            batteryValue.text = "Battery " + pct.ToString("F0") + "%";
            batteryValue.color = pct < Low ? danger : paper;
            int lit = Mathf.CeilToInt(pct / 100f * Segments);
            Color on = pct < Low ? danger : UiTheme.Info, off = WithAlpha(paper, 0.18f);
            for (int k = 0; k < Segments; k++) battery[k].color = k < lit ? on : off;
            rangeValue.text = rover.IsCharging ? "Full in " + Mathf.CeilToInt((100f - pct) / rover.rechargePercentPerSecond) + " s" : rover.RangeLeftKm.ToString("F0") + " km left";
            rangeValue.color = rover.IsCharging ? UiTheme.Info : paper;
        }

        private float fitted;
        /// <summary>The "Text and display size" setting: scales the walking display about the screen's own edges.</summary>
        private void Fit()
        {
            float k = mission.ShopOpen ? Mathf.Min(HudPrefs.Scale, 1.75f) : HudPrefs.Scale;   // beside the shop there is less room
            purse.gameObject.SetActive(!mission.ShopOpen);   // the shop shows the coins itself
            RectTransform r = (RectTransform)gameplay.transform;
            Vector2 whole = ((RectTransform)r.parent).rect.size;
            k = Mathf.Min(k, whole.y / 530f);   // very wide screens are short: the goal and the rover's keys need this much height
            if (Mathf.Approximately(k * whole.x, fitted)) return;
            fitted = k * whole.x;
            r.localScale = new Vector3(k, k, 1f);
            r.sizeDelta = whole * (1f / k - 1f);
            // Very large text: the numbers stay, the bars and the clock make room for them.
            bool tight = k > 1.3f;
            foreach (GameObject t in tracks) t.SetActive(!tight);
            for (int i = 0; i < 3; i++) ((RectTransform)values[i].transform.parent).anchoredPosition = new Vector2(tight ? 128 : 298, 0);
            vitals.sizeDelta = new Vector2(tight ? 238 : VitalsWidth, 164);
            day.gameObject.SetActive(!tight); purse.sizeDelta = new Vector2(tight ? 172 : 400, 68);
            // Messages: top centre, or at larger text the space beside the goal card, under the coins.
            float room = whole.x / k, from = 36f + GoalCard.Width + 16f;
            noticePlate.anchoredPosition = k > 1f ? new Vector2((from - 36f) * 0.5f, -110) : new Vector2(0, -34);
            noticePlate.sizeDelta = new Vector2(k > 1f ? room - 36f - from : 688f, 40);
            drive.anchoredPosition = new Vector2(tight ? 70 : 0, 30);
            driveKeys.anchoredPosition = new Vector2(0, k > 1f ? 220 : 190);   // above the vitals once they are wide enough to meet
            ridePrompt.anchoredPosition = tight ? new Vector2(195, -70) : new Vector2(330, 30);   // on the screen, under the goal's marker
        }

        private static void Ease(CanvasGroup group, float to, float dt) { group.alpha = Mathf.MoveTowards(group.alpha, to, dt * 4f); }

        // ------------------------------------------------------------------ pieces

        private RectTransform Plate(Transform parent, string name, Vector2 anchor, Vector2 position, Vector2 size)
        {
            RectTransform rect = NewRect(name, parent);
            rect.anchorMin = rect.anchorMax = rect.pivot = anchor;
            rect.anchoredPosition = position;
            rect.sizeDelta = size;
            FacetedImage plate = rect.gameObject.AddComponent<FacetedImage>();
            plate.KeepAlpha = true;
            plate.color = WithAlpha(UiTheme.Panel, UiTheme.PanelAlpha);
            plate.raycastTarget = false;
            return rect;
        }

        /// <summary>A soft dark patch that keeps loose text readable over bright ground.</summary>
        private static RectTransform Shade(Transform parent, Vector2 anchor, Vector2 position, Vector2 size, float strength)
        {
            RectTransform rect = NewRect("Shade", parent);
            rect.anchorMin = rect.anchorMax = rect.pivot = anchor;
            rect.anchoredPosition = position; rect.sizeDelta = size;
            FacetedImage f = rect.gameObject.AddComponent<FacetedImage>();
            f.KeepAlpha = true; f.Style = FacetedImage.Look.Shade; f.color = WithAlpha(UiTheme.Ink, strength); f.raycastTarget = false;
            rect.SetAsFirstSibling();
            return rect;
        }

        /// <summary>Text that stands on the world itself, with a dark outline.</summary>
        private TMP_Text Loose(RectTransform parent, string text, float size, Color color, TextAlignmentOptions align)
        {
            TMP_Text t = Label(parent, text, size, color, align);
            t.font = UiTypeface.Strong;
            t.overflowMode = TextOverflowModes.Overflow;   // big digits are taller than their line; never drop them
            UiStyle.Readable(t);
            return t;
        }

        private const float VitalsWidth = 408f;

        /// <summary>A bar or mark with round ends.</summary>
        private static FacetedImage Round(RectTransform rect, Color color)
        {
            var face = rect.gameObject.AddComponent<FacetedImage>();
            face.KeepAlpha = true; face.color = color; face.raycastTarget = false;
            return face;
        }

        /// <summary>The coin picture, centred on the row's height.</summary>
        private static void Coin(RectTransform row, float x, float size)
        {
            ResourceGlyph coin = ResourceGlyph.Create(row, ResourceSymbol.Coin, size);
            coin.Plain = true; coin.Tint = UiTheme.Accent;
            coin.rectTransform.anchoredPosition = new Vector2(x, 0);
        }

        /// <summary>A bar that fills its track from the left (set anchorMax.x).</summary>
        private static RectTransform Bar(RectTransform track, Color color)
        {
            RectTransform r = NewRect("Bar", track);
            r.anchorMin = Vector2.zero; r.anchorMax = Vector2.one; r.offsetMin = r.offsetMax = Vector2.zero;
            Round(r, color);
            return r;
        }

        /// <summary>Key caps with what they do, in a row (from the right edge, or centred).</summary>
        private CanvasGroup Keys(RectTransform holder, bool right, params string[] pairs)
        {
            HorizontalLayoutGroup row = holder.gameObject.AddComponent<HorizontalLayoutGroup>();
            row.childAlignment = right ? TextAnchor.MiddleRight : TextAnchor.MiddleCenter;
            row.childControlWidth = row.childControlHeight = row.childForceExpandWidth = row.childForceExpandHeight = false;
            row.spacing = 12;
            for (int i = 0; i < pairs.Length; i += 2)
            {
                UiStyle.KeyCap(holder, pairs[i], 36);
                RectTransform r = NewRect(pairs[i + 1], holder);
                TMP_Text t = Loose(r, pairs[i + 1], UiStyle.Label, paper, TextAlignmentOptions.MidlineLeft);
                r.sizeDelta = new Vector2(t.GetPreferredValues(pairs[i + 1]).x + 16, 36);
            }
            CanvasGroup g = holder.gameObject.AddComponent<CanvasGroup>();
            g.alpha = 0f;
            return g;
        }

        /// <summary>A child rect at (x, y) from the parent's bottom left, in reference pixels.</summary>
        private static RectTransform Region(Transform parent, float x, float y, float width, float height)
        {
            RectTransform rect = NewRect("Region", parent);
            rect.anchorMin = rect.anchorMax = rect.pivot = Vector2.zero;
            rect.anchoredPosition = new Vector2(x, y);
            rect.sizeDelta = new Vector2(width, height);
            return rect;
        }

        private static Image Fill(RectTransform rect, Color color)
        {
            Image image = rect.gameObject.AddComponent<Image>();
            image.color = color;
            image.raycastTarget = false;
            return image;
        }

        private TMP_Text Label(RectTransform parent, string text, float size, Color color, TextAlignmentOptions align)
        {
            RectTransform rect = NewRect("Text", parent);
            rect.anchorMin = Vector2.zero; rect.anchorMax = Vector2.one;
            rect.offsetMin = rect.offsetMax = Vector2.zero;
            TextMeshProUGUI label = rect.gameObject.AddComponent<TextMeshProUGUI>();
            label.font = font;
            label.text = text;
            label.fontSize = size;
            label.color = color;
            label.alignment = align;
            UiStyle.OneLine(label, size);
            label.raycastTarget = false;
            return label;
        }

        private static RectTransform NewRect(string name, Transform parent)
        {
            RectTransform rect = new GameObject(name, typeof(RectTransform)).GetComponent<RectTransform>();
            rect.SetParent(parent, false);
            return rect;
        }

        private static Color WithAlpha(Color color, float alpha) { color.a = alpha; return color; }
    }
}
