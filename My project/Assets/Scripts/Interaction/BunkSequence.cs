using System.Collections.Generic;
using MarsSurvival.Gameplay;
using MarsTrainer.UI;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

namespace MarsSurvival.Interaction
{
    /// <summary>
    /// Going to bed and getting up, seen from inside the helmet. The view is a head on a body: hips that move, a back
    /// that turns about them and a head that turns about the neck a moment later, so the eyes always travel on arcs.
    /// Each part runs through hand-placed poses on its own smooth curve.
    ///
    /// To bed: step to the edge and look down at it, turn and sit with the head dipping forward, swing the legs in,
    /// lean back on one side, settle on the pillow, blink heavily, sleep. Up again is its own move: light through the
    /// lids, a look out at the room, push up off the mattress, sit a moment on the edge, stand and step back to where
    /// you were. The astronaut's own place never changes, and control comes back only once upright.
    /// With "Camera Effects" off both are a short fade instead.
    ///
    /// Places are outpost-local metres: the room is toward -z from the bunk, the pillow toward -x, the foot toward +x.
    /// </summary>
    [DefaultExecutionOrder(3900)]   // LateUpdate: after the soundscape's last word on breathing, before MarsCameraFeel reads it
    public sealed class BunkSequence : MonoBehaviour
    {
        private enum Stage { Off, GoingIn, Asleep, GettingUp }

        /// <summary>One moment of the body: where the hips are, which way the back and the head point.</summary>
        private struct Pose
        {
            public float at;
            public Vector3 hips;
            public Quaternion back, head;
            public Pose(float at, Vector3 hips, Quaternion back, Quaternion head) { this.at = at; this.hips = hips; this.back = back; this.head = head; }
        }

        // The body, metres: standing, these add up to the eyes' usual place (MarsAstronautPlayer).
        private const float HipHeight = 1f, Back = 0.55f;
        private const float HeadLag = 0.10f;          // the head follows the back
        private const float Settle = 0.45f;           // lying still before the eyes grow heavy
        private const float DarkBefore = 1.1f, DarkAfter = 0.75f;   // the night runs between the two
        private const float QuickPace = 1.45f;        // getting up after pressing Space
        private const float FastestTurn = 105f;       // degrees a second, for the head
        private const float FadeSeconds = 0.45f;      // each way, with Camera Effects off

        private static readonly int LidsId = Shader.PropertyToID("_Lids"), LidColourId = Shader.PropertyToID("_LidColour");

        private MarsAstronautPlayer player;
        private Stage stage;
        private readonly List<Pose> poses = new List<Pose>();
        private float clock, moveEnds, pace = 1f, wakeHold;
        private bool still, quick;                   // still: Camera Effects are off
        private Vector3 home;                         // the feet, outpost-local
        private Pose now;
        private Vector3 hipSpeed, headSpeed;          // metres and degrees a second
        private Vector3 drift, spin;                  // the same, carried over from an interrupted move
        private float shut, bleary, dim, glow;
        private Canvas canvas;
        private Material lids;
        private GameObject glass;
        private CanvasGroup hint;
        private AudioLowPassFilter muffle;

        /// <summary>True from the first step toward the bunk until standing again.</summary>
        public bool Active { get { return stage != Stage.Off; } }
        /// <summary>True once it is fully dark and has been for a moment: the night may pass.</summary>
        public bool SoundAsleep { get { return stage == Stage.Asleep && clock >= DarkBefore; } }
        /// <summary>How far the lids are shut, 0 to 1.</summary>
        public float LidsShut { get { return shut; } }
        /// <summary>Which way to look once up: out into the room. World degrees.</summary>
        public float EndHeading { get { return (Frame * Quaternion.Euler(0f, 180f, 0f)).eulerAngles.y; } }

        public Vector3 NeckPosition { get; private set; }
        public Quaternion HeadRotation { get; private set; }

        public static BunkSequence Create(MarsAstronautPlayer player)
        {
            var s = player.gameObject.AddComponent<BunkSequence>();
            s.player = player;
            return s;
        }

