using System;
using System.Collections;
using System.Collections.Generic;
using MarsSurvival.Gameplay;
using MarsSurvival.Integration;
using MarsSurvival.UI;
using MarsTrainer.UI;
using TMPro;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.UI;

namespace MarsSurvival.Opening
{
    /// <summary>
    /// What you see while the game loads: a day on Mars told in panels, like a comic whose pictures have depth. The
    /// pictures are taken in the game (OpeningPanelCamera). The last panel is not a picture but the game itself: a
    /// window onto the title screen's view of the base, which opens until it is the whole screen.
    ///
    /// Loading stops the whole program for moments at a time, so the panels are paced round it: a panel opens and
    /// drifts, everything comes gently to rest, and only while nothing moves is the next piece of work done
    /// (<see cref="Work"/>). Once all of it is done the rest of the panels follow briskly, and then the title.
    ///
    /// Runs in Assets/Scenes/Opening.unity, the first scene of a built game. Opening Mars.unity directly skips it.
    /// With "Camera Effects" off the panels only fade, and nothing drifts.
    /// </summary>
    public sealed class MarsOpening : MonoBehaviour
    {
        /// <summary>True from the first panel until the title screen has the whole screen.</summary>
        public static bool Playing { get; private set; }
        /// <summary>True while a panel is opening or drifting (the checks look for stalls only then).</summary>
        public static bool Moving { get; private set; }

        private const string World = "Assets/Scenes/Mars.unity";
        private const float WipeSeconds = 0.70f, LeadSeconds = 0.50f, BeatSeconds = 1.30f, BriskSeconds = 1.05f;   // a panel opens; from the first of a pair to the second; until everything rests; and once all is loaded
        private const float SettleSeconds = 0.22f;                      // coming to rest before a piece of work, and off again
        private const float HoldSeconds = 1.8f;                         // the longest stillness before something moves again, if the work allows
        private const float Margin = 36f, Gutter = 14f, Corner = 10f;   // reference pixels
        private const float Drift = 7.5f;                               // seconds a panel's camera takes from end to end

        private sealed class Panel
        {
            public string name, words;
            public int page;
            public Rect place;              // of the page, 0..1, y up
            public Vector2 wipe;            // the way it opens
            public Vector2 focus;           // what must stay in view, in the picture
            public Vector3 from, to;        // the camera's place (metres: right, up, ahead)
            public float haze, dust;
            public Vector4 lamp;
            public bool outdoors, leads;    // leads: the next one opens before this one has rested

            public RectTransform rect;
            public Material material;
            public CanvasGroup caption;
            public Shot shot;
            public float open, drift;
        }

        [Serializable] private sealed class Shot { public string name = ""; public float view = 0, split = 0, nearest = 0; public int width = 0, height = 0; }
        [Serializable] private sealed class Shots { public Shot[] panels = new Shot[0]; }

