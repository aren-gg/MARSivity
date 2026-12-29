using MarsSurvival.TimeAndWeather;
using MarsWeather;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace MarsSurvival.World
{
    /// <summary>
    /// The wind and what it carries: sand sliding over the ground (MarsGround.hlsl), ice clouds at dawn and dusk
    /// (Atmosphere.shader), soft cloud shadows crossing the land, and dust devils on warm days.
    /// Runs after <see cref="MarsDayNightCycle"/> has placed the Sun.
    /// </summary>
    [DefaultExecutionOrder(210)]
    public sealed class MarsAir : MonoBehaviour
    {
        /// <summary>The way the wind blows, level. The bright streaks on the ground run the same way.</summary>
        public static readonly Vector3 Wind = new Vector3(0.94f, 0f, 0.34f).normalized;

        public MarsDayNightCycle cycle;
        [Tooltip("Cloud shadows: how much of the sunlight the thickest patch takes.")]
        [Range(0f, 1f)] public float shadow = 0.4f;
        [Tooltip("Metres across one repeat of the cloud shadows.")]
        [Min(100f)] public float shadowSize = 1500f;
        [Tooltip("Average seconds between dust devils on a warm clear day.")]
        [Min(1f)] public float devilEvery = 70f;

        /// <summary>Wind speed near the ground, m/s.</summary>
        public float Speed { get; private set; }
        /// <summary>The air in the scene, if there is any.</summary>
        public static MarsAir Instance { get; private set; }
        /// <summary>How thick the storm is right now, 0 to 1.</summary>
        public float Storm { get; private set; }
        /// <summary>Dust the last storm left lying on things, 0 to 1.</summary>
        public float Settled { get; private set; }
        public int Devils { get { return devils == null ? 0 : devils.childCount; } }

        private float blown;
        private Texture2D shadowMap;
        private UniversalAdditionalLightData sunData;
        private Transform devils;
        private Mesh column;
        private Material columnMaterial;

        private void Start()
        {
            devils = new GameObject("Dust devils").transform;
            column = MarsDustDevil.Column();
            columnMaterial = new Material(Shader.Find("Mars/DustDevil")) { name = "Dust devil" };
            if (cycle == null || cycle.sun == null) return;
            shadowMap = Shadows(shadow);
            sunData = cycle.sun.GetUniversalAdditionalLightData();
            cycle.sun.cookie = shadowMap;
            sunData.lightCookieSize = new Vector2(shadowSize, shadowSize);
            Flare();
        }

        private void LateUpdate()
        {
            if (cycle == null) return;
            WeatherController weather = cycle.weather;
            Instance = this;
            float storm = Storm = weather != null ? weather.DustAmount : 0f, elevation = (float)cycle.Now.sunElevation;
            float gust = 0.5f + 0.5f * Mathf.PerlinNoise(Time.time * 0.13f, 4.2f);
            Speed = Mathf.Lerp(5f, 19f, storm) * (0.6f + 0.8f * gust);
            blown += Speed * Time.deltaTime;

            // Water ice clouds form in the cold air near sunrise and sunset, and thin out by day.
            float ice = Mathf.Lerp(0.16f, 1f, 1f - Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(6f, 32f, Mathf.Abs(elevation)))) * cycle.SkyLight * (1f - storm);
            float sand = Mathf.Lerp(0.45f * Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(0.55f, 0.85f, gust)), 1f, storm);
            Shader.SetGlobalVector("_MarsAir", new Vector4(ice, sand, blown, Time.time * 0.004f));
            if (sunData != null) sunData.lightCookieOffset = new Vector2(Mathf.Repeat(Time.time * 7f, shadowSize), Mathf.Repeat(Time.time * 2.5f, shadowSize));

            // A storm leaves dust lying on everything. It blows off again over the next few minutes.
            Settled = storm > 0.3f ? Mathf.MoveTowards(Settled, 1f, storm * Time.deltaTime / 25f) : Mathf.MoveTowards(Settled, 0f, Time.deltaTime / 420f);
            Shader.SetGlobalFloat("_MarsSettled", Settled);

            // Stray light in the visor, only while the Sun itself is in sight.
            if (flare != null) flare.intensity = 1.1f * cycle.Daylight * (1f - storm);

            bool warm = elevation > 22f && storm < 0.05f && (weather == null || weather.ColdAmount < 0.1f);
            if (warm && Devils < 3 && Random.value < Time.deltaTime / devilEvery) Raise(Random.Range(180f, 1100f), Random.Range(0f, 360f));
        }

        private LensFlareComponentSRP flare;
        private LensFlareDataSRP flareData;

        /// <summary>A faint row of ghosts across the view when looking toward the Sun. Whatever hides the Sun hides them.</summary>
        private void Flare()
        {
            LensFlareDataElementSRP Ghost(float along, float size, Color tint, float strength, int sides)
            {
                return new LensFlareDataElementSRP
                {
                    flareType = sides > 0 ? SRPLensFlareType.Polygon : SRPLensFlareType.Circle, sideCount = Mathf.Max(3, sides), position = along, uniformScale = size, tint = tint,
                    localIntensity = strength, blendMode = SRPLensFlareBlendMode.Additive, fallOff = 0.85f, edgeOffset = 0.2f, modulateByLightColor = false,
                };
            }
            flareData = ScriptableObject.CreateInstance<LensFlareDataSRP>();
            flareData.elements = new[]
            {
                Ghost(0.7f, 0.5f, new Color(0.55f, 0.75f, 1f), 0.10f, 6),
                Ghost(1.25f, 1.1f, new Color(1f, 0.7f, 0.45f), 0.06f, 6),
                Ghost(1.7f, 0.35f, new Color(0.6f, 0.9f, 1f), 0.12f, 6),
                Ghost(2.1f, 2.0f, new Color(0.8f, 0.7f, 1f), 0.04f, 6),
            };
            flare = cycle.sun.gameObject.AddComponent<LensFlareComponentSRP>();
            flare.lensFlareData = flareData;
            flare.useOcclusion = true;
            flare.occlusionRadius = 0.05f;
            flare.sampleCount = 24;
            flare.allowOffScreen = false;
        }

        /// <summary>Starts a dust devil this far from the viewer. Null when there is no ground to stand it on.</summary>
        public MarsDustDevil Raise(float metres, float heading)
        {
            MarsTerrain terrain = cycle.terrain;
            if (terrain == null || !terrain.IsReady || terrain.viewer == null) return null;
            var devil = new GameObject("Dust devil").AddComponent<MarsDustDevil>();
            devil.transform.SetParent(devils, false);
            devil.transform.position = terrain.viewer.position + Quaternion.Euler(0f, heading, 0f) * Vector3.forward * metres;
            devil.Begin(terrain, column, columnMaterial);
            return devil;
        }

        /// <summary>Soft patches of shade that repeat without a seam: white is full sun.</summary>
        private static Texture2D Shadows(float depth)
        {
            const int size = 256;
            var map = new Texture2D(size, size, TextureFormat.RGBA32, true, true) { name = "Cloud shadows", wrapMode = TextureWrapMode.Repeat };
            var pixels = new Color32[size * size];
            var noise = new float[size * size];
            float low = float.MaxValue, high = float.MinValue;
            for (int y = 0; y < size; y++)
                for (int x = 0; x < size; x++)
                {
                    float n = 0f, weight = 0.5f;
                    for (int cells = 4; cells <= 32; cells *= 2, weight *= 0.5f) n += weight * Tiled(x / (float)size, y / (float)size, cells);
                    noise[y * size + x] = n;
                    low = Mathf.Min(low, n); high = Mathf.Max(high, n);
                }
            for (int i = 0; i < noise.Length; i++)
            {
                byte sun = (byte)(255f * (1f - depth * Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(0.44f, 0.68f, Mathf.InverseLerp(low, high, noise[i])))));
                pixels[i] = new Color32(sun, sun, sun, sun);
            }
            map.SetPixels32(pixels);
            map.Apply(true, true);
            return map;
        }

        private static float Tiled(float u, float v, int cells)
        {
            float x = u * cells, y = v * cells, a = Mathf.SmoothStep(0f, 1f, u), b = Mathf.SmoothStep(0f, 1f, v), o = cells * 7.3f;
            return Mathf.Lerp(Mathf.Lerp(Mathf.PerlinNoise(x + o, y + o), Mathf.PerlinNoise(x - cells + o, y + o), a),
                Mathf.Lerp(Mathf.PerlinNoise(x + o, y - cells + o), Mathf.PerlinNoise(x - cells + o, y - cells + o), a), b);
        }

        private void OnDestroy()
        {
            Shader.SetGlobalVector("_MarsAir", Vector4.zero);
            Shader.SetGlobalFloat("_MarsSettled", 0f);
            if (cycle != null && cycle.sun != null && cycle.sun.cookie == shadowMap) cycle.sun.cookie = null;
            if (devils != null) Destroy(devils.gameObject);
            if (flare != null) Destroy(flare);
            if (flareData != null) Destroy(flareData);
            if (shadowMap != null) Destroy(shadowMap);
            if (column != null) Destroy(column);
            if (columnMaterial != null) Destroy(columnMaterial);
        }
    }
}
