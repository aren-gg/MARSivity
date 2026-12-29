using TMPro;
using UnityEngine;
using UnityEngine.UI;

namespace MarsTrainer.UI
{
    /// <summary>
    /// The type rules shared by every screen. Labels and titles are tracked capitals in Chakra Petch
    /// SemiBold; numbers are SemiBold; body text is Chakra Petch Medium. Text that stands
    /// on the world itself gets a dark outline (<see cref="Readable"/>).
    /// </summary>
    public static class UiStyle
    {
        // The type scale (reference pixels at 1920x1080). Nothing on screen is smaller than Label.
        public const float Label = 22f;     // labels, small print
        public const float Body = 26f;      // running text
        public const float Lead = 28f;      // messages, prompts, buttons
        public const float Heading = 32f;   // headings
        public const float Title = 54f;     // window titles
        public const float Display = 68f;   // the hero readout

        /// <summary>A key cap: the key's name in dark ink on a light chip.</summary>
        public static RectTransform KeyCap(Transform parent, string key, float height = 34f)
        {
            RectTransform cap = Rect("Key " + key, parent, 0f, 0f, 0f, 0f);
            FacetedImage face = cap.gameObject.AddComponent<FacetedImage>();
            face.KeepAlpha = true; face.color = UiTheme.Text; face.raycastTarget = false;
            TMP_Text text = Text(cap, key, height * 0.62f, UiTheme.Ink);
            text.alignment = TextAlignmentOptions.Center;
            text.rectTransform.anchorMax = Vector2.one;
            cap.sizeDelta = new Vector2(Mathf.Max(height, text.GetPreferredValues(key).x + height * 0.6f), height);
            return cap;
        }

        /// <summary>One line of text that shrinks (to Label size at the smallest) before it would be cut off.</summary>
        public static void OneLine(TMP_Text text, float size)
        {
            text.fontSize = size; text.enableWordWrapping = false; text.overflowMode = TextOverflowModes.Overflow;
            text.enableAutoSizing = size > Label; text.fontSizeMax = size; text.fontSizeMin = Mathf.Min(Label, size);
        }

        /// <summary>Changing a text's font drops its outline, so only change it when it is another font.</summary>
        private static void Strong(TMP_Text text) { if (text.font != UiTypeface.Strong) text.font = UiTypeface.Strong; }

        /// <summary>A title: SemiBold in normal case (capitals are kept for short labels only).</summary>
        public static void Titled(TMP_Text text)
        {
            Strong(text);
            text.fontStyle &= ~(FontStyles.UpperCase | FontStyles.Italic);
            text.characterSpacing = 0.5f;
        }

        /// <summary>A number readout: SemiBold, upright.</summary>
        public static void Readout(TMP_Text text)
        {
            Strong(text);
            text.fontStyle &= ~(FontStyles.Italic | FontStyles.UpperCase);
        }

        /// <summary>A label or title: SemiBold tracked capitals.</summary>
        public static void Caps(TMP_Text text, float spacing = 4f)
        {
            Strong(text);
            text.fontStyle |= FontStyles.UpperCase;
            text.characterSpacing = spacing;
        }

        private static readonly System.Collections.Generic.Dictionary<TMP_FontAsset, Material> outlined = new System.Collections.Generic.Dictionary<TMP_FontAsset, Material>();

        /// <summary>
        /// The dark outline that keeps floating HUD text readable over bright ground. All such text shares one
        /// material per font, so it is drawn together, and it can be set before the text is first shown.
        /// </summary>
        public static void Readable(TMP_Text text)
        {
            Material m;
            if (!outlined.TryGetValue(text.font, out m) || m == null)
            {
                m = new Material(text.font.material) { name = text.font.name + " outlined", hideFlags = HideFlags.DontSave };
                m.EnableKeyword(ShaderUtilities.Keyword_Outline);
                m.SetFloat(ShaderUtilities.ID_OutlineWidth, 0.17f);
                m.SetFloat(ShaderUtilities.ID_FaceDilate, 0.08f);
                m.SetColor(ShaderUtilities.ID_OutlineColor, new Color(0.04f, 0.047f, 0.055f, 0.8f));
                outlined[text.font] = m;
            }
            text.fontSharedMaterial = m;
        }

        private static TMP_Text Text(RectTransform parent, string value, float size, Color color)
        {
            TextMeshProUGUI text = Rect("Text", parent, 0f, 0f, 0f, 1f).gameObject.AddComponent<TextMeshProUGUI>();
            text.font = UiTypeface.Strong;
            text.text = value;
            text.fontSize = size;
            text.color = color;
            text.alignment = TextAlignmentOptions.MidlineLeft;
            text.enableWordWrapping = false;
            text.overflowMode = TextOverflowModes.Overflow;
            text.raycastTarget = false;
            return text;
        }

        private static RectTransform Rect(string name, Transform parent, float x0, float y0, float x1, float y1)
        {
            RectTransform rect = new GameObject(name, typeof(RectTransform)).GetComponent<RectTransform>();
            rect.SetParent(parent, false);
            rect.anchorMin = new Vector2(x0, y0); rect.anchorMax = new Vector2(x1, y1);
            rect.offsetMin = rect.offsetMax = Vector2.zero;
            return rect;
        }
    }
}