        // Page one: out on the plain, in through the airlock, home. Page two: a day's work, and night. Its last
        // corner is left for the game itself.
        private readonly Panel[] panels =
        {
            new Panel { name = "base", page = 0, place = new Rect(0f, 0.36f, 0.64f, 0.64f), wipe = Vector2.right, focus = new Vector2(0.55f, 0.52f), from = new Vector3(-0.55f, 0f, 0f), to = new Vector3(0.45f, 0.05f, 0.6f), haze = 0.22f, dust = 0.8f, outdoors = true, leads = true, words = "Mars. This is home." },
            new Panel { name = "airlock", page = 0, place = new Rect(0f, 0f, 0.64f, 0.36f), wipe = Vector2.right, focus = new Vector2(0.5f, 0.5f), from = new Vector3(-0.10f, 0f, 0f), to = new Vector3(0.08f, 0f, 0.3f), haze = 0.10f, dust = 0.5f, outdoors = true },
            new Panel { name = "hub", page = 0, place = new Rect(0.64f, 0f, 0.36f, 1f), wipe = Vector2.up, focus = new Vector2(0.5f, 0.55f), from = new Vector3(0f, -0.16f, 0f), to = new Vector3(0.05f, 0.16f, 0.12f), haze = 0.06f, dust = 0.25f },
            new Panel { name = "greenhouse", page = 1, place = new Rect(0f, 0f, 0.40f, 1f), wipe = Vector2.up, focus = new Vector2(0.5f, 0.5f), from = new Vector3(-0.05f, -0.03f, 0f), to = new Vector3(0.05f, 0.03f, 0.10f), haze = 0.08f, dust = 0.25f, leads = true, words = "Grow your food." },
            new Panel { name = "rover", page = 1, place = new Rect(0.40f, 0.38f, 0.60f, 0.62f), wipe = Vector2.right, focus = new Vector2(0.5f, 0.5f), from = new Vector3(-0.10f, 0f, 0f), to = new Vector3(0.09f, 0f, 0.45f), haze = 0.20f, dust = 1f, outdoors = true, words = "Explore." },
            new Panel { name = "bunk", page = 1, place = new Rect(0.40f, 0f, 0.36f, 0.38f), wipe = Vector2.right, focus = new Vector2(0.5f, 0.5f), from = new Vector3(-0.06f, 0f, 0f), to = new Vector3(0.05f, 0.01f, 0.08f), haze = 0.05f, dust = 0.15f, words = "Rest." },
        };
        private static readonly Rect Window = new Rect(0.76f, 0f, 0.24f, 0.38f);   // page two's last panel: the game

        private static readonly int WindowId = Shader.PropertyToID("_Window"), MoveId = Shader.PropertyToID("_Move"), RangeId = Shader.PropertyToID("_Range"),
            WipeId = Shader.PropertyToID("_Wipe"), LiveId = Shader.PropertyToID("_Live"), LampId = Shader.PropertyToID("_Lamp"), SizeId = Shader.PropertyToID("_Size");

        private Canvas canvas;
        private RectTransform stage;
        private CanvasGroup whole;
        private RectTransform[] pages;
        private readonly Image[] ink = new Image[4];     // the paper round the window
        private readonly RawImage[] corners = new RawImage[4];
        private Texture2D corner;
        private CanvasGroup hint, waiting;
        private AudioSource wind, hum;
        private float clock, flow = 1f, windLevel, humLevel, soundLevel = 1f;
        private bool still, ready, skipped, told, resting;
        private int shown = -1;
        private Rect hole;                               // reference pixels from the lower left

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ResetStatics() { Playing = Moving = false; }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        private static void Begin()
        {
            if (SceneManager.GetActiveScene().name != "Opening") return;
            // The automatic checks want the game, not the show.
            if (MarsMissionController.Automated && Array.IndexOf(Environment.GetCommandLineArgs(), "--opening") < 0) { SceneManager.LoadScene(World); return; }
            new GameObject("Opening").AddComponent<MarsOpening>();
        }

        private void Awake()
        {
            DontDestroyOnLoad(gameObject);
            Playing = true;
            still = !CameraPrefs.Effects;
            Time.timeScale = 0f;
            // Something must clear the screen until the game's own camera is there.
            var eye = new GameObject("Opening camera", typeof(Camera), typeof(AudioListener)).GetComponent<Camera>();
            eye.clearFlags = CameraClearFlags.SolidColor; eye.backgroundColor = UiTheme.Ink; eye.cullingMask = 0;
            Build();
        }

        // ------------------------------------------------------------------ the story

