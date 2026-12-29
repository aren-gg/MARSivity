using System.Collections.Generic;
using MarsSurvival.Gameplay;
using MarsSurvival.Simulation;
using MarsSurvival.Tools;
using MarsSurvival.World;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

namespace MarsSurvival.UI
{
    /// <summary>
    /// On-screen display for the tools, built in code with uGUI and the MarsTrainer UI font:
    /// a numbered hotbar that dims when left alone, a crosshair with a progress ring, one tag beside the thing you
    /// aim at (its name, what it is, and a key cap for each thing you can do), the held tool's readout,
    /// floating pop-ups, waypoints and a low-oxygen glow.
    /// Vitals and messages are on the mission HUD. Only shown while walking on a mission.
    /// </summary>
    public sealed class MarsToolHud : MonoBehaviour
    {
        private const int WaypointCount = 4;
        private const int PopupCount = 6;
        private const float SlotSize = 72f;
        private const float SlotGap = 10f;

        private MarsExpedition expedition;
        private MarsToolBelt belt;
        private TMP_FontAsset font;
        private Sprite round, circle, disc;

        private Canvas canvas, markers;
        private CanvasScaler markerScaler;
        private Sprite arrow;
        private readonly List<RectTransform> waypointArrows = new List<RectTransform>();
        private RectTransform canvasRect;
        private Image crosshair, crosshairRing, progressRing;
        private RectTransform promptRect, tag, tagLine;
        private CanvasGroup tagGroup, barGroup, toolText;
        private TMP_Text prompt, tagTitle, tagBody;
        private readonly RectTransform[] tagRows = new RectTransform[2];
        private readonly TMP_Text[] tagVerbs = new TMP_Text[2];
        private RectTransform seedKey;
        private CanvasGroup promptGroup;
        private Vector2 tagAt;
        private CanvasScaler scaler;
        private string lastBlocked = "";
        private float blockedUntil, handsUntil;
        private int lastShown = -1;
        private TMP_Text toolName, toolHint;
        private RectTransform[] slots;
        private Image[] slotBackgrounds, slotRings;
        private RawImage[] slotIcons;
        private TMP_Text[] slotKeys;
        private RectTransform readoutCard;
        private TMP_Text readoutTitle, readoutBody;
        private readonly List<RectTransform> waypoints = new List<RectTransform>();
        private readonly List<Image> waypointIcons = new List<Image>();
        private readonly List<TMP_Text> waypointTexts = new List<TMP_Text>();
        private readonly List<RectTransform> waypointPlates = new List<RectTransform>();
        private readonly List<TMP_Text> popups = new List<TMP_Text>();
        private Image flash;
        private RawImage warning;

        private void Start()
        {
            expedition = GetComponent<MarsExpedition>();
            belt = GetComponent<MarsToolBelt>();
            font = MarsTrainer.UI.UiTypeface.Font;
            if (font == null) font = TMP_Settings.defaultFontAsset;
            round = MarsTrainer.UI.UiTheme.Slot(false);
            circle = CircleSprite(128, 0.14f);
            disc = CircleSprite(64, 0f);
            arrow = ArrowSprite();
        }

        // ------------------------------------------------------------------ layout

