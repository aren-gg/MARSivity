using UnityEngine;

namespace MarsWeather
{
    /// <summary>What the sky and the height fog are drawn from this moment. Both shaders read these as globals.</summary>
    public static class MarsSky
    {
        private static bool placed;   // the stars have been turned to a real place and time

        /// <param name="sky">The weather's sky material, holding its colours for this frame.</param>
        /// <param name="lowSun">0 with the Sun well up, 1 at the horizon.</param>
        /// <param name="glow">Light scattered round the Sun: 1 by day, 0 at night.</param>
        public static void Show(Material sky, Vector3 towardSun, float lowSun, float glow, float stars, float sunDegrees = 0.6f)
        {
            if (sky == null) return;
            if (!placed) Shader.SetGlobalMatrix("_MarsToStars", Matrix4x4.identity);   // scenes without the game clock
            float strength = sky.GetFloat("_SunStrength") / 0.45f;   // 0.45 is clear weather
            Shader.SetGlobalVector("_MarsHorizon", sky.GetColor("_Horizon").linear);
            Shader.SetGlobalVector("_MarsZenith", sky.GetColor("_Zenith").linear);
            Shader.SetGlobalVector("_MarsSun", new Vector4(towardSun.x, towardSun.y, towardSun.z, lowSun));
            Shader.SetGlobalVector("_MarsSunGlow", new Vector4(glow * Mathf.Min(strength, 1.6f), strength, sunDegrees * 0.5f * Mathf.Deg2Rad, stars));
        }

        /// <param name="density">At the base height, per metre: 0.0003 dims the ground 3 km away by about 60%.</param>
        public static void Haze(float density, float falloffHeight, float baseHeight, float night = 0f)
        {
            Shader.SetGlobalVector("_MarsHaze", new Vector4(density, Mathf.Max(1f, falloffHeight), baseHeight, night));
        }

        /// <summary>
        /// Turns the stars with Mars and places its moons and Earth, for a real instant and place. The moons run on
        /// their real periods and distances, so Phobos rises in the west and crosses in a few hours. Earth keeps
        /// near the Sun as the evening or morning star; its exact place there is approximate.
        /// </summary>
        /// <param name="toLocal">World directions to east, up, north.</param>
        public static void Heavens(double unixSeconds, float latitude, float longitude, Vector3 towardSun, Quaternion toLocal)
        {
            double Turn(double period) { double t = unixSeconds / period; return (t - System.Math.Floor(t)) * 2.0 * System.Math.PI; }
            Vector3 Orbit(double angle) { return new Vector3((float)System.Math.Cos(angle), (float)System.Math.Sin(angle), 0f); }

            float around = (float)Turn(88642.663) + longitude * Mathf.Deg2Rad, lat = latitude * Mathf.Deg2Rad;
            float ca = Mathf.Cos(around), sa = Mathf.Sin(around), cl = Mathf.Cos(lat), sl = Mathf.Sin(lat);
            Vector3 east = new Vector3(-sa, ca, 0f), up = new Vector3(cl * ca, cl * sa, sl), north = new Vector3(-sl * ca, -sl * sa, cl);
            Matrix4x4 toStars = Matrix4x4.identity;
            toStars.SetColumn(0, east); toStars.SetColumn(1, up); toStars.SetColumn(2, north);
            toStars *= Matrix4x4.Rotate(toLocal);
            Matrix4x4 toWorld = toStars.transpose;   // a pure rotation

            Vector4 Seen(Vector3 direction, float degrees)
            {
                Vector3 d = toWorld.MultiplyVector(direction).normalized;
                return new Vector4(d.x, d.y, d.z, degrees * 0.5f * Mathf.Deg2Rad);
            }
            // Distances in Mars radii from its centre; the viewer stands on the surface. Phobos is drawn about three times its real size.
            Shader.SetGlobalVector("_MarsPhobos", Seen(Orbit(Turn(27553.84)) * 2.77f - up, 0.6f));
            Shader.SetGlobalVector("_MarsDeimos", Seen(Orbit(Turn(109074.8) + 2.0) * 6.92f - up, 0f));
            Vector3 sun = toStars.MultiplyVector(towardSun);
            Shader.SetGlobalVector("_MarsEarth", Seen(Quaternion.AngleAxis(42f * Mathf.Sin((float)Turn(67387000.0)), Vector3.forward) * sun, 0f));
            Shader.SetGlobalMatrix("_MarsToStars", toStars);
            placed = true;
        }
    }
}