        private IEnumerator Start()
        {
            // Every picture is fetched before the world, and before anything moves: nothing else is read while a scene waits to be let in.
            foreach (Panel p in panels) Fetch(p);
            yield return null;
            StartCoroutine(Load());

            while (shown + 1 < panels.Length)
            {
                int next = shown + 1;
                if (next > 0 && panels[next].page != panels[shown].page) yield return Turn();
                shown = next;
                if (panels[next].leads) { yield return Pass(LeadSeconds); if (!skipped) shown++; }      // its neighbour follows on its heels
                yield return Pass(ready ? BriskSeconds : BeatSeconds);
                if (skipped) break;              // every place is shown, however fast the computer: only a key ends the pictures
                hint.alpha = 1f;                 // (the rest of the loading is then done in one go)
                yield return Rest();
                if (skipped) break;
            }
            hint.alpha = 0f;
            // The first start after installing takes longest: there everything has to be prepared for this computer.
            while (!ready)
            {
                waiting.alpha = 1f;
                if (skipped) yield return null; else yield return Pass(0.9f);
                yield return Rest();
            }
            waiting.alpha = 0f;
            yield return Open();
            Playing = Moving = false;
            Destroy(gameObject);
        }

        /// <summary>Lets the pictures move for a while: only until the newest one is open, if there is work waiting or a key was pressed.</summary>
        private IEnumerator Pass(float seconds)
        {
            for (float t = 0f; t < seconds && !((work.Count > 0 || skipped) && t > WipeSeconds); t += Step) yield return null;
        }

        /// <summary>The way out to the title: nothing waits for a key, so a key only hurries it.</summary>
        private float Quick { get { return Step * (skipped ? 3.5f : 1f); } }

        /// <summary>Unscaled, and never more than a frame's worth, so a long frame does not throw the pictures forward.</summary>
        private static float Step { get { return Mathf.Min(Time.unscaledDeltaTime, 1f / 30f); } }

        /// <summary>Everything comes to rest, the next pieces of work are done, and it moves off again.</summary>
        private IEnumerator Rest()
        {
            if (work.Count == 0) yield break;
            resting = true;
            while (flow > 0f) yield return null;
            Moving = false;
            // The world's own clock stands still while the pictures move and runs fast while they rest: what it does by
            // itself at intervals, like the reflections in each room, stops the program as well.
            Time.timeScale = 6f;
            yield return null;                       // the still picture is on the screen
            float began = Time.realtimeSinceStartup;
            do
            {
                if (work.Count > 0) work.Dequeue()();
                yield return Calm(2);                // the frames that pay for it have gone by as well
            }
            while (work.Count > 0 && (skipped || Time.realtimeSinceStartup - began < HoldSeconds));
            Time.timeScale = 0f;                     // nothing new starts now
            yield return Calm(16);                   // and what has started ends: a reflection takes fourteen frames
            resting = false;
        }

        /// <summary>Waits for a number of ordinary frames in a row, though not for ever on a slow computer.</summary>
        private static IEnumerator Calm(int frames)
        {
            for (int calm = 0, i = 0; calm < frames && i < frames * 6; i++) { yield return null; calm = Time.unscaledDeltaTime < 0.045f ? calm + 1 : 0; }
        }

        /// <summary>The page slides away to the left; the next one opens on clean paper.</summary>
        private IEnumerator Turn()
        {
            float width = stage.rect.width;
            CanvasGroup group = pages[0].GetComponent<CanvasGroup>();
            for (float t = 0f; t < 1f; t += Step / 0.55f)
            {
                if (still) group.alpha = 1f - Smooth(t); else pages[0].anchoredPosition = new Vector2(-width * Smooth(t), 0f);
                yield return null;
            }
            pages[0].gameObject.SetActive(false);
        }