        private void Build()
        {
            GameObject root = new GameObject("Tool HUD", typeof(RectTransform));
            root.transform.SetParent(transform, false);
            canvas = Overlay(root, 50, out scaler);
            canvasRect = (RectTransform)root.transform;
            // The markers have their own canvas: they stay up at the rover's wheel, where the tools are away.
            GameObject signs = new GameObject("Markers", typeof(RectTransform));
            signs.transform.SetParent(transform, false);
            markers = Overlay(signs, 49, out markerScaler);

            Color pink = MarsTrainer.UI.UiTheme.Text;
            Color purple = MarsTrainer.UI.UiTheme.Ink;
            Color orange = MarsTrainer.UI.UiTheme.Accent;

            // Low-oxygen glow around the screen edges (drawn first, under everything).
            warning = NewRect("Low Oxygen Glow", canvasRect, new Vector2(0.5f, 0.5f), Vector2.zero, Vector2.zero).gameObject.AddComponent<RawImage>();
            Stretch(warning.rectTransform);
            warning.texture = VignetteTexture();
            warning.color = WithAlpha(MarsTrainer.UI.UiTheme.Danger, 0f);
            warning.raycastTarget = false;

            // Waypoints.
            for (int i = 0; i < WaypointCount; i++)
            {
                RectTransform marker = NewRect("Waypoint", signs.transform, new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(360f, 70f));
                // A coin-shaped pin whose arrow points at the place: down at it, or off the edge towards it.
                Image icon = Panel(marker, "Pin", disc, new Vector2(0.5f, 0.5f), new Vector2(0f, 34f), new Vector2(52f, 52f), purple);
                Image point = Panel(icon.rectTransform, "Arrow", arrow, new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(24f, 24f), purple);
                Image face = Panel(icon.rectTransform, "Face", disc, new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(44f, 44f), orange);
                Panel(face.rectTransform, "Dot", disc, new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(16f, 16f), purple);
                waypointArrows.Add(point.rectTransform);
                TMP_Text label = Label(marker, "", 26, pink, FontStyle.Bold, TextAnchor.UpperCenter);
                Place(label.rectTransform, new Vector2(0.5f, 0.5f), new Vector2(0f, 82f), new Vector2(360f, 34f));
                AddShadow(label);
                waypoints.Add(marker);
                waypointIcons.Add(icon);
                Image plate = Panel(marker, "Plate", MarsTrainer.UI.UiTheme.Slot(false), new Vector2(0.5f, 0.5f), new Vector2(0f, 86f), new Vector2(200f, 40f), WithAlpha(MarsTrainer.UI.UiTheme.Panel, 0.85f));
                plate.transform.SetAsFirstSibling();
                waypointPlates.Add(plate.rectTransform);
                waypointTexts.Add(label);
            }

            // Crosshair with a progress ring.
            crosshairRing = Panel(canvasRect, "Crosshair Ring", CircleSprite(128, 0.12f), new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(34f, 34f), pink);
            crosshair = Panel(canvasRect, "Crosshair", disc, new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(6f, 6f), pink);
            progressRing = Panel(canvasRect, "Progress", circle, new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(64f, 64f), orange);
            Image track = Panel(progressRing.rectTransform, "Track", circle, new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(64f, 64f), WithAlpha(purple, 0.55f));
            Image fill = Panel(progressRing.rectTransform, "Fill", circle, new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(64f, 64f), orange);
            progressRing.color = Color.clear; // the parent only groups the track and the fill
            fill.type = Image.Type.Filled;
            fill.fillMethod = Image.FillMethod.Radial360;
            fill.fillOrigin = (int)Image.Origin360.Top;
            fill.fillClockwise = true;
            fill.fillAmount = 0f;
            track.transform.SetAsFirstSibling();
            progressRing = fill;

            // Work in progress, and why something can't be done: one line under the crosshair.
            promptRect = NewRect("Prompt", canvasRect, new Vector2(0.5f, 0.5f), new Vector2(0f, -64f), new Vector2(1000f, 40f));
            Shade(promptRect, new Vector2(700f, 120f), 0.55f);
            prompt = Label(promptRect, "", 26, pink, FontStyle.Normal, TextAnchor.MiddleCenter);
            Stretch(prompt.rectTransform);
            AddShadow(prompt);
            promptGroup = promptRect.gameObject.AddComponent<CanvasGroup>();

            // The tag beside the thing you aim at, joined to it by a line.
            tag = NewRect("Tag", canvasRect, new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(400f, 120f));
            tag.pivot = new Vector2(0f, 1f);
            tagGroup = tag.gameObject.AddComponent<CanvasGroup>();
            tagGroup.alpha = 0f;
            Shade(tag, new Vector2(720f, 380f), 0.8f);
            tagLine = Panel(tag, "Line", null, new Vector2(0f, 1f), new Vector2(-62f, -22f), new Vector2(50f, 2f), WithAlpha(pink, 0.7f)).rectTransform;
            tagLine.pivot = new Vector2(0f, 0.5f);
            Panel(tag, "Edge", null, new Vector2(0f, 1f), new Vector2(-12f, -8f), new Vector2(3f, 30f), orange).rectTransform.pivot = new Vector2(0f, 1f);
            tagTitle = Label(tag, "", 30, pink, FontStyle.Bold, TextAnchor.UpperLeft);
            Place(tagTitle.rectTransform, new Vector2(0f, 1f), new Vector2(4f, -3f), new Vector2(390f, 40f), new Vector2(0f, 1f));
            AddShadow(tagTitle);
            tagBody = Label(tag, "", 23, WithAlpha(pink, 0.92f), FontStyle.Normal, TextAnchor.UpperLeft);
            tagBody.enableWordWrapping = true;
            Place(tagBody.rectTransform, new Vector2(0f, 1f), new Vector2(4f, -44f), new Vector2(390f, 60f), new Vector2(0f, 1f));
            AddShadow(tagBody);
            for (int i = 0; i < 2; i++)
            {
                tagRows[i] = NewRect("Do", tag, new Vector2(0f, 1f), Vector2.zero, new Vector2(400f, 36f));
                tagRows[i].pivot = new Vector2(0f, 1f);
                RectTransform cap = MarsTrainer.UI.UiStyle.KeyCap(tagRows[i], i == 0 ? "E" : "Click", 40f);
                cap.anchorMin = cap.anchorMax = cap.pivot = new Vector2(0f, 0.5f);
                cap.anchoredPosition = new Vector2(4f, 0f);
                tagVerbs[i] = Label(tagRows[i], "", 26, pink, FontStyle.Normal, TextAnchor.MiddleLeft);
                Place(tagVerbs[i].rectTransform, new Vector2(0f, 0.5f), new Vector2(cap.sizeDelta.x + 16f, 0f), new Vector2(320f, 36f), new Vector2(0f, 0.5f));
                AddShadow(tagVerbs[i]);
            }

            // Hotbar with key numbers.
            int count = belt.Tools.Length;
            float width = count * SlotSize + (count - 1) * SlotGap;
            RectTransform bar = NewRect("Hotbar", canvasRect, new Vector2(0.5f, 0f), new Vector2(0f, 30f), new Vector2(width, SlotSize));
            bar.pivot = new Vector2(0.5f, 0f);
            barGroup = bar.gameObject.AddComponent<CanvasGroup>();
            slots = new RectTransform[count];
            slotBackgrounds = new Image[count];
            slotRings = new Image[count];
            slotIcons = new RawImage[count];
            slotKeys = new TMP_Text[count];
            for (int i = 0; i < count; i++)
            {
                RectTransform slot = NewRect("Slot " + MarsTool.KeyOf(belt.Tools[i].Id), bar, new Vector2(0f, 0.5f),
                                             new Vector2(i * (SlotSize + SlotGap) + SlotSize * 0.5f, 0f), new Vector2(SlotSize, SlotSize));
                slotBackgrounds[i] = slot.gameObject.AddComponent<Image>();
                slotBackgrounds[i].sprite = round;
                slotBackgrounds[i].type = Image.Type.Sliced;
                slotBackgrounds[i].raycastTarget = false;
                RawImage icon = NewRect("Icon", slot, new Vector2(0.5f, 0.5f), new Vector2(0f, -2f), new Vector2(SlotSize - 12f, SlotSize - 12f)).gameObject.AddComponent<RawImage>();
                icon.texture = belt.Tools[i].Icon;
                icon.raycastTarget = false;
                slotIcons[i] = icon;
                slotRings[i] = Panel(slot, "Selected", null, new Vector2(0.5f, 0f), new Vector2(0f, -7f), new Vector2(SlotSize - 12f, 4f), orange);
                TMP_Text key = Label(slot, "", 22, pink, FontStyle.Bold, TextAnchor.UpperLeft);
                Place(key.rectTransform, new Vector2(0f, 1f), new Vector2(8f, -2f), new Vector2(30f, 28f), new Vector2(0f, 1f));
                AddShadow(key);
                slotKeys[i] = key;
                slots[i] = slot;
            }

            RectTransform words = NewRect("Tool text", canvasRect, new Vector2(0.5f, 0f), new Vector2(0f, 146f), new Vector2(1000f, 66f));
            toolText = words.gameObject.AddComponent<CanvasGroup>();
            Shade(words, new Vector2(1100f, 210f), 0.6f);
            toolName = Label(words, "", 30, pink, FontStyle.Bold, TextAnchor.LowerCenter);
            Place(toolName.rectTransform, new Vector2(0.5f, 0f), new Vector2(0f, 46f), new Vector2(1000f, 34f));
            AddShadow(toolName);
            toolHint = Label(words, "", 24, WithAlpha(pink, 0.9f), FontStyle.Normal, TextAnchor.LowerCenter);
            Place(toolHint.rectTransform, new Vector2(0.5f, 0f), new Vector2(0f, 10f), new Vector2(1200f, 32f));
            AddShadow(toolHint);

            // What the held tool carries (the seeds), bottom right above the key hints.
            readoutCard = NewRect("Readout", canvasRect, new Vector2(1f, 0f), new Vector2(-36f, 96f), new Vector2(280f, 120f));
            readoutCard.pivot = new Vector2(1f, 0f);
            Shade(readoutCard, new Vector2(520f, 340f), 0.65f);
            readoutTitle = Label(readoutCard, "", 24, pink, FontStyle.Normal, TextAnchor.UpperLeft);
            Place(readoutTitle.rectTransform, new Vector2(0f, 1f), new Vector2(50f, -2f), new Vector2(220f, 32f), new Vector2(0f, 1f));
            AddShadow(readoutTitle);
            seedKey = MarsTrainer.UI.UiStyle.KeyCap(readoutCard, "R", 36f);
            seedKey.anchorMin = seedKey.anchorMax = seedKey.pivot = new Vector2(0f, 1f);
            seedKey.anchoredPosition = Vector2.zero;
            readoutBody = Label(readoutCard, "", 26, pink, FontStyle.Normal, TextAnchor.UpperLeft);
            readoutBody.lineSpacing = 10f;
            Place(readoutBody.rectTransform, new Vector2(0f, 1f), new Vector2(0f, -48f), new Vector2(280f, 200f), new Vector2(0f, 1f));
            AddShadow(readoutBody);

            // Floating "+research" pop-ups.
            for (int i = 0; i < PopupCount; i++)
            {
                TMP_Text popup = Label(canvasRect, "", 32, orange, FontStyle.Bold, TextAnchor.MiddleCenter);
                Place(popup.rectTransform, new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(500f, 40f));
                AddShadow(popup);
                popups.Add(popup);
            }

            flash = Panel(canvasRect, "Camera Flash", null, new Vector2(0.5f, 0.5f), Vector2.zero, Vector2.zero, new Color(1f, 1f, 1f, 0f));
            Stretch(flash.rectTransform);
        }