        private static Vector3 Origin { get { return MarsWorldTasks.World(Vector3.zero); } }
        private static Quaternion Frame { get { return Quaternion.LookRotation(MarsWorldTasks.World(Vector3.forward) - Origin, MarsWorldTasks.World(Vector3.up) - Origin); } }
        private static float Scale { get { return (MarsWorldTasks.World(Vector3.up) - Origin).magnitude; } }
        private static Quaternion Face(float yaw, float down, float roll = 0f) { return Quaternion.Euler(down, yaw, roll); }

        // ------------------------------------------------------------------ the two moves

        private void GoIn(Quaternion worldHead)
        {
            Quaternion inverse = Quaternion.Inverse(Frame);
            bool fresh = stage == Stage.Off;
            if (fresh)
            {
                home = inverse * (player.transform.position - Origin) / Scale;
                now = new Pose(0f, home + Vector3.up * HipHeight, inverse * player.transform.rotation, inverse * worldHead);
                drift = spin = Vector3.zero; shut = bleary = dim = glow = 0f;
            }
            else { drift = hipSpeed; spin = headSpeed; }
            still = !CameraPrefs.Effects;
            Pose from = now; from.at = 0f;
            float turn = Quaternion.Angle(from.head, Face(54f, 40f)), walk = Vector3.Distance(from.hips, new Vector3(-14.80f, 1f, 2.42f));
            float t = Mathf.Clamp(Mathf.Max(walk / 1.35f, turn / 62f), 0.7f, 2.2f);
            poses.Clear();
            poses.Add(from);
            poses.Add(new Pose(t, new Vector3(-14.80f, 1.00f, 2.42f), Face(60f, 10f), Face(54f, 40f)));           // at the edge, looking at the bed
            poses.Add(new Pose(t + 0.70f, new Vector3(-14.94f, 0.80f, 2.68f), Face(115f, 36f), Face(50f, 48f)));  // hips back and down, eyes on the hand that takes the weight
            poses.Add(new Pose(t + 1.30f, new Vector3(-14.98f, 0.62f, 2.90f), Face(130f, 32f), Face(53f, 44f)));  // sitting, leaning on it
            poses.Add(new Pose(t + 1.60f, new Vector3(-14.98f, 0.60f, 2.91f), Face(130f, 35f), Face(54f, 46f)));  // a moment with all the weight on it
            poses.Add(new Pose(t + 2.45f, new Vector3(-14.86f, 0.64f, 3.22f), Face(98f, -14f), Face(102f, -4f)));   // legs in
            poses.Add(new Pose(t + 3.25f, new Vector3(-14.84f, 0.63f, 3.31f), Face(98f, -48f, -8f), Face(104f, -32f, -5f)));  // back on one elbow
            poses.Add(new Pose(t + 4.00f, Lying.hips, Lying.back, Lying.head));
            stage = Stage.GoingIn; clock = 0f; pace = 1f; quick = false;
            t = Unhurried();
            moveEnds = still ? FadeSeconds * 2f + 0.5f : t + HeadLag;
        }

        private static readonly Pose Lying = new Pose(0f, new Vector3(-14.84f, 0.63f, 3.36f), Face(92f, -84f), Face(108f, -68f));

