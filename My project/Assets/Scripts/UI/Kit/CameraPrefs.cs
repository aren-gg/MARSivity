using System;
using UnityEngine;

namespace MarsTrainer.UI
{
    /// <summary>
    /// Saved camera options: look sensitivity, camera effects and motion blur. Stored in PlayerPrefs.
    /// </summary>
    public static class CameraPrefs
    {
        public const float MinSensitivity = 0.1f;
        public const float MaxSensitivity = 4f;
        public const float SensitivityStep = 0.1f;

        private const string SensitivityKey = "camera.sensitivity";

        private const string EffectsKey = "camera.effects", BlurKey = "camera.motionBlur";

        private static bool loaded;
        private static bool effects = true, motionBlur;
        private static float sensitivity = 1f;

        /// <summary>Raised whenever any camera option changes.</summary>
        public static event Action Changed;

        private static void Load()
        {
            if (loaded) return;
            loaded = true;
            sensitivity = Mathf.Clamp(PlayerPrefs.GetFloat(SensitivityKey, 1f), MinSensitivity, MaxSensitivity);
            effects = PlayerPrefs.GetInt(EffectsKey, 1) != 0;
            motionBlur = PlayerPrefs.GetInt(BlurKey, 0) != 0;
        }

        /// <summary>Shake, lean and the helmet view.</summary>
        public static bool Effects
        {
            get { Load(); return effects; }
            set { Load(); if (value == effects) return; effects = value; PlayerPrefs.SetInt(EffectsKey, value ? 1 : 0); Changed?.Invoke(); }
        }

        /// <summary>Slight blur when the camera moves fast. Off unless asked for.</summary>
        public static bool MotionBlur
        {
            get { Load(); return motionBlur; }
            set { Load(); if (value == motionBlur) return; motionBlur = value; PlayerPrefs.SetInt(BlurKey, value ? 1 : 0); Changed?.Invoke(); }
        }

        /// <summary>Multiplies mouse look speed. 1 is the default.</summary>
        public static float Sensitivity
        {
            get { Load(); return sensitivity; }
            set
            {
                Load();
                float v = Mathf.Clamp(Mathf.Round(value / SensitivityStep) * SensitivityStep, MinSensitivity, MaxSensitivity);
                if (Mathf.Approximately(v, sensitivity)) return;
                sensitivity = v;
                PlayerPrefs.SetFloat(SensitivityKey, v);
                Changed?.Invoke();
            }
        }

        public static string SensitivityText { get { return Sensitivity.ToString("0.0", System.Globalization.CultureInfo.InvariantCulture); } }
    }
}
