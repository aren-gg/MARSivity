using System.Runtime.InteropServices;
using Unity.Collections;
using Unity.Jobs;
using UnityEngine;
using UnityEngine.Rendering;

namespace MarsSurvival.World
{
    /// <summary>
    /// Builds one flat-shaded terrain chunk on a worker thread, writing straight
    /// into Unity's mesh buffers (no managed allocations, no main-thread copy).
    ///
    /// Every triangle owns its three vertices so each facet has a single hard
    /// normal, as the art guide requires. Each corner is coloured from the real terrain
    /// slope averaged over a window wider than a facet: flat, base and steep ground
    /// blend into each other, so crater walls stand out without hard-edged patches.
    /// A vertical skirt around the chunk hides gaps where neighbouring chunks use a
    /// different detail level.
    /// </summary>
    public struct MarsChunkMeshJob : IJob
    {
        [StructLayout(LayoutKind.Sequential)]
        public struct Vertex
        {
            public Vector3 position;
            public Vector3 normal;
            public Color32 color;
        }

        /// <summary>Bytes per vertex including its 16-bit index.</summary>
        public const int BytesPerVertex = 28 + 2;

        [ReadOnly] public NativeArray<short> heights;
        public int mapWidth;
        public int mapHeight;
        /// <summary>Grid sample of the chunk's south-west corner.</summary>
        public int originX;
        public int originZ;
        /// <summary>Facets along one chunk edge at this detail level.</summary>
        public int cells;
        /// <summary>Heightmap samples per facet edge.</summary>
        public int stride;
        public float cellX;
        public float cellZ;
        public float baseElevation;
        public float yPerMeter;

        /// <summary>Real metres between samples, for slope in real units.</summary>
        public float metersPerSampleX;
        public float metersPerSampleZ;
        /// <summary>Half-width, in samples, of the window the colour slope is averaged over.</summary>
        public int slopeHalfWidth;
        /// <summary>Tangents of the slopes about which ground turns steep, and flat.</summary>
        public float steepTan, flatTan;
        public Color baseColor, steepColor, flatColor;
        public float skirtDepth;
        /// <summary>
        /// Grid rectangle covered by the 1 m patch. Vertices strictly inside it are
        /// lowered by <see cref="sinkDepth"/> (local units) so the patch hides them;
        /// vertices on its edges stay put, so the seam is exact. 0 = no sinking.
        /// </summary>
        public int sinkX0, sinkZ0, sinkX1, sinkZ1;
        public float sinkDepth;

        public Mesh.MeshData mesh;
        /// <summary>Length 2: lowest and highest local Y, for bounds.</summary>
        public NativeArray<float> yRange;

        public static int TriangleCount(int cells)
        {
            return cells * cells * 2 + cells * 8;
        }

        public static void ConfigureBuffers(Mesh.MeshData mesh, int cells)
        {
            int vertexCount = TriangleCount(cells) * 3;
            var layout = new NativeArray<VertexAttributeDescriptor>(3, Allocator.Temp);
            layout[0] = new VertexAttributeDescriptor(VertexAttribute.Position, VertexAttributeFormat.Float32, 3);
            layout[1] = new VertexAttributeDescriptor(VertexAttribute.Normal, VertexAttributeFormat.Float32, 3);
            layout[2] = new VertexAttributeDescriptor(VertexAttribute.Color, VertexAttributeFormat.UNorm8, 4);
            mesh.SetVertexBufferParams(vertexCount, layout);
            layout.Dispose();
            mesh.SetIndexBufferParams(vertexCount, IndexFormat.UInt16);
        }

        public void Execute()
        {
            NativeArray<Vertex> vertices = mesh.GetVertexData<Vertex>();
            NativeArray<ushort> indices = mesh.GetIndexData<ushort>();

            int slot = 0;   // next free triangle
            float minY = float.MaxValue;
            float maxY = float.MinValue;
            Vertex a, b, c, d, e, f;

            for (int cz = 0; cz < cells; cz++)
            {
                for (int cx = 0; cx < cells; cx++)
                {
                    CellTriangles(cx, cz, out a, out b, out c, out d, out e, out f);
                    Write(vertices, slot++, a, b, c, FaceNormal(a, b, c));
                    Write(vertices, slot++, d, e, f, FaceNormal(d, e, f));

                    // a..f cover all four corners of the cell in both diagonal layouts.
                    float low = Mathf.Min(Mathf.Min(a.position.y, b.position.y), Mathf.Min(c.position.y, Mathf.Min(e.position.y, f.position.y)));
                    float high = Mathf.Max(Mathf.Max(a.position.y, b.position.y), Mathf.Max(c.position.y, Mathf.Max(e.position.y, f.position.y)));
                    if (low < minY) minY = low;
                    if (high > maxY) maxY = high;
                }
            }

            // Skirts. Edge direction is chosen so the wall faces outward.
            for (int i = 0; i < cells; i++)
            {
                slot = Skirt(vertices, slot, Point(i, 0), Point(i + 1, 0));          // south
                slot = Skirt(vertices, slot, Point(i + 1, cells), Point(i, cells));  // north
                slot = Skirt(vertices, slot, Point(0, i + 1), Point(0, i));          // west
                slot = Skirt(vertices, slot, Point(cells, i), Point(cells, i + 1));  // east
            }

            // Every triangle owns its vertices, so the index buffer is the identity.
            for (int i = 0; i < indices.Length; i++) indices[i] = (ushort)i;

            yRange[0] = minY - skirtDepth;
            yRange[1] = maxY;
        }

