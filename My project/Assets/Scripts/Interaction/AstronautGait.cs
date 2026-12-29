using UnityEngine;

namespace MarsSurvival.Interaction
{
    /// <summary>
    /// The layer between the motion clips and the ground, run after the clips every frame:
    ///
    /// - Timing: a planted boot in the clips slides back at one known speed (stride.txt, written by
    ///   tools/blender/astronaut_suit.py), so the stride runs exactly as fast as the ground passes. When running,
    ///   only the time in the air is stretched: long floating bounds, as in Mars gravity, not faster legs.
    /// - Footholds: a planted boot is held where it landed. Standing still, the boots stay put while the body turns
    ///   and step round one at a time once they are too far off.
    /// - Direction: walking sideways or backwards turns the hips and the path of the feet, the chest keeps facing
    ///   ahead, and the stride plays backwards going back.
    /// - Weight: the body leans into speeding up, braking and turns; the knees take up a landing.
    /// - Small life: breathing, the helmet turning where you look, fingers that relax or grip.
    /// </summary>
    public sealed class AstronautGait
    {
        private readonly Transform root, hips, head, neck;
        private readonly Transform[] spine = new Transform[3], thigh = new Transform[2], shin = new Transform[2], foot = new Transform[2];
        private readonly float[] slide = { 1.42f, 2.7f, 3.4f }, duty = { 0.6f, 0.3f, 0.26f };   // walk, run, sprint
        private readonly Foothold[] holds = { new Foothold(), new Foothold() };
        private readonly Finger[] fingers;
        private float phase, move, sprint, bounce, hipDrop, squash, squashSpeed, turn, tuck;
        private bool backwards, running;
        private Vector3 lean, lastVelocity, lastRoot;
        private float lastYaw, lookYaw, lookPitch, gripL, gripR;
        /// <summary>Set by the arm when it holds something, each frame it does.</summary>
        public bool holdingRight, holdingLeft;

        private sealed class Foothold
        {
            public bool set, held;
            public Vector3 at, shift;       // where it stands; how far it is drawn from the clip's own place
            public float yaw, shiftYaw, lift;
            public float step = 1f, fromYaw;
            public Vector3 from;
        }
        private struct Finger { public Transform bone; public Quaternion rest; public Vector3 axis; public bool right, thumb, tip; }

        public AstronautGait(Transform root, Animator a, Transform model)
        {
            this.root = root;
            hips = a.GetBoneTransform(HumanBodyBones.Hips); head = a.GetBoneTransform(HumanBodyBones.Head); neck = a.GetBoneTransform(HumanBodyBones.Neck);
            for (int i = 0; i < 2; i++)
            {
                thigh[i] = a.GetBoneTransform(i == 1 ? HumanBodyBones.RightUpperLeg : HumanBodyBones.LeftUpperLeg);
                shin[i] = a.GetBoneTransform(i == 1 ? HumanBodyBones.RightLowerLeg : HumanBodyBones.LeftLowerLeg);
                foot[i] = a.GetBoneTransform(i == 1 ? HumanBodyBones.RightFoot : HumanBodyBones.LeftFoot);
            }
            Transform chest = head != null ? head.parent.parent : null;     // spine_03, up from the neck
            for (int i = 2; i >= 0 && chest != null && chest != hips; i--) { spine[i] = chest; chest = chest.parent; }
            var table = Resources.Load<TextAsset>(AstronautRig.Folder + "/stride");
            if (table != null)
                foreach (string line in table.text.Split('\n'))
                {
                    string[] w = line.Split(' ');
                    int k = w[0] == "Walk" ? 0 : w[0] == "Run" ? 1 : w[0] == "Sprint" ? 2 : -1;
                    if (k < 0 || w.Length < 3) continue;
                    slide[k] = float.Parse(w[1], System.Globalization.CultureInfo.InvariantCulture);
                    duty[k] = float.Parse(w[2], System.Globalization.CultureInfo.InvariantCulture);
                }
            // The model is in its rest pose now: arms out, palms down.
            var list = new System.Collections.Generic.List<Finger>();
            foreach (Transform t in model.GetComponentsInChildren<Transform>())
            {
                if (!t.name.StartsWith("digit_")) continue;
                bool thumb = t.name[6] == 'e', tip = t.name[7] == '2';
                Vector3 along = tip ? t.position - t.parent.position : t.GetChild(0).position - t.position;
                Vector3 palm = thumb ? -root.up - root.forward * 0.6f : -root.up;
                list.Add(new Finger { bone = t, rest = t.localRotation, right = t.name.EndsWith("_r"), thumb = thumb, tip = tip,
                    axis = Quaternion.Inverse(t.rotation) * Vector3.Cross(along, palm).normalized });
            }
            fingers = list.ToArray();
            Forget();
        }

