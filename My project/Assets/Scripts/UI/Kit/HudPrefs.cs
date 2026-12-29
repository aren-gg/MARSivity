using System;
using UnityEngine;

namespace MarsTrainer.UI
{
    /// <summary>The saved size of everything on the walking screen, text included, 80-200%. Stored in PlayerPrefs.</summary>
    public static class HudPrefs
    {
        public const float Min = 0.8f, Max = 2f, Step = 0.1f;
        private const string Key = "hud.scale";
        private static bool loaded;
        private static float scale = 1f;

        public static event Action Changed;

        public static float Scale
        {
            get
            {
                if (!loaded) { loaded = true; scale = Mathf.Clamp(PlayerPrefs.GetFloat(Key, 1f), Min, Max); }
                return scale;
            }
            set
            {
                float v = Mathf.Clamp(Mathf.Round(value * 20f) / 20f, Min, Max);
                if (loaded && Mathf.Approximately(v, scale)) return;
                loaded = true; scale = v;
                PlayerPrefs.SetFloat(Key, v);
                PlayerPrefs.Save();
                Changed?.Invoke();
            }
        }

        public static string Text => Mathf.RoundToInt(Scale * 100f) + "%";
    }
}