        // ------------------------------------------------------------------ update

        private void LateUpdate()
        {
            if (belt == null || belt.Tools == null || font == null || expedition == null) return;
            if (canvas == null) Build();
            canvas.enabled = belt.Active;
            // Past 140% the tools stop growing, so the hotbar never runs into the vitals.
            scaler.referenceResolution = markerScaler.referenceResolution = new Vector2(1920f, 1080f) / Mathf.Min(MarsTrainer.UI.HudPrefs.Scale, 1.4f);
            MarsMissionController mission = MarsMissionController.Instance;
            markers.enabled = mission != null && !mission.InputBlocked && !MarsHomeScreen.IsOpen;
            if (markers.enabled) UpdateWaypoints();
            if (!belt.Active) return;

            float now = Time.unscaledTime;
            float dt = Time.unscaledDeltaTime;
            Color pink = MarsTrainer.UI.UiTheme.Text;
            Color orange = MarsTrainer.UI.UiTheme.Accent;
            MarsTool tool = belt.Current;
            ToolAction plan = belt.Plan;
            float ease = 1f - Mathf.Exp(-15f * dt);

            // Crosshair, progress ring and prompt.
            bool working = belt.Working != null;
            MarsToolPickup pickup = MarsMissionController.Instance == null ? null : MarsMissionController.Instance.Tools;
            string use = pickup == null ? null : pickup.Aimed != null ? "take it" : pickup.UseLabel;
            bool click = plan != null && !plan.Blocked, usable = click || use != null;
            crosshairRing.color = Color.Lerp(crosshairRing.color, usable ? orange : WithAlpha(pink, 0f), ease);
            float ringScale = working ? 0f : usable ? 1f : 0.4f;
            crosshairRing.rectTransform.localScale = Vector3.one * Mathf.Lerp(crosshairRing.rectTransform.localScale.x, ringScale, ease);
            progressRing.transform.parent.gameObject.SetActive(working);
            progressRing.fillAmount = working ? Mathf.MoveTowards(progressRing.fillAmount, belt.Progress, dt * 3f) : 0f;
            progressRing.color = belt.AimLost ? WithAlpha(pink, 0.6f) : orange;
            float pop = Mathf.Clamp01(1f - (now - belt.CompletedAt) / 0.3f);
            crosshair.rectTransform.localScale = Vector3.one * (1f + pop * 1.5f);
            crosshair.color = pop > 0f ? orange : pink;

            // Under the crosshair: the work going on, or for a moment why this can't be done.
            string blocked = plan != null && plan.Blocked && use == null ? plan.Label : "";
            if (blocked != lastBlocked) { lastBlocked = blocked; blockedUntil = now + 2.5f; }
            bool refused = now - belt.RefusedAt < 1.8f;
            if (working)
            {
                prompt.text = belt.AimLost ? "Keep aiming at it" : Capitalize(belt.Working.Label) + "...";
                prompt.color = pink;
            }
            else if (blocked.Length > 0) { prompt.text = Capitalize(blocked); prompt.color = refused ? MarsTrainer.UI.UiTheme.Warn : pink; }
            bool say = working || blocked.Length > 0 && (refused || now < blockedUntil);
            promptGroup.alpha = Mathf.MoveTowards(promptGroup.alpha, say ? 1f : 0f, dt * 6f);
            float shake = Mathf.Clamp01(1f - (now - belt.RefusedAt) / 0.35f);
            promptRect.anchoredPosition = new Vector2(Mathf.Sin(now * 60f) * 10f * shake, -64f);

            UpdateTag(!working && usable, use, click ? plan.Label : null, Vector2.zero, ease, dt);

            // Hotbar: what you carry, in the order you picked it up (keys 1, 2, ...), centred; empty
            // hands, empty bar. The tool in hand keeps its size and gets the accent outline.
            int shown = belt.Hotbar.Count;
            float barWidth = slots.Length * SlotSize + (slots.Length - 1) * SlotGap;
            for (int i = 0; i < slots.Length; i++)
            {
                int order = belt.Hotbar.IndexOf(i);
                bool carried = order >= 0;
                if (slots[i].gameObject.activeSelf != carried) slots[i].gameObject.SetActive(carried);
                if (!carried) continue;
                bool selected = i == belt.Selected && belt.Equipped;
                slots[i].anchoredPosition = new Vector2(barWidth * 0.5f + (order - (shown - 1) * 0.5f) * (SlotSize + SlotGap), 0f);
                slotKeys[i].text = (order + 1).ToString();
                slotBackgrounds[i].color = selected ? orange : WithAlpha(MarsTrainer.UI.UiTheme.Panel, 0.85f);
                slotIcons[i].color = selected ? Color.white : WithAlpha(Color.white, 0.85f);
                slotRings[i].enabled = false;
                slots[i].localScale = Vector3.one * Mathf.Lerp(slots[i].localScale.x, selected ? 1.14f : 1f, ease);
            }
            // The bar and the tool's name come up when your hands change, then step back.
            if (shown != lastShown) { lastShown = shown; handsUntil = now + 4f; }
            bool awake = now < handsUntil || now - belt.SwitchedAt < 4f || Input.GetKey(KeyCode.Tab);
            barGroup.alpha = Mathf.MoveTowards(barGroup.alpha, 1f, dt * 2f);
            toolText.alpha = Mathf.MoveTowards(toolText.alpha, awake && belt.CurrentCarried ? 1f : 0f, dt * 4f);
            if (belt.CurrentCarried) { toolName.text = tool.Name; toolHint.text = tool.Hint; }

            // Low-oxygen glow while outside on suit air.
            float oxygen = MarsExpedition.State == null ? 100f : (float)MarsExpedition.State.astronaut.oxygen;
            float danger = expedition.Outdoors ? Mathf.Clamp01((25f - oxygen) / 25f) : 0f;
            warning.color = WithAlpha(warning.color, danger * (0.45f + 0.25f * Mathf.Sin(now * 5f)));

            // Readout.
            string readout = belt.Readout;
            readoutCard.gameObject.SetActive(!string.IsNullOrEmpty(readout));
            if (!string.IsNullOrEmpty(readout))
            {
                bool more = belt.SecondaryLabel != null;
                seedKey.gameObject.SetActive(more);
                readoutTitle.text = more ? "Next seed" : "";
                readoutBody.text = readout;
                readoutCard.sizeDelta = new Vector2(280f, 52f + readoutBody.preferredHeight);
                readoutCard.anchoredPosition = new Vector2(-36f, Mathf.Max(96f, 64f * PanelScale(canvasRect.rect) + 14f));   // above "Menu and help"
            }


            UpdatePopups(now);

            float flashAlpha = Mathf.Clamp01(1f - (now - belt.FlashAt) / 0.35f);
            flash.color = new Color(1f, 1f, 1f, flashAlpha * 0.85f);
        }

