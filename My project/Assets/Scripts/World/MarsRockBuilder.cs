using System.Collections.Generic;
using UnityEngine;

namespace MarsSurvival.World
{
    /// <summary>
    /// Scatters rocks over one rock tile, copying the sculpted shapes in Resources/Rocks/MarsRocks
    /// (tools/blender/mars_rocks.py). Bigger rocks use more detailed copies.
    ///
    /// This is procedural decoration, not NASA data: the 200 m elevation grid
    /// cannot resolve individual rocks. Placement is deterministic for a given
    /// seed and chunk, so the same rocks reappear when a chunk comes back into range.
    /// </summary>
    public static class MarsRockBuilder
    {
        // What the Mars/Rock shader reads. shape: the point on the rock with its size evened out, w which shape.
        // rock: metres above the ground at the rock's middle, a random number of its own, cos and sin of its turn.
        private static readonly List<Vector3> Positions = new List<Vector3>(16384), Normals = new List<Vector3>(16384);
        private static readonly List<Vector4> ShapePoints = new List<Vector4>(16384), RockValues = new List<Vector4>(16384);
        private static readonly List<int> Indices = new List<int>(65536), SolidIndices = new List<int>(16384);
        private static readonly List<Vector3> SolidPositions = new List<Vector3>(4096);
        /// <summary>Rocks smaller than this (radius, metres) can be stepped over, so they get no collider.</summary>
        private const float SolidRadiusMeters = 0.3f;
        /// <summary>Rocks from these radii up (metres) use the finest shape and the middle one; smaller ones the coarsest.</summary>
        private const float FineRadiusMeters = 0.45f, MiddleRadiusMeters = 0.15f;

        private sealed class Shape { public Vector3[] points, normals; public Vector4[] shapePoints; public int[] triangles; }
        /// <summary>[shape][level], level 0 the finest.</summary>
        private static Shape[][] shapes;
        /// <summary>In the order of their squares in the rock textures (SHAPES in mars_rocks.py).</summary>
        private static readonly string[] ShapeNames = { "boulder", "block", "slab", "ventifact", "vesicular", "shard", "cobble", "rubble" };
        private const int Levels = 3;

        /// <summary>Memory of one tile's rock mesh: position, normal and two four-number channels a vertex.</summary>
        public static long Bytes(Mesh mesh)
        {
            return mesh == null ? 0 : (long)mesh.vertexCount * 56 + (long)mesh.GetIndexCount(0) * (mesh.indexFormat == UnityEngine.Rendering.IndexFormat.UInt16 ? 2 : 4);
        }

        /// <summary>Basalt with its baked detail, grain and dust.</summary>
        public static Material CreateMaterial(string name)
        {
            Shader shader = Shader.Find("Mars/Rock");
            if (shader == null) return MarsPalette.CreateMatteMaterial(name, MarsPalette.RockBasalt);
            var material = new Material(shader) { name = name, color = MarsPalette.RockBasalt };
            material.SetTexture("_RockNormal", Resources.Load<Texture2D>("Rocks/rock_normal"));
            material.SetTexture("_RockMask", Resources.Load<Texture2D>("Rocks/rock_mask"));
            material.SetTexture("_RockGrain", Resources.Load<Texture2D>("Rocks/rock_grain"));
            return material;
        }

        private static Shape[][] Shapes()
        {
            if (shapes != null) return shapes;
            GameObject prefab = Resources.Load<GameObject>("Rocks/MarsRocks");
            var meshes = new Dictionary<string, Mesh>();
            if (prefab != null) foreach (MeshFilter f in prefab.GetComponentsInChildren<MeshFilter>()) meshes[f.name] = f.sharedMesh;
            var made = new Shape[ShapeNames.Length][];
            for (int i = 0; i < made.Length; i++)
            {
                made[i] = new Shape[Levels];
                for (int level = 0; level < Levels; level++)
                {
                    if (!meshes.TryGetValue(ShapeNames[i] + "_" + level, out Mesh m) || !m.isReadable)
                    {
                        Debug.LogError("Rock shape " + ShapeNames[i] + "_" + level + " is missing from Resources/Rocks/MarsRocks or not readable; no rocks are drawn.");
                        return shapes = new Shape[0][];
                    }
                    Vector3[] points = m.vertices, normals = m.normals; Vector2[] across = m.uv, up = m.uv2;
                    var shapePoints = new Vector4[points.Length];
                    for (int v = 0; v < points.Length; v++)
                    {
                        points[v] = new Vector3(-points[v].x, points[v].y, -points[v].z);   // half a turn: the importer's axes to Blender's, which the textures use
                        normals[v] = new Vector3(-normals[v].x, normals[v].y, -normals[v].z);
                        shapePoints[v] = new Vector4(across[v].x, across[v].y, up[v].x, i);
                    }
                    made[i][level] = new Shape { points = points, normals = normals, shapePoints = shapePoints, triangles = m.triangles };
                }
            }
            return shapes = made;
        }

