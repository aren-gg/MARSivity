using System.Collections.Generic;
using MarsSurvival.World;
using UnityEngine;
using UnityEngine.Rendering;

namespace MarsSurvival.Tools
{
    /// <summary>The eight art-guide colours, used to paint generated meshes and imported models.</summary>
    public enum Paint { Terracotta, DustyRose, MutedOlive, WarmOrange, DeepPurple, PalePink, Mauve, ClaySand }

    /// <summary>
    /// Palette materials (one shared matte material per colour) and the garden tool models.
    /// </summary>
    public static class MarsLowPoly
    {
        private static readonly string[] Names =
            { "terracotta", "dusty_rose", "muted_olive", "warm_orange", "deep_purple", "pale_pink", "mauve", "clay_sand" };
        private static Material[] materials;

        public static Color ColorOf(Paint paint)
        {
            switch (paint)
            {
                case Paint.Terracotta: return MarsPalette.Terracotta;
                case Paint.DustyRose: return MarsPalette.DustyRose;
                case Paint.MutedOlive: return MarsPalette.MutedOlive;
                case Paint.WarmOrange: return MarsPalette.WarmOrange;
                case Paint.DeepPurple: return MarsPalette.DeepPurple;
                case Paint.PalePink: return MarsPalette.PalePink;
                case Paint.Mauve: return MarsPalette.Mauve;
                default: return MarsPalette.ClaySand;
            }
        }

        public static Material Material(Paint paint)
        {
            if (materials == null)
            {
                materials = new Material[Names.Length];
                for (int i = 0; i < Names.Length; i++)
                {
                    materials[i] = MarsPalette.CreateMatteMaterial("Palette " + Names[i], ColorOf((Paint)i));
                    materials[i].hideFlags = HideFlags.DontSave;
                }
            }
            return materials[(int)paint];
        }

        private static readonly Dictionary<string, Mesh> toolMeshes = new Dictionary<string, Mesh>();
        private static readonly Dictionary<string, Material[]> toolMaterials = new Dictionary<string, Material[]>();

        /// <summary>
        /// A garden tool from Resources/Garden/Tools (tools/blender/garden_assets.py): metres, Y up, grip at the
        /// origin. Returns null if the file is missing.
        /// </summary>
        public static GameObject LoadTool(string id, Transform parent)
        {
            Mesh mesh;
            if (!toolMeshes.TryGetValue(id, out mesh) || mesh == null)
            {
                if (Resources.Load<GameObject>("Garden/Tools/" + id) == null) return null;
                Transform made = MarsSurvival.Gameplay.MarsWorldTasks.Model("Tools/" + id, null);
                mesh = made.GetComponentInChildren<MeshFilter>().sharedMesh;
                toolMeshes[id] = mesh;
                toolMaterials[id] = made.GetComponentInChildren<MeshRenderer>().sharedMaterials;
                Object.Destroy(made.gameObject);
            }
            GameObject go = new GameObject(id);
            go.transform.SetParent(parent, false);
            go.AddComponent<MeshFilter>().sharedMesh = mesh;
            MeshRenderer renderer = go.AddComponent<MeshRenderer>();
            renderer.sharedMaterials = toolMaterials[id];
            renderer.lightProbeUsage = LightProbeUsage.Off;
            renderer.reflectionProbeUsage = ReflectionProbeUsage.Off;
            return go;
        }
    }

    /// <summary>
    /// Builds flat-shaded meshes from boxes, one submesh per palette
    /// colour. Every face gets its own vertices so the shading stays faceted.
    /// </summary>
    public sealed class LowPolyMesh
    {
        private readonly List<Vector3> positions = new List<Vector3>();
        private readonly List<Vector3> normals = new List<Vector3>();
        private readonly Dictionary<Paint, List<int>> indices = new Dictionary<Paint, List<int>>();

        public bool IsEmpty { get { return positions.Count == 0; } }