        /// <summary>The last panel: a window on the title screen's own view, which grows and pushes the page off the screen.</summary>
        private IEnumerator Open()
        {
            Show(eye, true);
            Moving = true;
            float w = stage.rect.width, h = stage.rect.height;
            if (still)
            {
                for (float t = 0f; t < 1f; t += Quick / 0.7f) { whole.alpha = 1f - Smooth(t); soundLevel = 1f - t; if (t > 0.5f) MarsHomeScreen.Curtain = false; yield return null; }
                MarsHomeScreen.Curtain = false;
                yield break;
            }
            // It takes the place the page still has free; a full page is pushed out by it from the right.
            int on = panels[shown].page, last = shown;
            Rect part = shown == panels.Length - 1 ? Window : new Rect(0f, 0f, 0f, 0f);
            for (int i = shown + 1; i < panels.Length; i++)
                if (panels[i].page == on) { Rect p = panels[i].place; part = part.width > 0f ? Rect.MinMaxRect(Mathf.Min(part.xMin, p.xMin), Mathf.Min(part.yMin, p.yMin), 1f, Mathf.Max(part.yMax, p.yMax)) : Rect.MinMaxRect(p.xMin, p.yMin, 1f, p.yMax); }
            bool finished = part.width > 0f;
            Rect from = finished ? Place(part, w, h) : new Rect(w + Gutter, 0f, 0f, h);
            Rect full = new Rect(0f, 0f, w, h);
            if (finished)
            {
                // It opens in the corner that was left for it, and is there for a moment as one panel among the others.
                for (float t = 0f; t < 1f; t += Quick / 0.42f) { hole = new Rect(from.x, from.y, from.width * Smooth(t), from.height); Paper(w, h); yield return null; }
                hole = from; Paper(w, h);
                for (float t = 0f; t < 0.25f; t += Quick) yield return null;
            }
            var starts = new Dictionary<Panel, Vector2>();
            for (int i = 0; i <= last; i++) if (panels[i].page == on) starts[panels[i]] = panels[i].rect.anchoredPosition;
            for (float t = 0f; t < 1f; t += Quick / 1.05f)
            {
                float k = Mathf.SmoothStep(0f, 1f, Mathf.SmoothStep(0f, 1f, t) * 0.5f + t * 0.5f);
                hole = new Rect(Mathf.Lerp(from.x, full.x, k), Mathf.Lerp(from.y, full.y, k), Mathf.Lerp(from.width, full.width, k), Mathf.Lerp(from.height, full.height, k));
                Paper(w, h);
                // Its edges push the other panels away.
                float left = from.x - hole.x, up = hole.yMax - from.yMax;
                foreach (var s in starts) s.Key.rect.anchoredPosition = s.Value + (finished && s.Key.place.yMin >= part.yMax - 0.01f && s.Key.place.xMax > part.xMin + 0.01f ? new Vector2(0f, up) : new Vector2(-left, 0f));
                soundLevel = 1f - Mathf.Clamp01(t * 1.2f);
                if (t > 0.72f) MarsHomeScreen.Curtain = false;     // the title arrives as the panel becomes the screen
                yield return null;
            }
            MarsHomeScreen.Curtain = false;
        }

        // ------------------------------------------------------------------ the work behind it

        private readonly Queue<Action> work = new Queue<Action>();
        private Camera eye;                  // the game's own camera, blind until its things have been drawn once
        private int sees;

        /// <summary>
        /// Reads the world in the background, then lines up what can only be done with the program standing still: letting
        /// the scene in, building the base and the rest one by one, and drawing each kind of surface once, which is when
        /// the graphics card's programs are made (over ten seconds of it the first time the game is started).
        /// </summary>
        private IEnumerator Load()
        {
            yield return null;
            MarsWorldStart.Paced = true;
            MarsHomeScreen.Curtain = true;
            Application.backgroundLoadingPriority = ThreadPriority.High;
            int slice = QualitySettings.asyncUploadTimeSlice; QualitySettings.asyncUploadTimeSlice = 8;      // milliseconds a frame for textures
            AsyncOperation scene = SceneManager.LoadSceneAsync(World);
            scene.allowSceneActivation = false;
            while (scene.progress < 0.9f) yield return null;
            work.Enqueue(() => scene.allowSceneActivation = true);
            while (!scene.isDone) yield return null;
            QualitySettings.asyncUploadTimeSlice = slice; Application.backgroundLoadingPriority = ThreadPriority.BelowNormal;
            MarsWorldStart.Paced = false;
            eye = Camera.main;
            if (eye != null) { sees = eye.cullingMask; Show(eye, false); }
            foreach (Action step in MarsWorldStart.Steps) work.Enqueue(step);
            FirstDraw first = null;
            work.Enqueue(() => first = new FirstDraw(eye, sees));
            while (first == null) yield return null;
            for (int i = 0; i < 400 && !first.Done; i++)
            {
                bool drawn = false;
                work.Enqueue(() => { first.Next(); drawn = true; });
                while (!drawn) yield return null;
            }
            work.Enqueue(first.Finish);
            // The whole view a few times over behind the pictures, and what the world does by itself in its first seconds.
            for (int i = 0; i < 5; i++)
            {
                // In turn as the screen and as the last panel show it: small, it takes in more of the land around.
                bool seen = false; float w = stage.rect.width, h = stage.rect.height;
                Rect part = i % 2 == 0 ? Place(Window, w, h) : new Rect(0f, 0f, w, h);
                bool menu = i == 2;          // the title and its buttons once as well, under the pictures
                work.Enqueue(() => { Look(part, w, h); MarsHomeScreen.Curtain = !menu; seen = true; });
                while (!seen) yield return null;
            }
            work.Enqueue(() => ready = true);
        }

