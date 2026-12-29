using System.Collections.Generic;
using MarsSurvival.TimeAndWeather;
using MarsSurvival.Gameplay;
using MarsSurvival.World;
using MarsTrainer.UI;
using TMPro;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.UI;

namespace MarsSurvival.Vehicles
{
    /// <summary>
    /// The rover's cabin from the driver's seat, laid out like a car's (Resources/Rover/Cockpit.fbx, from
    /// tools/blender/rover_cabin.py). While you drive it stands in for the outside model, whose windows are too few and
    /// whose shading is too dark to sit in; that one goes on casting the rover's shadow. It has its own soft daylight,
    /// a wheel that turns, a working instrument cluster, a middle screen, and a reversing camera.
    /// </summary>
    [DefaultExecutionOrder(10)]     // after the rover has turned its yoke, before the hands take hold
    public sealed class RoverCockpit : MonoBehaviour
    {
        // In the hull's space, metres. The same points as in rover_cabin.py (there x, forward, up).
        public static readonly Vector3 Eyes = new Vector3(-0.43f, 2.02f, 0.92f);
        private static readonly Vector3 Hub = new Vector3(-0.43f, 1.68f, 1.42f), Cluster = new Vector3(-0.43f, 1.678f, 1.712f), Middle = new Vector3(0f, 1.655f, 1.700f);
        private const float Rake = 22f, Rim = 0.180f, RimLift = 0.022f;
        private static readonly Vector3 Toward = Quaternion.Euler(Rake, 0f, 0f) * Vector3.back, Along = Quaternion.Euler(Rake, 0f, 0f) * Vector3.up;   // out of the wheel's face, and up it

        /// <summary>True while the driver sees this cabin: its dials then show what the driving HUD would.</summary>
        public static bool Shown { get; private set; }

        /// <summary>The turning wheel; the driver's hands hold it at <see cref="Grip"/>.</summary>
        public Transform Wheel { get; private set; }
        public static Vector3 Grip(int side) { return new Vector3(Rim * side, 0f, 0f) + Toward * RimLift + Along * 0.012f; }
        public static Vector3 Thumb(int side) { return Along + Vector3.right * (-0.1f * side); }

        private MarsRover rover;
        private Transform hull, yoke;
        private MarsDayNightCycle cycle;
        private Transform home;
        private readonly List<Object> owned = new List<Object>();
        private readonly List<Renderer> cabin = new List<Renderer>();
        private readonly Dictionary<Renderer, ShadowCastingMode> outside = new Dictionary<Renderer, ShadowCastingMode>();
        private MaterialPropertyBlock daylight;
        private readonly SphericalHarmonicsL2[] probe = new SphericalHarmonicsL2[1];
        private Material glow, dome;
        private GameObject root;
        private Camera rear;
        private RawImage rearView;

        public static RoverCockpit Build(MarsRover rover, Transform hull)
        {
            var source = Resources.Load<GameObject>("Rover/Cockpit");
            if (source == null) return null;
            var c = new GameObject("Cockpit").AddComponent<RoverCockpit>();
            c.transform.SetParent(hull, false);
            c.rover = rover; c.hull = hull; c.root = c.gameObject;
            c.Assemble(source);
            c.root.SetActive(false);
            return c;
        }

        // ------------------------------------------------------------------ parts and finishes

        private void Assemble(GameObject source)
        {
            foreach (Transform t in hull.GetComponentsInChildren<Transform>(true)) if (t.name == "Yoke") { yoke = t; break; }
            cycle = FindObjectOfType<MarsDayNightCycle>();
            var outpost = FindObjectOfType<Base.MarsOutpost>(); if (outpost != null) home = outpost.transform;
            daylight = new MaterialPropertyBlock();
            Wheel = new GameObject("Steering wheel").transform; Wheel.SetParent(transform, false); Wheel.localPosition = Hub;
            var made = new Dictionary<string, Material>();
            foreach (string name in new[] { "Cabin", "CabinWheel", "CabinGlass" })
            {
                Transform from = source.transform.Find(name);
                var part = new GameObject(name);
                part.transform.SetParent(name == "CabinWheel" ? Wheel : transform, false);
                part.transform.localRotation = Base.OutpostModules.ImportFix * Quaternion.Inverse(source.transform.rotation) * from.rotation;
                part.transform.localScale = from.lossyScale;
                part.AddComponent<MeshFilter>().sharedMesh = from.GetComponent<MeshFilter>().sharedMesh;
                var r = part.AddComponent<MeshRenderer>();
                Material[] slots = from.GetComponent<MeshRenderer>().sharedMaterials;
                for (int i = 0; i < slots.Length; i++)
                {
                    string slot = slots[i].name;
                    if (!made.TryGetValue(slot, out Material m)) { made[slot] = m = Finish(slot); owned.Add(m); }
                    slots[i] = m;
                }
                r.sharedMaterials = slots;
                r.lightProbeUsage = LightProbeUsage.CustomProvided;
                r.shadowCastingMode = name == "CabinGlass" ? ShadowCastingMode.Off : ShadowCastingMode.On;
                cabin.Add(r);
            }
            glow = made["Cab Glow"]; dome = made["Cab Dome"];
            Instruments();
            MiddleScreen();
        }

