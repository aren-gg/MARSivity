using System.Collections;
using System.Collections.Generic;
using MarsSurvival.Base;
using MarsSurvival.Gameplay;
using MarsSurvival.Interaction;
using MarsSurvival.TimeAndWeather;
using MarsSurvival.UI;
using MarsSurvival.Vehicles;
using MarsSurvival.World;
using UnityEngine;

namespace MarsSurvival.Tools
{
    /// <summary>
    /// The sound of the place, all synthesized like <see cref="MarsSfx"/>: wind and blown sand, the hum of the
    /// base, machines that sound where they stand, doors, the rover, boots on sand, rock and metal, and the
    /// astronaut's own breath. The air outside is thin, so there everything but what you touch is quiet and
    /// dull; indoors it is full. Loops fade in as they are made, one a frame.
    /// </summary>
    [DefaultExecutionOrder(4100)]
    public sealed class MarsSoundscape : MonoBehaviour
    {
        public enum Ground { Sand, Rock, Metal }

        /// <summary>A sound in the world: how loud it is, how far it carries and how dull the air makes it.</summary>
        private sealed class Voice
        {
            public AudioSource source;
            public AudioLowPassFilter dull;
            public float level;      // wanted loudness, set each frame
            public bool indoors;     // the machine stands inside the base
        }

        private const int Rate = 22050;
        private static MarsSoundscape instance;

        private readonly Dictionary<string, AudioClip> clips = new Dictionary<string, AudioClip>();
        private readonly List<Voice> voices = new List<Voice>();
        private readonly List<MarsOutpostDoor> doors = new List<MarsOutpostDoor>();
        private readonly List<bool> doorOpening = new List<bool>();
        private readonly System.Random random = new System.Random(11);
        private Voice wind, sand, hum, motor, tyres;
        private AudioSource body, world;
        private AudioLowPassFilter worldDull;
        private MarsAstronautPlayer player;
        private MarsOutpost outpost;
        private MarsRover rover;
        private MarsDayNightCycle cycle;
        private MarsAir air;
        private float inside, exertion, lastPhase, alarm;
        private bool ready;

        /// <summary>0 out in the open, 1 inside the base.</summary>
        public float Inside { get { return inside; } }
        public int Voices { get { return voices.Count; } }
        public IEnumerable<AudioClip> Clips { get { return clips.Values; } }

        /// <summary>Run by MarsWorldStart each time a scene with a MarsTerrain loads.</summary>
        internal static void Install()
        {
            if (FindObjectOfType<MarsTerrain>() != null) new GameObject("Soundscape").AddComponent<MarsSoundscape>();
        }

        private void Awake()
        {
            instance = this;
            body = gameObject.AddComponent<AudioSource>();
            body.playOnAwake = false;
            var at = new GameObject("World sounds");
            at.transform.SetParent(transform, false);
            world = Placed(at, 2f, 30f);
            worldDull = at.AddComponent<AudioLowPassFilter>();
        }

        private void OnDestroy()
        {
            if (instance == this) instance = null;
            foreach (AudioClip c in clips.Values) if (c != null) Destroy(c);
        }

        // ------------------------------------------------------------------ what others call

        /// <summary>A boot coming down.</summary>
        public static void Step(Ground ground, float loudness)
        {
            if (instance == null || !instance.ready) return;
            instance.body.PlayOneShot(instance.clips[ground + " " + instance.random.Next(3)], loudness * (ground == Ground.Metal ? 0.34f : 0.26f));
        }

        /// <summary>A sound at a place: "door", "vent", "clunk", "thud".</summary>
        public static void At(string name, Vector3 where, float loudness = 1f)
        {
            if (instance == null || !instance.ready) return;
            instance.world.transform.position = where;
            instance.world.pitch = 0.96f + 0.08f * (float)instance.random.NextDouble();
            instance.world.PlayOneShot(instance.clips[name], loudness);
        }

        // ------------------------------------------------------------------ setting up

