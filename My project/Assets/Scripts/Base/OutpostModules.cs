using System.Collections.Generic;
using MarsSurvival.World;
using UnityEngine;

namespace MarsSurvival.Base
{
    /// <summary>
    /// The outpost's modules, modelled in Blender (tools/blender/outpost_modules.py, exported to
    /// Assets/Resources/OutpostModules): one model per module and tunnel that is both the
    /// outside and the inside. Each is a closed printed shell whose inner face is the room's wall
    /// and ceiling, with the interior lining (deck, ribs, light coves, wainscot, door frames and
    /// lit signs) and the exterior kit (buttresses, ridge, berms, ID plates).
    ///
    /// Style: NASA printed habitats. The command hub is a MARSHA-style double shell (AI
    /// SpaceFactory, NASA 3D-Printed Habitat Challenge); the other modules are printed vaults
    /// after Mars Dune Alpha (ICON / BIG for NASA's CHAPEA). Inside, cyan marks information,
    /// amber marks the way and caution, warm white does the lighting.
    ///
    /// The models are authored in outpost-local metres around the game's floor rectangles, so
    /// the code-built furniture, tools, sliding doors and room logic fit inside unchanged. When
    /// the modules are present <see cref="MarsOutpostBuilder"/> stops drawing its own walls,
    /// roofs and tunnels. Each file holds a "&lt;piece&gt; solid" mesh (shell, end walls, tube,
    /// fins, berms, door frames), which gets a mesh collider, and a "&lt;piece&gt; trim" mesh.
    /// </summary>
    public static class OutpostModules
    {
        public const string ResourceFolder = "OutpostModules";

        private static readonly string[] Pieces =
        {
            "Hub", "Storage", "Utilities", "Greenhouse", "Airlock", "Tunnel0", "Tunnel1", "Tunnel2", "Tunnel3",
        };

        /// <summary>
        /// How the FBX files land in Unity: Blender's exporter plus Unity's importer turn the
        /// authored layout half a turn about the vertical, so it is turned back here.
        /// </summary>
        public static readonly Quaternion ImportFix = Quaternion.Euler(0f, 180f, 0f);

        /// <summary>True when the module models are in Resources (the hub is the one that must be there).</summary>
        public static bool Available => Resources.Load<GameObject>(ResourceFolder + "/Hub") != null;

        private static readonly Dictionary<string, Material> materials = new Dictionary<string, Material>();

        /// <summary>One loose piece (the sliding doors' leaf) with the modules' materials, or null if it is not there. Call after <see cref="Attach"/>.</summary>
        public static GameObject Piece(string name, Transform parent, List<Object> owned)
        {
            GameObject prefab = Resources.Load<GameObject>(ResourceFolder + "/" + name);
            if (prefab == null) return null;
            GameObject piece = Object.Instantiate(prefab, parent, false);
            piece.name = name;
            foreach (MeshRenderer renderer in piece.GetComponentsInChildren<MeshRenderer>()) Dress(renderer, owned);
            return piece;
        }

        private static void Dress(MeshRenderer renderer, List<Object> owned)
        {
            Material[] slots = renderer.sharedMaterials;
            for (int i = 0; i < slots.Length; i++) slots[i] = Material(materials, slots[i] != null ? slots[i].name : "", owned);
            renderer.sharedMaterials = slots;
        }