        /// <summary>A triangle wound to face away from <paramref name="inside"/>.</summary>
        public void Triangle(Vector3 a, Vector3 b, Vector3 c, Vector3 inside, Paint paint)
        {
            Vector3 normal = Vector3.Cross(b - a, c - a);
            if (normal.sqrMagnitude < 1e-12f) return;
            normal.Normalize();
            if (Vector3.Dot(normal, (a + b + c) / 3f - inside) < 0f)
            {
                Vector3 swap = b;
                b = c;
                c = swap;
                normal = -normal;
            }
            List<int> list;
            if (!indices.TryGetValue(paint, out list))
            {
                list = new List<int>();
                indices.Add(paint, list);
            }
            int first = positions.Count;
            positions.Add(a);
            positions.Add(b);
            positions.Add(c);
            normals.Add(normal);
            normals.Add(normal);
            normals.Add(normal);
            list.Add(first);
            list.Add(first + 1);
            list.Add(first + 2);
        }

        public void Quad(Vector3 a, Vector3 b, Vector3 c, Vector3 d, Vector3 inside, Paint paint)
        {
            Triangle(a, b, c, inside, paint);
            Triangle(a, c, d, inside, paint);
        }

        public void Box(Vector3 centre, Vector3 size, Quaternion rotation, Paint paint)
        {
            Vector3 x = rotation * new Vector3(size.x * 0.5f, 0f, 0f);
            Vector3 y = rotation * new Vector3(0f, size.y * 0.5f, 0f);
            Vector3 z = rotation * new Vector3(0f, 0f, size.z * 0.5f);
            Vector3[] p = new Vector3[8];
            for (int i = 0; i < 8; i++)
            {
                p[i] = centre + ((i & 1) == 0 ? -x : x) + ((i & 2) == 0 ? -y : y) + ((i & 4) == 0 ? -z : z);
            }
            Quad(p[0], p[1], p[3], p[2], centre, paint); // -Z
            Quad(p[4], p[5], p[7], p[6], centre, paint); // +Z
            Quad(p[0], p[2], p[6], p[4], centre, paint); // -X
            Quad(p[1], p[3], p[7], p[5], centre, paint); // +X
            Quad(p[0], p[1], p[5], p[4], centre, paint); // -Y
            Quad(p[2], p[3], p[7], p[6], centre, paint); // +Y
        }

        public void Box(Vector3 centre, Vector3 size, Paint paint)
        {
            Box(centre, size, Quaternion.identity, paint);
        }

        public Mesh ToMesh(string name, out Material[] usedMaterials)
        {
            Mesh mesh = new Mesh();
            mesh.name = name;
            mesh.hideFlags = HideFlags.DontSave;
            if (positions.Count > 65000) mesh.indexFormat = IndexFormat.UInt32;
            mesh.SetVertices(positions);
            mesh.SetNormals(normals);
            mesh.subMeshCount = indices.Count;
            usedMaterials = new Material[indices.Count];
            int sub = 0;
            foreach (KeyValuePair<Paint, List<int>> pair in indices)
            {
                mesh.SetTriangles(pair.Value, sub, false);
                usedMaterials[sub] = MarsLowPoly.Material(pair.Key);
                sub++;
            }
            mesh.RecalculateBounds();
            return mesh;
        }

        /// <summary>Creates a child object showing this mesh. Adds a MeshCollider if asked.</summary>
        public GameObject Build(string name, Transform parent, bool collider = false, bool shadows = true)
        {
            GameObject go = new GameObject(name);
            go.transform.SetParent(parent, false);
            Material[] used;
            Mesh mesh = ToMesh(name, out used);
            go.AddComponent<MeshFilter>().sharedMesh = mesh;
            MeshRenderer renderer = go.AddComponent<MeshRenderer>();
            renderer.sharedMaterials = used;
            renderer.shadowCastingMode = shadows ? ShadowCastingMode.On : ShadowCastingMode.Off;
            renderer.lightProbeUsage = LightProbeUsage.Off;
            renderer.reflectionProbeUsage = ReflectionProbeUsage.Off;
            if (collider) go.AddComponent<MeshCollider>().sharedMesh = mesh;
            return go;
        }
    }
}