        private IEnumerator Start()
        {
            MarsMissionController mission = null;
            while (mission == null || !mission.Ready) { mission = MarsMissionController.Instance; yield return null; }
            player = FindObjectOfType<MarsAstronautPlayer>();
            outpost = FindObjectOfType<MarsOutpost>();
            rover = FindObjectOfType<MarsRover>();
            cycle = FindObjectOfType<MarsDayNightCycle>();
            air = FindObjectOfType<MarsAir>();

            float slow = 0f, slower = 0f, brown = 0f;
            // Wind: a low rush whose pitch wanders. The cut-offs repeat a whole number of times, so the loop closes.
            yield return Loop("wind", 6f, t =>
            {
                float f = 0.085f + 0.045f * Mathf.Sin(Cycle(t, 6f, 1)) + 0.02f * Mathf.Sin(Cycle(t, 6f, 3));
                slow += (Noise() - slow) * f; slower += (slow - slower) * f;
                return slower * 2.6f;
            });
            slow = 0f;
            yield return Loop("sand", 4f, t => { float n = Noise(); slow += (n - slow) * 0.35f; return (n - slow) * (0.35f + 0.2f * Mathf.Sin(Cycle(t, 4f, 2)) + 0.1f * Mathf.Sin(Cycle(t, 4f, 7))); });
            yield return Loop("hum", 4f, t =>
            {
                brown = brown * 0.985f + Noise() * 0.015f;
                return Mathf.Sin(Cycle(t, 4f, 240)) * 0.16f + Mathf.Sin(Cycle(t, 4f, 481)) * 0.07f + Mathf.Sin(Cycle(t, 4f, 722)) * 0.03f * (1f + Mathf.Sin(Cycle(t, 4f, 1))) + brown * 1.4f;
            });
            slow = 0f;
            yield return Loop("fan", 2f, t => { slow += (Noise() - slow) * 0.12f; return slow * (0.8f + 0.35f * Mathf.Sin(Cycle(t, 2f, 26))) + Mathf.Sin(Cycle(t, 2f, 176)) * 0.05f; });
            brown = 0f;
            yield return Loop("pump", 2.4f, t =>
            {
                float beat = Mathf.Repeat(t, 1.2f), stroke = Mathf.Exp(-beat * 7f) + 0.6f * Mathf.Exp(-Mathf.Abs(beat - 0.55f) * 11f);
                brown += (Noise() - brown) * 0.2f;
                return Mathf.Sin(Cycle(t, 2.4f, 151)) * 0.35f * stroke + brown * 0.35f * stroke;
            });
            // An electric drive: a whine with overtones, no engine.
            yield return Loop("motor", 1f, t => Mathf.Sin(Cycle(t, 1f, 110)) * 0.30f + Mathf.Sin(Cycle(t, 1f, 220)) * 0.16f + Mathf.Sin(Cycle(t, 1f, 331)) * 0.10f + Mathf.Sin(Cycle(t, 1f, 663)) * 0.05f * (1f + Mathf.Sin(Cycle(t, 1f, 9))));
            slow = brown = 0f;
            yield return Loop("tyres", 3f, t => { float n = Noise(); slow += (n - slow) * 0.10f; brown = brown * 0.95f + (random.NextDouble() < 0.004 ? 0.9f : 0f); return slow * 1.3f + brown * n * 0.5f; });

            for (int i = 0; i < 3; i++)
            {
                float low = 0f, crush = 0f, tune = 1f + (i - 1) * 0.07f, wait = 0.045f + 0.012f * i;
                // Sand gives way: a soft press, then grains sliding.
                Shot("Sand " + i, 0.26f, t => { float n = Noise(); low += (n - low) * 0.22f; crush = random.NextDouble() < 0.06 ? 1f : crush * 0.8f; return low * (Swell(t, 0.02f, 0.13f) + 0.7f * Swell(t - wait, 0.03f, 0.18f)) * 1.3f + n * crush * Swell(t, 0.03f, 0.22f) * 0.25f; });
                low = 0f;
                Shot("Rock " + i, 0.16f, t => { float n = Noise(); low += (n - low) * 0.5f; return low * Swell(t, 0.001f, 0.035f) * 1.2f + Mathf.Sin(6.2832f * 190f * tune * t) * Swell(t, 0.002f, 0.07f) * 0.5f + low * Swell(t - wait, 0.004f, 0.07f) * 0.5f; });
                Shot("Metal " + i, 0.3f, t => { float n = Noise(); low += (n - low) * 0.3f; return low * Swell(t, 0.001f, 0.03f) * 0.8f + (Mathf.Sin(6.2832f * 142f * tune * t) * 0.55f + Mathf.Sin(6.2832f * 391f * tune * t) * 0.16f + Mathf.Sin(6.2832f * 853f * tune * t) * 0.06f) * Swell(t, 0.002f, 0.24f); });
                yield return null;
            }
            float a = 0f, b = 0f;
            Shot("in", 1f, t => { float n = Noise(); a += (n - a) * 0.32f; b += (a - b) * 0.10f; return (a - b) * Swell(t, 0.55f, 0.95f) * 0.75f; });
            a = b = 0f;
            Shot("out", 1.2f, t => { a += (Noise() - a) * Mathf.Lerp(0.20f, 0.10f, t); return a * Swell(t, 0.16f, 1.15f) * 0.8f; });
            yield return null;
            a = 0f;
            Shot("door", 0.75f, t => { a += (Noise() - a) * 0.25f; float pull = Swell(t, 0.08f, 0.55f); return a * pull * 0.55f + Mathf.Sin(6.2832f * (70f * t + 40f * t * t)) * pull * 0.22f + Mathf.Sin(6.2832f * 96f * t) * Swell(t - 0.5f, 0.003f, 0.2f) * 0.7f; });
            a = 0f;
            Shot("vent", 1.9f, t => { float n = Noise(); a += (n - a) * 0.45f; return (n - a * 0.6f) * Swell(t, 0.03f, 1.85f) * 0.42f; });
            Shot("clunk", 0.35f, t => (Mathf.Sin(6.2832f * 82f * t) * 0.8f + Mathf.Sin(6.2832f * 217f * t) * 0.3f + Noise() * Swell(t, 0.001f, 0.02f)) * Swell(t, 0.002f, 0.32f));
            yield return null;
            a = 0f;
            Shot("thud", 0.5f, t => { a += (Noise() - a) * 0.08f; return Mathf.Sin(6.2832f * (75f * t - 45f * t * t)) * Swell(t, 0.002f, 0.42f) * 0.9f + a * Swell(t, 0.002f, 0.3f) * 1.4f; });
            Shot("alarm", 0.5f, t => Mathf.Sin(6.2832f * 880f * t) * (Swell(t, 0.005f, 0.12f) + Swell(t - 0.18f, 0.005f, 0.14f)) * 0.4f);

            // The hologram: a scatter of small glassy pings as it breaks, and a rising shimmer as it closes again.
            var pings = new Vector3[34];
            for (int i = 0; i < pings.Length; i++) { float late = (float)random.NextDouble(); pings[i] = new Vector3(late * late * 0.55f, 1500f * Mathf.Pow(3.6f, (float)random.NextDouble()), 0.05f + 0.16f * (float)random.NextDouble()); }
            a = 0f;
            Shot("shards", 0.85f, t =>
            {
                float n = Noise(), sum = 0f; a += (n - a) * 0.5f;
                foreach (Vector3 p in pings) if (t > p.x && t < p.x + p.z) sum += Mathf.Sin(6.2832f * p.y * (t - p.x)) * Swell(t - p.x, 0.001f, p.z);
                return sum * 0.10f + (n - a) * Swell(t, 0.004f, 0.16f) * 0.22f;
            });
            yield return null;
            Shot("mend", 2f, t =>
            {
                float sum = 0f;
                for (int i = 0; i < 5; i++) sum += Mathf.Sin(6.2832f * (330f * (1f + i * 0.5f) * t + 22f * t * t * (1f + i * 0.5f))) * Swell(t - i * 0.22f, 0.35f, 1.1f) / (1f + i * 0.5f);
                return sum * 0.16f;
            });

            wind = Everywhere("wind"); sand = Everywhere("sand"); hum = Everywhere("hum");
            motor = Machine("motor", rover != null ? rover.transform : transform, Vector3.up, false, 4f, 60f);
            tyres = Machine("tyres", rover != null ? rover.transform : transform, Vector3.up * 0.3f, false, 4f, 60f);
            Transform home = outpost.transform;
            Machine("fan", home, new Vector3(0f, 2.6f, -12.3f), true, 1.5f, 14f).level = 0.30f;    // the greenhouse fan
            Machine("pump", home, new Vector3(-12.6f, 1f, 2.2f), true, 1.5f, 12f).level = 0.34f;   // the drinking water pump
            Machine("fan", home, new Vector3(0f, 0.6f, 0f), true, 2f, 11f).level = 0.16f;          // air drawn in round the projector
            Machine("pump", home, new Vector3(10f, 1f, 4.6f), true, 1.5f, 11f).level = 0.14f;      // the garage compressor
            foreach (MarsOutpostDoor door in outpost.GetComponentsInChildren<MarsOutpostDoor>()) { doors.Add(door); doorOpening.Add(false); }
            ready = true;
        }

