using UnityEngine;
using UnityEngine.Rendering;

namespace MarsSurvival.World
{
    /// <summary>
    /// Dust and grit kicked up from bare ground by boots and wheels. Two shared particle systems: soft puffs
    /// that slow down, swell and thin out, and solid grains that fly in clean arcs under Mars gravity.
    /// </summary>
    public sealed class MarsGroundDust : MonoBehaviour
    {
        private const float MarsGravity = 3.71f;
        private static readonly Color Dust = new Color(0.85f, 0.60f, 0.50f), Grit = new Color(0.52f, 0.30f, 0.22f);

        private static MarsGroundDust instance;
        private static readonly RaycastHit[] hits = new RaycastHit[8];
        private ParticleSystem dust, grit;
        private Material dustMaterial, gritMaterial;

        /// <summary>Particles alive now.</summary>
        public static int Alive { get { return instance == null ? 0 : instance.dust.particleCount + instance.grit.particleCount; } }

        /// <summary>
        /// True when the ground at a point is open soil, not a floor, a ramp or a boulder (those have colliders;
        /// the terrain has none). Gives the surface point and slope.
        /// </summary>
        public static bool IsSoil(MarsTerrain terrain, Vector3 at, Transform ignore, out Vector3 point, out Vector3 normal)
        {
            point = at; normal = Vector3.up;
            if (terrain == null || !terrain.IsReady) return false;
            point.y = terrain.GetGroundY(at);
            int count = Physics.RaycastNonAlloc(new Vector3(at.x, Mathf.Max(at.y, point.y) + 0.6f, at.z), Vector3.down, hits,
                Mathf.Max(at.y - point.y, 0f) + 0.65f, Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore);
            for (int i = 0; i < count; i++)
            {
                Transform t = hits[i].transform;
                if (ignore != null && t.IsChildOf(ignore)) continue;
                if (t.IsChildOf(terrain.transform) && !MarsTerrain.IsRock(hits[i].collider)) continue;
                return false;
            }
            const float reach = 0.4f;
            float dx = terrain.GetGroundY(point + Vector3.right * reach) - point.y, dz = terrain.GetGroundY(point + Vector3.forward * reach) - point.y;
            normal = new Vector3(-dx, reach, -dz).normalized;
            return true;
        }

        /// <summary>One kick of dust: <paramref name="push"/> is the way it is thrown (m/s), amount 1 is a firm step.</summary>
        public static void Kick(Vector3 point, Vector3 normal, Vector3 push, float amount, float size)
        {
            MarsGroundDust d = Get();
            int puffs = Count(amount * 2.5f), grains = Count(amount * 5f);
            for (int i = 0; i < puffs; i++)
                d.Emit(d.dust, point + Flat(size * 0.3f) + normal * size * 0.15f, push * Random.Range(0.3f, 0.8f) + normal * Random.Range(0.6f, 2.4f) * size + Flat(0.25f),
                    size * Random.Range(0.7f, 1.2f), Random.Range(1.2f, 2.2f) * (1f + size * 0.6f), Dust, Random.Range(0.2f, 0.7f) * Mathf.Clamp(amount, 0.4f, 1.1f) / (0.7f + size * 0.6f));
            for (int i = 0; i < grains; i++)
                d.Emit(d.grit, point + Flat(size * 0.2f) + normal * 0.02f, push * Random.Range(0.6f, 1.3f) + normal * Random.Range(0.5f, 1.4f) + Flat(0.4f),
                    Random.Range(0.012f, 0.032f), Random.Range(0.6f, 1.1f), Grit, 0.9f);
        }

        /// <summary>A landing: dust rolls outward in a low ring and grains jump up. Strength 0 to 1.</summary>
        public static void Burst(Vector3 point, Vector3 normal, float strength)
        {
            MarsGroundDust d = Get();
            int puffs = Mathf.RoundToInt(Mathf.Lerp(8f, 26f, strength)), grains = Mathf.RoundToInt(Mathf.Lerp(12f, 60f, strength));
            for (int i = 0; i < puffs; i++)
            {
                Vector3 outward = Around((i + Random.value) / puffs, normal);
                d.Emit(d.dust, point + outward * 0.2f + normal * 0.08f, outward * Random.Range(0.9f, 1.3f) * Mathf.Lerp(1f, 3f, strength) + normal * Random.Range(0.1f, 0.45f),
                    Mathf.Lerp(0.3f, 0.55f, strength) * Random.Range(0.8f, 1.2f), Random.Range(1.4f, 2.6f), Dust, Random.Range(0.4f, 0.65f));
            }
            for (int i = 0; i < grains; i++)
                d.Emit(d.grit, point + Flat(0.18f) + normal * 0.02f, Around(Random.value, normal) * Random.Range(0.4f, 2f) * Mathf.Lerp(0.7f, 1.4f, strength) + normal * Random.Range(0.6f, 2.2f),
                    Random.Range(0.012f, 0.036f), Random.Range(0.8f, 1.4f), Grit, 0.9f);
        }

