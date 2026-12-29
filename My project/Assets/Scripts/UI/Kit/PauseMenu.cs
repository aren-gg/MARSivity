using System;
using System.Collections.Generic;
using MarsTrainer.Sim;
using TMPro;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

namespace MarsTrainer.UI
{
    /// <summary>
    /// The pause menu: the frozen view goes soft behind dark glass, a short list of choices stands on the left and
    /// the chosen page (settings or controls) on the right. Every setting is one line: its name, then its value
    /// between two steps. Arrow keys and Enter work as well as the mouse.
    /// </summary>
    public sealed class PauseMenu : MonoBehaviour
    {
        private Button resume;
        private GameObject previousFocus;
        private readonly List<GameObject> pages = new List<GameObject>();
        private readonly List<TMP_Text> tabs = new List<TMP_Text>();
        private readonly List<Image> marks = new List<Image>();
        private readonly List<Action> refresh = new List<Action>();
        private int page;
        private TMP_Text[] texts;
        private float[] sizes;
        private static bool large;

        public Action Closed { get; set; }
        public Action Save { get; set; }
        public Action Load { get; set; }

        public void Open()
        {
            if (gameObject.activeSelf) return;
            previousFocus = EventSystem.current != null ? EventSystem.current.currentSelectedGameObject : null;
            gameObject.SetActive(true);
            Render();
            resume.Select();
        }

        public void Close()
        {
            if (!gameObject.activeSelf) return;
            gameObject.SetActive(false);
            if (EventSystem.current != null) EventSystem.current.SetSelectedGameObject(previousFocus);
            Closed?.Invoke();
        }

        public static PauseMenu Create(Transform parent)
        {
            RectTransform panel = StatBar.Frame(parent, "Pause menu", 0, 0, 1, 1);
            var glass = panel.gameObject.AddComponent<FacetedImage>();
            glass.KeepAlpha = true; glass.Style = FacetedImage.Look.Glass; glass.color = UiTheme.WithAlpha(UiTheme.Ink, 0.9f);
            glass.rectTransform.offsetMin = Vector2.one * -30f; glass.rectTransform.offsetMax = Vector2.one * 30f;   // its edge stays off screen
            panel.gameObject.AddComponent<UiGlass>();
            var view = panel.gameObject.AddComponent<PauseMenu>();
            RectTransform body = StatBar.Frame(panel, "Pause body", 0, 0, 1, 1);
            UiEase.On(body);

            TMP_Text title = Text(body, "Paused", UiStyle.Title, UiTheme.Text, 160, 150, 600, 70);
            UiStyle.Caps(title, 10f);

            view.resume = view.Choice(body, "Resume", 0, view.Close, -1);
            view.Choice(body, "Settings", 1, () => view.Show(0), 0);
            view.Choice(body, "Controls", 2, () => view.Show(1), 1);
            view.Choice(body, "Save game", 3, () => { view.Save?.Invoke(); view.Close(); }, -1);
            view.Choice(body, "Load last save", 4, () => { view.Load?.Invoke(); view.Close(); }, -1);

            RectTransform rule = At(StatBar.Frame(body, "Rule", 0, 0, 0, 0), 610, 170, 2, 740);
            var line = rule.gameObject.AddComponent<Image>(); line.color = UiTheme.WithAlpha(UiTheme.SteelLight, 0.25f); line.raycastTarget = false;

            view.pages.Add(view.Settings(body));
            view.pages.Add(Controls(body));
            view.Show(0);
            panel.gameObject.SetActive(false);
            return view;
        }

        // ------------------------------------------------------------------ pieces

        private static RectTransform At(RectTransform rect, float x, float down, float width, float height)
        {
            rect.anchorMin = rect.anchorMax = rect.pivot = new Vector2(0, 1);
            rect.anchoredPosition = new Vector2(x, -down); rect.sizeDelta = new Vector2(width, height);
            return rect;
        }

        private static TMP_Text Text(Transform parent, string value, float size, Color color, float x, float down, float width, float height)
        {
            TMP_Text t = StatBar.Text(parent, value, size, height);
            t.color = color; t.enableWordWrapping = false;
            At(t.rectTransform, x, down, width, height);
            return t;
        }

        private static Button Press(RectTransform rect, Action act)
        {
            var face = rect.gameObject.AddComponent<FacetedImage>(); face.KeepAlpha = true; face.color = UiTheme.WithAlpha(UiTheme.Hover, 0.55f);
            var b = rect.gameObject.AddComponent<Button>(); b.targetGraphic = face;
            ColorBlock c = StatBar.UiStates; c.normalColor = new Color(1, 1, 1, 0.9f); b.colors = c;
            b.onClick.AddListener(() => act());
            return b;
        }

        /// <summary>One line of the list on the left. An amber mark stands by the page that is open.</summary>
        private Button Choice(Transform parent, string label, int index, Action act, int opens)
        {
            RectTransform rect = At(StatBar.Frame(parent, label, 0, 0, 0, 0), 136, 270 + index * 66, 420, 58);
            Button b = Press(rect, act);
            ColorBlock c = b.colors; c.normalColor = new Color(1, 1, 1, 0f); c.highlightedColor = c.selectedColor = Color.white; b.colors = c;
            TMP_Text t = Text(rect, label, UiStyle.Heading, UiTheme.Text, 24, 0, 380, 58);
            UiStyle.Titled(t);
            Image mark = At(StatBar.Frame(rect, "Mark", 0, 0, 0, 0), 0, 12, 4, 34).gameObject.AddComponent<Image>();
            mark.color = UiTheme.Accent; mark.raycastTarget = false; mark.enabled = false;
            if (opens >= 0) { tabs.Add(t); marks.Add(mark); }
            return b;
        }

