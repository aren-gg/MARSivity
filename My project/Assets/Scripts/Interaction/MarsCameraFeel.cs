using MarsSurvival.Base;
using MarsSurvival.TimeAndWeather;
using MarsTrainer.UI;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace MarsSurvival.Interaction
{
    /// <summary>
    /// Small movements and marks that tie the camera to the body: a shake on knocks, landings and storm gusts, a
    /// lean when the rover corners, the inside of the helmet in first person, and optional motion blur. Runs after
    /// everything that places the camera, and takes its own offset off again before they next look at it.
    /// "Camera Effects" in the pause menu turns the shake, the lean and the helmet view off.
    /// </summary>
    [DefaultExecutionOrder(4000)]
    public sealed class MarsCameraFeel : MonoBehaviour
    {
        private static MarsCameraFeel instance;

        private MarsAstronautPlayer player;
        private MarsDayNightCycle cycle;
        private MarsOutpost outpost;
        private Transform view;
        private float knock, lean, breath, sunlit;
        private Quaternion placed, shaken;
        private bool offset;
        private MeshRenderer visor;
        private Material visorMaterial;
        private Mesh sheet;
        private MotionBlur blur;
        private VolumeProfile profile;

        /// <summary>Wanted lean in degrees, set each frame by whoever is driving; it eases in and out.</summary>
        public static float Lean { get; set; }
        /// <summary>How hard the astronaut is breathing: breaths per second.</summary>
        public static float BreathRate { get; set; } = 0.27f;
        /// <summary>0 to 1 through one breath; under 0.45 is breathing in.</summary>
        public static float BreathPhase { get; private set; }
        public static bool VisorShown { get { return instance != null && instance.visor != null && instance.visor.enabled; } }

        /// <summary>A knock, 0 to 1. Several add up.</summary>
        public static void Shake(float strength) { if (instance != null) instance.knock = Mathf.Min(1f, instance.knock + strength); }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        private static void Install()
        {
            if (FindObjectOfType<MarsSurvival.World.MarsTerrain>() != null) new GameObject("Camera feel").AddComponent<MarsCameraFeel>();
        }

        private void Awake() { instance = this; }

        private void Start()
        {
            visorMaterial = new Material(Shader.Find("Mars/Visor")) { name = "Visor" };
            sheet = new Mesh { name = "Visor", vertices = new[] { new Vector3(-0.5f, -0.5f), new Vector3(-0.5f, 0.5f), new Vector3(0.5f, -0.5f), new Vector3(0.5f, 0.5f) }, triangles = new[] { 0, 1, 2, 2, 1, 3 }, bounds = new Bounds(Vector3.zero, Vector3.one * 1e6f) };
            var go = new GameObject("Visor");
            go.transform.SetParent(transform, false);
            go.AddComponent<MeshFilter>().sharedMesh = sheet;
            visor = go.AddComponent<MeshRenderer>();
            visor.sharedMaterial = visorMaterial;
            visor.shadowCastingMode = ShadowCastingMode.Off;
            visor.enabled = false;

            var volume = gameObject.AddComponent<Volume>();
            volume.priority = 40f;
            volume.profile = profile = ScriptableObject.CreateInstance<VolumeProfile>();
            blur = profile.Add<MotionBlur>();
            blur.intensity.Override(0.22f);
            blur.clamp.Override(0.03f);
            blur.active = false;
        }

        private UniversalRenderPipelineAsset pipeline;
        private float fullScale;

        private void Update()
        {
            TakeOff();
            // A very sharp screen has three times the pixels of a normal one. The world is drawn with at most
            // about 1080p's worth and scaled up; the interface stays at full sharpness.
            if (pipeline == null)
            {
                pipeline = GraphicsSettings.currentRenderPipeline as UniversalRenderPipelineAsset;
                if (pipeline == null) return;
                fullScale = pipeline.renderScale;
            }
            float scale = Mathf.Min(fullScale, Mathf.Sqrt(PixelBudget / Mathf.Max(1f, (float)Screen.width * Screen.height)));
            if (Mathf.Abs(pipeline.renderScale - scale) > 0.01f) pipeline.renderScale = scale;
        }
        private const float PixelBudget = 2.4e6f;

        private void TakeOff()
        {
            if (offset && view != null && view.rotation == shaken) view.rotation = placed;   // untouched since: nobody placed the camera
            offset = false;
        }

        private void LateUpdate()
        {
            if (player == null) player = FindObjectOfType<MarsAstronautPlayer>();
            if (cycle == null) cycle = FindObjectOfType<MarsDayNightCycle>();
            if (outpost == null) outpost = FindObjectOfType<MarsOutpost>();
            if (player == null || player.ViewCamera == null) return;
            view = player.ViewCamera.transform;
            float dt = Time.deltaTime, t = Time.time;
            bool on = CameraPrefs.Effects;
            blur.active = CameraPrefs.MotionBlur;

            bool inside = outpost != null && outpost.Sheltered(player.transform.position);
            float storm = cycle != null && cycle.weather != null && !inside ? cycle.weather.DustAmount : 0f;
            knock = Mathf.MoveTowards(knock, 0f, dt * 1.6f);
            lean = Mathf.Lerp(lean, Lean, 1f - Mathf.Exp(-4f * dt));
            Lean = 0f;
            float rough = knock * knock * 2.6f + storm * 0.14f;
            BreathPhase = Mathf.Repeat(BreathPhase + dt * BreathRate, 1f);

            if (on && (rough > 0.001f || Mathf.Abs(lean) > 0.01f))
            {
                placed = view.rotation;
                Vector3 turn = new Vector3(Mathf.PerlinNoise(t * 17f, 0f) - 0.47f, Mathf.PerlinNoise(0f, t * 17f) - 0.47f, Mathf.PerlinNoise(t * 13f, 9f) - 0.47f) * rough;
                turn.z += lean;
                view.rotation = shaken = placed * Quaternion.Euler(turn);
                shaken = view.rotation;
                offset = true;
            }

            bool helmet = on && !player.IsThirdPerson && !player.IsDriving && player.IsReady;
            visor.enabled = helmet;
            if (!helmet) return;
            visor.transform.position = view.position + view.forward;
            breath = Mathf.Lerp(breath, BreathPhase > 0.45f ? Mathf.Clamp01(BreathRate * 1.8f) : 0f, 1f - Mathf.Exp(-(BreathPhase > 0.45f ? 2.2f : 0.9f) * dt));
            bool lit = !inside && cycle != null && cycle.Daylight > 0.05f && !Physics.Raycast(view.position, cycle.SunDirection, 60f, Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore);
            sunlit = Mathf.MoveTowards(sunlit, lit ? 1f : 0f, dt * 5f);
            visorMaterial.SetVector("_Visor", new Vector4(1f, breath, 0.6f + 0.4f * storm, sunlit));
        }

        private void OnDestroy()
        {
            if (pipeline != null) pipeline.renderScale = fullScale;   // it is an asset: leave it as it was
            if (visorMaterial != null) Destroy(visorMaterial);
            if (sheet != null) Destroy(sheet);
            if (profile != null) Destroy(profile);
        }
    }
}