        private void GetUp(bool early)
        {
            still = !CameraPrefs.Effects;
            quick = early;
            drift = hipSpeed; spin = headSpeed;
            bool inBed = stage == Stage.Asleep || Vector3.Angle(now.back * Vector3.up, Vector3.up) > 50f;
            bool sat = now.hips.y < 0.85f;
            Pose from = now; from.at = 0f;
            poses.Clear();
            poses.Add(from);
            float t = 0f;
            if (inBed)
            {
                Quaternion side = Quaternion.LookRotation(new Vector3(0f, 0.25f, -1f), new Vector3(-1f, 0.1f, 0f));
                poses.Add(new Pose(1.05f, new Vector3(-14.84f, 0.63f, 3.27f), side, Quaternion.LookRotation(new Vector3(0.18f, -0.5f, -1f), new Vector3(-0.45f, 0.89f, 0f))));   // over on one side, a hand on the edge
                poses.Add(new Pose(1.50f, new Vector3(-14.76f, 0.63f, 3.12f), Quaternion.LookRotation(new Vector3(0.08f, -0.1f, -1f), new Vector3(-0.6f, 0.8f, 0f)),
                    Quaternion.LookRotation(new Vector3(0.14f, -0.62f, -1f), new Vector3(-0.2f, 0.98f, 0f))));                                                                // pushing up
                t = 2.00f;
            }
            else if (sat) t = Mathf.Max(0.55f, Quaternion.Angle(now.head, Face(180f, 3f)) / 70f);
            if (inBed || sat)
            {
                poses.Add(new Pose(t, new Vector3(-14.66f, 0.62f, 2.98f), Face(178f, 4f), Face(180f, 3f)));               // on the edge
                poses.Add(new Pose(t + 0.30f, new Vector3(-14.66f, 0.62f, 2.96f), Face(179f, 10f), Face(180f, 3f)));      // a beat
                poses.Add(new Pose(t + 0.72f, new Vector3(-14.66f, 0.80f, 2.68f), Face(180f, 28f), Face(180f, 8f)));      // up, head first
                t += 0.72f;
            }
            Vector3 stand = home + Vector3.up * HipHeight;
            Vector3 last = poses[poses.Count - 1].hips;
            t += Mathf.Clamp(Mathf.Max(Vector3.Distance(last, stand) / 1.6f, Quaternion.Angle(poses[poses.Count - 1].head, Face(180f, 0f)) / 70f), 0.7f, 2.2f);
            poses.Add(new Pose(t, stand, Face(180f, 0f), Face(180f, 0f)));
            wakeHold = still ? 0f : early ? (shut > 0.5f ? 0.25f : 0f) : DarkAfter + 0.40f;    // the eyes open first
            pace = early ? QuickPace : 1f;
            t = Unhurried();
            clock = 0f; stage = Stage.GettingUp;
            moveEnds = still ? FadeSeconds * 2f : wakeHold + (t + HeadLag) / pace;
        }

        /// <summary>Gives any part of the move that would turn the view too fast for comfort the time it needs. Returns when it ends.</summary>
        private float Unhurried()
        {
            float later = 0f, was = 0f;
            for (int i = 1; i < poses.Count; i++)
            {
                Pose p = poses[i];
                float has = p.at - was; was = p.at;
                // The middle of a smooth step is half again as fast as the whole.
                float needs = 1.5f * Quaternion.Angle(poses[i - 1].head, p.head) * pace / FastestTurn;
                later += Mathf.Max(0f, needs - has);
                p.at += later;
                poses[i] = p;
            }
            return poses[poses.Count - 1].at;
        }

        /// <summary>Called by the astronaut once a frame. <paramref name="head"/> is where the player is looking now.</summary>
        public void Step(bool asleep, Quaternion head, float dt)
        {
            if (dt <= 0f) return;
            if (asleep && (stage == Stage.Off || stage == Stage.GettingUp)) GoIn(head);
            else if (!asleep && (stage == Stage.GoingIn || stage == Stage.Asleep)) GetUp(!SoundAsleep);
            if (stage == Stage.Off) return;
            clock += dt;
            Pose before = now;
            if (still) StillStep(); else MovingStep(dt);
            if (stage == Stage.Off) return;
            hipSpeed = (now.hips - before.hips) / dt;
            (now.head * Quaternion.Inverse(before.head)).ToAngleAxis(out float angle, out Vector3 axis);
            if (angle > 180f) angle -= 360f;
            headSpeed = Mathf.Abs(angle) < 0.001f ? Vector3.zero : axis * (angle / dt);
            Quaternion frame = Frame;
            Vector3 origin = Origin; float scale = Scale;
            NeckPosition = origin + frame * (now.hips + now.back * Vector3.up * Back) * scale;
            HeadRotation = frame * now.head;
            player.Posture.SetPositionAndRotation(origin + frame * (now.hips - now.back * Vector3.up * HipHeight) * scale, frame * now.back);
            Hands(frame, origin, scale, dt);
            ShowEyes(dt);
        }

        /// <summary>Called instead of <see cref="Step"/> while the game is paused: the hands stay where they are, or they would be gone when it goes on.</summary>
        public void Wait() { if (Active) Hands(Frame, Origin, Scale, 0f); }