        private void Show(Camera camera, bool on) { if (camera != null) camera.cullingMask = on ? sees : 0; }

        // ------------------------------------------------------------------ every frame

        private void Update()
        {
            float dt = Step;
            flow = Mathf.MoveTowards(flow, resting ? 0f : 1f, dt / SettleSeconds);
            float pace = flow * flow * (3f - 2f * flow) * dt;
            clock += pace;
            if (!resting && shown >= 0) Moving = true;
#if ENABLE_LEGACY_INPUT_MANAGER
            if (Input.anyKeyDown && shown >= 0) skipped = true;
#endif
            if (skipped && !ready && !told)
            {
                told = true;
                hint.alpha = 0f;
                waiting.GetComponentInChildren<TMP_Text>().text = "Getting Mars ready...";
                waiting.alpha = 1f;
            }
            float w = stage.rect.width, h = stage.rect.height;
            if (hole.width <= 0.5f) Paper(w, h);                   // the window may be resized before the last panel opens
            float wantWind = 0f, wantHum = 0f;
            for (int i = 0; i <= shown; i++)
            {
                Panel p = panels[i];
                p.open = Mathf.Min(1f, p.open + pace / WipeSeconds);
                p.drift = Mathf.Min(1f, p.drift + pace / Drift);
                p.caption.alpha = Mathf.Clamp01(p.open * 3f - 2f);
                Draw(p, w, h);
                if (i == shown) { if (p.outdoors) wantWind = 1f; else wantHum = 1f; }
            }
            windLevel = Mathf.MoveTowards(windLevel, wantWind, dt * 1.1f); humLevel = Mathf.MoveTowards(humLevel, wantHum, dt * 1.1f);
            wind.volume = 0.26f * windLevel * soundLevel; hum.volume = 0.20f * humLevel * soundLevel;
        }

        private void Draw(Panel p, float w, float h)
        {
            Rect r = Place(p.place, w, h);
            if (p.rect.sizeDelta != r.size) { p.rect.sizeDelta = r.size; p.rect.anchoredPosition = r.position; }
            // As much of the picture as fits the panel's shape, round what matters in it, with a little to spare for the drift.
            float picture = p.shot.width / (float)p.shot.height, frame = r.width / r.height, spare = still ? 1f : 0.90f;
            Vector2 size = (picture > frame ? new Vector2(frame / picture, 1f) : new Vector2(1f, picture / frame)) * spare;
            Vector2 at = new Vector2(Mathf.Clamp(p.focus.x - size.x * 0.5f, 0f, 1f - size.x), Mathf.Clamp(p.focus.y - size.y * 0.5f, 0f, 1f - size.y));
            if (!still) at = new Vector2(Mathf.Clamp(at.x, (1f - spare) * 0.5f, 1f - size.x - (1f - spare) * 0.5f), Mathf.Clamp(at.y, (1f - spare) * 0.5f, 1f - size.y - (1f - spare) * 0.5f));
            Vector3 move = still ? Vector3.zero : Vector3.Lerp(p.from, p.to, Mathf.SmoothStep(0f, 1f, 0.12f + 0.88f * p.drift));
            p.material.SetVector(WindowId, new Vector4(at.x, at.y, size.x, size.y));
            p.material.SetVector(MoveId, new Vector4(move.x, move.y, move.z, Mathf.Tan(p.shot.view * 0.5f * Mathf.Deg2Rad)));
            p.material.SetVector(WipeId, new Vector4(p.wipe.x, p.wipe.y, still ? 1f : Smooth(p.open), 0.05f));
            p.material.SetVector(LiveId, new Vector4(still ? 0f : clock, p.dust * (still ? 0f : 1f), p.haze, still ? Smooth(p.open) : 1f));
            float blink = p.lamp.w * Mathf.Pow(0.5f + 0.5f * Mathf.Sin(clock * 2.6f), 3f);
            p.material.SetVector(LampId, new Vector4(p.lamp.x, p.lamp.y, p.lamp.z, still ? p.lamp.w * 0.5f : blink));
            p.material.SetVector(SizeId, new Vector4(r.width, r.height, Corner, 1f / Mathf.Max(0.1f, canvas.scaleFactor)));
        }

