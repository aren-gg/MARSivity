using UnityEngine;

namespace MarsSurvival.Vehicles
{
    /// <summary>
    /// Tyre marks behind the rover: each wheel presses a strip into the soil as it rolls (the TyreMarks shader gives it
    /// depth, tread bars and rims), and the wind fills it in over <see cref="Life"/> seconds. One world-space mesh in a
    /// ring buffer, so the oldest marks are reused once it is full.
    /// </summary>
    public sealed class MarsRoverTracks : MonoBehaviour
    {
        public const float Life = 150f;           // seconds until a mark has faded completely
        private const int Capacity = 2400;        // marks kept at once (all wheels)
        private const float Step = 0.35f;         // metres of rolling per mark
        private const float HalfWidth = 0.28f;    // the tyre and the rim of soil on each side

        private Transform[] wheels;
        private Transform rover;
        private MarsSurvival.World.MarsTerrain terrain;
        private MarsSurvival.Base.MarsOutpost outpost;
        private Vector3?[] last;
        private Mesh mesh;
        private Material material;
        private GameObject marks;
        private Vector3[] verts, normals;
        private Vector4[] tangents, uvs;
        private float[] rolled;      // metres each wheel has rolled, so the tread runs on from mark to mark
        private int[] before;        // each wheel's last mark, or -1: the next one starts from its end
        private float[] born;
        private int next;
        private Vector3 lastPosition, velocity;
        private float skid;   // sideways acceleration, m/s2: positive turning right

        /// <summary>Dirt on the rover, 0 to 1. Driving puts it on; standing in the garage gets it off again.</summary>
        public float Dirt { get; private set; } = 0.12f;
        private const float DirtyAfter = 1800f, CleanAfter = 25f;   // metres driven, seconds in the garage

        /// <summary>Marks still visible (not yet faded).</summary>
        public int Marks { get { int n = 0; foreach (float b in born ?? new float[0]) if (Time.time - b < Life) n++; return n; } }

        public void Init(Transform[] wheelPivots)
        {
            wheels = wheelPivots;
            rover = transform;
            lastPosition = rover.position;
            last = new Vector3?[wheels.Length];
            verts = new Vector3[Capacity * 4];
            normals = new Vector3[Capacity * 4]; tangents = new Vector4[Capacity * 4]; uvs = new Vector4[Capacity * 4];
            rolled = new float[wheels.Length]; before = new int[wheels.Length];
            for (int i = 0; i < before.Length; i++) before[i] = -1;
            born = new float[Capacity];
            for (int i = 0; i < Capacity; i++) born[i] = -Life;
            int[] tris = new int[Capacity * 6];
            for (int i = 0; i < Capacity; i++)
            {
                int v = i * 4, t = i * 6;
                tris[t] = v; tris[t + 1] = v + 2; tris[t + 2] = v + 1;
                tris[t + 3] = v + 1; tris[t + 4] = v + 2; tris[t + 5] = v + 3;
            }
            mesh = new Mesh { name = "Rover tracks" };
            mesh.MarkDynamic();
            mesh.indexFormat = UnityEngine.Rendering.IndexFormat.UInt32;
            mesh.vertices = verts; mesh.triangles = tris;
            mesh.bounds = new Bounds(Vector3.zero, Vector3.one * 100000f);   // world-space marks anywhere
            material = new Material(Shader.Find("Mars/TyreMarks")) { name = "Rover tracks" };
            material.SetFloat("_Life", Life);
            marks = new GameObject("Rover tracks");   // not under the rover: marks stay where they were laid
            marks.AddComponent<MeshFilter>().sharedMesh = mesh;
            var view = marks.AddComponent<MeshRenderer>();
            view.sharedMaterial = material;
            view.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
        }

        private void LateUpdate()
        {
            if (wheels == null) return;
            Motion();
            if (velocity.sqrMagnitude < 0.01f && OnDeck(rover.position)) Dirt = Mathf.MoveTowards(Dirt, 0.05f, Time.deltaTime / CleanAfter);
            else Dirt = Mathf.Min(1f, Dirt + velocity.magnitude * Time.deltaTime / DirtyAfter);
            Shader.SetGlobalVector("_MarsRover", new Vector4(rover.position.x, rover.position.y, rover.position.z, Dirt));
            Shader.SetGlobalVector("_MarsRoverAhead", rover.forward);
            material.SetFloat("_Now", Time.time);
            bool changed = false;
            for (int w = 0; w < wheels.Length; w++)
            {
                if (!OnGround(wheels[w], out Vector3 point, out Vector3 normal) || OnDeck(point)) { last[w] = null; before[w] = -1; continue; }
                if (last[w] == null) { last[w] = point; continue; }
                Vector3 from = last[w].Value;
                if ((point - from).sqrMagnitude < Step * Step) continue;
                if ((point - from).sqrMagnitude > 4f) { last[w] = point; before[w] = -1; continue; }   // moved, not rolled (loaded or placed): no streak
                Lay(w, from, point, normal);
                KickDust(w, point, normal);
                last[w] = point;
                changed = true;
            }
            if (changed) { mesh.vertices = verts; mesh.normals = normals; mesh.tangents = tangents; mesh.SetUVs(0, uvs); }
        }