        public bool Ready { get { return hips != null && thigh[0] != null && shin[0] != null && foot[0] != null && thigh[1] != null && shin[1] != null && foot[1] != null; } }

        /// <summary>Drops the footholds (after a jump in position, a ride, a seat or a bed).</summary>
        public void Forget()
        {
            foreach (Foothold h in holds) { h.set = h.held = false; h.shift = Vector3.zero; h.shiftYaw = 0f; h.step = 1f; }
            lastVelocity = Vector3.zero; running = false;
        }

        private float Mix(float[] v) { return sprint < 0.5f ? Mathf.Lerp(v[0], v[1], sprint * 2f) : Mathf.Lerp(v[1], v[2], sprint * 2f - 1f); }

        /// <summary>Moves the stride on by one frame. Phase is 0..2 pi; the left boot lands at 0, the right at pi.</summary>
        public float Advance(float phaseNow, Vector3 velocity, float moveBlend, float sprintBlend, bool grounded, float dt)
        {
            move = moveBlend; sprint = sprintBlend;
            Vector3 local = Quaternion.Inverse(root.rotation) * velocity; local.y = 0f;
            float speed = local.magnitude, cycle = Mathf.Repeat(phaseNow / (2f * Mathf.PI), 1f), d = Mix(duty);
            if (speed > 0.2f)
            {
                float angle = Mathf.Atan2(local.x, local.z) * Mathf.Rad2Deg;
                if (Mathf.Abs(angle) > (backwards ? 80f : 100f)) { backwards = true; angle = Mathf.DeltaAngle(180f, angle); } else backwards = false;
                turn = Mathf.LerpAngle(turn, angle, 1f - Mathf.Exp(-9f * dt));
            }
            else turn = Mathf.Lerp(turn, 0f, 1f - Mathf.Exp(-5f * dt));

            float rate = Mathf.Min(3.2f, speed / (Mix(slide) * Mathf.Clamp(moveBlend, 0.55f, 1f)));
            float half = Mathf.Repeat(cycle, 0.5f), airborne = Mathf.Max(0f, 0.5f - d);
            bounce = 0f;
            if (airborne > 0.02f)
            {
                float seconds = Mathf.Lerp(0.05f, 0.21f, sprint) * Mathf.Clamp01(moveBlend), u = (half - d) / airborne;
                if (u > 0f)
                {
                    float floating = airborne / Mathf.Max(seconds, airborne / Mathf.Max(rate, 0.01f));
                    rate = Mathf.Lerp(rate, floating, Mathf.Clamp01(Mathf.Min(u, 1f - u) * 6f + 0.35f));
                    bounce = 4f * u * (1f - u) * 0.055f * Mathf.Clamp01(sprint * 1.6f) * moveBlend;
                }
            }
            if (!grounded) rate *= 0.3f;
            return Mathf.Repeat(cycle + (backwards ? -rate : rate) * dt, 1f) * 2f * Mathf.PI;
        }

        /// <summary>Knees give on touching down; v is the falling speed in m/s.</summary>
        public void Land(float v) { squashSpeed -= Mathf.Clamp(v, 0f, 8f) * 0.32f; }

