using MarsSurvival.Tools;
using MarsSurvival.World;
using UnityEngine;

namespace MarsSurvival.Interaction
{
    /// <summary>
    /// The astronaut's marks on open ground: a boot print and a puff of dust where each foot comes down, a
    /// small kick at take-off and a burst on landing. Steps follow the astronaut's stride, in
    /// time with the head bob and the arms. Prints fade after <see cref="Life"/> seconds; the oldest are reused.
    /// </summary>
    [DefaultExecutionOrder(200)]   // after the astronaut has moved
    public sealed class MarsFootprints : MonoBehaviour
    {
        public const float Life = 90f;
        private const int Capacity = 400;
        private const float HalfWidth = 0.12f, HalfLength = 0.24f;   // the quad: the sole plus its raised rim

        private const float HipHalf = 0.13f;                          // each boot's distance from the midline

        private int standing = -1;                                    // the boot that came down last: 0 left, 1 right
        private MarsAstronautPlayer player;
        private Mesh mesh;
        private Material material;
        private GameObject prints;
        private Vector3[] verts, normals;
        private Vector4[] tangents, uvs;
        private int next;
        private Vector3 lastPosition;
        private bool wasGrounded = true;
        private float fallSpeed;

        /// <summary>Prints made since the start.</summary>
        public int Made { get; private set; }

        public void Init(MarsAstronautPlayer owner)
        {
            player = owner;
            lastPosition = transform.position;
            verts = new Vector3[Capacity * 4]; normals = new Vector3[Capacity * 4];
            tangents = new Vector4[Capacity * 4]; uvs = new Vector4[Capacity * 4];
            int[] tris = new int[Capacity * 6];
            for (int i = 0; i < Capacity; i++)
            {
                int v = i * 4, t = i * 6;
                tris[t] = v; tris[t + 1] = v + 2; tris[t + 2] = v + 1;
                tris[t + 3] = v + 1; tris[t + 4] = v + 2; tris[t + 5] = v + 3;
            }
            mesh = new Mesh { name = "Footprints" };
            mesh.MarkDynamic();
            mesh.vertices = verts;
            mesh.triangles = tris;
            mesh.bounds = new Bounds(Vector3.zero, Vector3.one * 100000f);   // world-space prints anywhere
            material = new Material(Shader.Find("Mars/Footprints")) { name = "Footprints" };
            material.SetFloat("_Life", Life);
            prints = new GameObject("Footprints");   // not under the astronaut: prints stay where they were made
            prints.AddComponent<MeshFilter>().sharedMesh = mesh;
            var view = prints.AddComponent<MeshRenderer>();
            view.sharedMaterial = material;
            view.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
        }

        private void LateUpdate()
        {
            if (player == null) return;
            material.SetFloat("_Now", Time.time);
            float dt = Time.deltaTime;
            Vector3 moved = transform.position - lastPosition;
            lastPosition = transform.position;
            if (dt <= 0f) return;
            // Driving, sitting, or put somewhere else: nothing touches the ground.
            if (player.IsDriving || player.IsSeated || moved.sqrMagnitude > 4f) { wasGrounded = true; fallSpeed = 0f; standing = -1; return; }

            bool grounded = player.IsGrounded;
            if (!grounded)
            {
                if (wasGrounded && moved.y > 0f) TakeOff();
                fallSpeed = Mathf.Max(fallSpeed, -moved.y / dt);
                standing = -1;
            }
            else if (!wasGrounded)
            {
                if (fallSpeed > 1f) Land(fallSpeed);   // slower drops are just uneven ground
                fallSpeed = 0f;
            }
            else
            {
                moved.y = 0f;
                float speed = moved.magnitude / dt;
                if (speed > 0.4f) Walk(moved / (speed * dt), speed);
                else standing = -1;
            }
            wasGrounded = grounded;
        }