        private void MovingStep(float dt)
        {
            if (stage == Stage.Asleep) { now = Breathing(Lying, 1f); return; }
            bool up = stage == Stage.GettingUp;
            float t = up ? Mathf.Max(0f, clock - wakeHold) * pace : clock;
            now = Read(t);
            // An interrupted move runs on for a moment instead of stopping dead.
            if (drift != Vector3.zero || spin != Vector3.zero)
            {
                float left = clock * Mathf.Exp(-7f * clock);
                now.hips += drift * left;
                now.head = Quaternion.AngleAxis(spin.magnitude * left, spin.normalized) * now.head;
            }
            if (up)
            {
                if (clock < wakeHold) now = Breathing(now, 1f);
                float opens = clock - (quick ? 0.05f : DarkAfter);
                // Light first, then a bleary first look, one more blink, and the room comes into focus.
                glow = quick ? 0f : Mathf.SmoothStep(0f, 1f, clock / DarkAfter);
                shut = quick ? Mathf.Min(shut, 1f - Ease(opens / 0.4f)) : opens <= 0f ? 1f : Mathf.Max(1f - 0.72f * Ease(opens / 0.5f), 0f) * (opens < 0.55f ? 1f : 0f) + (opens >= 0.55f ? SecondBlink(opens - 0.55f) : 0f);
                bleary = quick ? Mathf.Min(bleary, 1f - Ease(opens / 0.5f)) : 0.9f * (1f - Ease((opens - 0.5f) / 1.4f));
                dim = quick ? Mathf.MoveTowards(dim, 0f, dt * 2f) : 0.35f * (1f - Ease(opens / 1.5f));
                if (clock >= moveEnds) End();
                return;
            }
            // Down on the pillow: it gives, and pushes back a little.
            float sunk = t - (moveEnds - 0.28f);
            if (sunk > 0f)
            {
                float give = Mathf.SmoothStep(0f, 1f, sunk / 0.14f) * Mathf.Exp(-5.5f * sunk) * Mathf.Sin(9f * sunk);
                now.hips.y -= 0.022f * give;
                now.head = now.head * Quaternion.Euler(-1.6f * give, 0f, 0f);
                now = Breathing(now, Mathf.Clamp01(sunk));
            }
            float s = t - moveEnds - Settle;
            dim = 0.42f * Ease((t - moveEnds + 0.7f) / 2.2f);
            glow = 0f;
            // Three blinks, each heavier than the last; the third does not open again.
            if (s < 0.62f) shut = 0.92f * Lid(s, 0.17f, 0.05f, 0.38f);
            else if (s < 1.78f) shut = Mathf.Lerp(0f, 0.97f, Lid(s - 0.66f, 0.28f, 0.20f, 0.62f));
            else shut = Ease((s - 1.80f) / 0.60f);
            if (s >= 1.36f && s < 1.80f) shut = Mathf.Max(shut, 0.18f * Ease((s - 1.36f) / 0.44f));
            else if (s >= 1.80f) shut = Mathf.Lerp(0.18f, 1f, Ease((s - 1.80f) / 0.62f));
            bleary = 0.75f * Ease((s - 0.2f) / 1.6f);
            if (s > 2.42f) { stage = Stage.Asleep; clock = 0f; shut = 1f; }
        }

        private static float SecondBlink(float t) { return t < 0.12f ? 0.28f : Mathf.Lerp(0.28f + 0.42f * Lid(t - 0.12f, 0.14f, 0.03f, 0.34f), 0f, Ease((t - 0.20f) / 0.45f)); }

        /// <summary>One blink: 0 open, 1 shut. Lids fall faster than they lift.</summary>
        private static float Lid(float t, float fall, float hold, float lift)
        {
            if (t <= 0f) return 0f;
            return t < fall ? Ease(t / fall) : t < fall + hold ? 1f : 1f - Ease((t - fall - hold) / lift);
        }

        private static float Ease(float t) { t = Mathf.Clamp01(t); return t * t * (3f - 2f * t); }

        private static Pose Breathing(Pose p, float much)
        {
            p.hips.y += 0.004f * much * Mathf.Sin(MarsCameraFeel.BreathPhase * 2f * Mathf.PI);
            return p;
        }