        private static Material Finish(string slot)
        {
            const int Plain = 0, Brushed = 1, Cloth = 3, Glass = 6, Mirror = 7;
            switch (slot)
            {
                case "Cab Soft": return Make(slot, Plain, 0x3A3C41, 0.22f, 0f);
                case "Cab Trim": return Make(slot, Plain, 0xBDB7AB, 0.28f, 0f);
                case "Cab Leather": return Make(slot, Cloth, 0x9A6540, 0.42f, 0f);
                case "Cab Lining": return Make(slot, Cloth, 0xCFCABF, 0.1f, 0f);
                case "Cab Carpet": return Make(slot, Cloth, 0x4B4D52, 0.1f, 0f);
                case "Cab Suit": return Make(slot, Cloth, 0xA8A6AA, 0.2f, 0f);
                case "Cab Gloss": return Make(slot, Plain, 0x0E0F12, 0.90f, 0f);
                case "Cab Satin": return Make(slot, Brushed, 0xB9BABB, 0.6f, 0.9f);
                case "Cab Stitch": case "Accent": return Make(slot, Plain, 0xE0763A, 0.25f, 0f);
                case "Cab Grip": return Make(slot, Plain, 0x232428, 0.34f, 0f);
                case "Steel": return Make(slot, Brushed, 0x55575B, 0.52f, 0.85f);
                case "Tail Lamp": return Make(slot, Plain, 0xB0241A, 0.6f, 0f);
                case "Cab Glow": return Make(slot, Plain, 0xFFD9A8, 0.4f, 0f);
                case "Cab Dome": return Make(slot, Plain, 0xFFF4E2, 0.4f, 0f);
                case "Cab Mirror": return Make(slot, Mirror, 0xF0F0F0, 0.95f, 0.9f);
                case "Cab Glass":
                    Material m = Make(slot, Glass, 0x1B2226, 0.95f, 0f);
                    m.SetFloat("_Tint", 0.02f); m.SetFloat("_Dust", 0.10f); m.SetFloat("_ZWrite", 0f); m.SetFloat("_Src", (float)BlendMode.One); m.SetFloat("_Dst", (float)BlendMode.OneMinusSrcAlpha);
                    m.SetFloat("_Cull", (float)CullMode.Off); m.renderQueue = 3000;
                    return m;
                default: return Make(slot, Plain, 0x55575B, 0.3f, 0f);
            }
        }

        /// <summary>The rover's own shader without its dust and wear: this is the clean side of the airlock.</summary>
        private static Material Make(string name, int kind, uint color, float smoothness, float metallic)
        {
            var m = new Material(Shader.Find("Mars/Rover")) { name = "Rover " + name };
            m.SetFloat("_Kind", kind); m.SetColor("_BaseColor", UiTheme.Hex(color)); m.SetFloat("_Smoothness", smoothness); m.SetFloat("_Metallic", metallic);
            m.SetFloat("_Coat", 0f); m.SetFloat("_Worn", 0f); m.SetFloat("_Dust", 0f);
            if (kind == 3) m.SetTexture("_Map", Resources.Load<Texture2D>("Astronaut/suit_cloth"));
            m.SetTexture("_Wear", Resources.Load<Texture2D>("Astronaut/suit_wear"));
            return m;
        }

        // ------------------------------------------------------------------ getting in and out