        private int Height(int ix, int iz)
        {
            ix = ix < 0 ? 0 : ix >= mapWidth ? mapWidth - 1 : ix;
            iz = iz < 0 ? 0 : iz >= mapHeight ? mapHeight - 1 : iz;
            return heights[(mapHeight - 1 - iz) * mapWidth + ix];
        }

        /// <summary>
        /// Colour at a grid sample, from the real slope across a square window centred on it.
        /// Neighbours share most of their window, so colours change smoothly and form
        /// regions. Independent of vertical exaggeration.
        /// </summary>
        private Color32 GroundColor(int ix, int iz)
        {
            int half = slopeHalfWidth > stride ? slopeHalfWidth : stride;
            int xl = ix - half, xr = ix + half;
            int zl = iz - half, zr = iz + half;
            if (xl < 0) xl = 0;
            if (zl < 0) zl = 0;
            if (xr > mapWidth - 1) xr = mapWidth - 1;
            if (zr > mapHeight - 1) zr = mapHeight - 1;

            float hSW = Height(xl, zl), hSE = Height(xr, zl);
            float hNW = Height(xl, zr), hNE = Height(xr, zr);
            float gx = ((hSE + hNE) - (hSW + hNW)) / (2f * (xr - xl) * metersPerSampleX);
            float gz = ((hNW + hNE) - (hSW + hSE)) / (2f * (zr - zl) * metersPerSampleZ);
            float slope = Mathf.Sqrt(gx * gx + gz * gz);
            Color color = Color.Lerp(flatColor, baseColor, Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(flatTan * 0.5f, flatTan * 2.5f, slope)));
            return Color.Lerp(color, steepColor, Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(steepTan * 0.6f, steepTan * 1.4f, slope)));
        }

        /// <summary>Chunk-local position and colour of facet-grid corner (cx, cz).</summary>
        private Vertex Point(int cx, int cz)
        {
            int ix = originX + cx * stride;
            int iz = originZ + cz * stride;
            float elevation = heights[(mapHeight - 1 - iz) * mapWidth + ix];
            float y = (elevation - baseElevation) * yPerMeter;
            if (sinkDepth > 0f && ix > sinkX0 && ix < sinkX1 && iz > sinkZ0 && iz < sinkZ1) y -= sinkDepth;
            return new Vertex { position = new Vector3(cx * stride * cellX, y, cz * stride * cellZ), color = GroundColor(ix, iz) };
        }

        /// <summary>
        /// The two triangles of a facet cell, clockwise seen from above. The diagonal
        /// alternates in a checkerboard; MarsHeightmap.SampleFacetedY mirrors this rule.
        /// </summary>
        private void CellTriangles(int cx, int cz,
            out Vertex a, out Vertex b, out Vertex c, out Vertex d, out Vertex e, out Vertex f)
        {
            Vertex p00 = Point(cx, cz);
            Vertex p10 = Point(cx + 1, cz);
            Vertex p01 = Point(cx, cz + 1);
            Vertex p11 = Point(cx + 1, cz + 1);
            int globalX = originX / stride + cx;
            int globalZ = originZ / stride + cz;
            if (((globalX + globalZ) & 1) == 0)
            {
                a = p00; b = p01; c = p11;
                d = p00; e = p11; f = p10;
            }
            else
            {
                a = p00; b = p01; c = p10;
                d = p10; e = p01; f = p11;
            }
        }

        private static Vector3 FaceNormal(Vertex a, Vertex b, Vertex c)
        {
            return Vector3.Cross(b.position - a.position, c.position - a.position).normalized;
        }

        private static void Write(NativeArray<Vertex> vertices, int triangleSlot, Vertex a, Vertex b, Vertex c, Vector3 normal)
        {
            int i = triangleSlot * 3;
            a.normal = b.normal = c.normal = normal;
            vertices[i] = a;
            vertices[i + 1] = b;
            vertices[i + 2] = c;
        }

        private int Skirt(NativeArray<Vertex> vertices, int triangleSlot, Vertex p, Vertex q)
        {
            Vertex pLow = p, qLow = q;
            pLow.position.y -= skirtDepth;
            qLow.position.y -= skirtDepth;
            // Upward normal: a skirt seen through a gap is lit like the ground around it.
            Write(vertices, triangleSlot, p, q, qLow, Vector3.up);
            Write(vertices, triangleSlot + 1, p, qLow, pLow, Vector3.up);
            return triangleSlot + 2;
        }
    }
}
