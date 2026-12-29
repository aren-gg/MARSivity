using UnityEngine;

namespace MarsSurvival.Interaction
{
    /// <summary>
    /// The materials of the suit's sleeves and gloves (Mars/Suit): woven cloth, lacquered and painted hard parts,
    /// rubber, and the dust they gather outdoors.
    /// </summary>
    public static class SuitMaterials
    {
        public const string Folder = "Astronaut";

        private static readonly Color White = new Color(0.93f, 0.93f, 0.95f), Orange = new Color(0.93f, 0.45f, 0.18f);

        /// <summary>A new material for a slot of the arms model, by its name in the file.</summary>
        public static Material For(string slot)
        {
            slot = Strip(slot);
            switch (slot)
            {
                //                                            colour, smooth, metal, creases, cloth, lacquer, worn, dust
                case "Accent": return Make(slot, Orange * 0.92f, 0.25f, 0f, 0.6f, 0.8f, 0f, 0f, 1f);
                case "Trim": return Make(slot, new Color32(0x3B, 0x3F, 0x46, 255), 0.5f, 0.35f, 0.06f, 0f, 0f, 1f, 0.9f);
                case "Glove": return Make(slot, new Color32(0x3A, 0x3B, 0x3F, 255), 0.3f, 0f, 0.7f, 0.6f, 0f, 0f, 0.35f);   // the palms rub themselves clean
                case "Pack": return Make(slot, Color.Lerp(new Color32(0xD6, 0xD3, 0xCB, 255), White, 0.25f), 0.35f, 0f, 0.15f, 0f, 0.25f, 0.5f, 0.9f);
                case "Under": return Make(slot, new Color32(0x2C, 0x2C, 0x30, 255), 0.28f, 0f, 0.55f, 0.55f, 0f, 0f, 0.8f);
                case "Strap": return Make(slot, new Color32(0x3C, 0x35, 0x2E, 255), 0.25f, 0f, 0.2f, 0.8f, 0f, 0f, 1f);
                case "Bronze": return Make(slot, new Color32(0x86, 0x6E, 0x50, 255), 0.55f, 0.75f, 0.05f, 0f, 0f, 1f, 0.9f);
                case "Flag Red": return Make(slot, new Color32(0xB4, 0x23, 0x2A, 255), 0.25f, 0f, 0.4f, 1f, 0f, 0f, 1f);
                case "Screen": return Make(slot, new Color(0.05f, 0.08f, 0.11f), 0.85f, 0f, 0f, 0f, 0f, 0f, 0.4f, new Color(0.37f, 0.83f, 1f) * 0.8f);
                default: return Make(slot, Color.Lerp(new Color32(0xE6, 0xE3, 0xDB, 255), White, 0.35f), 0.22f, 0f, 0.6f, 1f, 0f, 0f, 1f);   // "Suit" and any other white cloth
            }
        }

        private static string Strip(string name)
        {
            name = name.Replace(" (Instance)", "").Replace("Astronaut ", "");
            int dot = name.LastIndexOf('.');
            return dot > 0 && dot >= name.Length - 4 ? name.Substring(0, dot) : name;
        }

        private static Material Make(string name, Color color, float smoothness, float metallic, float creases, float cloth, float lacquer, float worn, float dust, Color? emission = null)
        {
            var m = new Material(Shader.Find("Mars/Suit")) { name = "Astronaut " + name };
            m.SetColor("_BaseColor", color);
            m.SetFloat("_Smoothness", smoothness); m.SetFloat("_Metallic", metallic);
            m.SetFloat("_BumpScale", creases); m.SetFloat("_DetailNormalMapScale", cloth);
            m.SetFloat("_ClearCoatMask", lacquer); m.SetFloat("_Parallax", worn); m.SetFloat("_DetailAlbedoMapScale", dust);
            m.SetColor("_EmissionColor", emission ?? Color.black);
            m.SetTexture("_BumpMap", Resources.Load<Texture2D>(Folder + "/suit_cloth"));
            m.SetTexture("_DetailNormalMap", Resources.Load<Texture2D>(Folder + "/suit_weave"));
            m.SetTexture("_DetailMask", Resources.Load<Texture2D>(Folder + "/suit_wear"));
            return m;
        }

        // How dusty the suit is: 0 clean, 1 after a long day out. The airlock blows most of it off.
        private static float dustiness = 0.25f;

        /// <summary>Gathers dust outdoors, faster on the move and in a storm; cleaned while the airlock changes its air.</summary>
        public static void Soil(Vector3 feet, bool outdoors, bool airlock, float speed, float storm, float dt)
        {
            if (airlock) dustiness = Mathf.MoveTowards(dustiness, 0.12f, dt * 0.35f);
            else if (outdoors) dustiness = Mathf.MoveTowards(dustiness, 1f, dt * (0.0008f + 0.0009f * Mathf.Min(speed, 8f) + 0.012f * storm));
            Shader.SetGlobalFloat("_MarsSuitDust", dustiness);
            Shader.SetGlobalVector("_MarsSuitFeet", feet);
        }
    }
}