        /// <summary>Fine water spray, drifting off the way it was sprayed.</summary>
        public static void Mist(Vector3 from, Vector3 direction)
        {
            MarsGroundDust d = Get();
            for (int i = 0; i < 2; i++)
                d.Emit(d.dust, from, direction * Random.Range(2f, 4f) + Random.insideUnitSphere * 0.5f, Random.Range(0.05f, 0.1f), Random.Range(0.4f, 0.8f), new Color(0.85f, 0.95f, 1f), Random.Range(0.15f, 0.35f));
        }

        private static int Count(float expected) { return Mathf.FloorToInt(expected + Random.value); }

        private static Vector3 Flat(float radius) { Vector2 r = Random.insideUnitCircle * radius; return new Vector3(r.x, 0f, r.y); }

        private static Vector3 Around(float turn, Vector3 normal)
        {
            float a = turn * 2f * Mathf.PI;
            return Vector3.ProjectOnPlane(new Vector3(Mathf.Cos(a), 0f, Mathf.Sin(a)), normal).normalized;
        }

        private void Emit(ParticleSystem system, Vector3 position, Vector3 velocity, float size, float life, Color color, float alpha)
        {
            color.a = alpha;
            system.Emit(new ParticleSystem.EmitParams
            {
                position = position, velocity = velocity, startSize = size, startLifetime = life,
                startColor = color, rotation = Random.Range(0f, 360f),
            }, 1);
        }

        private static MarsGroundDust Get()
        {
            if (instance == null) instance = new GameObject("Ground dust").AddComponent<MarsGroundDust>();
            return instance;
        }

        private void Awake()
        {
            dustMaterial = new Material(Shader.Find("Mars/GroundDust")) { name = "Ground dust" };
            gritMaterial = new Material(dustMaterial) { name = "Ground grit" };
            gritMaterial.SetFloat("_Grit", 1f);

            dust = Build("Dust", 1200, dustMaterial, 0.02f);
            var drag = dust.limitVelocityOverLifetime; drag.enabled = true; drag.limit = 1000f; drag.drag = 2.2f; drag.multiplyDragByParticleSize = false;
            var swell = dust.sizeOverLifetime; swell.enabled = true;
            swell.size = new ParticleSystem.MinMaxCurve(1f, new AnimationCurve(new Keyframe(0f, 0.5f, 0f, 5f), new Keyframe(1f, 2.6f, 0.8f, 0f)));
            var fade = dust.colorOverLifetime; fade.enabled = true;
            var gradient = new Gradient();
            gradient.SetKeys(new[] { new GradientColorKey(Color.white, 0f), new GradientColorKey(Color.white, 1f) },
                new[] { new GradientAlphaKey(0f, 0f), new GradientAlphaKey(1f, 0.08f), new GradientAlphaKey(0.45f, 0.45f), new GradientAlphaKey(0f, 1f) });
            fade.color = gradient;

            grit = Build("Grit", 1500, gritMaterial, 1f);
        }

        private ParticleSystem Build(string title, int max, Material material, float gravity)
        {
            var go = new GameObject(title);
            go.transform.SetParent(transform, false);
            var system = go.AddComponent<ParticleSystem>();
            system.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            var main = system.main;
            main.maxParticles = max;
            main.simulationSpace = ParticleSystemSimulationSpace.World;
            main.gravityModifier = gravity * MarsGravity / Mathf.Max(0.1f, Physics.gravity.magnitude);
            var emission = system.emission; emission.enabled = false;   // everything is emitted by hand
            var shape = system.shape; shape.enabled = false;
            var view = go.GetComponent<ParticleSystemRenderer>();
            view.sharedMaterial = material;
            view.shadowCastingMode = ShadowCastingMode.Off;
            view.receiveShadows = false;
            view.maxParticleSize = 2f;
            view.SetActiveVertexStreams(new System.Collections.Generic.List<ParticleSystemVertexStream>
            {
                ParticleSystemVertexStream.Position, ParticleSystemVertexStream.Color, ParticleSystemVertexStream.UV,
                ParticleSystemVertexStream.StableRandomX, ParticleSystemVertexStream.Center,
            });
            system.Play();
            return system;
        }

        private void OnDestroy()
        {
            if (dustMaterial != null) Destroy(dustMaterial);
            if (gritMaterial != null) Destroy(gritMaterial);
        }
    }
}