        /// <summary>Holds the tag beside the thing aimed at, clear of the astronaut in the middle of the view.</summary>
        private void UpdateTag(bool show, string use, string click, Vector2 cross, float ease, float dt)
        {
            tagGroup.alpha = Mathf.MoveTowards(tagGroup.alpha, show ? 1f : 0f, dt * (show ? 7f : 10f));
            if (!show) return;
            string title, body;
            MarsTaskTarget picked = use == null || MarsMissionController.Instance == null || MarsMissionController.Instance.Tools == null ? null : MarsMissionController.Instance.Tools.AimedUse;
            if (picked != null && picked.kind == MarsTaskTarget.Kind.Plant && belt.Target.Get<MarsTaskTarget>() != picked) click = null;   // that would be another plant: say one thing at a time
            if (use == null || !MarsLookInfo.Describe(belt.Target, expedition, out title, out body)) title = body = "";
            float y = -6f;
            tagTitle.text = title;
            if (title.Length > 0) y -= 42f;
            tagBody.text = body;
            if (body.Length > 0) { y -= tagBody.GetPreferredValues(body, 390f, 0f).y + 8f; }
            string[] verbs = { use, click };
            for (int i = 0; i < 2; i++)
            {
                bool on = !string.IsNullOrEmpty(verbs[i]);
                if (tagRows[i].gameObject.activeSelf != on) tagRows[i].gameObject.SetActive(on);
                if (!on) continue;
                tagVerbs[i].text = Capitalize(verbs[i]);
                tagRows[i].anchoredPosition = new Vector2(0f, y);
                y -= 48f;
            }
            tag.sizeDelta = new Vector2(400f, -y);

            Vector2 point; bool behind;
            // The line runs to the plant E would pick, even when the tool in hand points at another one.
            Vector3 thing = picked != null && picked.kind == MarsTaskTarget.Kind.Plant ? picked.transform.position + Vector3.up * 0.2f : belt.Target.Point;
            if (!belt.Target.Hit || !ToCanvas(thing, out point, out behind) || behind || (point - cross).sqrMagnitude > 300f * 300f) point = cross;
            Vector2 half = canvasRect.rect.size * 0.5f;
            Vector2 to = point + new Vector2(150f, 40f);   // below the plant's own floating label
            to.x = Mathf.Clamp(to.x, -half.x + 90f, half.x - 430f); to.y = Mathf.Clamp(to.y, -half.y + 260f, half.y - 110f);
            tagAt = tagGroup.alpha < 0.2f ? to : Vector2.Lerp(tagAt, to, ease);
            tag.anchoredPosition = tagAt;
            // The line runs from the tag's edge to the thing itself.
            Vector2 from = new Vector2(-12f, -22f), way = point - tagAt - from;
            tagLine.anchoredPosition = from;
            tagLine.sizeDelta = new Vector2(Mathf.Max(0f, way.magnitude - 22f), 2f);
            tagLine.localRotation = Quaternion.Euler(0f, 0f, Mathf.Atan2(way.y, way.x) * Mathf.Rad2Deg);
        }