        private static float Cycle(float t, float length, int times) { return t / length * times * Mathf.PI * 2f; }

        /// <summary>Rises for a moment, then dies away; silent before 0.</summary>
        private static float Swell(float t, float rise, float length)
        {
            if (t <= 0f || t >= length) return 0f;
            if (t < rise) return t / rise;
            float k = (t - rise) / (length - rise);
            return (1f - k) * (1f - k);
        }

        private float Noise() { return (float)random.NextDouble() * 2f - 1f; }

        private void Shot(string name, float seconds, System.Func<float, float> wave) { Keep(name, Samples(seconds, 0, wave)); }

        /// <summary>A sound that repeats without a click: the bit after the end is blended over the beginning.</summary>
        private object Loop(string name, float seconds, System.Func<float, float> wave)
        {
            int blend = Rate / 5;
            float[] run = Samples(seconds, blend, wave);
            var data = new float[run.Length - blend];
            System.Array.Copy(run, data, data.Length);
            for (int i = 0; i < blend; i++)
            {
                float k = i / (float)blend;
                data[i] = run[i] * Mathf.Sqrt(k) + run[data.Length + i] * Mathf.Sqrt(1f - k);
            }
            Keep(name, data);
            return null;
        }

        private static float[] Samples(float seconds, int extra, System.Func<float, float> wave)
        {
            var data = new float[Mathf.RoundToInt(seconds * Rate) + extra];
            for (int i = 0; i < data.Length; i++) data[i] = Mathf.Clamp(wave(i / (float)Rate), -1f, 1f);
            return data;
        }