        private static float Smooth(float t) { t = Mathf.Clamp01(t); return t * t * t * (t * (t * 6f - 15f) + 10f); }

        /// <summary>A place on the page in reference pixels, with the margin and half a gutter taken off each side.</summary>
        private static Rect Place(Rect part, float w, float h)
        {
            float x0 = Margin + part.xMin * (w - 2f * Margin), x1 = Margin + part.xMax * (w - 2f * Margin), y0 = Margin + part.yMin * (h - 2f * Margin), y1 = Margin + part.yMax * (h - 2f * Margin);
            if (part.xMin > 0.001f) x0 += Gutter * 0.5f;
            if (part.xMax < 0.999f) x1 -= Gutter * 0.5f;
            if (part.yMin > 0.001f) y0 += Gutter * 0.5f;
            if (part.yMax < 0.999f) y1 -= Gutter * 0.5f;
            return Rect.MinMaxRect(x0, y0, x1, y1);
        }

        /// <summary>The paper is four sheets round the window.</summary>
        private void Paper(float w, float h)
        {
            Rect o = hole.width <= 0.5f || hole.height <= 0.5f ? new Rect(w, 0f, 0f, h) : hole;
            void Sheet(int i, float x0, float y0, float x1, float y1) { RectTransform r = ink[i].rectTransform; r.anchoredPosition = new Vector2(x0, y0); r.sizeDelta = new Vector2(Mathf.Max(0f, x1 - x0), Mathf.Max(0f, y1 - y0)); }
            const float over = 4f;      // past the screen's edges, whatever rounding does
            Sheet(0, -over, -over, o.xMin, h + over);
            Sheet(1, o.xMax, -over, w + over, h + over);
            Sheet(2, o.xMin, -over, o.xMax, o.yMin <= 0.5f ? -over : o.yMin);
            Sheet(3, o.xMin, o.yMax, o.xMax, h + over);
            // Round corners like the other panels', square once it is the screen.
            float round = Mathf.Min(Corner, Mathf.Min(o.xMin, w - o.xMax) + Mathf.Min(o.yMin, h - o.yMax), o.width * 0.5f);
            for (int i = 0; i < 4; i++)
            {
                RectTransform c = corners[i].rectTransform;
                bool right = i % 2 == 1, top = i > 1;
                c.sizeDelta = Vector2.one * Mathf.Max(0f, round);
                c.localScale = new Vector3(right ? -1f : 1f, top ? -1f : 1f, 1f);
                c.anchoredPosition = new Vector2(right ? o.xMax : o.xMin, top ? o.yMax : o.yMin);
            }
            if (hole.width > 0.5f) Look(o, w, h);
        }

