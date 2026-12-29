using System.Collections.Generic;
using UnityEngine;

namespace MarsWeather
{
    /// <summary>
    /// Put this on a point or spot light to make its light show in the air at night: a beam in the haze
    /// (HeightFog.shader) and lit dust (SoftDust and GroundDust). MarsLamps.hlsl holds the shader side.
    /// Lights without it, such as the lamps indoors, leave the air dark.
    /// </summary>
    [RequireComponent(typeof(Light)), DefaultExecutionOrder(300)]
    public sealed class LightHaze : MonoBehaviour
    {
        private const int Most = 8;   // MARS_LAMPS in MarsLamps.hlsl
        private static readonly List<LightHaze> all = new List<LightHaze>();
        private static readonly Vector4[] positions = new Vector4[Most], directions = new Vector4[Most], colors = new Vector4[Most];

        [Tooltip("Metres the light carries in the air.")]
        public float reach = 30f;
        [Tooltip("Brightness in the air, relative to the light itself.")]
        public float strength = 1f;
        [Tooltip("Where the lamps are, in local space, when one light stands for several.")]
        public Vector3[] lamps = { Vector3.zero };

        private Light source;

        private void OnEnable() { source = GetComponent<Light>(); all.Add(this); }

        private void OnDisable()
        {
            all.Remove(this);
            if (all.Count == 0) Shader.SetGlobalFloat("_MarsLampCount", 0f);
        }

        private void LateUpdate() { if (all[0] == this) Show(); }

        private static void Show()
        {
            int count = 0;
            for (int i = 0; i < all.Count; i++)
            {
                LightHaze h = all[i];
                if (!h.source.isActiveAndEnabled) continue;
                Color color = h.source.color.linear * (h.source.intensity * h.strength / h.lamps.Length);
                bool spot = h.source.type == LightType.Spot;
                float outer = spot ? Mathf.Cos(h.source.spotAngle * 0.5f * Mathf.Deg2Rad) : -3f;
                float inner = spot ? Mathf.Cos(h.source.innerSpotAngle * 0.5f * Mathf.Deg2Rad) : -2f;
                Vector3 forward = h.transform.forward;
                for (int k = 0; k < h.lamps.Length && count < Most; k++, count++)
                {
                    Vector3 at = h.transform.TransformPoint(h.lamps[k]);
                    positions[count] = new Vector4(at.x, at.y, at.z, h.reach);
                    directions[count] = new Vector4(forward.x, forward.y, forward.z, outer);
                    colors[count] = new Vector4(color.r, color.g, color.b, inner);
                }
            }
            Shader.SetGlobalFloat("_MarsLampCount", count);
            Shader.SetGlobalVectorArray("_MarsLampPosition", positions);
            Shader.SetGlobalVectorArray("_MarsLampDirection", directions);
            Shader.SetGlobalVectorArray("_MarsLampColor", colors);
        }
    }
}
