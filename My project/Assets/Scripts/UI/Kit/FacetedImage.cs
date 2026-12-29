using UnityEngine;
using UnityEngine.UI;

namespace MarsTrainer.UI
{
    /// <summary>
    /// The shared panel shape (see <see cref="UiTheme"/>): one quad whose shape, two cut corners, hairline and
    /// light are drawn by the "Mars/UI Plate" shader, so it is sharp at any size and never needs a picture.
    /// </summary>
    public sealed class FacetedImage : Image
    {
        /// <summary>Solid: buttons and rows. Glass: large panels over a blurred view. Shade: a soft dark breath behind loose text.</summary>
        public enum Look { Solid, Glass, Shade }

        /// <summary>Use the colour's alpha as given.</summary>
        public bool KeepAlpha;

        private static readonly Material[] materials = new Material[3];
        private Look look;

        public Look Style
        {
            get { return look; }
            set { look = value; material = MaterialFor(value); SetVerticesDirty(); }
        }

        protected override void OnEnable()
        {
            base.OnEnable();
            material = MaterialFor(look);
        }

        private static Material MaterialFor(Look look)
        {
            int i = (int)look;
            if (materials[i] != null) return materials[i];
            Shader shader = Resources.Load<Shader>("Shaders/UiPlate");
            if (shader == null) return null;
            Material m = new Material(shader) { name = "UI Plate " + look, hideFlags = HideFlags.DontSave };
            m.SetFloat("_Cut", look == Look.Glass ? 18f : UiTheme.Cut);
            m.SetFloat("_Glass", look == Look.Glass ? 1f : 0f);
            m.SetFloat("_Shade", look == Look.Shade ? 1f : 0f);
            return materials[i] = m;
        }

        protected override void OnPopulateMesh(VertexHelper mesh)
        {
            mesh.Clear();
            Rect r = GetPixelAdjustedRect();
            Vector2 half = r.size * 0.5f, centre = r.center;
            Color fill = color;
            if (!KeepAlpha && r.width >= 140f && r.height >= 70f) fill.a *= UiTheme.PanelAlpha;
            UIVertex v = UIVertex.simpleVert;
            v.color = fill;
            for (int i = 0; i < 4; i++)
            {
                // One pixel beyond the plate, so its edge can fade out.
                Vector2 p = new Vector2(i == 0 || i == 3 ? -half.x - 1f : half.x + 1f, i < 2 ? -half.y - 1f : half.y + 1f);
                v.position = centre + p;
                v.uv0 = new Vector4(p.x, p.y, half.x, half.y);
                mesh.AddVert(v);
            }
            mesh.AddTriangle(0, 1, 2);
            mesh.AddTriangle(0, 2, 3);
        }
    }
}