        public void Show(bool on)
        {
            if (on == root.activeSelf) return;
            root.SetActive(on); Shown = on;
            if (on)
            {
                outside.Clear();
                foreach (Renderer r in hull.GetComponentsInChildren<Renderer>(true))
                {
                    if (r.transform.IsChildOf(transform)) continue;
                    string part = r.transform.parent.name;
                    if (!part.StartsWith("Body") && part != "Glass" && part != "Yoke") continue;
                    outside[r] = r.shadowCastingMode;
                    if (part.StartsWith("Body")) r.shadowCastingMode = ShadowCastingMode.ShadowsOnly; else r.forceRenderingOff = true;
                }
            }
            else
            {
                foreach (var r in outside) if (r.Key != null) { r.Key.shadowCastingMode = r.Value; r.Key.forceRenderingOff = false; }
                if (rear != null) rear.enabled = false;
            }
        }

        private void OnDestroy()
        {
            Shown = false;
            foreach (Object o in owned) if (o != null) Destroy(o);
        }

        private void LateUpdate()
        {
            if (yoke != null)
            {
                yoke.localRotation.ToAngleAxis(out float turned, out Vector3 about);
                if (turned > 180f) turned -= 360f;
                Wheel.localRotation = Quaternion.AngleAxis(Vector3.Dot(about, MarsRoverModel.ColumnAxis) < 0f ? -turned : turned, Toward);
            }
            Daylight();
            Refresh();
        }

        /// <summary>
        /// The light that comes in through the glass and bounces about: strongest from ahead and above, a little warm from
        /// the ground. Eyes adjust to a cabin, so it is brighter than the open sky's share would be. After dark only the lamps are left.
        /// </summary>
        private void Daylight()
        {
            float day = cycle != null ? cycle.SkyLight : 1f;
            Quaternion q = hull.rotation;
            var sh = new SphericalHarmonicsL2();
            sh.AddAmbientLight(Color.Lerp(new Color(0.085f, 0.075f, 0.068f), new Color(0.62f, 0.60f, 0.58f), day));
            sh.AddDirectionalLight(q * new Vector3(0f, 0.45f, 0.9f).normalized, new Color(1f, 0.93f, 0.86f), 0.50f * day);
            sh.AddDirectionalLight(q * new Vector3(0f, 1f, 0f), new Color(1f, 0.84f, 0.66f), Mathf.Lerp(0.08f, 0.12f, day));
            probe[0] = sh;
            daylight.CopySHCoefficientArraysFrom(probe);
            foreach (Renderer r in cabin) r.SetPropertyBlock(daylight);
            glow.SetColor("_EmissionColor", new Color(1f, 0.62f, 0.30f) * Mathf.Lerp(0.9f, 0.45f, day));
            dome.SetColor("_EmissionColor", new Color(1f, 0.88f, 0.70f) * Mathf.Lerp(0.35f, 0.6f, day));
        }

        // ------------------------------------------------------------------ displays

        private static Sprite ring;
        private TMP_Text speed, gear, charge, range, clock, air, distance, bearing, trip;
        private Image arc, battery, lamps, brake;
        private RectTransform arrow;
        private GameObject map, reversing;
        private int lastSpeed = -1, lastCharge = -1, lastRange = -1, lastMinute = -1, lastAir = int.MinValue, lastMetres = -1, lastHeading = -1, lastTrip = -1;
        private string lastGear = "";
        private float reversed;
        private Light headlights;

        private RectTransform Face(string name, Vector3 at, Quaternion turn, float wide, float high)
        {
            var canvas = new GameObject(name, typeof(RectTransform)).AddComponent<Canvas>();
            canvas.renderMode = RenderMode.WorldSpace;
            canvas.additionalShaderChannels = AdditionalCanvasShaderChannels.TexCoord1 | AdditionalCanvasShaderChannels.Normal | AdditionalCanvasShaderChannels.Tangent;
            var rect = (RectTransform)canvas.transform;
            rect.SetParent(transform, false);
            rect.localRotation = turn; rect.localPosition = at + turn * Vector3.back * 0.0015f;
            rect.sizeDelta = new Vector2(wide, high) * 3000f; rect.localScale = Vector3.one / 3000f;
            return rect;
        }

        private static RectTransform At(Transform parent, string name, float x, float y, float w, float h)
        {
            var r = (RectTransform)new GameObject(name, typeof(RectTransform)).transform;
            r.SetParent(parent, false); r.anchoredPosition = new Vector2(x, y); r.sizeDelta = new Vector2(w, h);
            return r;
        }