        /// <summary>A soft dark patch centred behind loose text.</summary>
        private static void Shade(RectTransform parent, Vector2 size, float strength)
        {
            RectTransform rect = NewRect("Shade", parent, new Vector2(0.5f, 0.5f), Vector2.zero, size);
            var f = rect.gameObject.AddComponent<MarsTrainer.UI.FacetedImage>();
            f.KeepAlpha = true; f.Style = MarsTrainer.UI.FacetedImage.Look.Shade; f.raycastTarget = false;
            f.color = WithAlpha(MarsTrainer.UI.UiTheme.Ink, strength);
            rect.SetAsFirstSibling();
        }

        private bool ToCanvas(Vector3 world, out Vector2 local, out bool behind)
        {
            Camera cam = belt.ViewCamera;
            local = Vector2.zero;
            behind = false;
            if (cam == null) return false;
            Vector3 screen = cam.WorldToScreenPoint(world);
            behind = screen.z <= 0f;
            if (behind) screen = new Vector3(cam.pixelWidth - screen.x, cam.pixelHeight - screen.y, 0f);
            return RectTransformUtility.ScreenPointToLocalPointInRectangle(canvasRect, screen, canvas.worldCamera, out local);
        }

        /// <summary>How much larger the mission panels are than the tools and markers: those stop growing at 140%, and only follow the screen's height.</summary>
        private static float PanelScale(Rect screen)
        {
            return MarsTrainer.UI.HudPrefs.Scale / Mathf.Min(MarsTrainer.UI.HudPrefs.Scale, 1.4f) * Mathf.Sqrt(screen.width / screen.height * 1080f / 1920f);
        }

