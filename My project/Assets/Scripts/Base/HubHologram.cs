using System.Collections.Generic;
using MarsSurvival.Interaction;
using MarsSurvival.Tools;
using MarsSurvival.World;
using TMPro;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace MarsSurvival.Base
{
    /// <summary>
    /// The globe of Mars in the middle of the hub, drawn in light by the projector in the floor. It is made of some
    /// 25,000 triangular shards. Walk through and your own arms and legs knock them loose; the core glows in the gap,
    /// the pieces drift on the air you stirred, and the globe knits itself together again behind you.
    /// The shards live on the graphics card (Hologram.compute, Hologram.shader); this feeds them the astronaut's limbs.
    /// </summary>
    [DefaultExecutionOrder(400)]   // after the astronaut's pose is set
    public sealed class HubHologram : MonoBehaviour
    {
        public const float Radius = 1.35f, CentreHeight = 1.78f;
        private const float CoreShare = 0.5f, Exaggeration = 9f, MarsRadius = 3389500f, SecondsPerTurn = 150f, SpillLevel = 16f, GlowLevel = 1.8f, BuildSeconds = 2.8f;
        private const int Limbs = 14, Columns = 1440, Rows = 720, ShardBytes = 40, HomeBytes = 16;

        private struct Home { public Vector3 centre; public float plate; }

        private MarsAstronautPlayer player;
        private Animator body;
        private ComputeShader moving;
        private ComputeBuffer shards, homes;
        private Material back, front, beam, air, red;
        private Mesh mesh, cone;
        private MeshRenderer drawn;
        private Light spill;
        private Volume glow;
        private VolumeProfile glowProfile;
        private Texture2D heights;
        private Vector3 site;
        private TextMeshPro label;
        private readonly Vector4[] a = new Vector4[Limbs], b = new Vector4[Limbs], moveA = new Vector4[Limbs], moveB = new Vector4[Limbs];
        private readonly Vector3[] wasA = new Vector3[Limbs], wasB = new Vector3[Limbs];
        private int limbs, wasLimbs, count;
        private float turn, unsettled, chime, away, built, glitchIn = 12f, glitch;
        private bool touched;

        /// <summary>0 whole, 1 just run through.</summary>
        public float Broken { get; private set; }

        /// <summary>For checks: how many shards are more than 5 cm out of place, read back from the graphics card.</summary>
        public int CountLoose()
        {
            if (shards == null) return -1;
            var data = new float[count * (ShardBytes / 4)];
            shards.GetData(data);
            int loose = 0;
            for (int i = 0; i < count; i++)
            {
                int k = i * (ShardBytes / 4);
                if (new Vector3(data[k], data[k + 1], data[k + 2]).sqrMagnitude > 0.0025f) loose++;
            }
            return loose;
        }

        public int Count { get { return count; } }

        private void Start()
        {
            moving = Resources.Load<ComputeShader>("Hologram/Hologram");
            Shader look = Resources.Load<Shader>("Shaders/Hologram");
            TextAsset map = Resources.Load<TextAsset>("Hologram/mars_topography");
            if (moving == null || look == null || map == null || !SystemInfo.supportsComputeShaders) { enabled = false; return; }

            byte[] metres = map.bytes;
            Heights(metres);
            Shards(metres);
            shards = new ComputeBuffer(count, ShardBytes);
            shards.SetData(new float[count * (ShardBytes / 4)]);

            site = Direction(-4.59f, 137.44f);   // Bradbury Landing, Gale crater
            back = Look(look, CullMode.Front, 0.38f, 3000);
            front = Look(look, CullMode.Back, 1f, 3001);
            gameObject.AddComponent<MeshFilter>().sharedMesh = mesh;
            red = Look(look, CullMode.Back, 1f, 3002); red.SetVector("_Ghost", new Vector4(0.9f, 0.08f, 0.05f, -0.035f));
            drawn = gameObject.AddComponent<MeshRenderer>();
            drawn.sharedMaterials = new[] { back, front };
            drawn.shadowCastingMode = ShadowCastingMode.Off;
            drawn.receiveShadows = false;
            drawn.lightProbeUsage = LightProbeUsage.Off;
            drawn.reflectionProbeUsage = ReflectionProbeUsage.Off;
            Beam();
            Air();
            Spill();
            Glow();
            Label();
            player = FindObjectOfType<MarsAstronautPlayer>();
            turn = 60f;   // Gale crater comes round to face the airlock side, where the astronaut starts
        }

        private void OnDestroy()
        {
            if (shards != null) shards.Release();
            if (homes != null) homes.Release();
            foreach (Object o in new Object[] { back, front, beam, air, red, mesh, cone, heights, glowProfile }) if (o != null) Destroy(o);
        }

        // ------------------------------------------------------------------ making it

        /// <summary>Latitude and east longitude to a direction; the same turn as the shader's map look-up.</summary>
        private static Vector3 Direction(float latitude, float longitude)
        {
            float la = latitude * Mathf.Deg2Rad, lo = longitude * Mathf.Deg2Rad;
            return new Vector3(Mathf.Cos(la) * Mathf.Cos(lo), Mathf.Sin(la), Mathf.Cos(la) * Mathf.Sin(lo));
        }

        private static int Metres(byte[] map, int column, int row)
        {
            int i = (Mathf.Clamp(row, 0, Rows - 1) * Columns + (column % Columns + Columns) % Columns) * 2;
            return (short)(map[i] << 8 | map[i + 1]);
        }

        private void Heights(byte[] map)
        {
            var values = new ushort[Columns * Rows];
            for (int y = 0; y < Rows; y++)
                for (int x = 0; x < Columns; x++)
                    values[(Rows - 1 - y) * Columns + x] = (ushort)Mathf.Clamp(Metres(map, x, y) + 10000, 0, 65535);
            heights = new Texture2D(Columns, Rows, TextureFormat.R16, true, true)
                { name = "Mars heights", wrapModeU = TextureWrapMode.Repeat, wrapModeV = TextureWrapMode.Clamp, filterMode = FilterMode.Trilinear };
            heights.SetPixelData(values, 0);
            heights.Apply(true, true);
        }

        /// <summary>An icosahedron split again and again: near enough equal triangles all over the globe.</summary>
        private static List<Vector3> Sphere(int splits)
        {
            float g = (1f + Mathf.Sqrt(5f)) / 2f;
            Vector3[] v = { new Vector3(-1, g, 0), new Vector3(1, g, 0), new Vector3(-1, -g, 0), new Vector3(1, -g, 0), new Vector3(0, -1, g), new Vector3(0, 1, g),
                new Vector3(0, -1, -g), new Vector3(0, 1, -g), new Vector3(g, 0, -1), new Vector3(g, 0, 1), new Vector3(-g, 0, -1), new Vector3(-g, 0, 1) };
            int[] f = { 0, 11, 5, 0, 5, 1, 0, 1, 7, 0, 7, 10, 0, 10, 11, 1, 5, 9, 5, 11, 4, 11, 10, 2, 10, 7, 6, 7, 1, 8,
                3, 9, 4, 3, 4, 2, 3, 2, 6, 3, 6, 8, 3, 8, 9, 4, 9, 5, 2, 4, 11, 6, 2, 10, 8, 6, 7, 9, 8, 1 };
            var points = new List<Vector3>();
            foreach (int i in f) points.Add(v[i].normalized);
            for (int s = 0; s < splits; s++)
            {
                var finer = new List<Vector3>(points.Count * 4);
                for (int i = 0; i < points.Count; i += 3)
                {
                    Vector3 p = points[i], q = points[i + 1], r = points[i + 2];
                    Vector3 pq = (p + q).normalized, qr = (q + r).normalized, rp = (r + p).normalized;
                    finer.AddRange(new[] { p, pq, rp, pq, q, qr, rp, qr, r, pq, qr, rp });
                }
                points = finer;
            }
            return points;
        }

        private void Shards(byte[] map)
        {
            var at = new List<Vector3>(); var centre = new List<Vector3>(); var data = new List<Vector4>(); var home = new List<Home>();
            var random = new System.Random(11);
            for (int layer = 0; layer < 2; layer++)      // the core first, so that the crust is drawn over it
            {
                bool core = layer == 0;
                List<Vector3> points = Sphere(core ? 4 : 5);
                float plate = 0f;
                for (int i = 0; i < points.Count; i += 3)
                {
                    if (i / 3 % 16 == 0) plate = (float)random.NextDouble();   // neighbours that break off together
                    Vector3 middle = Vector3.zero;
                    var corner = new Vector3[3];
                    for (int c = 0; c < 3; c++)
                    {
                        Vector3 d = points[i + c];
                        float far = Radius * CoreShare;
                        if (!core)
                        {
                            float column = Mathf.Atan2(d.z, d.x) / (2f * Mathf.PI) * Columns, row = (0.5f - Mathf.Asin(Mathf.Clamp(d.y, -1f, 1f)) / Mathf.PI) * Rows;
                            far = Radius * (1f + Metres(map, Mathf.FloorToInt(column), Mathf.FloorToInt(row)) * Exaggeration / MarsRadius);
                        }
                        corner[c] = d * far;
                        middle += corner[c] / 3f;
                    }
                    for (int c = 0; c < 3; c++) { at.Add(corner[c]); centre.Add(middle); data.Add(new Vector4(c, home.Count, plate, core ? 1f : 0f)); }
                    home.Add(new Home { centre = middle, plate = plate });
                }
            }
            count = home.Count;
            var order = new int[at.Count];
            for (int i = 0; i < order.Length; i++) order[i] = i;
            mesh = new Mesh { name = "Hologram shards", indexFormat = IndexFormat.UInt32 };
            mesh.SetVertices(at); mesh.SetNormals(centre); mesh.SetUVs(0, data);
            mesh.SetIndices(order, MeshTopology.Triangles, 0, false);
            mesh.bounds = new Bounds(new Vector3(0f, 0.6f, 0f), new Vector3(9.6f, 5f, 9.6f));   // as far as pieces fly
            mesh.UploadMeshData(true);
            homes = new ComputeBuffer(count, HomeBytes);
            homes.SetData(home);
        }

        private Material Look(Shader shader, CullMode cull, float strength, int queue)
        {
            var m = new Material(shader) { name = "Hologram", renderQueue = queue };
            m.SetFloat("_Side", (float)cull);
            m.SetFloat("_Strength", strength);
            m.SetFloat("_Radius", Radius);
            m.SetTexture("_Heights", heights);
            m.SetBuffer("_Shards", shards);
            m.SetVector("_Site", site);
            return m;
        }

        /// <summary>The faint cone of light from the lens in the floor to the globe.</summary>
        private void Beam()
        {
            const int sides = 48;
            var at = new Vector3[(sides + 1) * 2]; var normal = new Vector3[at.Length]; var uv = new Vector2[at.Length]; var tris = new int[sides * 6];
            for (int i = 0; i <= sides; i++)
            {
                float t = i / (float)sides * Mathf.PI * 2f;
                Vector3 d = new Vector3(Mathf.Cos(t), 0f, Mathf.Sin(t));
                at[i * 2] = d * 0.16f + Vector3.down * (CentreHeight - 0.03f); at[i * 2 + 1] = d * (Radius * 0.9f) + Vector3.down * (Radius * 0.42f);
                normal[i * 2] = normal[i * 2 + 1] = d; uv[i * 2] = new Vector2(0f, 1f); uv[i * 2 + 1] = new Vector2(0f, 0.05f);
                if (i == sides) break;
                int k = i * 6, v = i * 2;
                tris[k] = v; tris[k + 1] = v + 1; tris[k + 2] = v + 2; tris[k + 3] = v + 2; tris[k + 4] = v + 1; tris[k + 5] = v + 3;
            }
            cone = new Mesh { name = "Hologram beam", vertices = at, normals = normal, uv = uv, triangles = tris };
            beam = new Material(Resources.Load<Shader>("Shaders/LightShaft")) { name = "Hologram beam" };
            var go = new GameObject("Beam");
            go.transform.SetParent(transform, false);
            go.AddComponent<MeshFilter>().sharedMesh = cone;
            var r = go.AddComponent<MeshRenderer>();
            r.sharedMaterial = beam; r.shadowCastingMode = ShadowCastingMode.Off; r.receiveShadows = false;
        }

        /// <summary>The thin glowing air round the globe.</summary>
        private void Air()
        {
            air = new Material(Resources.Load<Shader>("Shaders/HologramAir")) { name = "Hologram air", renderQueue = 2999 };
            air.SetFloat("_Radius", Radius);
            GameObject go = GameObject.CreatePrimitive(PrimitiveType.Sphere);
            go.name = "Air";
            DestroyImmediate(go.GetComponent<Collider>());   // now, not at the end of the frame: nothing may bump into it
            go.transform.SetParent(transform, false);
            go.transform.localScale = Vector3.one * (Radius * 1.25f * 2f);
            var r = go.GetComponent<MeshRenderer>();
            r.sharedMaterial = air; r.shadowCastingMode = ShadowCastingMode.Off; r.receiveShadows = false;
        }

        /// <summary>Now and then, and more often while the mains stutter, the picture slips for a moment.</summary>
        private void Glitches(float mains, float dt)
        {
            bool was = glitch > 0f;
            glitch = Mathf.Max(0f, glitch - dt);
            glitchIn -= dt * (mains < 0.85f ? 10f : 1f);
            if (glitchIn <= 0f) { glitch = Random.Range(0.16f, 0.34f); glitchIn = Random.Range(18f, 40f); }
            // The colour-split copy is only drawn while it lasts.
            if (was != glitch > 0f) drawn.sharedMaterials = glitch > 0f ? new[] { back, front, red } : new[] { back, front };
        }

        /// <summary>The light the globe throws on the floor, the walls and the astronaut's suit.</summary>
        private void Spill()
        {
            spill = new GameObject("Hologram light").AddComponent<Light>();
            spill.transform.SetParent(transform, false);
            spill.type = LightType.Point;
            spill.range = 6.5f;
            spill.shadows = LightShadows.None;
            spill.renderMode = LightRenderMode.ForcePixel;   // the hub touches more lamps than one mesh can take: keep this one
            spill.cullingMask = ~(1 << MarsTerrainInset.GroundLayer);   // no shadows, so it would shine through the walls onto the ground
        }

        /// <summary>Stronger bloom near the globe only; the rest of the game keeps the weather's faint one.</summary>
        private void Glow()
        {
            glowProfile = ScriptableObject.CreateInstance<VolumeProfile>();
            var bloom = glowProfile.Add<Bloom>();
            bloom.intensity.Override(GlowLevel);
            bloom.scatter.Override(0.6f);
            glow = gameObject.AddComponent<Volume>();
            glow.isGlobal = true;
            glow.priority = 30f;       // over the weather, under the home screen
            glow.weight = 0f;
            glow.sharedProfile = glowProfile;
        }

        private void Label()
        {
            label = new GameObject("Outpost label").AddComponent<TextMeshPro>();
            label.transform.SetParent(transform, false);
            label.font = MarsTrainer.UI.UiTypeface.Strong;
            label.text = "GALE CRATER\n<size=70%>YOU ARE HERE</size>";
            label.fontSize = 0.9f; label.alignment = TextAlignmentOptions.Left; label.enableWordWrapping = false;
            label.rectTransform.sizeDelta = new Vector2(1.2f, 0.3f); label.rectTransform.pivot = new Vector2(0f, 0.5f);
        }

        // ------------------------------------------------------------------ every frame

        private void LateUpdate()
        {
            float dt = Mathf.Min(Time.deltaTime, 1f / 20f);
            if (dt <= 0f || player == null) return;
            turn = Mathf.Repeat(turn - dt * 360f / SecondsPerTurn, 360f);
            Matrix4x4 turned = Matrix4x4.Rotate(Quaternion.Euler(0f, turn, 0f));

            Body(Mathf.Max(Time.deltaTime, 1e-4f));
            bool near = transform.InverseTransformPoint(player.transform.position).sqrMagnitude < 5.2f * 5.2f;
            float strike = Strike();
            Broken = Mathf.MoveTowards(Mathf.Max(Broken, strike), 0f, strike > 0f ? 0f : dt * 0.45f);
            unsettled = strike > 0f || Inside() ? 9f : unsettled - dt;
            if (near || unsettled > 0f)
            {
                moving.SetBuffer(0, "_Shards", shards); moving.SetBuffer(0, "_Homes", homes);
                moving.SetMatrix("_Turn", turned);
                moving.SetVectorArray("_LimbA", a); moving.SetVectorArray("_LimbB", b);
                moving.SetVectorArray("_LimbMoveA", moveA); moving.SetVectorArray("_LimbMoveB", moveB);
                moving.SetInt("_Limbs", limbs); moving.SetInt("_Count", count);
                moving.SetFloat("_Step", dt); moving.SetFloat("_Clock", Time.time);
                moving.SetFloat("_Floor", 0.03f - CentreHeight); moving.SetFloat("_Wall", 4.5f);
                moving.SetFloat("_Bottom", -Radius); moving.SetFloat("_Top", Radius);
                moving.Dispatch(0, (count + 63) / 64, 1, 1);
            }

            float mains = Mathf.Clamp01(OutpostAtmosphere.Mains), power = mains * (0.96f + 0.04f * Mathf.PerlinNoise(Time.time * 9f, 3f)) * (1f - 0.12f * Broken * Mathf.PerlinNoise(Time.time * 30f, 8f));
            // It switches on when the home screen closes, and again whenever the mains come back after failing.
            if (MarsSurvival.UI.MarsHomeScreen.IsOpen || player.ViewCamera == null || mains < 0.15f) built = 0f;
            else built = Mathf.MoveTowards(built, 1f, dt / BuildSeconds);
            float frontier = built >= 1f ? 99f : Mathf.Lerp(-Radius - 0.35f, Radius * 1.2f, Mathf.SmoothStep(0f, 1f, built));
            Glitches(mains, dt);
            foreach (Material m in new[] { back, front, red })
            {
                m.SetFloat("_Front", frontier);
                m.SetFloat("_Glitch", glitch > 0f ? 1f : 0f);
                m.SetMatrix("_Turn", turned);
                m.SetFloat("_Broken", Broken);
                m.SetFloat("_Power", power);
            }
            beam.SetColor("_Color", new Color(0.10f, 0.42f, 0.48f) * (0.16f * power));
            air.SetFloat("_Front", frontier);
            air.SetFloat("_Power", power * (1f - 0.7f * Broken));
            // Teal while whole; the molten core warms the room when the crust is knocked open.
            spill.color = Color.Lerp(new Color(0.16f, 0.80f, 1f), new Color(1f, 0.42f, 0.10f), Mathf.Clamp01(Broken * 1.5f));
            spill.intensity = SpillLevel * power * (0.15f + 0.85f * built);
            Camera eye = player.ViewCamera;
            glow.weight = eye == null ? 0f : Mathf.InverseLerp(8f, 5f, Vector3.Distance(eye.transform.position, transform.position)) * power;
            Sounds(strike, dt);
            Point(turned, power * Mathf.InverseLerp(0.85f, 1f, built));
        }

        /// <summary>The astronaut as a handful of capsules, and how fast each end of them moves.</summary>
        private void Body(float dt)
        {
            if (body == null) foreach (Animator found in player.GetComponentsInChildren<Animator>(true)) if (found.isHuman) { body = found; break; }
            limbs = 0;
            if (player.IsDriving) { wasLimbs = 0; return; }
            if (body != null)
            {
                Limb(HumanBodyBones.Hips, HumanBodyBones.Neck, 0.25f);
                Limb(HumanBodyBones.Neck, HumanBodyBones.Head, 0.20f);
                for (int side = 0; side < 2; side++)
                {
                    bool left = side == 0;
                    Limb(left ? HumanBodyBones.LeftUpperArm : HumanBodyBones.RightUpperArm, left ? HumanBodyBones.LeftLowerArm : HumanBodyBones.RightLowerArm, 0.10f);
                    Limb(left ? HumanBodyBones.LeftLowerArm : HumanBodyBones.RightLowerArm, left ? HumanBodyBones.LeftHand : HumanBodyBones.RightHand, 0.10f);
                    Limb(left ? HumanBodyBones.LeftUpperLeg : HumanBodyBones.RightUpperLeg, left ? HumanBodyBones.LeftLowerLeg : HumanBodyBones.RightLowerLeg, 0.13f);
                    Limb(left ? HumanBodyBones.LeftLowerLeg : HumanBodyBones.RightLowerLeg, left ? HumanBodyBones.LeftFoot : HumanBodyBones.RightFoot, 0.11f);
                }
            }
            if (limbs == 0) Limb(player.transform.position + Vector3.up * 0.3f, player.transform.position + Vector3.up * 1.6f, 0.3f);

            for (int i = 0; i < limbs; i++)
            {
                Vector3 goneA = (Vector3)a[i] - wasA[i], goneB = (Vector3)b[i] - wasB[i];
                bool jumped = i >= wasLimbs || goneA.magnitude > 1f;                      // loaded a save, stood up from the chair
                moveA[i] = jumped ? Vector4.zero : (Vector4)Vector3.ClampMagnitude(goneA / dt, 9f);
                moveB[i] = jumped ? Vector4.zero : (Vector4)Vector3.ClampMagnitude(goneB / dt, 9f);
                wasA[i] = a[i]; wasB[i] = b[i];
            }
            wasLimbs = limbs;
        }

        private void Limb(HumanBodyBones from, HumanBodyBones to, float radius)
        {
            Transform p = body.GetBoneTransform(from), q = body.GetBoneTransform(to);
            if (p != null && q != null) Limb(p.position, q.position, radius);
        }

        private void Limb(Vector3 from, Vector3 to, float radius)
        {
            Vector3 p = transform.InverseTransformPoint(from), q = transform.InverseTransformPoint(to);
            a[limbs] = new Vector4(p.x, p.y, p.z, radius); b[limbs] = new Vector4(q.x, q.y, q.z, radius);
            limbs++;
        }

        private bool Inside() { return limbs > 0 && ((Vector3)a[0]).magnitude < Radius + 0.5f; }

        /// <summary>How hard the body is hitting the globe just now, 0 to 1.</summary>
        private float Strike()
        {
            float hardest = 0f;
            for (int i = 0; i < limbs; i++)
                if (Mathf.Min(((Vector3)a[i]).magnitude, ((Vector3)b[i]).magnitude) < Radius + a[i].w)
                    hardest = Mathf.Max(hardest, Mathf.InverseLerp(0.6f, 4f, Mathf.Max(((Vector3)moveA[i]).magnitude, ((Vector3)moveB[i]).magnitude)));
            return hardest;
        }

        private void Sounds(float strike, float dt)
        {
            chime -= dt;
            away = strike > 0.05f || Inside() ? 0f : away + dt;
            if (strike > 0.15f && chime <= 0f) { MarsSoundscape.At("shards", transform.position, 0.25f + 0.45f * strike); chime = 0.38f; touched = true; }
            if (touched && away > 0.7f) { MarsSoundscape.At("mend", transform.position, 0.4f); touched = false; }
        }

        private void Point(Matrix4x4 turned, float power)
        {
            Camera eye = player.ViewCamera;
            label.enabled = eye != null;
            if (eye == null) return;    // the home screen is still up
            Vector3 at = turned.MultiplyVector(site) * (Radius * 1.03f), world = transform.TransformPoint(at);
            Vector3 view = (eye.transform.position - world).normalized;
            float facing = Vector3.Dot(transform.TransformDirection(at.normalized), view), far = Vector3.Distance(eye.transform.position, world);
            label.transform.position = world + eye.transform.right * 0.10f + eye.transform.up * 0.05f;
            label.transform.rotation = Quaternion.LookRotation(label.transform.position - eye.transform.position, eye.transform.up);
            float show = Mathf.InverseLerp(0.15f, 0.45f, facing) * Mathf.InverseLerp(9f, 6f, far) * Mathf.InverseLerp(0.8f, 1.4f, far) * Mathf.InverseLerp(0.25f, 0.05f, Broken) * power;
            label.color = new Color(1f, 0.80f, 0.45f, show);
        }
    }
}