        /// <summary>Places every module under <paramref name="root"/>. Returns how many were found.</summary>
        public static int Attach(Transform root, List<Object> owned)
        {
            materials.Clear();
            int placed = 0;
            foreach (string name in Pieces)
            {
                GameObject prefab = Resources.Load<GameObject>(ResourceFolder + "/" + name);
                if (prefab == null) continue;
                GameObject module = Object.Instantiate(prefab, root, false);
                module.name = name + " module";
                module.transform.localPosition = Vector3.zero;
                module.transform.localRotation = ImportFix;
                module.transform.localScale = Vector3.one;
                foreach (MeshRenderer renderer in module.GetComponentsInChildren<MeshRenderer>())
                {
                    Dress(renderer, owned);
                    bool solid = renderer.gameObject.name.EndsWith(" solid");
                    renderer.shadowCastingMode = solid ? UnityEngine.Rendering.ShadowCastingMode.TwoSided
                        : UnityEngine.Rendering.ShadowCastingMode.On;
                    // The furniture is a mesh per part of the room ("Hub NE trim"). No sun reaches it, so it need not be drawn
                    // again into the shadow maps; the dome's ribs and the greenhouse, under glass, do cast.
                    bool furniture = renderer.gameObject.name.Split(' ').Length > 2;
                    if (furniture && name != "Greenhouse" && !renderer.gameObject.name.StartsWith("Hub high"))
                        renderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                    if (!solid) continue;
                    MeshFilter filter = renderer.GetComponent<MeshFilter>();
                    if (filter != null && filter.sharedMesh != null && filter.sharedMesh.isReadable)
                        renderer.gameObject.AddComponent<MeshCollider>().sharedMesh = filter.sharedMesh;
                }
                placed++;
            }
            return placed;
        }