        private void Show(int index)
        {
            page = index;
            for (int i = 0; i < pages.Count; i++)
            {
                pages[i].SetActive(i == page);
                marks[i].enabled = i == page;
                tabs[i].color = i == page ? UiTheme.Accent : UiTheme.Text;
            }
        }

        private void Render() { foreach (Action a in refresh) a(); }

        private GameObject Settings(Transform parent)
        {
            RectTransform area = At(StatBar.Frame(parent, "Settings", 0, 0, 0, 0), 690, 150, 1070, 780);
            int n = 0;
            Head(area, "Display", ref n);
            Row(area, "HUD size", ref n, () => HudPrefs.Text, s => HudPrefs.Scale += s * HudPrefs.Step);
            Row(area, "Text size", ref n, () => large ? "Large" : "Standard", s => SetLargeText(!large));
            Row(area, "Motion blur", ref n, () => CameraPrefs.MotionBlur ? "On" : "Off", s => CameraPrefs.MotionBlur = !CameraPrefs.MotionBlur);
            Row(area, "Camera sway and shake", ref n, () => CameraPrefs.Effects ? "On" : "Off", s => CameraPrefs.Effects = !CameraPrefs.Effects);
            Head(area, "Camera control", ref n);
            Row(area, "Look sensitivity", ref n, () => CameraPrefs.SensitivityText, s => CameraPrefs.Sensitivity += s * CameraPrefs.SensitivityStep);
            Row(area, "Shift lock (Ctrl)", ref n, () => CameraPrefs.ShiftLockSwitch ? "On" : "Off", s => CameraPrefs.ShiftLockSwitch = !CameraPrefs.ShiftLockSwitch);
            Head(area, "Sound", ref n);
            Row(area, "Volume", ref n, () => Mathf.RoundToInt(AudioListener.volume * 100f) + "%", s => AudioListener.volume = Mathf.Clamp01(Mathf.Round((AudioListener.volume + s * 0.1f) * 10f) / 10f));
            return area.gameObject;
        }

        private static float Down(int n) { return n * 68f; }

        private static void Head(Transform area, string name, ref int n)
        {
            TMP_Text t = Text(area, name, UiStyle.Label, UiTheme.Info, 0, Down(n) + 24, 500, 34);
            UiStyle.Caps(t, 5f);
            n++;
        }

        private void Row(Transform area, string name, ref int n, Func<string> value, Action<int> step)
        {
            RectTransform row = At(StatBar.Frame(area, name, 0, 0, 0, 0), 0, Down(n), 1070, 60);
            var face = row.gameObject.AddComponent<FacetedImage>(); face.KeepAlpha = true; face.color = UiTheme.WithAlpha(UiTheme.SteelLight, 0.05f); face.raycastTarget = false;
            Text(row, name, UiStyle.Lead, UiTheme.Text, 24, 0, 560, 60);
            TMP_Text shown = Text(row, value(), UiStyle.Lead, UiTheme.Text, 740, 0, 220, 60);
            shown.font = UiTypeface.Strong; shown.alignment = TextAlignmentOptions.Center;
            Action show = () => shown.text = value();
            refresh.Add(show);
            for (int k = 0; k < 2; k++)
            {
                int way = k == 0 ? -1 : 1;
                RectTransform r = At(StatBar.Frame(row, way < 0 ? "Less" : "More", 0, 0, 0, 0), k == 0 ? 680 : 964, 6, 56, 48);
                Press(r, () => { step(way); show(); });
                TMP_Text sign = Text(r, way < 0 ? "<" : ">", UiStyle.Heading, UiTheme.Accent, 0, 0, 56, 48);
                sign.alignment = TextAlignmentOptions.Center;
            }
            n++;
        }

        private static GameObject Controls(Transform parent)
        {
            RectTransform area = At(StatBar.Frame(parent, "Controls", 0, 0, 0, 0), 690, 150, 1070, 780);
            string[,] list = ControlGuide.Exploration;
            for (int i = 0; i < list.GetLength(0); i++)
            {
                RectTransform cap = UiStyle.KeyCap(area, list[i, 0], 38f);
                At(cap, 0, 24 + i * 60, cap.sizeDelta.x, 38);
                Text(area, list[i, 1], UiStyle.Lead, UiTheme.Text, 290, 24 + i * 60, 760, 38);
            }
            return area.gameObject;
        }

        /// <summary>Makes the reading text of the whole interface a fifth larger (headings are large enough already).</summary>
        private void SetLargeText(bool value)
        {
            if (texts == null)
            {
                texts = transform.root.GetComponentsInChildren<TMP_Text>(true);
                sizes = new float[texts.Length];
                for (int i = 0; i < texts.Length; i++) sizes[i] = texts[i].fontSize;
            }
            large = value;
            for (int i = 0; i < texts.Length; i++)
                if (texts[i] != null) texts[i].fontSize = sizes[i] * (large && sizes[i] < UiStyle.Heading ? GameConstants.SettingsLargeTextScale : 1f);
        }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ResetStatics() { large = false; }
    }
}