        /// <summary>The whole of the game's view fits the window, whatever its shape, and grows with it.</summary>
        private void Look(Rect o, float w, float h)
        {
            if (eye == null) return;
            eye.ResetProjectionMatrix();
            float size = Mathf.Max(o.width / w, o.height / h);
            eye.projectionMatrix = Matrix4x4.TRS(new Vector3(2f * o.center.x / w - 1f, 2f * o.center.y / h - 1f, 0f), Quaternion.identity, new Vector3(size, size, 1f)) * eye.projectionMatrix;
        }

        // ------------------------------------------------------------------ setting up

        private static void Fetch(Panel p)
        {
            string path = "Opening/" + p.name;
            p.rect.GetComponent<RawImage>().texture = Resources.Load<Texture2D>(path + "_far");      // the canvas sets _MainTex itself
            p.material.SetTexture("_Near", Resources.Load<Texture2D>(path + "_near"));
            p.material.SetTexture("_NearDepth", Resources.Load<Texture2D>(path + "_near_depth"));
        }

        private void Build()
        {
            var root = new GameObject("Panels", typeof(RectTransform), typeof(Canvas), typeof(CanvasScaler), typeof(CanvasGroup));
            root.transform.SetParent(transform, false);
            canvas = root.GetComponent<Canvas>(); canvas.renderMode = RenderMode.ScreenSpaceOverlay; canvas.sortingOrder = 500;
            var scaler = root.GetComponent<CanvasScaler>();
            scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize; scaler.referenceResolution = new Vector2(1920f, 1080f); scaler.matchWidthOrHeight = 1f;
            whole = root.GetComponent<CanvasGroup>(); whole.blocksRaycasts = false;
            stage = (RectTransform)root.transform;
            Canvas.ForceUpdateCanvases();
            for (int i = 0; i < 4; i++)
            {
                ink[i] = Corner0("Paper", stage).gameObject.AddComponent<Image>();
                ink[i].color = UiTheme.Ink; ink[i].raycastTarget = false;
            }
            // A square of paper with a quarter circle cut out of it.
            corner = new Texture2D(32, 32, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp };
            for (int y = 0; y < 32; y++)
                for (int x = 0; x < 32; x++)
                    corner.SetPixel(x, y, new Color(1f, 1f, 1f, Mathf.Clamp01(new Vector2(31.5f - x, 31.5f - y).magnitude - 31f)));
            corner.Apply(false, true);
            for (int i = 0; i < 4; i++)
            {
                corners[i] = Corner0("Corner", stage).gameObject.AddComponent<RawImage>();
                corners[i].texture = corner; corners[i].color = UiTheme.Ink; corners[i].raycastTarget = false;
            }
            Paper(stage.rect.width, stage.rect.height);

            var table = JsonUtility.FromJson<Shots>(Resources.Load<TextAsset>("Opening/panels").text);
            Shader shader = Resources.Load<Shader>("Shaders/OpeningPanel");
            pages = new RectTransform[2];
            for (int i = 0; i < 2; i++) { pages[i] = Corner0("Page " + (i + 1), stage); pages[i].gameObject.AddComponent<CanvasGroup>(); }
            foreach (Panel p in panels)
            {
                p.shot = Array.Find(table.panels, s => s.name == p.name);
                p.rect = Corner0(p.name, pages[p.page]);
                var picture = p.rect.gameObject.AddComponent<RawImage>(); picture.raycastTarget = false;
                p.material = new Material(shader) { name = p.name };
                p.material.SetVector(RangeId, new Vector4(p.shot.split, p.shot.nearest, p.shot.width / (float)p.shot.height, 1f));
                picture.material = p.material;
                RectTransform words = Corner0("Words", p.rect);
                p.caption = words.gameObject.AddComponent<CanvasGroup>(); p.caption.alpha = 0f;
                if (p.words == null) continue;
                TMP_Text text = Write(words, p.words, 34f * HudPrefs.Scale);
                words.anchorMax = Vector2.one; words.offsetMin = new Vector2(26f, 20f); words.offsetMax = new Vector2(-26f, -20f);
                text.alignment = TextAlignmentOptions.BottomLeft; text.enableWordWrapping = true;
            }
            foreach (Panel p in panels) { p.open = 0f; Draw(p, stage.rect.width, stage.rect.height); }

            hint = Corner0("Hint", stage).gameObject.AddComponent<CanvasGroup>(); hint.alpha = 0f;
            Note(hint, "Any key: skip");
            waiting = Corner0("Waiting", stage).gameObject.AddComponent<CanvasGroup>(); waiting.alpha = 0f;
            Note(waiting, "Getting Mars ready. The first time takes longest.");

            wind = Sound("Wind", 6f, (t, n, s) => { float f = 0.085f + 0.045f * Mathf.Sin(t / 6f * 6.2832f) + 0.02f * Mathf.Sin(t / 6f * 18.85f); s[0] += (n - s[0]) * f; s[1] += (s[0] - s[1]) * f; return s[1] * 2.6f; });
            hum = Sound("Hum", 4f, (t, n, s) => { s[0] = s[0] * 0.985f + n * 0.015f; return Mathf.Sin(t * 6.2832f * 60f) * 0.16f + Mathf.Sin(t * 6.2832f * 120.25f) * 0.07f + s[0] * 1.4f; });
        }