        private static Material Material(Dictionary<string, Material> cache, string imported, List<Object> owned)
        {
            string key = Key(imported);
            if (cache.TryGetValue(key, out Material existing)) return existing;
            Material m;
            switch (key)
            {
                case "Shell Hull": m = Lit(key, Hex(0xDCD3C1), 0.42f, 0f); break;
                case "Shell Hull Grey": m = Lit(key, Hex(0xA9A297), 0.4f, 0f); break;
                case "Shell Accent Orange": case "Int Accent Orange": m = Lit(key, Hex(0xBE5220), 0.42f, 0f); break;
                case "Shell Accent Teal": case "Int Accent Teal": m = Lit(key, Hex(0x2B737A), 0.42f, 0f); break;
                case "Shell Accent Ochre": case "Int Accent Ochre": m = Lit(key, Hex(0xCB922C), 0.42f, 0f); break;
                case "Shell Accent Olive": case "Int Accent Olive": m = Lit(key, Hex(0x74823F), 0.42f, 0f); break;
                case "Shell Regolith": m = Lit(key, Hex(0x8E5748), 0.05f, 0f); break;
                case "Int Fabric": m = Lit(key, Hex(0xA99C88), 0.12f, 0f); break;
                case "Int Wood": m = Lit(key, Hex(0xA67B50), 0.4f, 0f); break;
                case "Int Timber": case "Int Slat": m = Lit(key, Hex(0xA87A4C), 0.38f, 0f); break;
                case "Int Quilt": m = Lit(key, Hex(0xC9C1B2), 0.12f, 0f); break;
                case "Int Cloth Orange": m = Lit(key, Hex(0xA94A26), 0.12f, 0f); break;
                case "Int Cloth Teal": m = Lit(key, Hex(0x2C666B), 0.12f, 0f); break;
                case "Int Cloth Slate": m = Lit(key, Hex(0x3C4552), 0.12f, 0f); break;
                case "Int Cloth Sand": m = Lit(key, Hex(0xA88E65), 0.12f, 0f); break;
                case "Int Perforated": m = Lit(key, Hex(0xCBC5B9), 0.3f, 0f); break;
                case "Int Panel Grey": m = Lit(key, Hex(0x83878C), 0.42f, 0f); break;
                case "Int Floor": m = Lit(key, Hex(0x7F7B75), 0.48f, 0f); break;
                case "Int Plastic": m = Lit(key, Hex(0x24272D), 0.42f, 0f); break;
                case "Int Brushed": m = Lit(key, Hex(0xA2A8AF), 0.62f, 0.85f); break;
                case "Int Copper": m = Lit(key, Hex(0xB0663A), 0.62f, 0.85f); break;
                case "Int Handrail": m = Lit(key, Hex(0xD19C1E), 0.5f, 0f); break;
                case "Int Cable Blue": m = Lit(key, Hex(0x2D5F8C), 0.4f, 0f); break;
                case "Int Cable Red": m = Lit(key, Hex(0x9A3829), 0.4f, 0f); break;
                case "Int Clear": m = Glass(key, new Color(0.74f, 0.84f, 0.88f, 0.16f), Color.black); break;
                case "Int Water": m = Lit(key, Hex(0x123A55), 0.88f, 0f, Hex(0x2E8FD6) * 0.35f); break;
                case "Int Display": m = Lit(key, Hex(0x05090C), 0.82f, 0f); break;
                case "Int Display Cyan": m = Lit(key, Color.black, 0.6f, 0f, Hex(0x49C6DC) * 0.95f); break;
                case "Int Display Green": m = Lit(key, Color.black, 0.6f, 0f, Hex(0x6CCB7A) * 0.9f); break;
                case "Int Display Amber": m = Lit(key, Color.black, 0.6f, 0f, Hex(0xF0AE48) * 0.95f); break;
                case "Int Display White": m = Lit(key, Color.black, 0.6f, 0f, Hex(0xD9E6EA) * 0.95f); break;
                case "Int Display Dim": m = Lit(key, Color.black, 0.6f, 0f, Hex(0x1B4650) * 0.7f); break;
                case "Int Light Cool": m = Lit(key, Color.black, 0.6f, 0f, Hex(0xE4F1FF) * 1.3f); break;
                case "Int Leaf": m = Lit(key, Hex(0x4F7A38), 0.3f, 0f); m.SetFloat("_BumpScale", 0.5f); break;
                case "Int Screen": m = Lit(key, Hex(0x06161B), 0.85f, 0f, Hex(0x3FB8C8) * 0.22f); break;
                case "Shell Printed Dark": m = Lit(key, Hex(0x8C8278), 0.1f, 0f); break;
                case "Int Printed": m = Lit(key, Hex(0xCFC4B4), 0.1f, 0f); break;
                case "Int Panel": m = Lit(key, Hex(0xCFC9BE), 0.4f, 0f); break;
                case "Int Deck": m = Lit(key, Hex(0x474B53), 0.5f, 0.7f); break;
                case "Int Rubber": m = Lit(key, Hex(0x1A1B1F), 0.1f, 0f); break;
                case "Int Hazard": m = Lit(key, Hex(0xE2A21B), 0.5f, 0f); break;
                case "Shell Gunmetal": m = Lit(key, Hex(0x3A3D44), 0.6f, 0.8f); break;
                case "Shell Steel": m = Lit(key, Hex(0x8E949C), 0.7f, 0.9f); break;
                case "Shell Window": m = Lit(key, Hex(0x0E141C), 0.92f, 0.2f, Hex(0xFFB468) * 0.42f); break;
                case "Shell Dome Glass": m = Glass(key, new Color(0.66f, 0.78f, 0.88f, 0.3f), Hex(0xCFE6FF) * 0.1f); break;
                case "Shell Greenhouse Glass": m = Glass(key, new Color(0.62f, 0.85f, 0.70f, 0.38f), Hex(0xCFF5D8) * 0.25f); break;
                case "Shell Solar": m = Lit(key, Hex(0x1C2A55), 0.8f, 0.4f); break;
                case "Shell Light Cyan": m = Lit(key, Color.black, 0.6f, 0f, Hex(0x3FE0FF) * 1.1f); break;
                case "Shell Light Amber": m = Lit(key, Color.black, 0.6f, 0f, Hex(0xFFB547) * 1.0f); break;
                case "Int Light Warm": m = Lit(key, Color.black, 0.6f, 0f, Hex(0xFFE9CF) * 1.5f); break;
                case "Shell Signal Red": m = Lit(key, Hex(0x6E1E22), 0.5f, 0f); break;
                case "Int Soil": m = Lit(key, Hex(0x3B2A22), 0.05f, 0f); break;
                default: m = Lit("Shell Printed", Hex(0xD8CFC2), 0.15f, 0f); break;   // printed basalt shell
            }
            if (key.EndsWith("Glass") || key == "Shell Window" || key == "Shell Solar") MarsPalette.Weathered(m, 0.45f);
            else if (key.StartsWith("Shell") && !key.StartsWith("Shell Light")) MarsPalette.Weathered(m, 0.8f, 0.7f, 0.25f);
            Finish(m, key);
            owned.Add(m);
            cache[key] = m;
            return m;
        }