        /// <summary>Small deterministic generator (xorshift32); no allocations.</summary>
        private struct Rng
        {
            private uint state;

            public Rng(uint seed)
            {
                state = seed != 0 ? seed : 0x9E3779B9u;
            }

            public float Next()
            {
                state ^= state << 13;
                state ^= state >> 17;
                state ^= state << 5;
                return (state & 0xFFFFFF) / 16777216f;
            }

            public float Range(float min, float max)
            {
                return min + (max - min) * Next();
            }
        }

        private static bool InClearing(List<Vector3> clearings, float x, float z, float margin)
        {
            if (clearings == null) return false;
            for (int i = 0; i < clearings.Count; i++)
            {
                float dx = x - clearings[i].x;
                float dz = z - clearings[i].y;
                float r = clearings[i].z + margin;
                if (dx * dx + dz * dz < r * r) return true;
            }
            return false;
        }

        /// <summary>One rock, about 1 m across before scaling: sized, turned, and sunk a little. Colliders copy the middle level.</summary>
        private static void AddRock(int shape, Vector3 ground, float radius, float cos, float sin, float squash, float own, bool solid, MarsTerrainConfig config)
        {
            float metres = radius / config.ToUnits(1f), rise = 0.6f + squash * 0.5f;
            Vector3 basePos = ground + Vector3.down * (radius * 0.15f);
            Shape s = Shapes()[shape][metres >= FineRadiusMeters ? 0 : metres >= MiddleRadiusMeters ? 1 : 2];
            int first = Positions.Count;
            for (int i = 0; i < s.points.Length; i++)
            {
                Vector3 p = basePos + Turn(s.points[i], cos, sin, radius * 2f, rise), n = s.normals[i];
                Positions.Add(p);
                Normals.Add(Turn(n, cos, sin, 1f, 1f / rise).normalized);
                ShapePoints.Add(s.shapePoints[i]);
                RockValues.Add(new Vector4((p.y - ground.y) / config.ToUnits(1f), own, cos, sin));
            }
            for (int i = 0; i < s.triangles.Length; i++) Indices.Add(first + s.triangles[i]);
            if (!solid) return;
            s = Shapes()[shape][1];
            first = SolidPositions.Count;
            for (int i = 0; i < s.points.Length; i++) SolidPositions.Add(basePos + Turn(s.points[i], cos, sin, radius * 2f, rise));
            for (int i = 0; i < s.triangles.Length; i++) SolidIndices.Add(first + s.triangles[i]);
        }

        private static Vector3 Turn(Vector3 p, float cos, float sin, float scale, float rise)
        {
            return new Vector3((p.x * cos - p.z * sin) * scale, p.y * scale * rise, (p.x * sin + p.z * cos) * scale);
        }

