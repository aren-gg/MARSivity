using MarsSurvival.Tools;
using MarsSurvival.World;
using UnityEngine;
using UnityEngine.Rendering;

namespace MarsSurvival.Base
{
    /// <summary>
    /// What happens between the airlock's two doors: one shuts behind you, the light over the other is red, a
    /// beacon turns and the vents hiss while the air is changed, then the light goes green and the door lets
    /// you through. Turning back opens the first door again.
    /// </summary>
    public sealed class AirlockSequence : MonoBehaviour
    {
        public const float Seconds = 1.7f;
        private static readonly Color Red = new Color(1f, 0.10f, 0.06f), Green = new Color(0.20f, 1f, 0.45f), Amber = new Color(1f, 0.55f, 0.12f);

        private MarsOutpost outpost;
        private MarsOutpostDoor inner, outer, from;   // from: the door the astronaut came in by
        private Renderer innerLamp, outerLamp, dome;
        private Light sweep;
        private Material dark;
        private MaterialPropertyBlock look;
        private float left;

        /// <summary>The air is being changed.</summary>
        public bool Cycling { get { return left > 0f; } }

        public void Init(MarsOutpost home)
        {
            outpost = home;
            foreach (MarsOutpostDoor door in home.GetComponentsInChildren<MarsOutpostDoor>())
            {
                if (door.partner == null) continue;
                if (home.transform.InverseTransformPoint(door.transform.position).z < 15f) inner = door; else outer = door;
            }
            if (inner == null || outer == null) { enabled = false; return; }
            look = new MaterialPropertyBlock();
            dark = MarsPalette.CreateMatteMaterial("Airlock lamp", new Color(0.12f, 0.12f, 0.14f));
            dark.EnableKeyword("_EMISSION");
            innerLamp = Piece(PrimitiveType.Cube, new Vector3(0f, 2.28f, 13.36f), new Vector3(0.7f, 0.05f, 0.05f));
            outerLamp = Piece(PrimitiveType.Cube, new Vector3(0f, 2.24f, 16.64f), new Vector3(0.7f, 0.05f, 0.05f));
            dome = Piece(PrimitiveType.Sphere, new Vector3(1.57f, 2.06f, 15f), Vector3.one * 0.09f);   // on the middle rib
            sweep = new GameObject("Airlock beacon light").AddComponent<Light>();
            sweep.transform.SetParent(home.transform, false);
            sweep.transform.localPosition = new Vector3(1.3f, 2.08f, 15f);
            sweep.type = LightType.Spot;
            sweep.spotAngle = 75f;
            sweep.range = 5f;
            sweep.color = Amber;
            sweep.cullingMask = ~(1 << MarsTerrainInset.GroundLayer);
            sweep.enabled = false;
        }

        private Renderer Piece(PrimitiveType shape, Vector3 at, Vector3 size)
        {
            GameObject go = GameObject.CreatePrimitive(shape);
            go.name = "Airlock lamp";
            DestroyImmediate(go.GetComponent<Collider>());
            go.transform.SetParent(outpost.transform, false);
            go.transform.localPosition = at;
            go.transform.localScale = size;
            var view = go.GetComponent<MeshRenderer>();
            view.sharedMaterial = dark;
            view.shadowCastingMode = ShadowCastingMode.Off;
            return view;
        }

        private void Update()
        {
            Transform viewer = MarsOutpost.Viewer;
            bool within = false;
            if (viewer != null)
            {
                Vector3 p = outpost.transform.InverseTransformPoint(viewer.position);
                within = Mathf.Abs(p.x) < 1.8f && p.z > 13.3f && p.z < 16.7f && Mathf.Abs(p.y) < 4f;
            }
            if (!within) { from = null; End(); }
            else if (inner.Opening || outer.Opening)
            {
                // Standing in an open door: the other one waits until the air has been changed.
                MarsOutpostDoor open = inner.Opening ? inner : outer;
                if (from != open) End();
                if (!open.partner.Locked && from != open) { from = open; open.partner.Locked = true; }
            }
            else if (from != null && from.partner.Locked && left <= 0f && from.Open01 <= 0.001f)
            {
                left = Seconds;
                MarsSoundscape.At("clunk", from.transform.position + Vector3.up, 0.7f);
                MarsSoundscape.At("vent", outpost.transform.TransformPoint(new Vector3(0f, 0.3f, 15f)), 0.8f);
            }

            if (left > 0f)
            {
                left -= Time.deltaTime;
                if (left > 0.7f && Time.deltaTime > 0f)
                    for (int side = -1; side <= 1; side += 2)
                        MarsGroundDust.Mist(outpost.transform.TransformPoint(new Vector3(side * 1.5f, 0.45f, 15f + Random.Range(-0.7f, 0.7f))), outpost.transform.TransformDirection(new Vector3(-side, 0.35f, 0f)) * 0.5f);
                if (left <= 0f)
                {
                    from.partner.Locked = false;
                    MarsSoundscape.At("clunk", from.partner.transform.position + Vector3.up, 0.5f);
                }
            }
            sweep.enabled = left > 0f;
            sweep.intensity = 14f;
            sweep.transform.localRotation = Quaternion.Euler(28f, Time.time * 260f, 0f);
            Glow(innerLamp, Shut(inner) ? Red : Green, 1.5f);
            Glow(outerLamp, Shut(outer) ? Red : Green, 1.5f);
            Glow(dome, Amber, left > 0f ? 1.1f : 0.22f);
        }

        private static bool Shut(MarsOutpostDoor door) { return door.Locked || door.partner.Open01 > 0.001f; }

        private void End()
        {
            left = 0f;
            inner.Locked = outer.Locked = false;
        }

        private void Glow(Renderer lamp, Color color, float strength)
        {
            look.SetColor("_EmissionColor", color * strength);
            lamp.SetPropertyBlock(look);
        }

        private void OnDestroy() { if (dark != null) Destroy(dark); }
    }
}
