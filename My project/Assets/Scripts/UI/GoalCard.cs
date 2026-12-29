using MarsSurvival.Gameplay;
using MarsTrainer.UI;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

namespace MarsSurvival.UI
{
    /// <summary>
    /// The goal, always on screen at the top left: what to do, how far along it is, and the one key to press now.
    /// A finished goal shows a green tick for a moment; a low vital turns the card red.
    /// </summary>
    public sealed class GoalCard : MonoBehaviour
    {
        /// <summary>Very large text: the hint takes two lines beside its key, and the card narrows, so the middle of the screen (the plant you look at) stays clear.</summary>
        private static bool Tight { get { return HudPrefs.Scale > 1.3f; } }
        public static float Height { get { return Tight ? 224f : 206f; } }
        public static float Width { get { return Mathf.Min(580f, Mathf.Floor(792f / HudPrefs.Scale - 36f)); } }   // its right edge never passes 792 of 1920
        private const float Pad = 24f, DoneSeconds = 1.9f;

        private RectTransform card, tab, fill, bar, tick, keyCap;
        private FacetedImage tabFace, fillFace;
        private TMP_Text tabText, count, title, how;
        private string shownKey = "", shownTitle = "";
        private float shownFill, popAt = -9f;
        private int shownHave;

        public static GoalCard Create(Transform parent)
        {
            RectTransform rect = Box("Goal", parent, 36f, -28f, Width, Height);
            var view = rect.gameObject.AddComponent<GoalCard>();
            view.card = rect;
            Face(rect, UiTheme.WithAlpha(UiTheme.Panel, 0.9f));
            view.tab = Box("Tab", rect, Pad, -20f, 104f, 36f);
            view.tabFace = Face(view.tab, UiTheme.Accent);
            view.tabText = Words(view.tab, 0f, 0f, 104f, 36f, UiStyle.Label, UiTheme.Ink, TextAlignmentOptions.Center);
            view.tick = Box("Tick", rect, Pad + 116f, -20f, 36f, 36f);
            Stroke(view.tick, new Vector2(-7f, -3f), 14f, -45f); Stroke(view.tick, new Vector2(4f, 1f), 26f, 50f);
            view.count = Words(rect, Width - Pad - 200f, -20f, 200f, 36f, UiStyle.Heading, UiTheme.Text, TextAlignmentOptions.MidlineRight);
            view.title = Words(rect, Pad, -62f, Width - 2f * Pad, 46f, 34f, UiTheme.Text, TextAlignmentOptions.MidlineLeft);
            view.bar = Box("Progress", rect, Pad, -116f, Width - 2f * Pad, 14f);
            Face(view.bar, UiTheme.WithAlpha(UiTheme.Text, 0.2f));
            view.fill = Box("Fill", view.bar, 0f, 0f, 14f, 14f);
            view.fillFace = Face(view.fill, UiTheme.Accent);
            view.how = Words(rect, Pad, -144f, Width - 2f * Pad, 44f, UiStyle.Body, UiTheme.Text, TextAlignmentOptions.MidlineLeft);
            return view;
        }

        private static GoalCard shown;
        private Canvas canvas;

        private void OnEnable() { shown = this; }
        private void OnDisable() { if (shown == this) shown = null; }

        /// <summary>True when the card, at its resting size, lies over this point of the screen (pixels) or closer to it than the margin (a share of the screen's height).</summary>
        public static bool Covers(Vector2 screen, float margin)
        {
            if (shown == null || shown.card == null) return false;
            if (shown.canvas == null) shown.canvas = shown.GetComponentInParent<Canvas>().rootCanvas;
            Vector2 at;
            if (!RectTransformUtility.ScreenPointToLocalPointInRectangle(shown.card, screen - new Vector2(Screen.height * margin, 0f), shown.canvas.worldCamera, out at)) return false;
            return shown.card.rect.Contains(at * shown.card.localScale.x);   // as if it never swelled, so a label at its edge doesn't blink
        }

        private void Resize()
        {
            float width = Width;
            if (Mathf.Approximately(card.sizeDelta.x, width)) return;
            card.sizeDelta = new Vector2(width, Height);
            count.rectTransform.anchoredPosition = new Vector2(width - Pad - 200f, -20f);
            title.rectTransform.sizeDelta = new Vector2(width - 2f * Pad, 46f);
            bar.sizeDelta = new Vector2(width - 2f * Pad, 14f);
        }