        private void UpdateWaypoints()
        {
            List<MarsExpedition.Waypoint> points = expedition.Waypoints;
            MissionGoals goals = MarsMissionController.Instance.Goals;
            RectTransform area = (RectTransform)markers.transform;
            int used = 0;
            float big = PanelScale(area.rect);
            Camera cam = Camera.main;
            MarsTaskTarget looked = belt.Active && belt.Target.Hit ? belt.Target.Get<MarsTaskTarget>() : null;
            for (int i = 0; i < points.Count && used < WaypointCount && cam != null; i++)
            {
                float meters = expedition.Meters(Vector3.Distance(cam.transform.position, points[i].position));
                if (meters < (points[i].goal ? 2.2f : 6f)) continue;
                // Already looking at that plant (or the one beside it): its own label takes over from the pin.
                if (points[i].goal && looked != null && looked.kind == MarsTaskTarget.Kind.Plant && (looked.transform.position - points[i].position).sqrMagnitude < 1.5f * 1.5f) continue;
                Vector3 screen = cam.WorldToScreenPoint(points[i].position);
                bool behind = screen.z <= 0f;
                if (behind) screen = new Vector3(cam.pixelWidth - screen.x, cam.pixelHeight - screen.y, 0f);
                Vector2 local;
                if (!RectTransformUtility.ScreenPointToLocalPointInRectangle(area, screen, markers.worldCamera, out local)) continue;
                // Off-screen markers stick to the edge, clear of the panels, and their arrow says which way to turn.
                Vector2 half = area.rect.size * 0.5f, wanted = local;
                if (behind) wanted = local = new Vector2(local.x < 0f ? -10000f : 10000f, 0f);
                // Its real size: the text decides how wide it is, and its plate reaches 106 above the point.
                waypointTexts[used].text = points[i].label + "  " + Mathf.RoundToInt(meters) + " m";
                float plate = waypointTexts[used].preferredWidth + 32f, side = Mathf.Max(150f, plate * 0.5f + 40f);
                waypointPlates[used].sizeDelta = new Vector2(plate, 40f);
                local.x = Mathf.Clamp(local.x, -half.x + side, half.x - side);
                float cardRight = -half.x + (36f + GoalCard.Width * 1.03f) * big + plate * 0.5f + 12f, belowCard = half.y - 118f - (28f + GoalCard.Height * 1.03f) * big;   // the card swells a little when it nudges
                float top = half.y - 118f - Mathf.Max(96f, MarsMissionHud.MessageBottom) * big;   // 96: the day and coins
                float floor = -half.y + Mathf.Max(260f * big, MarsMissionHud.DriveKeysTop * big + 40f);
                bool underCard = local.x < cardRight;
                // Very large text leaves no gap between the goal card and the rover's keys: go beside the card instead.
                if (underCard && belowCard < floor) { local.x = cardRight; underCard = false; }
                local.y = Mathf.Max(floor, Mathf.Min(local.y, underCard ? belowCard : top));
                bool edge = (wanted - local).sqrMagnitude > 60f * 60f;
                Vector2 way = edge ? (wanted - local).normalized : Vector2.down;
                RectTransform marker = waypoints[used];
                marker.gameObject.SetActive(true);
                marker.anchoredPosition = local;
                bool stuck = points[i].goal && goals.Stuck;
                float bob = points[i].goal && !MarsMissionController.Instance.ReducedMotion ? Mathf.Abs(Mathf.Sin(Time.unscaledTime * (stuck ? 5f : 2.5f))) * (stuck ? 22f : 7f) : 0f;
                waypointIcons[used].rectTransform.anchoredPosition = new Vector2(0f, 34f) + (edge ? way * bob : Vector2.up * bob);
                waypointArrows[used].anchoredPosition = way * 30f;
                waypointArrows[used].localRotation = Quaternion.Euler(0f, 0f, Mathf.Atan2(way.y, way.x) * Mathf.Rad2Deg + 90f);
                marker.localScale = Vector3.one * (points[i].goal ? 1f : 0.75f);
                used++;
            }
            for (int i = used; i < WaypointCount; i++) waypoints[i].gameObject.SetActive(false);
        }