        /// <summary>Call after the clips have posed the body. ground gives the height of whatever is underfoot.</summary>
        public void Pose(System.Func<Vector3, float> ground, float phaseNow, Vector3 velocity, float air, float vertical, float viewYaw, float viewPitch, float dt)
        {
            if (!Ready || dt <= 0f) return;
            phase = Mathf.Repeat(phaseNow / (2f * Mathf.PI), 1f);
            float unit = root.lossyScale.y, onGround = 1f - air;
            Vector3 origin = root.position, up = Vector3.up;
            if ((origin - lastRoot).magnitude > 1.2f * unit) Forget();
            lastRoot = origin;

            // ---- weight
            Quaternion facing = root.rotation;
            float yawRate = Mathf.DeltaAngle(lastYaw, facing.eulerAngles.y) / dt; lastYaw = facing.eulerAngles.y;
            Vector3 push = Quaternion.Inverse(facing) * ((velocity - lastVelocity) / dt); lastVelocity = velocity;
            float speed = new Vector2(velocity.x, velocity.z).magnitude;
            Vector3 wantLean = new Vector3(Mathf.Clamp(push.x * 0.5f + Mathf.Clamp(yawRate, -200f, 200f) * speed * 0.008f, -9f, 9f), 0f, Mathf.Clamp(push.z * 0.75f, -11f, 9f)) * onGround;
            lean = Vector3.Lerp(lean, wantLean, 1f - Mathf.Exp(-7f * dt));
            squashSpeed += (-190f * squash - 22f * squashSpeed) * dt; squash = Mathf.Clamp(squash + squashSpeed * dt, -0.26f, 0.03f);
            tuck = Mathf.Lerp(tuck, air * Mathf.Clamp01(1f - Mathf.Abs(vertical + 0.1f)), 1f - Mathf.Exp(-8f * dt));

            // ---- where the clip has the feet, turned to the way of travel
            float way = turn * Mathf.Clamp01(move * 1.5f) * onGround;
            Quaternion path = Quaternion.AngleAxis(way, up), tilt = Quaternion.AngleAxis(lean.z, root.right) * Quaternion.AngleAxis(-lean.x, root.forward);
            var goal = new Vector3[2]; var pose = new Quaternion[2];
            for (int i = 0; i < 2; i++)
            {
                goal[i] = origin + path * (foot[i].position - origin) + up * (bounce + tuck * (i == 0 ? 0.20f : 0.11f)) * unit;
                pose[i] = Quaternion.AngleAxis(way * 0.8f, up) * foot[i].rotation;
            }
            hips.position = origin + tilt * (hips.position - origin) + up * bounce * unit;
            hips.rotation = tilt * Quaternion.AngleAxis(way * 0.55f, up) * hips.rotation;
            float breath = MarsCameraFeel.BreathPhase * 2f * Mathf.PI;
            for (int i = 0; i < 3; i++)
                if (spine[i] != null) spine[i].rotation = Quaternion.AngleAxis(-way * 0.55f / 3f, up) * Quaternion.AngleAxis(Mathf.Sin(breath) * -0.45f, root.right) * spine[i].rotation;

            // ---- footholds
            float d = Mix(duty), easeShift = Mathf.Exp(-11f * dt);
            bool walking = speed > 0.25f;
            for (int i = 0; i < 2; i++)
            {
                Foothold h = holds[i];
                float goalYaw = facing.eulerAngles.y + way * 0.8f;
                float u = Mathf.Repeat(phase - 0.5f * i, 1f) / d;
                bool plant = air < 0.2f && (!walking || (u > 0.02f && u < 0.92f));
                if (!plant) { h.held = false; h.step = 1f; }
                else if (!h.held) { h.held = true; h.at = goal[i] + h.shift; h.yaw = goalYaw + h.shiftYaw; h.step = 1f; }
                if (h.held)
                {
                    Vector3 off = h.at - goal[i]; off.y = 0f; float offYaw = Mathf.DeltaAngle(goalYaw, h.yaw);
                    if (walking)
                    {
                        // Moving off or turning hard: let go rather than drag the leg behind.
                        if (off.magnitude > 0.16f * unit || Mathf.Abs(offYaw) > 40f) { off *= easeShift; offYaw *= easeShift; h.at = goal[i] + off; h.yaw = goalYaw + offYaw; }
                        h.step = 1f;
                    }
                    else
                    {
                        Foothold other = holds[1 - i];
                        if (h.step >= 1f && other.step >= 1f && (off.magnitude > 0.13f * unit || Mathf.Abs(offYaw) > 28f)
                            && (off.magnitude / (0.13f * unit) + Mathf.Abs(offYaw) / 28f >= Off(1 - i, goal[1 - i], goalYaw, unit) || !other.held))
                        { h.step = 0f; h.from = h.at; h.fromYaw = h.yaw; }
                        if (h.step < 1f)
                        {
                            h.step = Mathf.Min(1f, h.step + dt / 0.30f); float s = h.step * h.step * (3f - 2f * h.step);
                            h.at = Vector3.Lerp(h.from, goal[i], s); h.yaw = Mathf.LerpAngle(h.fromYaw, goalYaw, s);
                            goal[i] += up * Mathf.Sin(h.step * Mathf.PI) * 0.07f * unit;
                            off = h.at - goal[i]; off.y = 0f; offYaw = Mathf.DeltaAngle(goalYaw, h.yaw);
                        }
                    }
                    h.shift = off; h.shiftYaw = offYaw;
                }
                else { h.shift *= easeShift; h.shiftYaw *= easeShift; }
                goal[i] += h.shift; pose[i] = Quaternion.AngleAxis(h.shiftYaw, up) * pose[i];
            }

            // ---- the ground under each boot
            float settle = 1f - Mathf.Exp(-16f * dt), low = 0f;
            for (int i = 0; i < 2; i++)
            {
                float want = Mathf.Clamp(ground(goal[i]) - origin.y, -0.32f * unit, 0.32f * unit) * onGround;
                holds[i].lift = holds[i].set ? Mathf.Lerp(holds[i].lift, want, settle) : want; holds[i].set = true;
                low = Mathf.Min(low, holds[i].lift);
            }
            hipDrop = Mathf.Lerp(hipDrop, low, settle);
            hips.position += up * (hipDrop + squash * unit);
            for (int i = 0; i < 2; i++)
            {
                goal[i] += up * holds[i].lift;
                AstronautRig.Bend(thigh[i], shin[i], foot[i], goal[i]);
                float reach = 0.1f * unit; Vector3 f = root.forward * reach, s = root.right * reach;
                Vector3 slope = Vector3.Cross(f * 2f + up * (ground(goal[i] + f) - ground(goal[i] - f)), s * 2f + up * (ground(goal[i] + s) - ground(goal[i] - s))).normalized;
                if (slope.y < 0.6f) slope = up;     // the edge of a step, not a slope
                foot[i].rotation = Quaternion.Slerp(Quaternion.identity, Quaternion.FromToRotation(up, slope), onGround) * pose[i];
            }

            // ---- helmet: turns with your view, never round past the shoulder
            float relative = Mathf.DeltaAngle(facing.eulerAngles.y, viewYaw);
            float keep = Mathf.InverseLerp(130f, 80f, Mathf.Abs(relative));
            float slow = 1f - Mathf.Exp(-8f * dt);
            lookYaw = Mathf.Lerp(lookYaw, Mathf.Clamp(relative, -48f, 48f) * keep, slow);
            lookPitch = Mathf.Lerp(lookPitch, Mathf.Clamp(viewPitch, -28f, 24f) * keep * 0.7f, slow);
            if (neck != null && head != null)
            {
                Quaternion q = Quaternion.AngleAxis(lookYaw * 0.5f, up) * Quaternion.AngleAxis(lookPitch * 0.5f, root.right);
                neck.rotation = q * neck.rotation; head.rotation = q * head.rotation;
            }
        }

        private float Off(int i, Vector3 goal, float goalYaw, float unit)
        {
            Vector3 off = holds[i].at - goal; off.y = 0f;
            return off.magnitude / (0.13f * unit) + Mathf.Abs(Mathf.DeltaAngle(goalYaw, holds[i].yaw)) / 28f;
        }

        /// <summary>Fingers: loosely curled, or closed round a handle.</summary>
        public void Hands(float dt)
        {
            float k = 1f - Mathf.Exp(-14f * dt);
            gripR = Mathf.Lerp(gripR, holdingRight ? 1f : 0f, k); gripL = Mathf.Lerp(gripL, holdingLeft ? 1f : 0f, k);
            holdingRight = holdingLeft = false;
            for (int i = 0; i < fingers.Length; i++)
            {
                Finger f = fingers[i];
                float grip = f.right ? gripR : gripL;
                float angle = f.thumb ? Mathf.Lerp(12f, f.tip ? 45f : 38f, grip) : Mathf.Lerp(f.tip ? 30f : 22f, f.tip ? 88f : 72f, grip);
                f.bone.localRotation = f.rest * Quaternion.AngleAxis(angle, f.axis);
            }
        }
    }
}