        private static void Note(CanvasGroup group, string words)
        {
            var r = (RectTransform)group.transform;
            r.anchorMin = r.anchorMax = r.pivot = new Vector2(1f, 0f); r.sizeDelta = new Vector2(760f, 200f); r.anchoredPosition = new Vector2(-Margin - 22f, Margin + 16f);
            TMP_Text text = Write(r, words, UiStyle.Lead * HudPrefs.Scale);
            text.alignment = TextAlignmentOptions.BottomRight; text.enableWordWrapping = true;
        }

        private static TMP_Text Write(RectTransform parent, string words, float size)
        {
            var text = Corner0("Text", parent).gameObject.AddComponent<TextMeshProUGUI>();
            text.rectTransform.anchorMax = Vector2.one; text.rectTransform.sizeDelta = Vector2.zero;
            text.font = UiTypeface.Strong; text.fontSize = size; text.color = UiTheme.Text; text.text = words; text.raycastTarget = false;
            UiStyle.Readable(text);
            return text;
        }

        private static RectTransform Corner0(string name, Transform parent)
        {
            var r = new GameObject(name, typeof(RectTransform)).GetComponent<RectTransform>();
            r.SetParent(parent, false);
            r.anchorMin = r.anchorMax = r.pivot = Vector2.zero; r.anchoredPosition = Vector2.zero; r.sizeDelta = Vector2.zero;
            return r;
        }

        /// <summary>A quiet loop made like those of MarsSoundscape: the end is blended over the beginning, so it closes.</summary>
        private AudioSource Sound(string name, float seconds, Func<float, float, float[], float> wave)
        {
            const int rate = 22050; int n = (int)(seconds * rate), blend = rate / 4;
            var random = new System.Random(5); var state = new float[2]; var run = new float[n + blend];
            for (int i = 0; i < run.Length; i++) run[i] = wave(i / (float)rate, (float)random.NextDouble() * 2f - 1f, state);
            for (int i = 0; i < blend; i++) { float k = i / (float)blend; run[i] = run[i] * k + run[n + i] * (1f - k); }
            var data = new float[n]; Array.Copy(run, data, n);
            AudioClip clip = AudioClip.Create(name, n, 1, rate, false); clip.SetData(data, 0);
            var source = gameObject.AddComponent<AudioSource>();
            source.clip = clip; source.loop = true; source.volume = 0f; source.Play();
            return source;
        }

        private void OnDestroy()
        {
            Playing = Moving = false;
            Time.timeScale = 1f;
            MarsWorldStart.Paced = false; MarsHomeScreen.Curtain = false;
            foreach (Panel p in panels) if (p.material != null) Destroy(p.material);
            if (wind != null) Destroy(wind.clip);
            if (hum != null) Destroy(hum.clip);
            if (corner != null) Destroy(corner);
            if (eye != null) eye.ResetProjectionMatrix();
            Resources.UnloadUnusedAssets();
        }
    }
}
