using System.Collections.Generic;
using MarsSurvival.Interaction;
using UnityEngine;
using UnityEngine.Rendering;

namespace MarsSurvival.Opening
{
    /// <summary>
    /// Draws every kind of surface in the game once, a few kinds a frame, through the game's own camera. The graphics
    /// card's programs are made the first time something is drawn with them, which otherwise freezes the first look at
    /// each new thing. The camera is told that nothing is out of view, so one place is enough.
    /// </summary>
    internal sealed class FirstDraw
    {
        private readonly Camera camera;
        private readonly int sees;
        private readonly List<List<Renderer>> kinds = new List<List<Renderer>>();
        private readonly List<Renderer> hidden = new List<Renderer>();
        private GameObject sample;
        private int next, some = 1;
        private float last;

        public bool Done { get { return next >= kinds.Count; } }

        public FirstDraw(Camera camera, int sees)
        {
            this.camera = camera; this.sees = sees;
            if (camera == null) return;
            // The gloves are only made when the mission starts.
            sample = new GameObject("Gloves, for their first drawing");
            sample.transform.position = camera.transform.position + camera.transform.forward * 3f;
            FirstPersonArms.Create(sample.transform);

            var byKind = new Dictionary<string, List<Renderer>>();
            foreach (Renderer r in Object.FindObjectsOfType<Renderer>())
            {
                if (!r.enabled || r.forceRenderingOff) continue;
                hidden.Add(r);
                var filter = r.GetComponent<MeshFilter>();
                Mesh mesh = filter != null ? filter.sharedMesh : r is SkinnedMeshRenderer skin ? skin.sharedMesh : null;
                string shape = r.GetType().Name + (mesh == null ? 0 : mesh.vertexAttributeCount) + r.shadowCastingMode;
                foreach (Material m in r.sharedMaterials)
                {
                    if (m == null) continue;
                    string kind = m.shader.name + "|" + string.Join(" ", m.shaderKeywords) + "|" + m.renderQueue + "|" + shape;
                    if (!byKind.TryGetValue(kind, out List<Renderer> list)) { byKind[kind] = list = new List<Renderer>(); kinds.Add(list); }
                    if (list.Count < 3) list.Add(r);
                }
            }
        }

        /// <summary>Shows the next few kinds for one frame: more at a time while they turn out to be ready already.</summary>
        public void Next()
        {
            if (camera == null) { next = kinds.Count; return; }
            float now = Time.realtimeSinceStartup, took = now - last;
            some = next == 0 || took > 0.25f ? 1 : took < 0.09f ? some * 4 : some;
            last = now;
            foreach (Renderer r in hidden) if (r != null) r.forceRenderingOff = true;
            for (int i = 0; i < some && next < kinds.Count; i++, next++)
                foreach (Renderer r in kinds[next]) if (r != null) r.forceRenderingOff = false;
            camera.cullingMask = sees;
            camera.cullingMatrix = Matrix4x4.Ortho(-600f, 600f, -600f, 600f, -600f, 600f) * camera.worldToCameraMatrix;
        }

        /// <summary>Everything back as it was; the whole view is drawn from here on.</summary>
        public void Finish()
        {
            foreach (Renderer r in hidden) if (r != null) r.forceRenderingOff = false;
            if (camera != null) { camera.ResetCullingMatrix(); camera.cullingMask = sees; }
            if (sample != null) Object.Destroy(sample);
        }
    }
}
