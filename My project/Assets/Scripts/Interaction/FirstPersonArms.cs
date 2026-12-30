using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace MarsSurvival.Interaction
{
    /// <summary>
    /// The arms you see: the suit's own sleeves and gloves (Resources/Astronaut/Astronaut_Arms) hung on the view.
    /// This is how first-person games are usually built:
    ///
    /// - An empty hand hangs from a swinging arm: the stride drives shoulder and elbow angles (<see cref="Swing"/>), each
    ///   joint trailing the one above it, and the hand goes where they put it. Everything to tune is in <see cref="Motion"/>.
    /// - What is held moves first and the gloves follow it: a tool or a control calls <see cref="Hold"/> every frame
    ///   with the point and the line of its handle, and the arm bends (two-bone IK) to close the fist round it.
    /// - Weight comes from damped springs (<see cref="Offset"/>, <see cref="Tilt"/>), shared by the hands and the tool. The
    ///   turn is about <see cref="Pivot"/>, between the shoulders, so looking round swings the arms rather than sliding them.
    /// - <see cref="Reach"/> sends a free hand out to what you use, closes it there and brings it back.
    /// - Close to a wall everything is drawn in toward the chest, so nothing pokes through (<see cref="Step"/>).
    ///
    /// All positions are metres in view space: x right, y up, z ahead of the eyes.
    /// </summary>
    [DefaultExecutionOrder(100)]   // after the tools and vehicles have placed what the hands hold
    public sealed class FirstPersonArms : MonoBehaviour
    {
        public enum Touch { Grab, Press }

        private const string ModelPath = SuitMaterials.Folder + "/Astronaut_Arms";
        private const float PalmAlong = 0.085f, PalmDown = 0.028f;   // wrist to the middle of a closed fist
        private static readonly Vector3 ShoulderAt = new Vector3(0.21f, -0.27f, -0.10f);    // the right one

        /// <summary>The middle of the shoulders, view space: what <see cref="Tilt"/> turns about.</summary>
        public static readonly Vector3 Pivot = new Vector3(0f, -0.30f, -0.10f);

        /// <summary>One gait. Angles in degrees: the shoulder from hanging straight down, forward positive; the elbow from straight.</summary>
        [System.Serializable]
        private struct Gait
        {
            public float shoulder, shoulderSwing;   // middle of the swing, and how far it goes each way
            public float elbow, elbowSwing;         // bends more as the arm comes forward
            public float lane;                      // where the hand crosses the view, sideways / ahead: it rises and drops along this line
            public float roll, curl;                // thumb turned in from straight up; how closed the fist is
            public float wrist;                     // how loosely the hand trails the forearm
            public float lift;                      // metres the shoulders, out of sight, are carried up and forward: brings the forearm into view
            public Gait(float shoulder, float shoulderSwing, float elbow, float elbowSwing, float lane, float roll, float curl, float wrist, float lift)
            { this.shoulder = shoulder; this.shoulderSwing = shoulderSwing; this.elbow = elbow; this.elbowSwing = elbowSwing; this.lane = lane; this.roll = roll; this.curl = curl; this.wrist = wrist; this.lift = lift; }
            public static Gait Mix(Gait a, Gait b, float t)
            {
                return new Gait(Mathf.Lerp(a.shoulder, b.shoulder, t), Mathf.Lerp(a.shoulderSwing, b.shoulderSwing, t), Mathf.Lerp(a.elbow, b.elbow, t), Mathf.Lerp(a.elbowSwing, b.elbowSwing, t),
                                Mathf.Lerp(a.lane, b.lane, t), Mathf.Lerp(a.roll, b.roll, t), Mathf.Lerp(a.curl, b.curl, t), Mathf.Lerp(a.wrist, b.wrist, t), Mathf.Lerp(a.lift, b.lift, t));
            }
        }

        /// <summary>
        /// How the arms move: tune here. A pressurised suit holds its arms bent and a little out from the body, so even a
        /// walk is bent-armed. The hands rest at the bottom edge, just enter on a walk and pump into view on a run.
        /// </summary>
        [System.Serializable]
        private sealed class Motion
        {
            //                            shoulder  swing  elbow  swing  lane   roll  curl   wrist  lift
            public Gait still = new Gait(      55f,    0f,   60f,    0f, 0.60f,  48f, 0.35f,  0f,   0f);
            public Gait walk  = new Gait(    45.5f,   13f,   62f,    8f, 0.60f,  48f, 0.40f, 0.9f,  0f);
            public Gait run   = new Gait(      30f,   28f,   74f,    5f, 0.50f,  45f, 0.95f, 0.4f, 0.07f);
            public float elbowOut = 13f;            // degrees the elbow stands off the body
            public float forearmLag = 22f, handLag = 13f;   // how fast each follows the joint above it (1/s): lower trails more
            public float trunk = 4f;                // degrees the shoulders turn against the hips on a run (half on a walk)
            public float breath = 1.1f;             // degrees the resting arms rise with a breath
            public float strafe = 0.55f;            // share of the swing left when stepping sideways
            public float carrying = 0.7f;           // share of the swing left when the other hand holds something
            public float calm = 0.3f;               // share of all of it left with "Camera shake" off
            public Vector2 lookYaw = new Vector2(0.010f, 4.2f), lookPitch = new Vector2(0.008f, 3f);    // degrees of lag for each degree a second of turning, and the most
            public float lookRoll = 0.5f;           // roll that goes with the yaw lag
        }
        private readonly Motion motion = new Motion();

        private sealed class Arm
        {
            public float side;                                      // -1 left, 1 right
            public Transform upper, fore, hand;
            public Quaternion upperRest, foreRest, handRest;        // in the model's space, arms straight out, palms down
            public float upperLength, foreLength;
            public readonly List<Finger> fingers = new List<Finger>();
            // The joints, degrees: the elbow and the hand follow the upper arm late.
            public Lag bend, trail;
            // Where the fist is and which way the thumb end of the handle points, view space.
            public Vector3 heldPalm, heldThumb;
            public float heldCurl, hold;
            public Vector3 knuckles;                                // which way the fingers set off round the handle, or zero: in line with the forearm
            public bool held;
            // Reaching for something.
            public Vector3 goal, aim;
            public float reach = 1f, on;
            public Touch touch;
        }
        private struct Finger { public Transform bone; public Quaternion rest; public Vector3 axis; public bool thumb, tip, index; }

        /// <summary>A damped spring: pushed about, it settles back to zero with a little overshoot.</summary>
        internal struct Spring
        {
            public Vector3 value, speed;
            private Vector3 last;
            public void Step(Vector3 target, float stiffness, float damping, float dt)
            {
                // Small steps whatever the frame rate: one long frame would otherwise throw it off to infinity for good.
                dt = Mathf.Min(dt, 0.1f);
                int steps = Mathf.CeilToInt(dt * 240f); float h = dt / Mathf.Max(1, steps);
                for (int i = 1; i <= steps; i++) { speed += ((Vector3.Lerp(last, target, (float)i / steps) - value) * stiffness - speed * damping) * h; value += speed * h; }
                last = target;
            }
        }

        /// <summary>Follows a value a little late, by the same amount at any frame rate.</summary>
        internal struct Lag
        {
            public float value;
            private float last;
            private bool set;
            public float Step(float target, float rate, float dt)
            {
                if (!set) { set = true; value = last = target; }
                float behind = dt > 0f ? (target - last) / (dt * rate) : 0f;    // how far it trails a steady climb
                value = target - behind + (value - last + behind) * Mathf.Exp(-rate * dt);
                last = target;
                return value;
            }
            /// <summary>Moves it and what it follows together (a full turn of a phase).</summary>
            public void Shift(float by) { value += by; last += by; }
        }

        private Transform model;
        private readonly Arm left = new Arm { side = -1f }, right = new Arm { side = 1f };
        private readonly List<Material> owned = new List<Material>();
        private Spring shift, turn;
        private Vector3 lastVelocity;
        private Lag airEase, seatEase, sideEase, moveEase, beat, pace;
        private float boots;                    // the stride given, without the jump at a full turn
        private float phase, move, sprint, air, seat, retract, side;
        private bool shown = true;

        /// <summary>How far the hands and the held tool lag, sink and bounce (metres, view space).</summary>
        public Vector3 Offset { get { return shift.value + new Vector3(0f, -0.04f, -0.20f) * retract; } }
        /// <summary>The same as a turn, in degrees.</summary>
        public Vector3 Tilt { get { return turn.value; } }

        public static FirstPersonArms Create(Transform eye)
        {
            var prefab = Resources.Load<GameObject>(ModelPath);
            if (prefab == null) return null;
            var root = new GameObject("First-person arms");
            root.transform.SetParent(eye, false);
            var arms = root.AddComponent<FirstPersonArms>();
            arms.Build(prefab);
            return arms;
        }

        private void Build(GameObject prefab)
        {
            model = Instantiate(prefab, transform, false).transform;
            model.localPosition = Vector3.zero; model.localRotation = Quaternion.identity;
            var animator = model.GetComponent<Animator>();
            if (animator != null) Destroy(animator);
            var bones = new Dictionary<string, Transform>();
            foreach (Transform t in model.GetComponentsInChildren<Transform>()) bones[t.name] = t;
            Find(left, bones, "_l"); Find(right, bones, "_r");
            Dress();
        }

        private Vector3 InModel(Vector3 world) { return transform.InverseTransformPoint(world); }

        private void Find(Arm arm, Dictionary<string, Transform> bones, string end)
        {
            arm.upper = bones["upperarm" + end]; arm.fore = bones["lowerarm" + end]; arm.hand = bones["hand" + end];
            Quaternion inverse = Quaternion.Inverse(transform.rotation);
            arm.upperRest = inverse * arm.upper.rotation; arm.foreRest = inverse * arm.fore.rotation; arm.handRest = inverse * arm.hand.rotation;
            arm.upperLength = Vector3.Distance(InModel(arm.upper.position), InModel(arm.fore.position));
            arm.foreLength = Vector3.Distance(InModel(arm.fore.position), InModel(arm.hand.position));
            foreach (Transform t in arm.hand.GetComponentsInChildren<Transform>())
            {
                if (!t.name.StartsWith("digit_")) continue;
                bool thumb = t.name[6] == 'e', tip = t.name[7] == '2';
                Vector3 along = tip ? t.position - t.parent.position : t.GetChild(0).position - t.position;
                Vector3 toPalm = transform.rotation * (thumb ? new Vector3(0f, -1f, -0.6f) : Vector3.down);
                arm.fingers.Add(new Finger { bone = t, rest = t.localRotation, thumb = thumb, tip = tip, index = t.name[6] == 'a',
                    axis = Quaternion.Inverse(t.rotation) * Vector3.Cross(along, toPalm).normalized });
            }
        }

        /// <summary>Puts on the suit's materials.</summary>
        private void Dress()
        {
            foreach (Renderer r in model.GetComponentsInChildren<Renderer>(true))
            {
                Material[] slots = r.sharedMaterials;
                for (int i = 0; i < slots.Length; i++)
                {
                    if (slots[i] == null) continue;
                    slots[i] = SuitMaterials.For(slots[i].name);
                    owned.Add(slots[i]);
                }
                r.sharedMaterials = slots;
                r.shadowCastingMode = ShadowCastingMode.Off;
                if (r is SkinnedMeshRenderer s) s.updateWhenOffscreen = true;
            }
        }

        public void Show(bool on) { shown = on; }

        // ------------------------------------------------------------------ what the game asks for

        /// <summary>
        /// Keeps a hand on something this frame. <paramref name="thumb"/> runs along the handle, toward the thumb
        /// (world space); <paramref name="curl"/> is 1 for a closed fist, 0 for a flat hand.
        /// </summary>
        public void Hold(bool rightHand, Vector3 at, Vector3 thumb, float curl)
        {
            Arm arm = rightHand ? right : left;
            arm.held = true;
            arm.heldPalm = InModel(at); arm.heldThumb = transform.InverseTransformDirection(thumb).normalized; arm.heldCurl = curl;
            arm.knuckles = Vector3.zero;
        }

        /// <summary>After <see cref="Hold"/>, for a handle nearly in line with the forearm: which way round it the hand sits (view space).</summary>
        internal void Knuckles(bool rightHand, Vector3 toward) { (rightHand ? right : left).knuckles = toward; }

        /// <summary>Reaches for a point in the world with a free hand, the nearer one if both are, and comes back.</summary>
        public void Reach(Vector3 at, Touch touch)
        {
            Vector3 to = InModel(at);
            bool useRight = right.hold < 0.5f && (left.hold > 0.5f || to.x > -0.05f);
            Arm arm = useRight ? right : left;
            // What is out of arm's length is reached toward.
            Vector3 flat = to.normalized * Mathf.Min(to.magnitude - 0.04f, 0.62f);
            flat.z = Mathf.Max(0.34f, flat.z);
            arm.goal = new Vector3(Mathf.Clamp(flat.x, -0.32f, 0.32f), Mathf.Clamp(flat.y, -0.34f, 0.20f), flat.z);
            if (arm.reach >= 1f) { arm.aim = arm.goal; arm.on = 0f; }
            arm.touch = touch; arm.reach = 0f;      // already on its way somewhere: it carries on from where it is
        }

        /// <summary>Where a picked-up thing starts its way into the hand: toward it, no further than the arm goes. World space.</summary>
        public Vector3 WithinReach(Vector3 world)
        {
            Vector3 to = InModel(world);
            to = to.normalized * Mathf.Min(to.magnitude, 0.66f); to.z = Mathf.Max(0.34f, to.z);
            return transform.TransformPoint(to);
        }

        /// <summary>A push, metres per second in view space (landing, a tool finishing its work).</summary>
        public void Push(Vector3 speed, Vector3 spin) { shift.speed += speed; turn.speed += spin; }

        /// <summary>Called by the astronaut once a frame, after moving and before anything held is placed.</summary>
        public void Step(Vector2 look, Vector3 velocity, float stride, float moving, float running, float airborne, float seated, float dt)
        {
            if (dt <= 0f) return;
            move = moveEase.Step(moving, 13f, dt); sprint = running;    // a jump cuts the walk off at once: the arms take a moment
            // In step with the boots, but without the jerk where a boot pushes off and the stride suddenly hangs: that
            // is smoothed, and the delay it costs is given back from the average pace. It runs backwards as well.
            float on = Mathf.DeltaAngle(boots * Mathf.Rad2Deg, stride * Mathf.Rad2Deg) * Mathf.Deg2Rad;
            boots += on;
            phase = beat.Step(boots, 16f, dt) + pace.Step(on / dt, 5f, dt) / 16f;
            if (Mathf.Abs(boots) > 20f * Mathf.PI) { float back = -Mathf.Sign(boots) * 20f * Mathf.PI; boots += back; phase += back; beat.Shift(back); }
            air = airEase.Step(airborne, 9f, dt); seat = seatEase.Step(seated, 9f, dt);
            float ease = MarsTrainer.UI.CameraPrefs.Effects ? 1f : motion.calm;
            // Turning leaves the arms behind for a moment, swung about the shoulders; speeding up and stopping swing them back and forward.
            Vector2 rate = look / dt;
            Vector3 local = transform.InverseTransformDirection(velocity), push = (local - lastVelocity) / dt; lastVelocity = local;
            push = Vector3.ClampMagnitude(push, 20f);
            side = sideEase.Step(Mathf.Clamp01(Mathf.Abs(local.x) / Mathf.Max(0.5f, local.magnitude)), 8f, dt);
            Vector3 lean = push * 0.0012f + Vector3.ClampMagnitude(local, 6f) * 0.002f; lean.x *= 0.4f;
            shift.Step(-lean * ease, 130f, 17f, dt);
            float yaw = Limit(rate.x * motion.lookYaw.x, motion.lookYaw.y), pitch = Limit(rate.y * motion.lookPitch.x, motion.lookPitch.y);
            turn.Step(new Vector3(pitch, -yaw, yaw * motion.lookRoll) * ease, 120f, 16f, dt);
            Bend(right, dt); Bend(left, dt);
            RaycastHit hit;
            float unit = transform.lossyScale.y, near = 0f;
            if (Physics.SphereCast(transform.position, 0.10f * unit, transform.forward, out hit, 0.62f * unit, Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore))
                near = 1f - Mathf.Clamp01((hit.distance / unit - 0.20f) / 0.42f);
            retract = Mathf.Lerp(retract, near, 1f - Mathf.Exp(-10f * dt));
        }

        // ------------------------------------------------------------------ posing

        /// <summary>Straight at first, then flattening out toward the limit: a mouse flick has no hard stop in it.</summary>
        private static float Limit(float x, float most) { return most * (float)System.Math.Tanh(x / most); }

        /// <summary>-1 the arm all the way back, 1 all the way forward: the right one is forward as the left boot lands.</summary>
        private float Stride(Arm arm) { return Mathf.Cos(phase) * arm.side; }

        private Gait Now { get { return Gait.Mix(Gait.Mix(motion.still, motion.walk, move), motion.run, sprint * move); } }

        /// <summary>The upper arm's angle now: the only joint the stride drives.</summary>
        private float Shoulder(Arm arm, Gait g)
        {
            float share = Mathf.Lerp(1f, motion.strafe, side) * Mathf.Lerp(1f, motion.carrying, (arm == right ? left : right).hold) * (MarsTrainer.UI.CameraPrefs.Effects ? 1f : motion.calm);
            // At rest the arms rise with the breath, the left a moment after the right.
            float breath = Mathf.Sin((MarsCameraFeel.BreathPhase - (arm == left ? 0.07f : 0f)) * 2f * Mathf.PI) * motion.breath * (1f - move);
            return g.shoulder + g.shoulderSwing * Stride(arm) * share + breath;
        }

        /// <summary>Lets the forearm follow the upper arm, and the hand follow the forearm, each a little later.</summary>
        private void Bend(Arm arm, float dt)
        {
            Gait g = Now;
            float shoulder = Shoulder(arm, g), forward = g.shoulderSwing > 0.01f ? (shoulder - g.shoulder) / g.shoulderSwing : 0f;
            float fore = arm.bend.Step(shoulder + g.elbow + g.elbowSwing * forward, motion.forearmLag, dt);
            arm.trail.Step(fore, motion.handLag, dt);
        }

        /// <summary>
        /// An empty hand, from the joints up: the shoulder turns with the trunk, the upper arm swings from it, the forearm and
        /// the hand trail. The upper arm rolls just enough to keep the hand in one upright plane through the eye, so on
        /// screen it rises and drops along a line instead of raking across.
        /// </summary>
        private void Swing(Arm arm, out Vector3 shoulder, out Vector3 elbow, out Vector3 palm, out Vector3 thumb, out float curl)
        {
            Gait g = Now;
            float s = arm.side, up = Shoulder(arm, g) * Mathf.Deg2Rad, fore = arm.bend.value * Mathf.Deg2Rad, out_ = motion.elbowOut * Mathf.Deg2Rad;
            float trunk = motion.trunk * Mathf.Lerp(0.5f, 1f, sprint) * move * Stride(arm) * Mathf.Deg2Rad;
            shoulder = new Vector3(ShoulderAt.x * s, ShoulderAt.y + g.lift, ShoulderAt.z + g.lift + ShoulderAt.x * Mathf.Sin(trunk));
            elbow = shoulder + new Vector3(s * Mathf.Sin(out_), -Mathf.Cos(up) * Mathf.Cos(out_), Mathf.Sin(up) * Mathf.Cos(out_)) * arm.upperLength;
            float reach = arm.foreLength + PalmAlong, turnIn = 0.4f;
            Vector3 along = Vector3.forward;
            for (int pass = 0; pass < 3; pass++)
            {
                along = new Vector3(-s * turnIn, -Mathf.Cos(fore) * Mathf.Sqrt(1f - turnIn * turnIn), Mathf.Sin(fore) * Mathf.Sqrt(1f - turnIn * turnIn));
                float ahead = Mathf.Max(0.24f, elbow.z + along.z * reach);
                turnIn = Mathf.Clamp((elbow.x * s - g.lane * ahead) / reach, 0f, 0.75f);
            }
            // The thumb square to the forearm, then tipped by however far the hand is behind it.
            Vector3 above = Vector3.ProjectOnPlane(Vector3.up - Vector3.forward * 0.2f, along).normalized;
            thumb = Quaternion.AngleAxis(g.roll * s, along) * above;
            thumb = Quaternion.AngleAxis(Mathf.Clamp((arm.bend.value - arm.trail.value) * g.wrist, -25f, 25f), Vector3.right) * thumb;
            palm = elbow + along * reach;
            curl = g.curl;
        }

        private void LateUpdate()
        {
            if (model == null) return;
            if (model.gameObject.activeSelf != shown) model.gameObject.SetActive(shown);
            if (shown) { Pose(right); Pose(left); }
            left.held = right.held = false;
        }

        private static float Smooth(float t) { t = Mathf.Clamp01(t); return t * t * (3f - 2f * t); }

        private void Pose(Arm arm)
        {
            float dt = Time.deltaTime, s = arm.side;
            Vector3 shoulder, elbow, palm, thumb; float curl;
            Swing(arm, out shoulder, out elbow, out palm, out thumb, out curl);
            // Out to the side in the air, on the desk when seated.
            float sit = Smooth(seat);
            palm = Vector3.Lerp(Vector3.Lerp(palm, new Vector3(0.27f * s, -0.23f, 0.43f), air), new Vector3(0.17f * s, -0.27f, 0.46f), sit);
            thumb = Vector3.Slerp(thumb, new Vector3(-0.8f * s, 0.2f, 0.45f), Mathf.Max(air * 0.8f, sit)).normalized;
            curl = Mathf.Lerp(curl, 0.12f, Mathf.Max(air, sit));
            float swung = 1f - Mathf.Max(air, sit);
            // Left behind by the turn of the head, about the shoulders.
            Quaternion lag = Quaternion.Euler(Tilt);
            palm = Pivot + lag * (palm - Pivot) + Offset; elbow = Pivot + lag * (elbow - Pivot) + Offset; thumb = lag * thumb;

            if (arm.reach < 1f)
            {
                // Out in a third of the time, a moment on it, and back.
                arm.reach = Mathf.Min(1f, arm.reach + dt / 0.62f);
                float r = arm.reach, u = Mathf.Clamp01(r / 0.34f), lift = Mathf.Sin(u * Mathf.PI);
                arm.on = r < 0.34f ? Mathf.Max(arm.on, Smooth(u)) : 1f - Smooth((r - 0.52f) / 0.48f);
                arm.aim = Vector3.Lerp(arm.aim, arm.goal, 1f - Mathf.Exp(-22f * dt));
                float on = arm.on;
                bool grab = arm.touch == Touch.Grab;
                palm = Vector3.Lerp(palm, arm.aim, on) + Vector3.up * 0.04f * lift * lift;
                thumb = Vector3.Slerp(thumb, grab ? new Vector3(-0.35f * s, 0.93f, 0f) : new Vector3(-0.95f * s, 0.25f, 0.1f), on).normalized;
                curl = Mathf.Lerp(curl, grab ? Mathf.Lerp(0.05f, 0.9f, Smooth((r - 0.32f) / 0.14f)) : 0.05f, on);
                swung *= 1f - on;
            }

            // Onto the handle quickly, then exactly on it for as long as it is held.
            arm.hold = Mathf.MoveTowards(arm.hold, arm.held ? 1f : 0f, dt * (arm.held ? 6.5f : 5f));
            float h = Smooth(arm.hold);
            if (h > 0f)
            {
                palm = Vector3.Lerp(palm, arm.heldPalm, h); thumb = Vector3.Slerp(thumb, arm.heldThumb, h).normalized; curl = Mathf.Lerp(curl, arm.heldCurl, h);
                swung *= 1f - h;
            }
            // A swinging elbow is where the joints put it; a hand on something has its elbow down and out.
            Vector3 still = new Vector3(ShoulderAt.x * s, ShoulderAt.y, ShoulderAt.z);
            shoulder = Vector3.Lerp(still, shoulder, swung);
            Vector3 hint = Vector3.Lerp(still + new Vector3(0.41f * s, -0.45f, 0.05f).normalized * arm.upperLength, elbow, swung);
            Solve(arm, shoulder, hint, palm, thumb);
            foreach (Finger f in arm.fingers)
            {
                float open = f.thumb ? 8f : f.tip ? 12f : 6f, closed = f.thumb ? (f.tip ? 45f : 38f) : f.tip ? 88f : 72f;
                f.bone.localRotation = f.rest * Quaternion.AngleAxis(Mathf.Lerp(open, closed, curl), f.axis);
            }
        }

        /// <summary>Bends the arm so the fist closes round <paramref name="palm"/>, the handle running through it toward the thumb.</summary>
        private void Solve(Arm arm, Vector3 shoulder, Vector3 hint, Vector3 palm, Vector3 thumb)
        {
            float s = arm.side, a = arm.upperLength, b = arm.foreLength;
            Vector3 out0 = Vector3.right * s;                       // rest: the arm straight out, the thumb ahead, the palm down
            Vector3 elbow = shoulder + (hint - shoulder).normalized * a, wrist = palm, along = Vector3.forward;
            Quaternion hand = Quaternion.identity;
            float told = arm.knuckles == Vector3.zero ? 0f : Smooth(arm.hold);
            for (int pass = 0; pass < 3; pass++)
            {
                // The hand lies in line with the forearm, as far as the handle lets it.
                along = Vector3.ProjectOnPlane((palm - elbow).normalized, thumb);
                // A handle that runs along the forearm (the torch) says nothing about that, so its tool does.
                if (told > 0f) along = Vector3.Slerp(along.normalized, Vector3.ProjectOnPlane(arm.knuckles, thumb).normalized, told);
                if (along.sqrMagnitude < 1e-6f) along = Vector3.ProjectOnPlane(Vector3.forward, thumb);
                hand = Quaternion.LookRotation(along, thumb) * Quaternion.Inverse(Quaternion.LookRotation(out0, Vector3.forward));
                wrist = palm - hand * (out0 * PalmAlong + Vector3.down * PalmDown);
                Vector3 to = wrist - shoulder; float d = to.magnitude, near = (a + b) * 0.90f, last = (a + b) * 0.08f;
                if (d > near)
                {
                    // Nearly straight: the elbow eases toward its end and the shoulder, out of sight, gives the rest.
                    float held = near + last * (1f - Mathf.Exp((near - d) / last));
                    shoulder += to / d * (d - held); to = wrist - shoulder; d = held;
                }
                Vector3 dir = to / Mathf.Max(d, 1e-4f), bend = Vector3.ProjectOnPlane(hint - shoulder, dir).normalized;
                float up = (a * a - b * b + d * d) / (2f * Mathf.Max(d, 1e-4f));
                elbow = shoulder + dir * up + bend * Mathf.Sqrt(Mathf.Max(0f, a * a - up * up));
            }
            Quaternion upperTurn = Quaternion.FromToRotation(out0, elbow - shoulder);
            Vector3 foreDir = (wrist - elbow).normalized;
            Quaternion foreTurn = Quaternion.FromToRotation(upperTurn * out0, foreDir) * upperTurn;
            // The sleeve turns part of the way with the glove, the wrist bearing does the rest.
            // (The hand's turn against the forearm, split into bend and twist: the twist stays clear however far the wrist bends.
            // A forearm turns from palm down to palm up, so it is counted either way from thumb up, never round the back.)
            Quaternion wristTurn = hand * Quaternion.Inverse(foreTurn);
            float roll = -90f * s + Mathf.DeltaAngle(-90f * s, 2f * Mathf.Rad2Deg * Mathf.Atan2(Vector3.Dot(new Vector3(wristTurn.x, wristTurn.y, wristTurn.z), foreDir), wristTurn.w));
            upperTurn = Quaternion.AngleAxis(roll * 0.25f, (elbow - shoulder).normalized) * upperTurn;
            foreTurn = Quaternion.AngleAxis(roll * 0.7f, foreDir) * foreTurn;
            Quaternion view = transform.rotation;
            arm.upper.position = transform.TransformPoint(shoulder); arm.upper.rotation = view * upperTurn * arm.upperRest;
            arm.fore.rotation = view * foreTurn * arm.foreRest;
            arm.hand.rotation = view * hand * arm.handRest;
        }

        private void OnDestroy() { foreach (Material m in owned) if (m != null) Destroy(m); }
    }
}