        /// <summary>A step: the left boot lands as the stride passes 0, the right as it passes pi, each a little ahead of the body.</summary>
        private void Walk(Vector3 heading, float speed)
        {
            int side = player.StridePhase < Mathf.PI ? 0 : 1;
            if (side == standing) return;
            bool first = standing < 0;      // just set off: both boots are still where they stood
            standing = side;
            if (first) return;

            float run = Mathf.InverseLerp(player.walkSpeed, player.sprintSpeed, speed);
            Vector3 foot = transform.position + heading * Mathf.Lerp(0.30f, 0.42f, run) + transform.right * (side == 1 ? HipHalf : -HipHalf);
            bool soil = MarsGroundDust.IsSoil(player.terrain, foot, transform, out Vector3 point, out Vector3 normal);
            MarsSoundscape.Step(Under(soil), Mathf.Lerp(0.6f, 1f, run));
            if (!soil) return;
            Print(point, normal, side == 1, Mathf.Lerp(0.85f, 1f, run));
            // Walking lifts a little dust along with the boot; running throws it out behind.
            MarsGroundDust.Kick(point, normal, heading * Mathf.Lerp(0.5f, -1.6f, run), Mathf.Lerp(1f, 2.4f, run), Mathf.Lerp(0.2f, 0.4f, run));
        }

        private void TakeOff()
        {
            if (MarsGroundDust.IsSoil(player.terrain, transform.position, transform, out Vector3 point, out Vector3 normal))
                MarsGroundDust.Burst(point, normal, 0f);
        }

        /// <summary>What the boots stand on, for the sound of them.</summary>
        private MarsSoundscape.Ground Under(bool soil)
        {
            if (soil) return MarsSoundscape.Ground.Sand;
            return Physics.Raycast(transform.position + Vector3.up * 0.4f, Vector3.down, out RaycastHit hit, 1f, ~(1 << gameObject.layer | 1 << 2), QueryTriggerInteraction.Ignore) && MarsTerrain.IsRock(hit.collider)
                ? MarsSoundscape.Ground.Rock : MarsSoundscape.Ground.Metal;
        }

        private void Land(float speed)
        {
            bool soil = MarsGroundDust.IsSoil(player.terrain, transform.position, transform, out Vector3 point, out Vector3 normal);
            MarsSoundscape.Step(Under(soil), 1.2f);
            if (speed > 2.5f) MarsSoundscape.At("thud", transform.position, Mathf.InverseLerp(1f, 7f, speed));
            if (!soil) return;
            MarsGroundDust.Burst(point, normal, Mathf.InverseLerp(1f, 6f, speed));
            for (int side = 0; side < 2; side++)
            {
                Vector3 at = transform.position + transform.right * (side == 1 ? HipHalf : -HipHalf);
                if (MarsGroundDust.IsSoil(player.terrain, at, transform, out point, out normal)) Print(point, normal, side == 1, 1f);
            }
        }

        private void Print(Vector3 point, Vector3 normal, bool right, float strength)
        {
            // Boots turn out a little.
            Vector3 toe = Vector3.ProjectOnPlane(Quaternion.Euler(0f, right ? 6f : -6f, 0f) * transform.forward, normal).normalized;
            Vector3 across = Vector3.Cross(normal, toe);
            Vector3 centre = point + normal * 0.012f;
            int v = next * 4;
            for (int i = 0; i < 4; i++)
            {
                float x = i % 2 == 0 ? -HalfWidth : HalfWidth, y = i < 2 ? -HalfLength : HalfLength;
                verts[v + i] = centre + across * x + toe * y;
                normals[v + i] = normal;
                tangents[v + i] = new Vector4(across.x, across.y, across.z, 1f);
                uvs[v + i] = new Vector4(x, y, Time.time, strength);
            }
            next = (next + 1) % Capacity;
            Made++;
            mesh.vertices = verts; mesh.normals = normals; mesh.tangents = tangents; mesh.SetUVs(0, uvs);
        }

        private void OnDestroy()
        {
            if (prints != null) Destroy(prints);
            if (mesh != null) Destroy(mesh);
            if (material != null) Destroy(material);
        }
    }
}