        private void Keep(string name, float[] data)
        {
            AudioClip clip = AudioClip.Create(name, data.Length, 1, Rate, false);
            clip.SetData(data, 0);
            clips[name] = clip;
        }

        private static AudioSource Placed(GameObject at, float near, float far)
        {
            var source = at.AddComponent<AudioSource>();
            source.playOnAwake = false;
            source.spatialBlend = 1f;
            source.dopplerLevel = 0f;
            source.rolloffMode = AudioRolloffMode.Linear;
            source.minDistance = near;
            source.maxDistance = far;
            return source;
        }

        private Voice Everywhere(string clip)
        {
            var at = new GameObject(clip);
            at.transform.SetParent(transform, false);
            var source = at.AddComponent<AudioSource>();
            return Add(source, clip, false);
        }

        private Voice Machine(string clip, Transform on, Vector3 where, bool indoors, float near, float far)
        {
            var at = new GameObject(clip + " sound");
            at.transform.SetParent(on, false);
            at.transform.position = on.TransformPoint(where);
            Voice v = Add(Placed(at, near, far), clip, indoors);
            v.dull = at.AddComponent<AudioLowPassFilter>();
            return v;
        }

        private Voice Add(AudioSource source, string clip, bool indoors)
        {
            source.clip = clips[clip];
            source.loop = true;
            source.volume = 0f;
            source.time = (float)random.NextDouble() * source.clip.length * 0.9f;
            source.Play();
            var v = new Voice { source = source, indoors = indoors };
            voices.Add(v);
            return v;
        }

        // ------------------------------------------------------------------ every frame