        /// <summary>The rover's velocity and how hard it is cornering, from how it moved this frame.</summary>
        private void Motion()
        {
            float dt = Time.deltaTime;
            if (dt <= 0f) return;
            Vector3 now = (rover.position - lastPosition) / dt;
            lastPosition = rover.position;
            if (now.magnitude > 60f) now = Vector3.zero;   // placed, not driven
            Vector3 change = (now - velocity) / dt;
            velocity = now;
            skid = Mathf.Lerp(skid, Mathf.Clamp(Vector3.Dot(change, rover.right), -12f, 12f), 1f - Mathf.Exp(-8f * dt));
        }

        /// <summary>Dust off a rolling tyre: thrown back and to the outside of a turn, more with speed and off the rear wheels.</summary>
        private void KickDust(int wheel, Vector3 point, Vector3 normal)
        {
            float speed = velocity.magnitude;
            if (speed < 1f) return;
            float pace = Mathf.InverseLerp(1f, 16f, speed), slide = Mathf.InverseLerp(2f, 9f, Mathf.Abs(skid));
            float amount = Mathf.Lerp(0.25f, 1.1f, pace) * (wheel >= 2 ? 1f : 0.5f) + slide * 0.8f;
            Vector3 push = -velocity * 0.18f - rover.right * Mathf.Sign(skid) * slide * 2.5f + normal * Mathf.Lerp(0.2f, 1.2f, pace);
            MarsSurvival.World.MarsGroundDust.Kick(point, normal, push, amount, Mathf.Lerp(0.4f, 1f, pace));
        }

        /// <summary>On the hangar's deck (or its door sill), where tyres leave no marks.</summary>
        public bool OnDeck(Vector3 point)
        {
            if (outpost == null) outpost = FindObjectOfType<MarsSurvival.Base.MarsOutpost>();
            if (outpost == null) return false;
            Vector3 local = outpost.transform.InverseTransformPoint(point);
            return MarsSurvival.Base.MarsOutpostBuilder.Utilities.Grow(0.6f).Contains(local.x, local.z);
        }

        /// <summary>The ground under a wheel (not the rover itself), if the tyre is touching it.</summary>
        private bool OnGround(Transform wheel, out Vector3 point, out Vector3 normal)
        {
            point = normal = Vector3.zero;
            float reach = (MarsRoverModel.WheelRadius + 0.2f) * wheel.lossyScale.y;
            foreach (RaycastHit hit in Physics.RaycastAll(wheel.position, Vector3.down, reach, Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore))
            {
                if (hit.transform.IsChildOf(rover)) continue;
                point = hit.point; normal = hit.normal;
                return true;
            }
            // The open terrain has no colliders: stand on its height field instead.
            if (terrain == null) terrain = FindObjectOfType<MarsSurvival.World.MarsTerrain>();
            if (terrain == null) return false;
            point = wheel.position; point.y = terrain.GetGroundY(point);
            Vector3 ahead = wheel.position + rover.forward, side = wheel.position + rover.right;
            ahead.y = terrain.GetGroundY(ahead); side.y = terrain.GetGroundY(side);
            normal = Vector3.Cross(ahead - point, side - point).normalized;   // the slope, so marks lie flat on hills
            if (normal.y < 0f) normal = -normal;
            return wheel.position.y - point.y <= reach;
        }

        private void Lay(int wheel, Vector3 from, Vector3 to, Vector3 normal)
        {
            Vector3 across = Vector3.Cross(normal, to - from).normalized;
            float half = HalfWidth * wheels[wheel].lossyScale.x, length = (to - from).magnitude;
            Vector3 side = across * half, lift = normal * 0.02f;   // just above the ground, so it doesn't flicker
            int v = next * 4, b = before[wheel] * 4;
            // Start where the last mark ended, so a turning wheel leaves one unbroken band.
            bool joined = b >= 0 && Vector3.Dot(tangents[b + 2], across) > 0.5f;
            verts[v] = joined ? verts[b + 2] : from - side + lift; verts[v + 1] = joined ? verts[b + 3] : from + side + lift;
            verts[v + 2] = to - side + lift; verts[v + 3] = to + side + lift;
            for (int i = 0; i < 4; i++)
            {
                bool old = joined && i < 2;
                normals[v + i] = old ? normals[b + 2] : normal;
                tangents[v + i] = old ? tangents[b + 2] : new Vector4(across.x, across.y, across.z, 1f);
                uvs[v + i] = new Vector4(i % 2 == 0 ? -HalfWidth : HalfWidth, rolled[wheel] + (i < 2 ? 0f : length), Time.time, 1f);
            }
            rolled[wheel] = Mathf.Repeat(rolled[wheel] + length, 220f);   // a whole number of tread bars
            born[next] = Time.time;
            before[wheel] = next;
            next = (next + 1) % Capacity;
        }

        private void OnDestroy()
        {
            if (marks != null) Destroy(marks);
            if (mesh != null) Destroy(mesh);
            if (material != null) Destroy(material);
        }
    }
}