        private static Image Fill(Transform parent, string name, float x, float y, float w, float h, Color color, Sprite sprite = null)
        {
            Image i = At(parent, name, x, y, w, h).gameObject.AddComponent<Image>();
            i.color = color; i.sprite = sprite; i.raycastTarget = false;
            return i;
        }

        private static TMP_Text Word(Transform parent, string text, float x, float y, float w, float size, Color color, TextAlignmentOptions align = TextAlignmentOptions.Center)
        {
            var t = At(parent, "Text", x, y, w, size * 1.3f).gameObject.AddComponent<TextMeshProUGUI>();
            t.font = UiTypeface.Strong; t.text = text; t.fontSize = size; t.color = color; t.alignment = align;
            t.enableWordWrapping = false; t.overflowMode = TextOverflowModes.Overflow; t.raycastTarget = false;
            return t;
        }

        /// <summary>An open ring for the dials, drawn once.</summary>
        private static Sprite Ring()
        {
            if (ring != null) return ring;
            const int n = 256;
            var tex = new Texture2D(n, n, TextureFormat.RGBA32, true) { wrapMode = TextureWrapMode.Clamp, hideFlags = HideFlags.DontSave };
            var px = new Color32[n * n];
            for (int y = 0; y < n; y++) for (int x = 0; x < n; x++)
                {
                    float r = new Vector2(x + 0.5f - n / 2, y + 0.5f - n / 2).magnitude;
                    px[y * n + x] = new Color32(255, 255, 255, (byte)(255f * Mathf.Clamp01(126f - r) * Mathf.Clamp01(r - 106f)));
                }
            tex.SetPixels32(px); tex.Apply(true, true);
            ring = Sprite.Create(tex, new Rect(0, 0, n, n), Vector2.one * 0.5f); ring.hideFlags = HideFlags.DontSave;
            return ring;
        }

        private static Image Dial(Transform parent, float x, float y, float size, Color color, float full)
        {
            Image i = Fill(parent, "Dial", x, y, size, size, color, Ring());
            i.type = Image.Type.Filled; i.fillMethod = Image.FillMethod.Radial360; i.fillOrigin = (int)Image.Origin360.Bottom; i.fillClockwise = true; i.fillAmount = full;
            i.rectTransform.localRotation = Quaternion.Euler(0f, 0f, -45f);
            return i;
        }

        private const float Sweep = 0.75f;

        /// <summary>Behind the wheel: speed in the middle, what is switched on to its left, the battery to its right.</summary>
        private void Instruments()
        {
            RectTransform f = Face("Instruments", Cluster, Quaternion.Euler(20f, 0f, 0f), 0.31f, 0.115f);
            Dial(f, 0f, -8f, 310f, UiTheme.WithAlpha(UiTheme.Text, 0.16f), Sweep);
            arc = Dial(f, 0f, -8f, 310f, UiTheme.Info, 0f);
            speed = Word(f, "0", 0f, 14f, 260f, 138f, UiTheme.Text);
            Word(f, "km/h", 0f, -72f, 200f, 40f, UiTheme.Dim);
            // Kept clear of the wheel's rim, which cuts across the glass's upper corners.
            gear = Word(f, "P", -265f, 26f, 160f, 104f, UiTheme.Text);
            lamps = Tell(f, -330f, "LIGHTS", UiTheme.Safe); brake = Tell(f, -205f, "BRAKE", UiTheme.Danger);
            charge = Word(f, "100%", 265f, 32f, 200f, 66f, UiTheme.Text);
            Fill(f, "Cell", 265f, -28f, 170f, 26f, UiTheme.WithAlpha(UiTheme.Text, 0.16f));
            battery = Fill(f, "Charge", 180f, -28f, 170f, 26f, UiTheme.Safe); battery.rectTransform.pivot = new Vector2(0f, 0.5f);
            range = Word(f, "", 265f, -90f, 220f, 46f, UiTheme.Dim);
        }

        private Image Tell(Transform f, float x, string word, Color color)
        {
            Image i = Fill(f, word, x, -88f, 116f, 42f, color, UiTheme.Slot(false));
            i.type = Image.Type.Sliced; i.pixelsPerUnitMultiplier = 2f;
            Word(i.transform, word, 0f, 0f, 116f, 27f, UiTheme.Ink);
            return i;
        }