        /// <summary>Camera Effects off: no move at all, only the dark coming and going.</summary>
        private void StillStep()
        {
            bleary = dim = glow = 0f;
            if (stage == Stage.GoingIn)
            {
                bool lying = clock > FadeSeconds;
                now = lying ? Lying : poses[0];
                shut = lying ? Mathf.Max(1f - Ease((clock - FadeSeconds) / FadeSeconds), Ease((clock - moveEnds) / FadeSeconds)) : Ease(clock / FadeSeconds);
                if (clock > moveEnds + FadeSeconds) { stage = Stage.Asleep; clock = 0f; }
            }
            else if (stage == Stage.Asleep) { now = Lying; shut = 1f; }
            else
            {
                float dark = quick ? 0f : DarkAfter;
                if (clock > FadeSeconds) now = poses[poses.Count - 1];
                shut = clock < FadeSeconds ? Mathf.Max(shut, Ease(clock / FadeSeconds)) : 1f - Ease((clock - FadeSeconds - dark) / FadeSeconds);
                if (clock > FadeSeconds * 2f + dark) End();
            }
        }

        // ------------------------------------------------------------------ smooth curves through the poses

        private Pose Read(float t)
        {
            Vector4 h = Curve(t, 0, 0f), b = Curve(t, 1, 0f), v = Curve(t, 2, HeadLag);
            return new Pose(t, h, Turn(b), Turn(v));
        }

        private static Quaternion Turn(Vector4 v) { v.Normalize(); return new Quaternion(v.x, v.y, v.z, v.w); }

        private readonly Vector4[] points = new Vector4[12];
        private readonly float[] times = new float[12];

        /// <summary>
        /// Goes through every pose without stopping at it and without overshooting (monotone cubic, Fritsch and Carlson),
        /// starting and ending at rest. Neighbouring turns are put on the same side first, so it never goes the long way round.
        /// </summary>
        private Vector4 Curve(float t, int part, float late)
        {
            int n = poses.Count;
            for (int i = 0; i < n; i++)
            {
                Pose p = poses[i];
                Quaternion q = part == 1 ? p.back : p.head;
                points[i] = part == 0 ? (Vector4)p.hips : new Vector4(q.x, q.y, q.z, q.w);
                if (part > 0 && i > 0 && Vector4.Dot(points[i], points[i - 1]) < 0f) points[i] = -points[i];
                times[i] = p.at + (i > 0 ? late : 0f);
            }
            if (t <= times[0]) return points[0];
            if (t >= times[n - 1]) return points[n - 1];
            int k = 0;
            while (t > times[k + 1]) k++;
            float w = times[k + 1] - times[k], u = (t - times[k]) / w, u2 = u * u, u3 = u2 * u;
            Vector4 m0 = Slope(k, n), m1 = Slope(k + 1, n);
            return points[k] * (2f * u3 - 3f * u2 + 1f) + m0 * (w * (u3 - 2f * u2 + u)) + points[k + 1] * (3f * u2 - 2f * u3) + m1 * (w * (u3 - u2));
        }

        private Vector4 Slope(int i, int n)
        {
            Vector4 m = Vector4.zero;
            if (i == 0 || i == n - 1) return m;
            float a = times[i] - times[i - 1], b = times[i + 1] - times[i];
            Vector4 d0 = (points[i] - points[i - 1]) / a, d1 = (points[i + 1] - points[i]) / b;
            for (int c = 0; c < 4; c++)
                if (d0[c] * d1[c] > 0f) m[c] = 3f * (a + b) / ((2f * b + a) / d0[c] + (b + 2f * a) / d1[c]);
            return m;
        }

        // ------------------------------------------------------------------ hands, eyes, ears

