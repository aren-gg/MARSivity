using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace MarsSurvival.Vehicles
{
    /// <summary>
    /// Puts the crew rover together from its parts (Resources/Rover/Rover.fbx, from tools/blender/rover.py) and moves
    /// them: the body on its springs, and at each wheel two wishbones, a coil-over, a steering rod, a hub and a tyre that
    /// flattens on the ground. Sizes are in metres; the origin is on the ground between the wheels and +Z is forward.
    /// The mounting points below are the ones the parts were drawn for: change them in both places.
    /// </summary>
    public static class MarsRoverModel
    {
        public const float WheelRadius = 0.62f;
        public const float WheelBase = 3.5f;   // front axle to rear axle
        public const float Track = 2.9f;       // left wheel centre to right wheel centre

        // At the right-hand wheels: x out from the middle, y up, z forward of the axle. Outer points are measured from the wheel's centre height.
        private static readonly Vector3 LowerIn = new Vector3(0.52f, 0.60f, 0f), LowerOut = new Vector3(1.15f, -0.15f, 0f);
        private static readonly Vector3 UpperIn = new Vector3(0.60f, 0.88f, 0f), UpperOut = new Vector3(1.13f, 0.20f, 0f);
        private static readonly Vector3 TieIn = new Vector3(0.50f, 0.66f, 0.26f), TieOut = new Vector3(1.13f, 0.02f, 0.26f);
        private static readonly Vector3 CoilTop = new Vector3(0.70f, 1.10f, 0f);
        private const float CoilOnArm = 0.66f, CoilFoot = 0.045f, SpringSeat = 0.09f, SpringRoom = 0.125f, SpringLength = 0.34f;

        /// <summary>What moves at one wheel.</summary>
        public sealed class Corner
        {
            internal float side, axle;                 // -1 left, 1 right; metres ahead of the middle
            internal Transform lower, upper, damper, piston, spring, tie, knuckle;
            internal Material[] tyre;
            internal Material blur;
            internal Renderer blurDisc;
        }

        /// <summary>Along the steering column, toward the driver.</summary>
        public static readonly Vector3 ColumnAxis = new Vector3(0f, 0.08f, -0.20f).normalized;

        public sealed class Parts
        {
            /// <summary>Front-left, front-right, rear-left, rear-right. Steering turns these; suspension moves them up and down.</summary>
            public Transform[] wheelPivots = new Transform[4];
            /// <summary>The spinning part of each wheel, a child of its pivot.</summary>
            public Transform[] wheelSpin = new Transform[4];
            public Corner[] corners = new Corner[4];
            /// <summary>Holds the body and wheels; wheel pivots are placed in its space.</summary>
            public Transform model;
            /// <summary>Wheel centre positions at rest, in the rover's local space.</summary>
            public Vector3[] wheelRest = new Vector3[4];
            public Transform headlightAnchor;
            /// <summary>The body on its springs, pivoting at axle height.</summary>
            public Transform body;
            /// <summary>The camera head on the mast, the dish, the whip aerials.</summary>
            public Transform mast, dish;
            public Transform[] whips = new Transform[2];
            /// <summary>The driver's yoke, at the end of its column. Turns about <see cref="ColumnAxis"/>.</summary>
            public Transform yoke;
            public GameObject driver;
            public Material lamps, tail, cabin, inside, seats;
        }

        private sealed class Shop
        {
            public GameObject prefab;
            public readonly Dictionary<string, Material> made = new Dictionary<string, Material>();
            public List<Object> owned;
        }

        public static Parts Build(Transform root, List<Object> owned)
        {
            var shop = new Shop { prefab = Resources.Load<GameObject>("Rover/Rover"), owned = owned };
            var parts = new Parts { model = Group("Model", root) };
            var near = new List<Renderer>(); var middle = new List<Renderer>(); var far = new List<Renderer>();

            parts.body = Group("Sprung body", parts.model);
            parts.body.localPosition = Vector3.up * WheelRadius;
            Transform hull = Group("Hull", parts.body);
            hull.localPosition = Vector3.down * WheelRadius;
            near.Add(Part(shop, "Body", hull)); middle.Add(Part(shop, "Body_1", hull)); far.Add(Part(shop, "Body_2", hull));
            foreach (var list in new[] { near, middle, far }) list.Add(Part(shop, "Glass", hull));
            Renderer driver = Part(shop, "Driver", hull);
            parts.driver = driver.transform.parent.gameObject;
            parts.driver.SetActive(false);
            near.Add(driver); middle.Add(driver);

            parts.mast = Group("Mast head", hull); parts.mast.localPosition = new Vector3(0f, 2.745f, 0.86f);
            parts.dish = Group("Dish", hull); parts.dish.localPosition = new Vector3(0.62f, 2.53f, -1.95f);
            foreach (string name in new[] { "Mast", "MastGlass" }) { Renderer r = Part(shop, name, parts.mast); near.Add(r); middle.Add(r); }
            parts.yoke = Group("Yoke", hull); parts.yoke.localPosition = new Vector3(-0.43f, 1.52f, 1.60f);
            Renderer yoke = Part(shop, "Yoke", parts.yoke); near.Add(yoke); middle.Add(yoke);
            Renderer dish = Part(shop, "Dish", parts.dish); near.Add(dish); middle.Add(dish);
            for (int i = 0; i < 2; i++)
            {
                parts.whips[i] = Group("Aerial", hull); parts.whips[i].localPosition = new Vector3(i == 0 ? -0.72f : -0.84f, i == 0 ? 2.33f : 2.27f, i == 0 ? -1.98f : -1.55f);
                near.Add(Part(shop, "Whip", parts.whips[i]));
            }

            string[] names = { "Wheel Front Left", "Wheel Front Right", "Wheel Rear Left", "Wheel Rear Right" };
            for (int i = 0; i < 4; i++)
            {
                float side = i % 2 == 0 ? -1f : 1f, z = i < 2 ? WheelBase * 0.5f : -WheelBase * 0.5f;
                Quaternion turned = side < 0f ? Quaternion.Euler(0f, 180f, 0f) : Quaternion.identity;   // everything is drawn for the right-hand side
                var c = parts.corners[i] = new Corner { side = side, axle = z };
                parts.wheelRest[i] = new Vector3(side * Track * 0.5f, WheelRadius, z);
                Transform pivot = parts.wheelPivots[i] = Group(names[i], parts.model);
                pivot.localPosition = parts.wheelRest[i];
                parts.wheelSpin[i] = Group("Spin", pivot);
                c.knuckle = Group("Knuckle", pivot); c.knuckle.localRotation = turned;
                Transform rim = Group("Rim", parts.wheelSpin[i]); rim.localRotation = turned;
                near.Add(Part(shop, "Knuckle", c.knuckle)); middle.Add(Part(shop, "Knuckle_1", c.knuckle)); far.Add(middle[middle.Count - 1]);

                // Each tyre has its own materials, which know where it touches the ground.
                var wheels = new[] { Part(shop, "Wheel", rim), Part(shop, "Wheel_1", rim), Part(shop, "Wheel_2", rim) };
                near.Add(wheels[0]); middle.Add(wheels[1]); far.Add(wheels[2]);
                var own = new Dictionary<Material, Material>();
                foreach (Renderer w in wheels)
                {
                    Material[] slots = w.sharedMaterials;
                    for (int k = 0; k < slots.Length; k++)
                    {
                        if (slots[k] != shop.made["Tread"] && slots[k] != shop.made["Mesh"]) continue;
                        if (!own.TryGetValue(slots[k], out Material m)) { own[slots[k]] = m = new Material(slots[k]); owned.Add(m); }
                        slots[k] = m;
                    }
                    w.sharedMaterials = slots;
                }
                c.tyre = new List<Material>(own.Values).ToArray();
                c.blurDisc = Part(shop, "WheelBlur", c.knuckle);
                c.blur = new Material(c.blurDisc.sharedMaterial); owned.Add(c.blur); c.blurDisc.sharedMaterial = c.blur;
                near.Add(c.blurDisc); middle.Add(c.blurDisc);

                foreach (string name in new[] { "LowerArm", "UpperArm", "Damper", "Piston", "Spring", "TieRod" })
                {
                    Transform t = Group(name, parts.model); Renderer r = Part(shop, name, t); near.Add(r); middle.Add(r);
                    if (name == "LowerArm") c.lower = t; else if (name == "UpperArm") c.upper = t; else if (name == "Damper") c.damper = t;
                    else if (name == "Piston") c.piston = t; else if (name == "Spring") c.spring = t; else c.tie = t;
                }
            }
            parts.lamps = shop.made["Lamp"]; parts.tail = shop.made["Tail Lamp"]; parts.cabin = shop.made["Cabin Light"]; parts.inside = shop.made["Interior"]; parts.seats = shop.made["Seat"];

            Transform lamp = parts.headlightAnchor = Group("Headlights", parts.model);
            lamp.localPosition = new Vector3(0f, 2.5f, 2.8f);

            var lods = parts.model.gameObject.AddComponent<LODGroup>();
            lods.SetLODs(new[] { new LOD(0.16f, near.ToArray()), new LOD(0.045f, middle.ToArray()), new LOD(0.004f, far.ToArray()) });
            lods.RecalculateBounds();
            Pose(parts);
            return parts;
        }

        /// <summary>Hangs the wishbones, coil-overs and steering rods between the body and wherever the wheels are now.</summary>
        public static void Pose(Parts parts)
        {
            Matrix4x4 body = parts.model.worldToLocalMatrix * parts.body.localToWorldMatrix * Matrix4x4.Translate(Vector3.down * WheelRadius);
            for (int i = 0; i < 4; i++)
            {
                Corner c = parts.corners[i];
                Transform pivot = parts.wheelPivots[i];
                // The steering turns the wheel about its own centre; the ball joints sit close to that line and stay put.
                Vector3 On(Vector3 p) => body.MultiplyPoint3x4(new Vector3(p.x * c.side, p.y, c.axle + p.z * c.side));
                Vector3 Hub(Vector3 p) => new Vector3(p.x * c.side, pivot.localPosition.y + p.y, c.axle + p.z * c.side);
                Vector3 ahead = new Vector3(0f, 0f, c.side);
                Vector3 a = On(LowerIn), b = Hub(LowerOut);
                Along(c.lower, a, b, ahead);
                Along(c.upper, On(UpperIn), Hub(UpperOut), ahead);
                Vector3 steered = pivot.localPosition + pivot.localRotation * new Vector3((TieOut.x - Track * 0.5f) * c.side, TieOut.y, TieOut.z * c.side);
                Along(c.tie, On(TieIn), steered, ahead);
                Vector3 foot = Vector3.Lerp(a, b, CoilOnArm) + Vector3.up * CoilFoot, top = On(CoilTop), axis = top - foot;
                float length = axis.magnitude; axis /= length;
                Quaternion up = Quaternion.LookRotation(Vector3.ProjectOnPlane(ahead, axis), axis);
                c.damper.localPosition = foot; c.damper.localRotation = up;
                c.piston.localPosition = top; c.piston.localRotation = up;
                c.spring.localPosition = foot + axis * SpringSeat; c.spring.localRotation = up;
                c.spring.localScale = new Vector3(1f, Mathf.Max(0.2f, (length - SpringRoom) / SpringLength), 1f);
            }
        }

        private static readonly int ContactId = Shader.PropertyToID("_Contact"), UpId = Shader.PropertyToID("_Up"), AxleId = Shader.PropertyToID("_Axle"), SpeedId = Shader.PropertyToID("_Speed");

        /// <summary>Tells a tyre where the ground is, how far it is squeezed and how fast it turns (0 to 1, for the blur).</summary>
        public static void Tyre(Parts parts, int wheel, Vector3 ground, float squeezed, float blur)
        {
            Corner c = parts.corners[wheel];
            Transform pivot = parts.wheelPivots[wheel];
            Vector3 up = parts.model.up, axle = pivot.right;
            Vector3 contact = pivot.position + Vector3.ProjectOnPlane(ground - pivot.position, axle);   // under the middle of the tyre
            foreach (Material m in c.tyre)
            {
                m.SetVector(ContactId, new Vector4(contact.x, contact.y, contact.z, 1f));
                m.SetVector(UpId, new Vector4(up.x, up.y, up.z, squeezed));
                m.SetVector(AxleId, axle);
                m.SetFloat(SpeedId, blur);
            }
            c.blurDisc.enabled = blur > 0.02f;
            c.blur.SetFloat(SpeedId, blur);
        }

        /// <summary>Lays a part drawn along +x from a to b, stretching it the last few millimetres.</summary>
        private static void Along(Transform t, Vector3 a, Vector3 b, Vector3 ahead)
        {
            Vector3 right = b - a; float length = right.magnitude; right /= length;
            Vector3 up = Vector3.Cross(ahead, right).normalized;
            t.localPosition = a; t.localRotation = Quaternion.LookRotation(Vector3.Cross(right, up), up);
            if (t.childCount > 0) t.localScale = new Vector3(length / Drawn(t.name), 1f, 1f);
        }

        private static float Drawn(string part)
        {
            Vector3 a = part == "LowerArm" ? LowerIn : part == "UpperArm" ? UpperIn : TieIn, b = part == "LowerArm" ? LowerOut : part == "UpperArm" ? UpperOut : TieOut;
            return Vector2.Distance(a, new Vector2(b.x, b.y + WheelRadius));
        }

        // ------------------------------------------------------------------ parts and finishes

        private static Transform Group(string name, Transform parent)
        {
            Transform t = new GameObject(name).transform;
            t.SetParent(parent, false);
            return t;
        }

        private static Renderer Part(Shop shop, string name, Transform parent)
        {
            Transform source = shop.prefab.transform.Find(name);
            Transform root = shop.prefab.transform;
            var holder = Group(name, parent);
            var part = new GameObject(name + " mesh");
            part.transform.SetParent(holder, false);
            // Blender's axes to the game's, as for every other model here.
            part.transform.localRotation = Base.OutpostModules.ImportFix * Quaternion.Inverse(root.rotation) * source.rotation;
            part.transform.localScale = source.lossyScale;
            part.AddComponent<MeshFilter>().sharedMesh = source.GetComponent<MeshFilter>().sharedMesh;
            var r = part.AddComponent<MeshRenderer>();
            Material[] slots = source.GetComponent<MeshRenderer>().sharedMaterials;
            bool clear = false;
            for (int i = 0; i < slots.Length; i++)
            {
                string slot = slots[i].name;
                if (!shop.made.TryGetValue(slot, out Material m)) { shop.made[slot] = m = Finish(slot); shop.owned.Add(m); }
                clear |= slot == "Glass" || slot == "Lens" || slot == "Blur";
                slots[i] = m;
            }
            r.sharedMaterials = slots;
            if (clear) r.shadowCastingMode = ShadowCastingMode.Off;
            return r;
        }

        private static Color32 C(int hex) { return new Color32((byte)(hex >> 16), (byte)(hex >> 8), (byte)hex, 255); }

        private static Material Finish(string slot)
        {
            const int Paint = 0, Brushed = 1, Foil = 2, Cloth = 3, Solar = 4, Wire = 5, Glass = 6, Mirror = 7, Label = 8, Blur = 9;
            switch (slot)
            {
                case "Paint": return Make(slot, Paint, C(0xDEDAD0), 0.42f, 0f, 0.75f, 0.40f, 1f);
                case "Accent": return Make(slot, Paint, C(0xC9491F), 0.42f, 0f, 0.7f, 0.45f, 1f);
                case "Dark": return Make(slot, Paint, C(0x2E3238), 0.42f, 0.1f, 0.15f, 0.32f, 1f);
                case "Alloy": return Make(slot, Brushed, C(0xB4B2AE), 0.62f, 0.92f, 0f, 0f, 0.9f);
                case "Steel": return Make(slot, Brushed, C(0x55575B), 0.52f, 0.85f, 0f, 0.4f, 0.9f);
                case "Tread": return Make(slot, Brushed, C(0x9A958D), 0.5f, 0.9f, 0f, 1f, 1f);
                case "Mesh":
                    Material mesh = Make(slot, Wire, C(0x8A8782), 0.55f, 0.9f, 0f, 0f, 0.8f, "Rover/rover_weave");
                    mesh.SetFloat("_Cull", (float)CullMode.Off); mesh.SetFloat("_Cover", 1f);
                    return mesh;
                case "Foil": return Make(slot, Foil, C(0xD9A24A), 0.82f, 1f, 0f, 0f, 0.75f, "Rover/rover_crinkle");
                case "Cloth": return Make(slot, Cloth, C(0xDAD6CB), 0.2f, 0f, 0f, 0f, 1f, "Astronaut/suit_cloth");
                case "Rubber": return Make(slot, Paint, C(0x222327), 0.3f, 0f, 0f, 0f, 1f);
                case "Radiator": return Make(slot, Paint, C(0xECEBE6), 0.5f, 0f, 0.2f, 0.2f, 0.7f);
                case "Solar": return Make(slot, Solar, C(0x0C1430), 0.55f, 0.3f, 1f, 0f, 0.6f);
                case "Interior": return Make(slot, Paint, C(0x8D8980), 0.3f, 0f, 0f, 0f, 0f);
                case "Seat": return Make(slot, Cloth, C(0x54443A), 0.25f, 0f, 0f, 0f, 0f, "Astronaut/suit_cloth");
                case "Visor": return Make(slot, Mirror, new Color(0.62f, 0.47f, 0.27f), 0.95f, 0.9f, 0f, 0f, 0.8f);
                case "Lamp": return Make(slot, Paint, C(0xE8E4DA), 0.8f, 0f, 0f, 0f, 0.2f);
                case "Tail Lamp": return Make(slot, Paint, C(0x4A0A08), 0.8f, 0f, 1f, 0f, 0.4f, null, new Color(1f, 0.12f, 0.07f) * 0.35f);
                case "Amber": return Make(slot, Paint, C(0x6A3408), 0.8f, 0f, 1f, 0f, 0.4f, null, new Color(1f, 0.55f, 0.12f) * 0.5f);
                case "Screen": return Make(slot, Paint, C(0x0A1216), 0.85f, 0f, 0.8f, 0f, 0f, null, new Color(0.30f, 0.72f, 0.86f) * 0.5f);
                case "Cabin Light": return Make(slot, Paint, C(0xFFF2DE), 0.4f, 0f, 0f, 0f, 0f, null, new Color(1f, 0.84f, 0.62f) * 0.8f);
                case "Glass": return Clear(Make(slot, Glass, C(0x1B2226), 0.95f, 0f, 0f, 0f, 1f), 0.42f, 3000);
                case "Lens": return Clear(Make(slot, Glass, C(0x1B2226), 0.95f, 0f, 0f, 0f, 1f), 0.10f, 2990);
                case "Blur":
                    Material blur = Clear(Make(slot, Blur, C(0x8E8C88), 0.45f, 0.6f, 0f, 0f, 1f), 0f, 2980, BlendMode.SrcAlpha);
                    blur.SetFloat("_Cull", (float)CullMode.Off);
                    return blur;
                case "Decal":
                    return Clear(Make(slot, Label, Color.white, 0.35f, 0f, 0f, 0f, 1f, "Rover/rover_decals"), 0f, 2460, BlendMode.SrcAlpha);
                default: return Make(slot, Paint, C(0x8A8A8A), 0.4f, 0f, 0f, 0.5f, 1f);
            }
        }

        private static Material Make(string name, int kind, Color color, float smoothness, float metallic, float coat, float worn, float dust, string map = null, Color? light = null)
        {
            var m = new Material(Shader.Find("Mars/Rover")) { name = "Rover " + name };
            m.SetFloat("_Kind", kind); m.SetColor("_BaseColor", color); m.SetFloat("_Smoothness", smoothness); m.SetFloat("_Metallic", metallic);
            m.SetFloat("_Coat", coat); m.SetFloat("_Worn", worn); m.SetFloat("_Dust", dust); m.SetColor("_EmissionColor", light ?? Color.black);
            if (map != null) m.SetTexture("_Map", Resources.Load<Texture2D>(map));
            m.SetTexture("_Wear", Resources.Load<Texture2D>("Astronaut/suit_wear"));
            return m;
        }

        private static Material Clear(Material m, float tint, int queue, BlendMode source = BlendMode.One)
        {
            m.SetFloat("_Tint", tint); m.SetFloat("_ZWrite", 0f);
            m.SetFloat("_Src", (float)source); m.SetFloat("_Dst", (float)BlendMode.OneMinusSrcAlpha);
            m.renderQueue = queue;
            return m;
        }
    }
}