        /// <param name="chunkCorner">Terrain-local X/Z of the tile's south-west corner (Unity units).</param>
        /// <param name="chunkIndex">Seed for this tile; the same value gives the same rocks.</param>
        /// <param name="clearings">Optional circles kept free of rocks: terrain-local X, Z and radius (Unity units).</param>
        /// <returns>A mesh in tile-local space (origin at the tile corner, Y = terrain-local Y).</returns>
        /// <param name="solid">Collision mesh of the rocks too big to step over (coarser copies), or null when there are none.</param>
        public static Mesh Build(MarsHeightmap map, MarsTerrainConfig config, Vector2 chunkCorner,
            float chunkSizeX, float chunkSizeZ, int chunkIndex, out int rockCount, out Mesh solid, List<Vector3> clearings = null,
            MarsTerrainInset inset = null)
        {
            Positions.Clear();
            Normals.Clear();
            ShapePoints.Clear();
            RockValues.Clear();
            Indices.Clear();
            SolidIndices.Clear();
            SolidPositions.Clear();
            int kinds = Shapes().Length;
            float solidRadius = config.ToUnits(SolidRadiusMeters);
            rockCount = 0;

            Rng rng = new Rng(unchecked((uint)(config.rockSeed * 73856093) ^ (uint)((chunkIndex + 1) * 19349663)));
            for (int i = 0; i < 8; i++) rng.Next();
            int stride = config.StrideForLod(0);
            int attempts = kinds > 0 ? config.rocksPerTile : 0;
            float minRadius = config.ToUnits(config.rockRadiusRangeMeters.x);
            float maxRadius = config.ToUnits(config.rockRadiusRangeMeters.y);

            for (int r = 0; r < attempts; r++)
            {
                // Draw every random value up front so one rejected rock does not shift the rest.
                float px = rng.Next() * chunkSizeX;
                float pz = rng.Next() * chunkSizeZ;
                float sizeT = rng.Next();
                float squash = rng.Range(0.55f, 0.85f);
                float yaw = rng.Range(0f, Mathf.PI * 2f);
                float own = rng.Next();
                for (int i = 0; i < 11; i++) rng.Next();   // keeps every rock where it has always been

                float localX = chunkCorner.x + px;
                float localZ = chunkCorner.y + pz;
                if (!map.Contains(localX, localZ)) continue;
                if (InClearing(clearings, localX, localZ, maxRadius)) continue;
                bool onPatch = inset != null && inset.Contains(localX, localZ);
                float slope = onPatch ? inset.SampleSlopeDegrees(localX, localZ) : map.SampleSlopeDegrees(localX, localZ, stride);
                if (slope > config.rockMaxSlopeDegrees) continue;

                // Mostly small rocks with an occasional boulder.
                float radius = Mathf.Lerp(minRadius, maxRadius, sizeT * sizeT * sizeT);
                float groundY = onPatch ? inset.SampleY(localX, localZ) : map.SampleFacetedY(localX, localZ, stride);
                float cos = Mathf.Cos(yaw);
                float sin = Mathf.Sin(yaw);
                AddRock((int)(sizeT * 7919f) % kinds, new Vector3(px, groundY, pz), radius, cos, sin, squash, own, radius >= solidRadius, config);
                rockCount++;

                // Broken bits lie round the foot of the bigger ones. Their own generator leaves the other rocks where they were.
                if (radius > solidRadius * 1.6f)
                {
                    Rng bits = new Rng(unchecked((uint)(sizeT * 16777216f) * 2654435761u ^ (uint)(r + 1)));
                    for (int i = 0; i < 4; i++) bits.Next();
                    int count = 5 + (int)(bits.Next() * 6f);
                    for (int i = 0; i < count; i++)
                    {
                        float turn = bits.Range(0f, Mathf.PI * 2f), away = radius * bits.Range(0.95f, 1.7f), bit = config.ToUnits(bits.Range(0.05f, 0.16f));
                        float bx = px + Mathf.Cos(turn) * away, bz = pz + Mathf.Sin(turn) * away, spin = bits.Range(0f, Mathf.PI * 2f);
                        float atX = chunkCorner.x + bx, atZ = chunkCorner.y + bz;
                        if (!map.Contains(atX, atZ) || InClearing(clearings, atX, atZ, bit)) continue;
                        float y = inset != null && inset.Contains(atX, atZ) ? inset.SampleY(atX, atZ) : map.SampleFacetedY(atX, atZ, stride);
                        AddRock((i + r) % kinds, new Vector3(bx, y, bz), bit, Mathf.Cos(spin), Mathf.Sin(spin), squash, own, false, config);
                    }
                }
            }

            Mesh mesh = new Mesh();
            mesh.name = "MarsRocks " + chunkIndex;
            if (Positions.Count > 65000) mesh.indexFormat = UnityEngine.Rendering.IndexFormat.UInt32;
            mesh.SetVertices(Positions);
            mesh.SetNormals(Normals);
            mesh.SetUVs(0, ShapePoints);
            mesh.SetUVs(1, RockValues);
            mesh.SetTriangles(Indices, 0, true);

            solid = null;
            if (SolidIndices.Count > 0)
            {
                solid = new Mesh { name = mesh.name + " solid", indexFormat = SolidPositions.Count > 65000 ? UnityEngine.Rendering.IndexFormat.UInt32 : UnityEngine.Rendering.IndexFormat.UInt16 };
                solid.SetVertices(SolidPositions);
                solid.SetTriangles(SolidIndices, 0, true);
            }
            return mesh;
        }
    }
}