        private void LateUpdate()
        {
            if (!ready) return;
            float dt = Time.unscaledDeltaTime;
            MarsMissionController mission = MarsMissionController.Instance;
            bool quiet = MarsHomeScreen.IsOpen || mission == null || !mission.IsRunning || mission.Paused;
            bool sheltered = outpost.Sheltered(player.transform.position);
            inside = Mathf.MoveTowards(inside, sheltered ? 1f : 0f, dt * 1.6f);
            float storm = cycle != null && cycle.weather != null ? cycle.weather.DustAmount : 0f, blow = air != null ? Mathf.Clamp01(air.Speed / 20f) : 0.3f;
            bool driving = player.IsDriving;

            wind.level = Mathf.Lerp(0.10f + 0.42f * blow, 0.05f + 0.14f * storm, inside) * (driving ? 0.7f : 1f);
            wind.source.pitch = 0.8f + 0.35f * blow + 0.25f * storm;
            sand.level = Mathf.Lerp(Mathf.Clamp01(blow - 0.45f) * 0.10f + 0.24f * storm, 0.05f * storm, inside);
            hum.level = 0.34f * inside * Mathf.Clamp01(OutpostAtmosphere.Mains);
            hum.source.pitch = 0.75f + 0.25f * OutpostAtmosphere.Mains;
            if (rover != null)
            {
                float pace = Mathf.Clamp01(Mathf.Abs(rover.SpeedKmh) / rover.maxSpeedKmh);
                motor.level = driving ? 0.10f + 0.22f * pace : 0f;
                motor.source.pitch = Mathf.Lerp(motor.source.pitch, 0.45f + 1.5f * pace, 1f - Mathf.Exp(-6f * dt));
                tyres.level = 0.55f * Mathf.Sqrt(pace);
                tyres.source.pitch = 0.6f + 0.7f * pace;
            }

            foreach (Voice v in voices)
            {
                // Through thin air, or through the wall of the base, little is left but the low notes. What you
                // sit in reaches you through the seat.
                bool touching = driving && (v == motor || v == tyres);
                float clear = touching ? 0.45f : v.dull == null ? 1f : v.indoors ? inside : 1f - inside;
                float loud = v.level * (v.dull == null || touching ? 1f : v.indoors ? Mathf.Lerp(0.05f, 1f, inside) : Mathf.Lerp(0.5f, 0.12f, inside));
                v.source.volume = Mathf.MoveTowards(v.source.volume, quiet ? 0f : loud, dt * 0.9f);
                if (v.dull != null) v.dull.cutoffFrequency = v.indoors || touching ? Mathf.Lerp(420f, 9000f, clear) : Mathf.Lerp(350f, 1100f, clear);
            }
            worldDull.cutoffFrequency = Mathf.Lerp(900f, 9000f, inside);
            world.volume = quiet ? 0f : Mathf.Lerp(0.45f, 0.8f, inside);

            for (int i = 0; i < doors.Count; i++)
            {
                if (doors[i].Opening == doorOpening[i]) continue;
                doorOpening[i] = doors[i].Opening;
                if (!quiet) At("door", doors[i].transform.position + Vector3.up, 0.55f);
            }
            Breathe(mission, quiet, driving, dt);
        }

        /// <summary>Breath quickens with running and with thin oxygen, and settles slowly.</summary>
        private void Breathe(MarsMissionController mission, bool quiet, bool driving, float dt)
        {
            float oxygen = mission != null && mission.Simulation != null ? (float)mission.Simulation.State.astronaut.oxygen : 100f;
            float want = driving || player.IsSeated ? 0f : player.IsSprinting && player.Speed > player.walkSpeed * 1.5f ? 1f : Mathf.Clamp01(player.Speed / 8f) * 0.4f;
            exertion = Mathf.MoveTowards(exertion, want, dt * (want > exertion ? 0.16f : 0.06f));
            float need = Mathf.Max(exertion, Mathf.InverseLerp(30f, 5f, oxygen));
            MarsCameraFeel.BreathRate = Mathf.Lerp(0.24f, 0.72f, need);
            float phase = MarsCameraFeel.BreathPhase;
            float loud = quiet ? 0f : Mathf.Lerp(0.035f, 0.26f, need) * Mathf.Lerp(1f, 0.35f, inside);
            body.pitch = 1f;
            if (loud > 0f && phase < lastPhase) body.PlayOneShot(clips["in"], loud * 0.8f);
            else if (loud > 0f && lastPhase < 0.45f && phase >= 0.45f) body.PlayOneShot(clips["out"], loud);
            lastPhase = phase;

            alarm -= dt;
            if (!quiet && oxygen < 25f && alarm <= 0f) { body.PlayOneShot(clips["alarm"], 0.22f); alarm = Mathf.Lerp(2.5f, 9f, oxygen / 25f); }
        }
    }
}
