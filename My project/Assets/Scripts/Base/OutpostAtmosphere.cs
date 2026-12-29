using System.Collections.Generic;
using MarsSurvival.TimeAndWeather;
using MarsSurvival.World;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace MarsSurvival.Base
{
    /// <summary>
    /// What makes the rooms feel lived in: reflections for shiny things, daylight falling through the dome in
    /// the pattern of its frames, shafts under the grow lights, lamps that waver a little, a fan, a flag and
    /// blinking beacons. It also moves the exposure like an eye adjusting between dim rooms and the open.
    /// </summary>
    public sealed class OutpostAtmosphere : MonoBehaviour
    {
        [Tooltip("Stops brighter for a moment when stepping out into daylight. 0 turns the glare off.")]
        [Range(0f, 2f)] public float glare = 1.1f;

        private MarsOutpost outpost;
        private MarsDayNightCycle cycle;
        private readonly List<Object> owned = new List<Object>();
        private readonly List<Light> lamps = new List<Light>();
        private readonly List<float> lampLevels = new List<float>();
        private readonly List<bool> lampOutside = new List<bool>();
        private Material windows;   // the lit windows seen from outside: dark glass by day
        private readonly List<Transform> fans = new List<Transform>();
        private readonly List<Renderer> beacons = new List<Renderer>();
        private ReflectionProbe outdoors;
        private Light dome;
        private ColorAdjustments eye;
        private MaterialPropertyBlock look;
        private Mesh cloth;
        private Vector3[] clothRest, clothNow;
        private float adjusted, refresh, probesIn = 2f;   // adjusted: how bright a place the eye is used to, 0 indoors, 1 in full day

        /// <summary>Stops the exposure is off by while the eye adjusts.</summary>
        public float Exposure { get; private set; }

        public void Init(MarsOutpost home) { outpost = home; }

        private void Start()
        {
            cycle = FindObjectOfType<MarsDayNightCycle>();
            look = new MaterialPropertyBlock();
            System.Func<Light, bool> home = l => outpost.Sheltered(l.transform.position);
            foreach (Light l in outpost.GetComponentsInChildren<Light>(true))
                if (l.type == LightType.Point) { lamps.Add(l); lampLevels.Add(l.intensity); lampOutside.Add(!home(l)); }
            foreach (MeshRenderer r in outpost.GetComponentsInChildren<MeshRenderer>(true))
                foreach (Material m in r.sharedMaterials)
                    if (m != null && m.name == "Shell Window") { windows = m; break; }

            Room("Hub", new Vector3(0f, 3f, 0f), new Vector3(10.5f, 6f, 10.5f));
            Room("Garage", new Vector3(14.2f, 2.2f, 0f), new Vector3(13.5f, 4.4f, 11f), new Vector3(-0.6f, 1.2f, 3.6f));   // seen from beside the rover, not from inside its cabin
            Room("Greenhouse", new Vector3(0f, 1.4f, -12.5f), new Vector3(7f, 2.8f, 11f));
            Room("Storage", new Vector3(-11.7f, 1.4f, 0f), new Vector3(8.5f, 2.8f, 8f));
            Room("Airlock", new Vector3(0f, 1.4f, 15f), new Vector3(3.4f, 2.8f, 3.5f));
            Room("Airlock tunnel", new Vector3(0f, 1.5f, 9.2f), new Vector3(3f, 3f, 7.8f));
            Room("Storage tunnel", new Vector3(-6.4f, 1.5f, 0f), new Vector3(2f, 3f, 3f));
            Room("Garage tunnel", new Vector3(6.4f, 1.5f, 0f), new Vector3(2f, 3f, 3f));
            Room("Greenhouse tunnel", new Vector3(0f, 1.5f, -6.1f), new Vector3(3f, 3f, 1.6f));
            Anchor();
            outdoors = Probe("Outdoors", new Vector3(400f, 200f, 400f), 0);
            outdoors.boxProjection = false;
            outdoors.cullingMask = 1 << MarsTerrainInset.GroundLayer;
            outdoors.timeSlicingMode = ReflectionProbeTimeSlicingMode.IndividualFaces;

            // Where the weather does not reach (Surface.shader).
            var plan = new Vector4[8];
            int count = Mathf.Min(plan.Length - 2, outpost.Rooms.Count);
            for (int i = 0; i < count; i++) { FloorRect r = outpost.Rooms[i].rect; plan[i] = new Vector4(r.x0, r.z0, r.x1, r.z1); }
            plan[count++] = new Vector4(-1.2f, -8f, 1.2f, 14f);   // the tunnels, front to back and side to side
            plan[count++] = new Vector4(-8f, -1.2f, 8f, 1.2f);
            Shader.SetGlobalTexture("_MarsNoise", Noise());
            Shader.SetGlobalMatrix("_MarsToBase", outpost.transform.worldToLocalMatrix);
            Shader.SetGlobalVectorArray("_MarsRooms", plan);
            Shader.SetGlobalFloat("_MarsRoomCount", count);

            DomeLight();
            for (int side = -1; side <= 1; side += 2) Shaft(new Vector3(side * 2.3f, 2.55f, -12.3f), 0.5f, 1.9f, 7.6f, 1.75f, new Color(0.95f, 0.62f, 0.95f) * 0.12f);
            Fan(new Vector3(0f, 2.62f, -12.3f));
            Flag(new Vector3(3.2f, 0f, 20.5f));
            Beacon(new Vector3(0f, 8.6f, 0f), 0.09f);

            var volume = gameObject.AddComponent<Volume>();
            volume.priority = 50f;
            volume.profile = ScriptableObject.CreateInstance<VolumeProfile>();
            owned.Add(volume.profile);
            eye = volume.profile.Add<ColorAdjustments>();
            adjusted = -1f;
        }

        private void LateUpdate()
        {
            float day = cycle != null ? cycle.SkyLight : 1f;
            if (dome != null) { dome.intensity = 130f * day; dome.color = Color.Lerp(new Color(0.55f, 0.7f, 1f), new Color(1f, 0.84f, 0.7f), cycle != null ? cycle.Daylight : 1f); }

            if (windows != null) windows.SetColor("_EmissionColor", new Color(1f, 0.46f, 0.14f) * (Mathf.Lerp(0.85f, 0.03f, day) * Mains));

            // Mains power: a barely visible waver, each lamp its own.
            for (int i = 0; i < lamps.Count; i++)
                if (lamps[i] != null) lamps[i].intensity = lampLevels[i] * (lampOutside[i] ? Mathf.Lerp(1f, 0.25f, day) : 1f) * Mains * (0.97f + 0.06f * Mathf.PerlinNoise(Time.time * 3.1f, i * 7.7f));
            foreach (Transform fan in fans) fan.Rotate(0f, 260f * Mains * Time.deltaTime, 0f, Space.Self);
            float blink = Mathf.Repeat(Time.time, 2.4f) < 0.16f ? 3.5f : 0.15f;
            look.SetColor("_EmissionColor", new Color(1f, 0.12f, 0.08f) * blink);
            foreach (Renderer b in beacons) b.SetPropertyBlock(look);
            Wave();
            Reflections();
            Unseen();
            Adjust(day);
        }

        /// <summary>1 with the power steady. A solar flare makes it stutter.</summary>
        public static float Mains { get; set; } = 1f;

        // ------------------------------------------------------------------ the eye

        private void Adjust(float day)
        {
            Transform viewer = MarsOutpost.Viewer;
            if (viewer == null || eye == null) return;
            float here = outpost.Sheltered(viewer.position) ? 0f : day;
            if (adjusted < 0f) adjusted = here;
            adjusted = Mathf.Lerp(adjusted, here, 1f - Mathf.Exp(-Time.deltaTime * (here > adjusted ? 1.5f : 1f)));
            float off = here - adjusted;   // more than it is used to: glare; less: dim
            Exposure = off > 0f ? off * glare : off * 0.7f;
            eye.postExposure.overrideState = Mathf.Abs(Exposure) > 0.01f;   // leave the look alone the rest of the time
            eye.postExposure.value = Exposure;
        }

        // ------------------------------------------------------------------ reflections

        private void Room(string title, Vector3 centre, Vector3 size, Vector3 from = default)
        {
            ReflectionProbe probe = Probe(title, size, 2);
            probe.transform.localPosition = centre + from;
            probe.center = -from;
            rooms.Add(probe);
        }
        private readonly List<ReflectionProbe> rooms = new List<ReflectionProbe>();

        /// <summary>Ties each part of the building and each door to the reflections of the room it stands in. Left alone, a part
        /// picks by its world bounds, which stick out of the room as the base stands at an angle, and mirrors the sky.</summary>
        private void Anchor()
        {
            foreach (MeshRenderer r in outpost.GetComponentsInChildren<MeshRenderer>(true))
            {
                Transform part = r.transform;
                while (part != null && part != outpost.transform && part.name != "DoorLeaf" && !part.name.EndsWith(" module")) part = part.parent;
                if (part == null || part == outpost.transform) continue;
                Vector3 at = outpost.transform.InverseTransformPoint(r.bounds.center);
                float best = float.MaxValue;
                foreach (ReflectionProbe room in rooms)
                {
                    float away = new Bounds(room.transform.localPosition + room.center, room.size).SqrDistance(at);
                    if (away >= best) continue;
                    best = away;
                    r.probeAnchor = room.transform;
                }
            }
        }

        private ReflectionProbe Probe(string title, Vector3 size, int importance)
        {
            var probe = new GameObject(title + " reflections").AddComponent<ReflectionProbe>();
            probe.transform.SetParent(outpost.transform, false);
            probe.mode = ReflectionProbeMode.Realtime;
            probe.refreshMode = ReflectionProbeRefreshMode.ViaScripting;
            probe.timeSlicingMode = ReflectionProbeTimeSlicingMode.AllFacesAtOnce;
            probe.resolution = 128;
            probe.size = size;
            probe.boxProjection = true;
            probe.importance = importance;
            probe.nearClipPlane = 0.2f;
            probe.farClipPlane = importance > 0 ? 25f : 600f;
            probe.shadowDistance = 0f;
            return probe;
        }

        private void Reflections()
        {
            Transform viewer = MarsOutpost.Viewer;
            if (viewer != null) outdoors.transform.position = viewer.position + Vector3.up * 2f;
            if ((refresh -= Time.deltaTime) <= 0f) { refresh = 12f; outdoors.RenderProbe(); }   // the sky changes slowly
            // The rooms hardly change: one picture each, spread over a few frames once everything is in place.
            if (rooms.Count > 0 && (probesIn -= Time.deltaTime) <= 0f)
            {
                rooms[rooms.Count - 1].RenderProbe();
                rooms.RemoveAt(rooms.Count - 1);
                probesIn = 0.2f;
            }
        }

        // ------------------------------------------------------------------ rooms out of sight

        /// <summary>A room off the hub: the module its furniture belongs to, and the middle of the tunnel to it.</summary>
        private sealed class Wing
        {
            public string piece;
            public Vector3 way;
            public bool reached;
            public readonly List<Renderer> things = new List<Renderer>();
            public readonly List<MarsOutpostDoor> doors = new List<MarsOutpostDoor>();
        }

        private readonly Wing[] wings =
        {
            new Wing { piece = "Storage", way = new Vector3(-6.4f, 0f, 0f) }, new Wing { piece = "Utilities", way = new Vector3(6.4f, 0f, 0f) },
            new Wing { piece = "Greenhouse", way = new Vector3(0f, 0f, -6.1f) }, new Wing { piece = "Tunnel3", way = new Vector3(0f, 0f, 5.6f) },
        };
        private readonly List<Renderer> hubThings = new List<Renderer>();
        private float unseenIn = 3f;

        /// <summary>Does not draw the furniture of a room while the doors on the way to it are shut and you are not near them.
        /// The walls stay, so the door windows never show a hole. From outside everything is drawn.</summary>
        private void Unseen()
        {
            if (rooms.Count > 0) return;   // the reflections still want every room
            if (unseenIn > 0f)
            {
                if ((unseenIn -= Time.deltaTime) <= 0f) Sort();
                return;
            }
            Camera main = Camera.main;
            Transform viewer = main != null ? main.transform : MarsOutpost.Viewer;
            if (viewer == null) return;
            Vector3 at = outpost.transform.InverseTransformPoint(viewer.position);
            at.y = 0f;
            bool outside = !outpost.Sheltered(viewer.position);
            Wing here = null;
            foreach (Wing w in wings)
            {
                w.reached = (at - w.way).sqrMagnitude < 25f;
                foreach (MarsOutpostDoor d in w.doors) w.reached |= d != null && d.Open01 > 0f;
                if (Vector3.Dot(at, w.way.normalized) > w.way.magnitude + 0.5f) here = w;
            }
            bool hub = outside || here == null || here.reached;
            Draw(hubThings, hub);
            foreach (Wing w in wings) Draw(w.things, outside || w == here || (hub && w.reached));
        }

        private static void Draw(List<Renderer> things, bool on)
        {
            foreach (Renderer r in things) if (r != null && r.forceRenderingOff == on) r.forceRenderingOff = !on;
        }

        private void Sort()
        {
            foreach (MeshRenderer r in outpost.GetComponentsInChildren<MeshRenderer>(true))
            {
                string[] words = r.name.Split(' ');
                if (words.Length < 3 || (words[2] != "solid" && words[2] != "trim"))
                {
                    // Not part of the building's models: the shop, pump and desk, or the beds, plants and tool shed.
                    Transform part = r.transform;
                    while (part != outpost.transform && part.name != "DoorLeaf" && !part.name.EndsWith(" module")) part = part.parent;
                    Vector3 at = outpost.transform.InverseTransformPoint(r.bounds.center);
                    if (part != outpost.transform || at.y < 0f || at.y > 3f) continue;
                    if (at.x < -7.6f && at.x > -16f && Mathf.Abs(at.z) < 4f) wings[0].things.Add(r);
                    else if (at.z < -7f && at.z > -18f && Mathf.Abs(at.x) < 3.5f) wings[2].things.Add(r);
                    continue;
                }
                if (words[0] == "Hub") hubThings.Add(r);
                foreach (Wing w in wings) if (words[0] == w.piece) w.things.Add(r);
            }
            foreach (MarsOutpostDoor d in outpost.GetComponentsInChildren<MarsOutpostDoor>(true))
                foreach (Wing w in wings)
                {
                    Vector3 off = outpost.transform.InverseTransformPoint(d.transform.position) - w.way;
                    off.y = 0f;
                    if (off.sqrMagnitude < 4f) w.doors.Add(d);
                }
        }

        // ------------------------------------------------------------------ light

        private static Texture3D noise;

        /// <summary>A repeating block of random values for the surface patterns, made once.</summary>
        private static Texture3D Noise()
        {
            if (noise != null) return noise;
            const int side = 32;
            var random = new System.Random(5);
            var values = new byte[side * side * side * 4];
            random.NextBytes(values);
            noise = new Texture3D(side, side, side, TextureFormat.RGBA32, false)
                { name = "Surface Noise", wrapMode = TextureWrapMode.Repeat, filterMode = FilterMode.Trilinear, hideFlags = HideFlags.DontSave };
            noise.SetPixelData(values, 0);
            noise.Apply(false, true);
            return noise;
        }

        /// <summary>Daylight through the dome: a lamp above it whose light is cut into the pattern of the window frames.</summary>
        private void DomeLight()
        {
            const int size = 128;
            var frames = new Texture2D(size, size, TextureFormat.RGBA32, true, true) { name = "Dome frames", wrapMode = TextureWrapMode.Clamp };
            var pixels = new Color32[size * size];
            for (int y = 0; y < size; y++)
                for (int x = 0; x < size; x++)
                {
                    Vector2 p = new Vector2(x - 63.5f, y - 63.5f) / 62f;
                    float r = p.magnitude, a = Mathf.Repeat(Mathf.Atan2(p.y, p.x) / (Mathf.PI * 2f) * 12f, 1f);
                    float rib = Mathf.Min(a, 1f - a) * r * 6f / 12f;   // how far from the nearest rib
                    float lit = Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(0.02f, 0.05f, rib)) * Mathf.InverseLerp(0.98f, 0.92f, r)
                        * Mathf.InverseLerp(0.02f, 0.05f, Mathf.Abs(r - 0.62f)) * Mathf.InverseLerp(0.24f, 0.30f, r);
                    byte b = (byte)(255f * lit);
                    pixels[y * size + x] = new Color32(b, b, b, b);
                }
            frames.SetPixels32(pixels);
            frames.Apply(true, true);
            owned.Add(frames);
            dome = new GameObject("Dome daylight").AddComponent<Light>();
            dome.transform.SetParent(outpost.transform, false);
            dome.transform.localPosition = new Vector3(0f, 6.2f, 0f);
            dome.transform.localRotation = Quaternion.Euler(90f, 0f, 0f);
            dome.type = LightType.Spot;
            dome.spotAngle = 82f;
            dome.innerSpotAngle = 78f;
            dome.range = 9f;
            dome.cookie = frames;
            dome.shadows = LightShadows.None;
            dome.renderMode = LightRenderMode.ForcePixel;   // the hub touches more lamps than one mesh can take: keep this one
            dome.cullingMask = ~(1 << MarsTerrainInset.GroundLayer);
        }

        /// <summary>A shaft under a strip lamp: long along z, wider at the foot than at the lamp.</summary>
        private void Shaft(Vector3 top, float width, float foot, float length, float drop, Color color)
        {
            var points = new List<Vector3>(); var normals = new List<Vector3>(); var uvs = new List<Vector2>(); var faces = new List<int>();
            const int sheets = 3;   // crossed sheets, so it has a body from every side
            for (int i = 0; i < sheets; i++)
            {
                float t = i / (sheets - 1f) * 2f - 1f;
                int v = points.Count;
                points.Add(new Vector3(t * width * 0.5f, 0f, -length * 0.5f)); points.Add(new Vector3(t * width * 0.5f, 0f, length * 0.5f));
                points.Add(new Vector3(t * foot * 0.5f, -drop, -length * 0.5f)); points.Add(new Vector3(t * foot * 0.5f, -drop, length * 0.5f));
                Vector3 n = Vector3.Cross(points[v + 1] - points[v], points[v + 2] - points[v]).normalized;
                for (int k = 0; k < 4; k++) { normals.Add(n); uvs.Add(new Vector2(k % 2, k < 2 ? 1f : 0f)); }
                faces.AddRange(new[] { v, v + 1, v + 2, v + 1, v + 3, v + 2 });
            }
            var mesh = new Mesh { name = "Light shaft" };
            mesh.SetVertices(points); mesh.SetNormals(normals); mesh.SetUVs(0, uvs); mesh.SetTriangles(faces, 0);
            var material = new Material(Shader.Find("Mars/LightShaft")) { name = "Light shaft" };
            material.SetColor("_Color", color);
            owned.Add(mesh); owned.Add(material);
            Place("Light shaft", mesh, material, top, false);
        }

        // ------------------------------------------------------------------ moving things

        private MeshRenderer Place(string title, Mesh mesh, Material material, Vector3 at, bool shadows, Transform parent = null)
        {
            var go = new GameObject(title);
            go.transform.SetParent(parent != null ? parent : outpost.transform, false);
            go.transform.localPosition = at;
            go.AddComponent<MeshFilter>().sharedMesh = mesh;
            var view = go.AddComponent<MeshRenderer>();
            view.sharedMaterial = material;
            view.shadowCastingMode = shadows ? ShadowCastingMode.On : ShadowCastingMode.Off;
            return view;
        }

        private Material Paint(string title, Color color)
        {
            Material m = MarsPalette.CreateMatteMaterial(title, color);
            owned.Add(m);
            return m;
        }

        private static Mesh Solid(PrimitiveType type)
        {
            GameObject go = GameObject.CreatePrimitive(type);
            Mesh mesh = go.GetComponent<MeshFilter>().sharedMesh;
            go.SetActive(false);
            Destroy(go);
            return mesh;
        }

        private void Fan(Vector3 at)
        {
            Material dark = Paint("Fan", new Color(0.2f, 0.21f, 0.24f));
            Mesh box = Solid(PrimitiveType.Cube);
            Transform hub = new GameObject("Circulation fan").transform;
            hub.SetParent(outpost.transform, false);
            hub.localPosition = at;
            for (int i = 0; i < 4; i++)
            {
                Transform arm = new GameObject("Blade").transform;
                arm.SetParent(hub, false);
                arm.localRotation = Quaternion.Euler(0f, i * 90f, 0f);
                Transform blade = Place("Blade", box, dark, new Vector3(0f, 0f, 0.27f), false, arm).transform;
                blade.localScale = new Vector3(0.12f, 0.012f, 0.42f);
                blade.localRotation = Quaternion.Euler(0f, 0f, 18f);
            }
            fans.Add(hub);
        }

        private void Beacon(Vector3 at, float size)
        {
            Renderer lamp = Place("Mast beacon", Solid(PrimitiveType.Sphere), Paint("Beacon", new Color(0.3f, 0.05f, 0.05f)), at, false);
            lamp.transform.localScale = Vector3.one * size * 2f;
            beacons.Add(lamp);
        }

        private const int ClothX = 12, ClothY = 7;

        private void Flag(Vector3 foot)
        {
            Transform pole = Place("Flag pole", Solid(PrimitiveType.Cylinder), Paint("Flag pole", new Color(0.75f, 0.75f, 0.78f)), foot + Vector3.up * 1.6f, true).transform;
            pole.localScale = new Vector3(0.05f, 1.6f, 0.05f);
            clothRest = new Vector3[(ClothX + 1) * (ClothY + 1)];
            var faces = new List<int>();
            for (int y = 0, v = 0; y <= ClothY; y++)
                for (int x = 0; x <= ClothX; x++, v++)
                {
                    clothRest[v] = new Vector3(0f, y / (float)ClothY * 0.65f, x / (float)ClothX);
                    if (x < ClothX && y < ClothY) faces.AddRange(new[] { v, v + ClothX + 1, v + 1, v + 1, v + ClothX + 1, v + ClothX + 2 });
                }
            clothNow = (Vector3[])clothRest.Clone();
            cloth = new Mesh { name = "Flag", vertices = clothRest };
            cloth.MarkDynamic();
            cloth.SetTriangles(faces, 0);
            cloth.bounds = new Bounds(Vector3.zero, Vector3.one * 3f);
            Material red = Paint("Flag", MarsPalette.WarmOrange);
            red.SetFloat("_Cull", 0f);
            owned.Add(cloth);
            Renderer view = Place("Flag", cloth, red, foot + Vector3.up * 2.5f, true);
            view.transform.rotation = Quaternion.LookRotation(MarsAir.Wind);   // it streams downwind
        }

        private void Wave()
        {
            if (cloth == null || MarsOutpost.Viewer == null || (MarsOutpost.Viewer.position - outpost.transform.position).sqrMagnitude > 120f * 120f) return;
            if (air == null) air = FindObjectOfType<MarsAir>();
            float wind = air != null ? Mathf.Clamp01(air.Speed / 16f) : 0.4f, t = Time.time;
            for (int i = 0; i < clothRest.Length; i++)
            {
                Vector3 p = clothRest[i];
                float far = p.z, wave = Mathf.Sin(p.z * 7f - t * (4f + 7f * wind) + p.y * 1.5f) * 0.10f + Mathf.Sin(p.z * 3f - t * 3.1f) * 0.08f;
                p.x = wave * far;
                p.y -= far * far * Mathf.Lerp(0.4f, 0.05f, wind);   // it sags when the wind drops
                clothNow[i] = p;
            }
            cloth.vertices = clothNow;
            cloth.RecalculateNormals();
        }
        private MarsAir air;

        private void OnDestroy()
        {
            Mains = 1f;
            Shader.SetGlobalFloat("_MarsRoomCount", 0f);
            foreach (Object o in owned) if (o != null) Destroy(o);
        }
    }
}