        /// <summary>The middle screen: the clock, the air outside, the way home; the camera on the tail while you reverse.</summary>
        private void MiddleScreen()
        {
            RectTransform f = Face("Middle screen", Middle, Quaternion.Euler(16f, 9f, 0f), 0.34f, 0.195f);
            map = At(f, "Drive", 0f, 0f, 1020f, 585f).gameObject; Transform m = map.transform;
            clock = Word(m, "", -290f, 236f, 380f, 64f, UiTheme.Text, TextAlignmentOptions.MidlineLeft);
            air = Word(m, "", 290f, 236f, 380f, 64f, UiTheme.Text, TextAlignmentOptions.MidlineRight);
            Fill(m, "Line", 0f, 188f, 960f, 6f, UiTheme.Line);
            Fill(m, "Compass", -270f, -52f, 400f, 400f, UiTheme.WithAlpha(UiTheme.Text, 0.20f), Ring());
            arrow = At(m, "Way home", -270f, -52f, 10f, 10f);
            var head = At(arrow, "Arrow", 0f, 20f, 150f, 190f).gameObject.AddComponent<ArrowShape>(); head.color = UiTheme.Accent; head.raycastTarget = false;
            Word(m, "To base", 200f, 128f, 460f, 46f, UiTheme.Dim, TextAlignmentOptions.MidlineLeft);
            distance = Word(m, "", 200f, 48f, 460f, 104f, UiTheme.Text, TextAlignmentOptions.MidlineLeft);
            Word(m, "Heading", 85f, -76f, 230f, 42f, UiTheme.Dim, TextAlignmentOptions.MidlineLeft);
            bearing = Word(m, "", 85f, -138f, 230f, 54f, UiTheme.Text, TextAlignmentOptions.MidlineLeft);
            Word(m, "Driven", 395f, -76f, 230f, 42f, UiTheme.Dim, TextAlignmentOptions.MidlineLeft);
            trip = Word(m, "", 395f, -138f, 230f, 54f, UiTheme.Text, TextAlignmentOptions.MidlineLeft);

            var picture = new RenderTexture(512, 288, 16) { name = "Reversing camera" }; owned.Add(picture);
            rear = new GameObject("Reversing camera").AddComponent<Camera>();
            rear.transform.SetParent(transform, false); rear.transform.localPosition = new Vector3(0f, 1.05f, -3.25f); rear.transform.localRotation = Quaternion.Euler(14f, 180f, 0f);
            rear.fieldOfView = 72f; rear.nearClipPlane = 0.05f; rear.farClipPlane = 600f; rear.targetTexture = picture; rear.enabled = false; rear.depth = -20f;
            UniversalAdditionalCameraData data = rear.GetUniversalAdditionalCameraData(); data.renderShadows = false; data.renderPostProcessing = false;
            reversing = At(f, "Reversing", 0f, 0f, 1020f, 585f).gameObject;
            rearView = At(reversing.transform, "Picture", 0f, 0f, 1020f, 574f).gameObject.AddComponent<RawImage>(); rearView.texture = picture; rearView.raycastTarget = false;
            rearView.uvRect = new Rect(1f, 0f, -1f, 1f);     // as in a mirror
            for (int s = -1; s <= 1; s += 2)
                for (int k = 0; k < 3; k++)
                {
                    Color c = k == 0 ? UiTheme.Danger : k == 1 ? UiTheme.Warn : UiTheme.Safe; float y = -210f + k * 105f, x = 350f - k * 62f;
                    Fill(reversing.transform, "Guide", s * (x - 31f), y + 26f, 8f, 118f, c).rectTransform.localRotation = Quaternion.Euler(0f, 0f, s * 30.5f);
                    Fill(reversing.transform, "Guide", s * (x - 90f), y + 76f, 60f, 8f, c);
                }
            Word(reversing.transform, "Rear camera", 0f, 246f, 600f, 48f, UiTheme.Text);
            reversing.SetActive(false);
        }

        private static readonly string[] Points = { "N", "NE", "E", "SE", "S", "SW", "W", "NW" };