        /// <summary>A flat glove on the front edge of the mattress while the body's weight goes through it.</summary>
        private void Hands(Quaternion frame, Vector3 origin, float scale, float dt)
        {
            FirstPersonArms arms = player.Arms;
            if (arms == null) return;
            arms.Show(!still && shut < 0.98f);
            arms.Step(Vector2.zero, Vector3.zero, 0f, 0f, 0f, 0f, 0f, dt);
            if (still) return;
            Vector3 On(float x, float z) { return origin + frame * new Vector3(x, 0.545f, z) * scale; }
            Vector3 Way(float x, float z) { return frame * new Vector3(x, 0f, z).normalized; }
            float t = stage == Stage.GettingUp ? Mathf.Max(0f, clock - wakeHold) * pace : clock;
            if (stage == Stage.GoingIn && poses.Count > 6)
            {
                // Poses: 1 at the edge, 2 going down, 3 sitting, 4 a moment, 5 legs in, 6 on one elbow, 7 lying.
                // The near hand goes to the mattress first; the other takes the weight behind as the legs come in.
                // It comes down as the hips do and lands flat, the fingers toward the wall: far enough out that the glove is seen, not only the cuff.
                if (t > poses[1].at && t < poses[4].at + 0.3f)
                    arms.Hold(false, On(-14.34f, 3.03f) + frame * Vector3.up * (0.035f + 0.11f * (1f - Ease((t - poses[1].at) / (poses[3].at - poses[1].at)))) * scale, frame * Quaternion.Euler(30f, 100f, 0f) * Vector3.forward, 0.10f);
                if (t > poses[4].at - 0.1f && t < poses[6].at - 0.3f) arms.Hold(true, On(-15.02f, 3.05f), Way(1f, 0.2f), 0.10f);
                if (t >= poses[5].at - 0.1f) arms.Hold(false, On(-14.35f, 3.20f), Way(0f, -1f), 0.3f);
                if (t >= poses[6].at - 0.2f) arms.Hold(true, On(-14.45f, 3.05f), Way(0f, 1f), 0.3f);
            }
            else if (stage == Stage.Asleep || stage == Stage.GettingUp && poses.Count > 5 && t < poses[1].at * 0.5f)
            {
                arms.Hold(false, On(-14.35f, 3.20f), Way(0f, -1f), 0.3f);
                arms.Hold(true, On(-14.45f, 3.05f), Way(0f, 1f), 0.3f);
            }
            else if (poses.Count > 5)
            {
                // Poses: 1 on one side, 2 pushing up, 3 on the edge, 4 a beat, 5 rising. The upper hand comes across to the edge and pushes.
                if (t < poses[2].at + 0.2f) arms.Hold(false, On(-15.10f, 2.93f), Way(-1f, -0.1f), 0.10f);
                if (t < poses[4].at + 0.2f && t > poses[1].at - 0.15f) arms.Hold(true, On(-15.40f, 3.05f), Way(1f, 0f), 0.10f);
                if (t > poses[3].at - 0.1f && t < poses[4].at + 0.3f) arms.Hold(false, On(-14.30f, 2.95f), Way(-1f, 0f), 0.10f);
            }
        }

        private void ShowEyes(float dt)
        {
            if (canvas == null) Build();
            canvas.enabled = true;
            bool blurred = bleary > 0.001f && shut < 0.995f;
            if (glass.activeSelf != blurred) glass.SetActive(blurred);
            // With effects off the picture simply fades.
            lids.SetVector(LidsId, still ? new Vector4(0f, 0f, shut, 0f) : new Vector4(shut, bleary, dim, 0f));
            lids.SetColor(LidColourId, Color.Lerp(Color.black, new Color(0.085f, 0.030f, 0.020f), glow));
            // Space works from the first step; it is said once you lie down, when nothing else is there to be seen.
            bool lying = stage == Stage.Asleep || stage == Stage.GoingIn && clock > (still ? FadeSeconds : moveEnds - 0.2f);
            hint.alpha = Mathf.MoveTowards(hint.alpha, lying ? 1f : 0f, dt * 2.5f);
            hint.transform.localScale = Vector3.one * HudPrefs.Scale;
            if (muffle == null)
            {
                AudioListener ears = FindObjectOfType<AudioListener>();
                if (ears != null) { muffle = ears.gameObject.AddComponent<AudioLowPassFilter>(); muffle.cutoffFrequency = 22000f; }
            }
            if (muffle != null) muffle.cutoffFrequency = Mathf.Exp(Mathf.Lerp(Mathf.Log(22000f), Mathf.Log(480f), stage == Stage.Asleep ? 1f : Mathf.Max(shut * 0.6f, dim * 1.6f)));
        }