        public void Show(MissionGoals goals, bool calm)
        {
            Resize();
            float now = Time.unscaledTime, dt = Time.unscaledDeltaTime;
            bool done = now - goals.FinishedAt < DoneSeconds;
            Color color = done ? UiTheme.Safe : goals.Urgent ? UiTheme.Danger : UiTheme.Accent;
            string heading = done ? goals.FinishedTitle : goals.Title;
            if (heading != shownTitle || done != tick.gameObject.activeSelf) { shownTitle = heading; popAt = now; }
            if (goals.Have > shownHave) popAt = now;
            shownHave = goals.Have;

            tabFace.color = fillFace.color = color;
            tabText.text = done ? "DONE" : goals.Urgent ? "HELP" : "GOAL";
            tick.gameObject.SetActive(done);
            title.text = heading;
            title.fontSizeMin = Tight ? 20f : UiStyle.Label;
            bool counted = !done && goals.Need > 1;
            count.text = counted ? goals.Have + " / " + goals.Need : "";
            bar.gameObject.SetActive(done || counted);
            shownFill = Mathf.MoveTowards(shownFill, done ? 1f : counted ? (float)goals.Have / goals.Need : 0f, dt * 3f);
            fill.gameObject.SetActive(shownFill > 0.005f);
            fill.sizeDelta = new Vector2(Mathf.Max(14f, bar.sizeDelta.x * shownFill), 14f);

            string key = done ? "" : goals.Key;
            if (key != shownKey)
            {
                shownKey = key;
                if (keyCap != null) Destroy(keyCap.gameObject);
                keyCap = null;
                if (key.Length > 0)
                {
                    keyCap = UiStyle.KeyCap(card, key, 42f);
                    keyCap.anchorMin = keyCap.anchorMax = keyCap.pivot = new Vector2(0f, 1f);
                }
            }
            float row = bar.gameObject.activeSelf ? Tight ? -154f : -146f : -126f, left = Pad;
            if (keyCap != null) { keyCap.anchoredPosition = new Vector2(Pad, row); left += keyCap.sizeDelta.x + 14f; }
            how.text = done ? "Great job!" : goals.How;
            // One line beside the key, or two centred on it.
            how.enableWordWrapping = Tight;
            how.fontSizeMin = Tight ? 18f : UiStyle.Label;
            how.rectTransform.anchoredPosition = new Vector2(left, row + (Tight ? 11f : 1f));
            how.rectTransform.sizeDelta = new Vector2(Width - Pad - left, Tight ? 64f : 44f);

            // It hops when something changes, and breathes while the player seems stuck.
            float hop = Mathf.Clamp01((now - popAt) / 0.35f), nudge = goals.Stuck ? 0.02f * Mathf.Abs(Mathf.Sin(now * 3f)) : 0f;
            card.localScale = Vector3.one * (1f + (calm ? 0f : 0.06f * Mathf.Sin(hop * Mathf.PI) + nudge));
        }

        // ------------------------------------------------------------------ pieces

        private static RectTransform Box(string name, Transform parent, float x, float y, float width, float height)
        {
            var rect = new GameObject(name, typeof(RectTransform)).GetComponent<RectTransform>();
            rect.SetParent(parent, false);
            rect.anchorMin = rect.anchorMax = rect.pivot = new Vector2(0f, 1f);
            rect.anchoredPosition = new Vector2(x, y); rect.sizeDelta = new Vector2(width, height);
            return rect;
        }

        private static FacetedImage Face(RectTransform rect, Color color)
        {
            var face = rect.gameObject.AddComponent<FacetedImage>();
            face.KeepAlpha = true; face.color = color; face.raycastTarget = false;
            return face;
        }

        private static void Stroke(RectTransform parent, Vector2 at, float length, float angle)
        {
            RectTransform r = Box("Stroke", parent, 0f, 0f, length, 7f);
            r.anchorMin = r.anchorMax = r.pivot = new Vector2(0.5f, 0.5f);
            r.anchoredPosition = at; r.localRotation = Quaternion.Euler(0f, 0f, angle);
            Face(r, UiTheme.Safe);
        }

        /// <summary>One line that shrinks a little before it would ever be cut off.</summary>
        private static TMP_Text Words(Transform parent, float x, float y, float width, float height, float size, Color color, TextAlignmentOptions align)
        {
            var t = Box("Text", parent, x, y, width, height).gameObject.AddComponent<TextMeshProUGUI>();
            t.font = UiTypeface.Strong; t.color = color; t.alignment = align; t.raycastTarget = false;
            UiStyle.OneLine(t, size);
            return t;
        }
    }
}