        private void UpdatePopups(float now)
        {
            List<MarsExpedition.Popup> list = expedition.Popups;
            int used = 0;
            for (int i = list.Count - 1; i >= 0 && used < PopupCount; i--)
            {
                float age = now - list[i].time;
                if (age > 1.6f) continue;
                Vector2 local = new Vector2(0f, 60f);
                bool behind = false;
                if (list[i].hasWorld && (!ToCanvas(list[i].world, out local, out behind) || behind)) local = new Vector2(0f, 60f);
                TMP_Text text = popups[used];
                text.gameObject.SetActive(true);
                text.text = list[i].text;
                text.rectTransform.anchoredPosition = local + new Vector2(0f, 30f + age * 70f + used * 36f);
                float alpha = Mathf.Clamp01((1.6f - age) / 0.5f);
                text.color = WithAlpha(MarsTrainer.UI.UiTheme.Accent, alpha);
                text.rectTransform.localScale = Vector3.one * (1f + 0.4f * Mathf.Clamp01(1f - age / 0.2f));
                used++;
            }
            for (int i = used; i < PopupCount; i++) popups[i].gameObject.SetActive(false);
        }

        /// <summary>Stretches a child across a fraction of its parent.</summary>
        private static void Span(RectTransform rect, float x0, float x1, float y0, float y1)
        {
            rect.anchorMin = new Vector2(Mathf.Clamp01(x0), y0);
            rect.anchorMax = new Vector2(Mathf.Clamp01(x1), y1);
            rect.offsetMin = rect.offsetMax = Vector2.zero;
        }

        // ------------------------------------------------------------------ helpers

        private static Canvas Overlay(GameObject root, int order, out CanvasScaler scaler)
        {
            Canvas c = root.AddComponent<Canvas>();
            c.renderMode = RenderMode.ScreenSpaceOverlay;
            c.sortingOrder = order;
            scaler = root.AddComponent<CanvasScaler>();
            scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            scaler.referenceResolution = new Vector2(1920f, 1080f);
            scaler.screenMatchMode = CanvasScaler.ScreenMatchMode.MatchWidthOrHeight;
            scaler.matchWidthOrHeight = 1f;
            return c;
        }

        private static string Capitalize(string text)
        {
            return string.IsNullOrEmpty(text) ? text : char.ToUpperInvariant(text[0]) + text.Substring(1);
        }

        private static RectTransform NewRect(string name, Transform parent, Vector2 anchor, Vector2 position, Vector2 size)
        {
            GameObject go = new GameObject(name, typeof(RectTransform));
            go.transform.SetParent(parent, false);
            RectTransform rect = (RectTransform)go.transform;
            rect.anchorMin = rect.anchorMax = anchor;
            rect.anchoredPosition = position;
            rect.sizeDelta = size;
            return rect;
        }

        private static void Place(RectTransform rect, Vector2 anchor, Vector2 position, Vector2 size, Vector2? pivot = null)
        {
            rect.anchorMin = rect.anchorMax = anchor;
            if (pivot.HasValue) rect.pivot = pivot.Value;
            rect.anchoredPosition = position;
            rect.sizeDelta = size;
        }

        private static void Stretch(RectTransform rect)
        {
            rect.anchorMin = Vector2.zero;
            rect.anchorMax = Vector2.one;
            rect.offsetMin = rect.offsetMax = Vector2.zero;
        }

        private static Image Panel(Transform parent, string name, Sprite sprite, Vector2 anchor, Vector2 position, Vector2 size, Color color)
        {
            Image image = NewRect(name, parent, anchor, position, size).gameObject.AddComponent<Image>();
            image.sprite = sprite;
            image.type = sprite != null && sprite.border.sqrMagnitude > 0f ? Image.Type.Sliced : Image.Type.Simple;
            image.color = color;
            image.raycastTarget = false;
            return image;
        }