        private void LateUpdate()
        {
            if (stage == Stage.Off) return;
            // The lids cover the readouts too, but never the pause menu or the end screen.
            var mission = MarsMissionController.Instance;
            if (canvas != null) canvas.sortingOrder = mission != null && (mission.Paused || !mission.IsRunning) ? 90 : 110;
            if (stage == Stage.GettingUp) return;
            // Breath slows from an evening's rest to sleep.
            MarsCameraFeel.BreathRate = Mathf.Lerp(0.24f, 0.13f, stage == Stage.Asleep ? 1f : Mathf.InverseLerp(moveEnds - 1f, moveEnds + 2f, clock));
        }

        private void Build()
        {
            var go = new GameObject("Eyelids", typeof(RectTransform), typeof(Canvas), typeof(CanvasScaler));
            go.transform.SetParent(transform, false);
            canvas = go.GetComponent<Canvas>();
            canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            var scaler = go.GetComponent<CanvasScaler>();
            scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            scaler.referenceResolution = new Vector2(1920f, 1080f); scaler.matchWidthOrHeight = 0.5f;
            RectTransform sheet = Rect("Lids", go.transform, Vector2.zero, Vector2.one);
            var picture = sheet.gameObject.AddComponent<RawImage>();
            picture.raycastTarget = false;
            lids = new Material(Resources.Load<Shader>("Shaders/Eyelids")) { name = "Eyelids" };
            picture.material = lids;
            glass = new GameObject("Bleary"); glass.SetActive(false); glass.AddComponent<UiGlass>(); glass.transform.SetParent(go.transform, false);

            RectTransform row = Rect("Hint", go.transform, new Vector2(0.5f, 0f), new Vector2(0.5f, 0f));
            row.pivot = new Vector2(0.5f, 0f); row.anchoredPosition = new Vector2(0f, 64f);
            hint = row.gameObject.AddComponent<CanvasGroup>(); hint.alpha = 0f;
            const float gap = 14f;
            RectTransform key = UiStyle.KeyCap(row, "Space", 40f);
            var words = Rect("Words", row, Vector2.zero, Vector2.zero).gameObject.AddComponent<TextMeshProUGUI>();
            words.font = UiTypeface.Font; words.fontSize = UiStyle.Lead; words.color = UiTheme.Text; words.text = "Get up now";
            words.enableWordWrapping = false; words.raycastTarget = false; words.alignment = TextAlignmentOptions.MidlineLeft;
            UiStyle.Readable(words);
            float width = words.GetPreferredValues(words.text).x, all = key.sizeDelta.x + gap + width;
            row.sizeDelta = new Vector2(all, 40f);
            key.anchorMin = key.anchorMax = key.pivot = new Vector2(0f, 0.5f); key.anchoredPosition = Vector2.zero;
            RectTransform w = words.rectTransform;
            w.anchorMin = w.anchorMax = w.pivot = new Vector2(0f, 0.5f); w.sizeDelta = new Vector2(width + 4f, 40f); w.anchoredPosition = new Vector2(key.sizeDelta.x + gap, 0f);
        }

        private static RectTransform Rect(string name, Transform parent, Vector2 min, Vector2 max)
        {
            var r = new GameObject(name, typeof(RectTransform)).GetComponent<RectTransform>();
            r.SetParent(parent, false);
            r.anchorMin = min; r.anchorMax = max; r.offsetMin = r.offsetMax = Vector2.zero;
            return r;
        }

        /// <summary>Leaves the bunk at once: standing, or put somewhere else by a new game or a loaded one.</summary>
        public void End()
        {
            stage = Stage.Off;
            shut = bleary = dim = glow = 0f; hipSpeed = headSpeed = drift = spin = Vector3.zero;
            if (canvas != null) { canvas.enabled = false; hint.alpha = 0f; glass.SetActive(false); }
            if (muffle != null) { Destroy(muffle); muffle = null; }
            if (player.Posture != null) { player.Posture.localPosition = Vector3.zero; player.Posture.localRotation = Quaternion.identity; }
        }

        private void OnDestroy()
        {
            if (lids != null) Destroy(lids);
            if (muffle != null) Destroy(muffle);
        }
    }
}