        private void Refresh()
        {
            float kmh = rover.SpeedKmh; int now = Mathf.RoundToInt(Mathf.Abs(kmh));
            if (kmh < -0.7f) reversed = Time.time;
            // The picture stays for a moment after stopping, as you line up; driving on ends it.
            bool back = reversed > 0f && Time.time - reversed < 2f && kmh < 0.5f, held = Input.GetKey(KeyCode.Space);
            if (now != lastSpeed) { lastSpeed = now; speed.text = now.ToString(); }
            arc.fillAmount = Mathf.Lerp(arc.fillAmount, Sweep * Mathf.Clamp01(Mathf.Abs(kmh) / rover.maxSpeedKmh), 1f - Mathf.Exp(-12f * Time.deltaTime));
            string g = back ? "R" : now > 0 ? "D" : "P";
            if (g != lastGear) { lastGear = g; gear.text = g; gear.color = g == "R" ? UiTheme.Accent : UiTheme.Text; }
            if (headlights == null) headlights = rover.GetComponentInChildren<Light>(true);
            Color off = UiTheme.WithAlpha(UiTheme.Text, 0.14f);
            lamps.color = headlights != null && headlights.enabled ? UiTheme.Safe : off;
            brake.color = held || g == "P" ? UiTheme.Danger : off;
            int pct = Mathf.RoundToInt(rover.BatteryPercent), km = Mathf.RoundToInt(rover.RangeLeftKm);
            if (pct != lastCharge)
            {
                lastCharge = pct; charge.text = pct + "%"; battery.rectTransform.sizeDelta = new Vector2(1.7f * pct, 26f);
                battery.color = pct < 20 ? UiTheme.Danger : pct < 40 ? UiTheme.Warn : UiTheme.Safe; charge.color = pct < 20 ? UiTheme.Danger : UiTheme.Text;
            }
            if (km != lastRange) { lastRange = km; range.text = km + " km left"; }

            if (reversing.activeSelf != back) { reversing.SetActive(back); map.SetActive(!back); rear.enabled = back; }
            if (back) return;
            var mission = MarsMissionController.Instance;
            if (mission != null && mission.Simulation != null)
            {
                int minute = (int)(mission.Environment.localHour * 60.0), c = (int)System.Math.Round(mission.Environment.temperatureC);
                if (minute != lastMinute) { lastMinute = minute; clock.text = (minute / 60 % 24).ToString("00") + ":" + (minute % 60).ToString("00"); }
                if (c != lastAir) { lastAir = c; air.text = c + " °C"; }
            }
            Vector3 ahead = hull.forward; int heading = Mathf.RoundToInt(Mathf.Atan2(ahead.x, ahead.z) * Mathf.Rad2Deg + 360f) % 360;
            if (heading != lastHeading) { lastHeading = heading; bearing.text = Points[Mathf.RoundToInt(heading / 45f) % 8] + " " + heading + "°"; }
            int tenths = Mathf.FloorToInt(rover.OdometerKm * 10f);
            if (tenths != lastTrip) { lastTrip = tenths; trip.text = (tenths * 0.1f).ToString("F1") + " km"; }
            if (home == null) return;
            Vector3 way = home.position - hull.position; way.y = 0f; ahead.y = 0f;
            int metres = Mathf.RoundToInt(way.magnitude);
            if (metres != lastMetres) { lastMetres = metres; distance.text = metres < 1000 ? metres + " m" : (metres * 0.001f).ToString("F1") + " km"; }
            arrow.localRotation = Quaternion.Euler(0f, 0f, -Vector3.SignedAngle(ahead, way, Vector3.up));
        }
    }

    /// <summary>The pointer on the compass: an arrowhead with a notch in its tail.</summary>
    [RequireComponent(typeof(CanvasRenderer))]
    public sealed class ArrowShape : MaskableGraphic
    {
        protected override void OnPopulateMesh(VertexHelper vh)
        {
            vh.Clear(); Rect r = rectTransform.rect; UIVertex v = UIVertex.simpleVert; v.color = color;
            foreach (Vector2 p in new[] { new Vector2(0f, r.yMax), new Vector2(r.xMax, r.yMin), new Vector2(0f, r.yMin + r.height * 0.26f), new Vector2(r.xMin, r.yMin) }) { v.position = p; vh.AddVert(v); }
            vh.AddTriangle(0, 1, 2); vh.AddTriangle(0, 2, 3);
        }
    }
}
