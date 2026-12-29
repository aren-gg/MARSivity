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
    /// the chosen page (goals, settings or controls) on the right. Every setting is one line: its name, then its value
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
        private readonly List<TMP_Text> goalNames = new List<TMP_Text>(), goalStates = new List<TMP_Text>();

        public Action Closed { get; set; }
        /// <summary>The goals in order, and whether each is done.</summary>
        public Func<List<KeyValuePair<string, bool>>> Goals { get; set; }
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
            view.Choice(body, "My goals", 1, () => view.Show(0), 0);
            view.Choice(body, "Controls", 2, () => view.Show(1), 1);
            view.Choice(body, "Settings", 3, () => view.Show(2), 2);
            view.Choice(body, "Save game", 4, () => { view.Save?.Invoke(); view.Close(); }, -1);
            view.Choice(body, "Load last save", 5, () => { view.Load?.Invoke(); view.Close(); }, -1);

            RectTransform rule = At(StatBar.Frame(body, "Rule", 0, 0, 0, 0), 610, 170, 2, 740);
            var line = rule.gameObject.AddComponent<Image>(); line.color = UiTheme.WithAlpha(UiTheme.SteelLight, 0.25f); line.raycastTarget = false;

            view.pages.Add(view.GoalList(body));
            view.pages.Add(Controls(body));
            view.pages.Add(view.Settings(body));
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

        /// <summary>One line of the list on the left. The page that is open is on solid amber.</summary>
        private Button Choice(Transform parent, string label, int index, Action act, int opens)
        {
            RectTransform rect = At(StatBar.Frame(parent, label, 0, 0, 0, 0), 136, 270 + index * 74, 420, 64);
            Button b = Press(rect, act);
            ColorBlock c = b.colors; c.normalColor = new Color(1, 1, 1, 0f); c.highlightedColor = c.selectedColor = Color.white; b.colors = c;
            TMP_Text t = Text(rect, label, UiStyle.Heading, UiTheme.Text, 28, 0, 380, 64);
            UiStyle.Titled(t);
            // The open page's choice stands on solid amber: one look says where you are.
            var mark = At(StatBar.Frame(rect, "Mark", 0, 0, 0, 0), 0, 0, 420, 64).gameObject.AddComponent<FacetedImage>();
            mark.KeepAlpha = true; mark.color = UiTheme.Accent; mark.raycastTarget = false; mark.enabled = false;
            mark.transform.SetAsFirstSibling();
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
                tabs[i].color = i == page ? UiTheme.Ink : UiTheme.Text;
            }
        }

        private void Render() { foreach (Action a in refresh) a(); }

        private GameObject Settings(Transform parent)
        {
            RectTransform area = At(StatBar.Frame(parent, "Settings", 0, 0, 0, 0), 690, 150, 1070, 780);
            int n = 0;
            Head(area, "Display", ref n);
            Row(area, "Text and display size", ref n, () => HudPrefs.Text, s => HudPrefs.Scale += s * HudPrefs.Step);
            Row(area, "Motion blur", ref n, () => CameraPrefs.MotionBlur ? "On" : "Off", s => CameraPrefs.MotionBlur = !CameraPrefs.MotionBlur);
            Row(area, "Camera shake", ref n, () => CameraPrefs.Effects ? "On" : "Off", s => CameraPrefs.Effects = !CameraPrefs.Effects);
            Head(area, "Mouse", ref n);
            Row(area, "Look speed", ref n, () => CameraPrefs.SensitivityText, s => CameraPrefs.Sensitivity += s * CameraPrefs.SensitivityStep);
            Head(area, "Sound", ref n);
            Row(area, "Volume", ref n, () => Mathf.RoundToInt(AudioListener.volume * 100f) + "%", s => AudioListener.volume = Mathf.Clamp01(Mathf.Round((AudioListener.volume + s * 0.1f) * 10f) / 10f));
            return area.gameObject;
        }

        private static float Down(int n) { return n * 68f; }

        private static void Head(Transform area, string name, ref int n)
        {
            TMP_Text t = Text(area, name, UiStyle.Label, UiTheme.Info, 0, Down(n) + 24, 500, 34);
            t.font = UiTypeface.Strong;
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

        private GameObject GoalList(Transform parent)
        {
            RectTransform area = At(StatBar.Frame(parent, "Goals", 0, 0, 0, 0), 690, 150, 1070, 780);
            refresh.Add(() =>
            {
                if (Goals == null) return;
                List<KeyValuePair<string, bool>> list = Goals();
                bool next = true;   // the first one not done is the goal now
                for (int i = 0; i < list.Count; i++)
                {
                    if (i == goalNames.Count)
                    {
                        goalStates.Add(Text(area, "", UiStyle.Label, UiTheme.Text, 0, 20 + i * 62, 110, 46));
                        goalNames.Add(Text(area, "", UiStyle.Lead, UiTheme.Text, 130, 20 + i * 62, 900, 46));
                    }
                    bool done = list[i].Value, now = !done && next;
                    if (now) next = false;
                    goalNames[i].text = list[i].Key; goalStates[i].text = done ? "Done" : now ? "Now" : "Later";
                    goalStates[i].color = done ? UiTheme.Safe : now ? UiTheme.Accent : UiTheme.Dim;
                    goalNames[i].color = done || now ? UiTheme.Text : UiTheme.Dim;
                    goalNames[i].font = now ? UiTypeface.Strong : UiTypeface.Font;
                }
            });
            return area.gameObject;
        }

        private static GameObject Controls(Transform parent)
        {
            RectTransform area = At(StatBar.Frame(parent, "Controls", 0, 0, 0, 0), 690, 150, 1070, 780);
            string[,] list = ControlGuide.Exploration;
            for (int i = 0; i < list.GetLength(0); i++)
            {
                RectTransform cap = UiStyle.KeyCap(area, list[i, 0], 44f);
                At(cap, 0, 24 + i * 68, cap.sizeDelta.x, 44);
                Text(area, list[i, 1], UiStyle.Lead, UiTheme.Text, 320, 24 + i * 68, 740, 44);
            }
            return area.gameObject;
        }
    }
}
