using UnityEngine;
using UnityEngine.Rendering;

namespace MarsSurvival.World
{
    /// <summary>A whirling column of dust that wanders downwind, lifts dust off the ground and dies away. Looks only.</summary>
    public sealed class MarsDustDevil : MonoBehaviour
    {
        private const float Clear = 70f;   // metres it keeps from the base

        private MarsTerrain terrain;
        private Transform outpost;
        private MeshRenderer view;
        private MaterialPropertyBlock look;
        private float age, life, height, radius, speed, turn, kick;

        public void Begin(MarsTerrain ground, Mesh column, Material material)
        {
            terrain = ground;
            var home = FindObjectOfType<MarsSurvival.Base.MarsOutpost>();
            if (home != null) outpost = home.transform;
            life = Random.Range(50f, 110f);
            height = Random.Range(45f, 150f);
            radius = height * Random.Range(0.035f, 0.055f);
            speed = Random.Range(3f, 7f);
            turn = Random.value * 100f;
            gameObject.AddComponent<MeshFilter>().sharedMesh = column;
            view = gameObject.AddComponent<MeshRenderer>();
            view.sharedMaterial = material;
            view.shadowCastingMode = ShadowCastingMode.Off;
            view.receiveShadows = false;
            look = new MaterialPropertyBlock();
            Place();
        }

        private void Update()
        {
            age += Time.deltaTime;
            if (age >= life) { Destroy(gameObject); return; }
            float veer = (Mathf.PerlinNoise(turn, age * 0.06f) - 0.5f) * 190f;
            Vector3 step = Quaternion.Euler(0f, veer, 0f) * MarsAir.Wind * (speed * Time.deltaTime);
            if (outpost != null)
            {
                Vector3 away = transform.position - outpost.position; away.y = 0f;
                if (away.magnitude < Clear) step = away.normalized * (speed * Time.deltaTime);
            }
            transform.position += step;
            Place();

            // Close enough to see: loose dust and grains thrown round its foot.
            if (terrain.viewer == null || (terrain.viewer.position - transform.position).sqrMagnitude > 200f * 200f || (kick -= Time.deltaTime) > 0f) return;
            kick = 0.06f;
            float a = Random.value * Mathf.PI * 2f;
            Vector3 outward = new Vector3(Mathf.Cos(a), 0f, Mathf.Sin(a)), at = transform.position + outward * radius * 0.7f;
            at.y = terrain.GetGroundY(at);
            MarsGroundDust.Kick(at, Vector3.up, new Vector3(-outward.z, 0.15f, outward.x) * 7f, 0.8f, 1.6f);
        }

        private void Place()
        {
            Vector3 at = transform.position;
            at.y = terrain.GetGroundY(at) - 0.5f;
            transform.position = at;
            transform.localScale = new Vector3(radius, height, radius);
            look.SetVector("_Devil", new Vector4(turn, Mathf.SmoothStep(0f, 1f, age / 8f) * Mathf.SmoothStep(0f, 1f, (life - age) / 12f), 0f, 0f));
            view.SetPropertyBlock(look);
        }

        /// <summary>An open tube 1 high and 1 in radius. The shader bends and flares it.</summary>
        public static Mesh Column()
        {
            const int around = 28, up = 24;
            var points = new Vector3[(around + 1) * (up + 1)];
            var faces = new int[around * up * 6];
            for (int y = 0, v = 0; y <= up; y++)
                for (int x = 0; x <= around; x++, v++)
                {
                    float a = x / (float)around * Mathf.PI * 2f, h = y / (float)up;
                    points[v] = new Vector3(Mathf.Cos(a), h * h, Mathf.Sin(a));   // rings closer together near the ground
                }
            for (int y = 0, f = 0; y < up; y++)
                for (int x = 0; x < around; x++)
                {
                    int v = y * (around + 1) + x;
                    faces[f++] = v; faces[f++] = v + around + 1; faces[f++] = v + 1;
                    faces[f++] = v + 1; faces[f++] = v + around + 1; faces[f++] = v + around + 2;
                }
            return new Mesh { name = "Dust devil", vertices = points, triangles = faces, bounds = new Bounds(Vector3.up * 0.5f, new Vector3(9f, 1.2f, 9f)) };
        }
    }
}