        private TMP_Text Label(Transform parent, string content, int size, Color color, FontStyle style, TextAnchor anchor)
        {
            TextMeshProUGUI text = NewRect("Text", parent, new Vector2(0.5f, 0.5f), Vector2.zero, new Vector2(100f, 30f)).gameObject.AddComponent<TextMeshProUGUI>();
            bool readout = style != FontStyle.Bold && MarsTrainer.UI.UiTypeface.LooksNumeric(content);
            text.font = font;
            text.text = content;
            text.fontSize = size;
            text.fontStyle = FontStyles.Normal;
            if (style == FontStyle.Bold) MarsTrainer.UI.UiStyle.Titled(text);
            else if (readout) MarsTrainer.UI.UiStyle.Readout(text);
            text.color = color;
            text.alignment = anchor == TextAnchor.UpperLeft ? TextAlignmentOptions.TopLeft
                : anchor == TextAnchor.UpperCenter ? TextAlignmentOptions.Top
                : anchor == TextAnchor.MiddleLeft ? TextAlignmentOptions.MidlineLeft
                : anchor == TextAnchor.LowerCenter ? TextAlignmentOptions.Bottom : TextAlignmentOptions.Center;
            text.richText = true;
            text.enableWordWrapping = false;
            text.overflowMode = TextOverflowModes.Overflow;
            text.raycastTarget = false;
            return text;
        }

        /// <summary>Dark outline so labels read over the bright Martian ground.</summary>
        private static void AddShadow(TMP_Text text)
        {
            MarsTrainer.UI.UiStyle.Readable(text);
        }

        private static Color WithAlpha(Color color, float alpha)
        {
            color.a = alpha;
            return color;
        }

        /// <summary>A soft-edged disc, or a ring when <paramref name="hole"/> (fraction of the radius) is above zero.</summary>
        private static Sprite CircleSprite(int size, float hole)
        {
            Texture2D texture = NewTexture(size, size);
            float half = size * 0.5f;
            float inner = (half - 1f) * (1f - hole);
            Color32[] pixels = new Color32[size * size];
            for (int y = 0; y < size; y++)
            {
                for (int x = 0; x < size; x++)
                {
                    float d = new Vector2(x + 0.5f - half, y + 0.5f - half).magnitude;
                    float alpha = Mathf.Clamp01(half - 1f - d + 0.5f);
                    if (hole > 0f) alpha *= Mathf.Clamp01(d - inner + 0.5f);
                    pixels[y * size + x] = new Color32(255, 255, 255, (byte)Mathf.RoundToInt(alpha * 255f));
                }
            }
            texture.SetPixels32(pixels);
            texture.Apply(false, true);
            return Sprite.Create(texture, new Rect(0f, 0f, size, size), new Vector2(0.5f, 0.5f), 100f);
        }

        /// <summary>Clear in the middle, solid at the edges: used for the low-oxygen glow.</summary>
        private static Texture2D VignetteTexture()
        {
            const int Size = 128;
            Texture2D texture = NewTexture(Size, Size);
            Color32[] pixels = new Color32[Size * Size];
            for (int y = 0; y < Size; y++)
            {
                for (int x = 0; x < Size; x++)
                {
                    float dx = (x + 0.5f) / Size * 2f - 1f;
                    float dy = (y + 0.5f) / Size * 2f - 1f;
                    float d = Mathf.Max(Mathf.Abs(dx), Mathf.Abs(dy)) * 0.6f + new Vector2(dx, dy).magnitude * 0.4f;
                    float alpha = Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(0.55f, 1.05f, d));
                    pixels[y * Size + x] = new Color32(255, 255, 255, (byte)Mathf.RoundToInt(alpha * 255f));
                }
            }
            texture.SetPixels32(pixels);
            texture.Apply(false, true);
            return texture;
        }

        /// <summary>A solid triangle pointing down.</summary>
        private static Sprite ArrowSprite()
        {
            const int size = 64;
            Texture2D texture = NewTexture(size, size);
            Color32[] pixels = new Color32[size * size];
            for (int y = 0; y < size; y++)
                for (int x = 0; x < size; x++)
                    pixels[y * size + x] = new Color32(255, 255, 255, (byte)Mathf.RoundToInt(Mathf.Clamp01(y * 0.5f - Mathf.Abs(x + 0.5f - size * 0.5f)) * 255f));
            texture.SetPixels32(pixels);
            texture.Apply(false, true);
            return Sprite.Create(texture, new Rect(0f, 0f, size, size), new Vector2(0.5f, 0.5f), 100f);
        }

        private static Texture2D NewTexture(int width, int height)
        {
            Texture2D texture = new Texture2D(width, height, TextureFormat.RGBA32, false);
            texture.wrapMode = TextureWrapMode.Clamp;
            texture.filterMode = FilterMode.Bilinear;
            texture.hideFlags = HideFlags.DontSave;
            return texture;
        }
    }
}