        /// <summary>
        /// Turns on the shading baked into the models (u: how open to the room, v: how sharp an edge) and picks the
        /// surface drawn on top: 1 printed layers, 2 painted panel, 3 cloth, 4 deck plate, 5 loose soil, 6 wood,
        /// 8 timber along x, 9 upright timber, 10 brushed metal, 11 perforated sheet.
        /// </summary>
        private static void Finish(Material m, string key)
        {
            float pattern = 0f, wear = 0f;
            if (key.Contains("Printed")) pattern = 1f;
            else if (key == "Int Fabric") pattern = 3f;
            else if (key == "Int Deck" || key == "Int Rubber") { pattern = 4f; wear = 0.5f; }
            else if (key == "Shell Regolith") { pattern = 5f; m.SetFloat("_ClearCoatMask", 0f); m.SetFloat("_ClearCoatSmoothness", 0f); }
            else if (key == "Int Wood" || key == "Int Timber") { pattern = 8f; wear = 0f; }
            else if (key == "Int Slat") pattern = 9f;
            else if (key == "Int Quilt" || key.StartsWith("Int Cloth")) pattern = 3f;
            else if (key == "Int Perforated") pattern = 11f;
            else if (key == "Int Brushed" || key == "Int Copper" || key == "Shell Steel") pattern = 10f;
            else if (key == "Int Panel" || key == "Int Panel Grey" || key == "Int Floor") { pattern = 2f; wear = 0.12f; }
            else if (key.Contains("Accent") || key.Contains("Hull") || key.Contains("Gunmetal") || key == "Int Hazard" || key == "Int Handrail" || key == "Shell Signal Red") { pattern = 2f; wear = key.StartsWith("Shell") ? 0.9f : 0.45f; }
            if (key.Contains("Light") || key.Contains("Glass") || key == "Int Clear" || key.StartsWith("Int Display ")) return;
            m.SetColor("_SpecColor", new Color(1f, pattern, wear, 0f));
        }

        /// <summary>The Blender material name without importer suffixes such as " (Instance)" or ".001".</summary>
        private static string Key(string imported)
        {
            string name = imported.Replace(" (Instance)", "");
            int dot = name.LastIndexOf('.');
            if (dot > 0 && dot >= name.Length - 4) name = name.Substring(0, dot);
            return name.Trim();
        }

        private static Material Lit(string name, Color color, float smoothness, float metallic, Color? emission = null)
        {
            Material m = MarsPalette.CreateMatteMaterial(name, color);
            if (m.HasProperty("_Smoothness")) m.SetFloat("_Smoothness", smoothness);
            if (m.HasProperty("_Glossiness")) m.SetFloat("_Glossiness", smoothness);
            if (m.HasProperty("_Metallic")) m.SetFloat("_Metallic", metallic);
            if (smoothness >= 0.5f) MarsPalette.Glossy(m);
            if (emission.HasValue)
            {
                m.EnableKeyword("_EMISSION");
                m.SetColor("_EmissionColor", emission.Value);
                m.globalIlluminationFlags = MaterialGlobalIlluminationFlags.RealtimeEmissive;
            }
            return m;
        }

        private static Material Glass(string name, Color color, Color emission)
        {
            Material m = Lit(name, color, 0.9f, 0f, emission);
            if (m.HasProperty("_Surface"))
            {
                m.SetFloat("_Surface", 1f);
                m.SetFloat("_Blend", 0f);
                m.SetFloat("_SrcBlend", (float)UnityEngine.Rendering.BlendMode.SrcAlpha);
                m.SetFloat("_DstBlend", (float)UnityEngine.Rendering.BlendMode.OneMinusSrcAlpha);
                m.SetFloat("_ZWrite", 0f);
                m.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
                m.renderQueue = (int)UnityEngine.Rendering.RenderQueue.Transparent;
            }
            if (m.HasProperty("_BaseColor")) m.SetColor("_BaseColor", color);
            return m;
        }

        private static Color Hex(uint rgb)
        {
            return new Color32((byte)(rgb >> 16), (byte)(rgb >> 8), (byte)rgb, 255);
        }
    }
}
