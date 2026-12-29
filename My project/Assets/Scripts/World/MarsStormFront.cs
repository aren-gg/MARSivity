using MarsSurvival.Base;
using MarsSurvival.Gameplay;
using MarsSurvival.Interaction;
using MarsSurvival.Simulation;
using MarsSurvival.TimeAndWeather;
using MarsSurvival.Tools;
using UnityEngine;

namespace MarsSurvival.World
{
    /// <summary>
    /// The big weather moments. Before a dust storm its front stands on the horizon upwind and comes closer until
    /// it rolls over you, timed from the mission's own forecast. During a solar flare the sky glows (Atmosphere.shader)
    /// and the base's power stutters.
    /// </summary>
    [DefaultExecutionOrder(215)]   // after the clock, the weather and the wind
    public sealed class MarsStormFront : MonoBehaviour
    {
        public MarsDayNightCycle cycle;
        [Tooltip("Real seconds before the dust arrives that the front comes into view.")]
        [Min(10f)] public float notice = 120f;
        [Tooltip("How fast it comes, metres a second.")]
        [Min(1f)] public float speed = 27f;

        // The dust thickens over the first 0.15 sol of a storm: the front passes when it is about a third of the way.
        private const double PassesAt = 0.05;

        private double arrives = double.NaN;   // mission seconds
        private MeshRenderer wall;
        private Material material;
        private Mesh mesh;
        private MaterialPropertyBlock look;
        private MarsTerrain terrain;
        private bool passed;
        private float dip = 1f, nextDip;

        /// <summary>Metres to the front; negative once it has passed. Infinity when none is coming.</summary>
        public float Distance { get; private set; } = float.PositiveInfinity;
        /// <summary>Solar storm strength where it shows: the sky, the display, the lamps.</summary>
        public static float Flare { get; private set; }

        /// <summary>Sends a front in from this far off, whatever the forecast says (for checks).</summary>
        public void Send(float metres) { arrives = Now + metres / speed * MissionSettings.TimeScale; passed = false; }

        private static double Now { get { var m = MarsMissionController.Instance; return m != null && m.Simulation != null ? m.Simulation.State.elapsedSeconds : 0; } }

        private void Start()
        {
            const int across = 60, high = 14;
            const float length = 28000f, height = 1400f;
            var points = new Vector3[(across + 1) * (high + 1)]; var uv = new Vector2[points.Length]; var faces = new int[across * high * 6];
            for (int y = 0, v = 0, f = 0; y <= high; y++)
                for (int x = 0; x <= across; x++, v++)
                {
                    float a = (x / (float)across - 0.5f) * length, h = y / (float)high * height - 500f;
                    points[v] = new Vector3(a, h, -Mathf.Max(0f, h) * 0.35f);   // leaning back at the top
                    uv[v] = new Vector2(a, h);
                    if (x == across || y == high) continue;
                    faces[f++] = v; faces[f++] = v + across + 1; faces[f++] = v + 1;
                    faces[f++] = v + 1; faces[f++] = v + across + 1; faces[f++] = v + across + 2;
                }
            mesh = new Mesh { name = "Storm front", vertices = points, uv = uv, triangles = faces, bounds = new Bounds(Vector3.zero, Vector3.one * 1e6f) };
            material = new Material(Shader.Find("Mars/StormWall")) { name = "Storm front" };
            var go = new GameObject("Storm front");
            go.transform.rotation = Quaternion.LookRotation(MarsAir.Wind);
            go.AddComponent<MeshFilter>().sharedMesh = mesh;
            wall = go.AddComponent<MeshRenderer>();
            wall.sharedMaterial = material;
            wall.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            wall.enabled = false;
            look = new MaterialPropertyBlock();
            terrain = FindObjectOfType<MarsTerrain>();
        }

        private void LateUpdate()
        {
            MarsMissionController mission = MarsMissionController.Instance;
            bool running = mission != null && mission.Simulation != null && terrain != null && terrain.viewer != null;
            if (running) Front(mission);
            else if (wall != null) wall.enabled = false;
            Sun(mission);
        }

        private void Front(MarsMissionController mission)
        {
            double inSols = mission.Environment.nextDustSols, now = Now;
            if (double.IsNaN(arrives) && inSols > 0 && inSols * MissionSettings.SolSeconds / MissionSettings.TimeScale < notice)
            { arrives = now + (inSols + PassesAt) * MissionSettings.SolSeconds; passed = false; }
            Distance = double.IsNaN(arrives) ? float.PositiveInfinity : (float)((arrives - now) / MissionSettings.TimeScale) * speed;
            if (Distance < -400f || Distance > 20000f) { arrives = double.NaN; Distance = float.PositiveInfinity; }
            wall.enabled = !float.IsInfinity(Distance);
            if (!wall.enabled) return;

            Vector3 eye = terrain.viewer.position, at = eye - MarsAir.Wind * Distance;
            at.y = terrain.GetGroundY(eye);
            wall.transform.position = at;
            float full = (notice + (float)(PassesAt * MissionSettings.SolSeconds / MissionSettings.TimeScale)) * speed;
            look.SetVector("_Front", new Vector4(Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(full, full * 0.8f, Distance)), 0f, 0f, 0f));
            wall.SetPropertyBlock(look);

            if (!passed && Distance < 30f)
            {
                passed = true;
                MarsCameraFeel.Shake(0.45f);
                MarsSoundscape.At("vent", eye - MarsAir.Wind * 6f, 0.9f);
            }
        }

        private void Sun(MarsMissionController mission)
        {
            Flare = cycle != null && cycle.weather != null ? cycle.weather.SolarAmount : 0f;
            Shader.SetGlobalFloat("_MarsAurora", Flare);
            // Every few seconds the power drops for a moment, sometimes twice.
            if (Flare < 0.05f) { OutpostAtmosphere.Mains = 1f; dip = 1f; return; }
            if (Time.time > nextDip)
            {
                dip = dip < 1f ? 1f : Random.Range(0.25f, 0.7f);
                nextDip = Time.time + (dip < 1f ? Random.Range(0.05f, 0.16f) : Random.value < 0.4f ? 0.08f : Random.Range(1.5f, 6f) / Mathf.Max(0.3f, Flare));
            }
            bool gentle = mission != null && mission.ReducedMotion;
            OutpostAtmosphere.Mains = Mathf.MoveTowards(OutpostAtmosphere.Mains, gentle ? 1f : Mathf.Lerp(1f, dip, Mathf.Clamp01(Flare * 1.5f)), Time.deltaTime * 9f);
        }

        private void OnDestroy()
        {
            Shader.SetGlobalFloat("_MarsAurora", 0f);
            Flare = 0f;
            OutpostAtmosphere.Mains = 1f;
            if (wall != null) Destroy(wall.gameObject);
            if (mesh != null) Destroy(mesh);
            if (material != null) Destroy(material);
        }
    }
}
