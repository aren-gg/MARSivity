using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace MarsSurvival.Interaction
{
    /// <summary>
    /// The arms you see: the suit's own sleeves and gloves (Resources/Astronaut/Astronaut_Arms) hung on the view, apart
    /// from the full body, which only casts the shadow. This is how first-person games are usually built:
    ///
    /// - What is held moves first and the gloves follow it: a tool or a control calls <see cref="Hold"/> every frame
    ///   with the point and the line of its handle, and the arm bends (two-bone IK) to close the fist round it.
    /// - Weight comes from damped springs (<see cref="Offset"/>, <see cref="Tilt"/>), shared by the hands and the tool.
    /// - <see cref="Reach"/> sends a free hand out to what you use, closes it there and brings it back.
    /// - Close to a wall everything is drawn in toward the chest, so nothing pokes through (<see cref="Retract"/>).
    ///
    /// All positions are metres in view space: x right, y up, z ahead of the eyes.
    /// </summary>
    [DefaultExecutionOrder(100)]   // after the tools and vehicles have placed what the hands hold
    public sealed class FirstPersonArms : MonoBehaviour
    {
        public enum Touch { Grab, Press }

        private const string ModelPath = AstronautRig.Folder + "/Astronaut_Arms";
        private const float PalmAlong = 0.085f, PalmDown = 0.028f;   // wrist to the middle of a closed fist

        private sealed class Arm
        {
            public float side;                                      // -1 left, 1 right
            public Transform upper, fore, hand;
            public Quaternion upperRest, foreRest, handRest;        // in the model's space, arms straight out, palms down
            public float upperLength, foreLength;
            public readonly List<Finger> fingers = new List<Finger>();
            // Where the fist is and which way the thumb end of the handle points, view space.
            public Vector3 palm, thumb, heldPalm, heldThumb;
            public float curl, heldCurl, hold;
            public bool held;
            // Reaching for something.
            public Vector3 goal;
            public float reach = 1f;
            public Touch touch;
        }
        private struct Finger { public Transform bone; public Quaternion rest; public Vector3 axis; public bool thumb, tip, index; }

        /// <summary>A damped spring: pushed about, it settles back to zero with a little overshoot.</summary>
        private struct Spring
        {
            public Vector3 value, speed;
            public void Step(Vector3 target, float stiffness, float damping, float dt)
            {
                // Small steps whatever the frame rate: one long frame would otherwise throw it off to infinity for good.
                dt = Mathf.Min(dt, 0.1f);
                int steps = Mathf.CeilToInt(dt * 120f); float h = dt / Mathf.Max(1, steps);
                for (int i = 0; i < steps; i++) { speed += ((target - value) * stiffness - speed * damping) * h; value += speed * h; }
            }
        }

        private Transform model;
        private readonly Arm left = new Arm { side = -1f }, right = new Arm { side = 1f };
        private readonly List<Material> owned = new List<Material>();
        private Spring shift, turn;
        private Vector3 lastVelocity;
        private float phase, move, sprint, air, seat, retract;
        private bool shown = true;

        /// <summary>How far the hands and the held tool lag, sink and bounce (metres, view space).</summary>
        public Vector3 Offset { get { return shift.value + new Vector3(0f, -0.04f, -0.20f) * retract; } }
        /// <summary>The same as a turn, in degrees.</summary>
        public Vector3 Tilt { get { return turn.value; } }
        /// <summary>0 in the open, 1 with a wall right in front of the visor.</summary>
        public float Retract { get { return retract; } }

        public static FirstPersonArms Create(Transform eye, AstronautLook look)
        {
            var prefab = Resources.Load<GameObject>(ModelPath);
            if (prefab == null) return null;
            var root = new GameObject("First-person arms");
            root.transform.SetParent(eye, false);
            var arms = root.AddComponent<FirstPersonArms>();
            arms.Build(prefab, look);
            return arms;
        }

        private void Build(GameObject prefab, AstronautLook look)
        {
            model = Instantiate(prefab, transform, false).transform;
            model.localPosition = Vector3.zero; model.localRotation = Quaternion.identity;
            var animator = model.GetComponent<Animator>();
            if (animator != null) Destroy(animator);
            var bones = new Dictionary<string, Transform>();
            foreach (Transform t in model.GetComponentsInChildren<Transform>()) bones[t.name] = t;
            Find(left, bones, "_l"); Find(right, bones, "_r");
            Dress(look);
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
            RestPose(arm, out arm.palm, out arm.thumb, out arm.curl);
        }

        /// <summary>Puts on the materials of the suit being worn.</summary>
        public void Dress(AstronautLook look)
        {
            foreach (Material m in owned) Destroy(m);
            owned.Clear();
            foreach (Renderer r in model.GetComponentsInChildren<Renderer>(true))
            {
                Material[] slots = r.sharedMaterials;
                for (int i = 0; i < slots.Length; i++)
                {
                    if (slots[i] == null) continue;
                    slots[i] = AstronautRig.Suit(AstronautRig.Strip(slots[i].name).Replace("Astronaut ", ""), look);
                    owned.Add(slots[i]);
                }
                r.sharedMaterials = slots;
                r.shadowCastingMode = ShadowCastingMode.Off;      // the body casts the shadow
                if (r is SkinnedMeshRenderer s) s.updateWhenOffscreen = true;
            }
        }

        public void Show(bool on) { shown = on; }

        private void OnEnable() { AstronautLook.Changed += Redress; }
        private void OnDisable() { AstronautLook.Changed -= Redress; }
        private void Redress() { if (model != null) Dress(AstronautLook.Current); }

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
        }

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
            arm.touch = touch; arm.reach = 0f;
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
            phase = stride; move = moving; sprint = running; air = airborne; seat = seated;
            // Turning leaves the hands behind for a moment; speeding up and stopping swing them back and forward.
            Vector2 rate = Vector2.ClampMagnitude(look / dt, 420f);
            Vector3 local = transform.InverseTransformDirection(velocity), push = (local - lastVelocity) / dt; lastVelocity = local;
            push = Vector3.ClampMagnitude(push, 20f);
            shift.Step(new Vector3(-rate.x * 0.00007f, -rate.y * 0.00006f, 0f) - push * 0.0012f - Vector3.ClampMagnitude(local, 6f) * 0.002f, 130f, 17f, dt);
            turn.Step(new Vector3(rate.y * 0.012f, -rate.x * 0.016f, rate.x * 0.010f), 120f, 16f, dt);
            RaycastHit hit;
            float unit = transform.lossyScale.y, near = 0f;
            if (Physics.SphereCast(transform.position, 0.10f * unit, transform.forward, out hit, 0.62f * unit, Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore))
                near = 1f - Mathf.Clamp01((hit.distance / unit - 0.20f) / 0.42f);
            retract = Mathf.Lerp(retract, near, 1f - Mathf.Exp(-10f * dt));
        }

        // ------------------------------------------------------------------ posing

        /// <summary>An empty hand: low at the edge of the view, pumping with the run, out to the side in the air, on the desk when seated.</summary>
        private void RestPose(Arm arm, out Vector3 palm, out Vector3 thumb, out float curl)
        {
            float s = arm.side, swing = Mathf.Cos(phase) * s;       // the right arm is forward when the left boot lands
            Vector3 still = new Vector3(0.235f * s, -0.275f + 0.004f * Mathf.Sin(MarsCameraFeel.BreathPhase * 2f * Mathf.PI), 0.40f);
            Vector3 walk = new Vector3((0.245f - 0.012f * swing) * s, -0.265f + 0.025f * swing, 0.41f + 0.06f * swing);
            Vector3 run = new Vector3((0.215f - 0.045f * swing) * s, -0.235f + 0.06f * swing, 0.42f + 0.10f * swing);
            palm = Vector3.Lerp(Vector3.Lerp(still, walk, move), run, sprint * move);
            palm = Vector3.Lerp(palm, new Vector3(0.31f * s, -0.22f, 0.45f), air);
            palm = Vector3.Lerp(palm, new Vector3(0.17f * s, -0.27f, 0.46f), seat);
            thumb = Vector3.Slerp(new Vector3(-0.45f * s, 0.85f, 0.1f), new Vector3(-0.8f * s, 0.2f, 0.45f), Mathf.Max(air * 0.8f, seat)).normalized;
            curl = Mathf.Lerp(Mathf.Lerp(0.35f, 0.85f, sprint * move), 0.12f, Mathf.Max(air, seat));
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
            float dt = Time.deltaTime;
            Vector3 palm, thumb; float curl;
            RestPose(arm, out palm, out thumb, out curl);
            palm += Offset;
            float ease = 1f - Mathf.Exp(-16f * dt);
            arm.palm = Vector3.Lerp(arm.palm, palm, ease); arm.thumb = Vector3.Slerp(arm.thumb, thumb, ease).normalized; arm.curl = Mathf.Lerp(arm.curl, curl, ease);
            palm = arm.palm; thumb = arm.thumb; curl = arm.curl;

            if (arm.reach < 1f)
            {
                // Out in a third of the time, a moment on it, and back.
                arm.reach = Mathf.Min(1f, arm.reach + dt / 0.62f);
                float r = arm.reach, on = r < 0.34f ? 1f - Mathf.Pow(1f - r / 0.34f, 3f) : 1f - Smooth((r - 0.52f) / 0.48f);
                bool grab = arm.touch == Touch.Grab;
                palm = Vector3.Lerp(palm, arm.goal, on) + Vector3.up * 0.04f * Mathf.Sin(Mathf.Clamp01(r / 0.34f) * Mathf.PI);
                thumb = Vector3.Slerp(thumb, grab ? new Vector3(-0.35f * arm.side, 0.93f, 0f) : new Vector3(-0.95f * arm.side, 0.25f, 0.1f), on).normalized;
                curl = Mathf.Lerp(curl, grab ? Mathf.Lerp(0.05f, 0.9f, Smooth((r - 0.32f) / 0.14f)) : 0.05f, on);
            }

            // Onto the handle quickly, then exactly on it for as long as it is held.
            arm.hold = Mathf.MoveTowards(arm.hold, arm.held ? 1f : 0f, dt * (arm.held ? 9f : 5f));
            float h = Smooth(arm.hold);
            if (h > 0f)
            {
                palm = Vector3.Lerp(palm, arm.heldPalm, h); thumb = Vector3.Slerp(thumb, arm.heldThumb, h).normalized; curl = Mathf.Lerp(curl, arm.heldCurl, h);
            }
            Solve(arm, palm, thumb);
            foreach (Finger f in arm.fingers)
            {
                float open = f.thumb ? 8f : f.tip ? 12f : 6f, closed = f.thumb ? (f.tip ? 45f : 38f) : f.tip ? 88f : 72f;
                f.bone.localRotation = f.rest * Quaternion.AngleAxis(Mathf.Lerp(open, closed, curl), f.axis);
            }
        }

        /// <summary>Bends the arm so the fist closes round <paramref name="palm"/>, the handle running through it toward the thumb.</summary>
        private void Solve(Arm arm, Vector3 palm, Vector3 thumb)
        {
            float s = arm.side, a = arm.upperLength, b = arm.foreLength;
            Vector3 shoulder = new Vector3(0.21f * s, -0.27f, -0.10f), hint = new Vector3(0.62f * s, -0.72f, -0.05f);
            Vector3 out0 = Vector3.right * s;                       // rest: the arm straight out, the thumb ahead, the palm down
            Vector3 elbow = shoulder + (hint - shoulder).normalized * a, wrist = palm, along = Vector3.forward;
            Quaternion hand = Quaternion.identity;
            for (int pass = 0; pass < 3; pass++)
            {
                // The hand lies in line with the forearm, as far as the handle lets it.
                along = Vector3.ProjectOnPlane(palm - elbow, thumb);
                if (along.sqrMagnitude < 1e-6f) along = Vector3.ProjectOnPlane(Vector3.forward, thumb);
                hand = Quaternion.LookRotation(along, thumb) * Quaternion.Inverse(Quaternion.LookRotation(out0, Vector3.forward));
                wrist = palm - hand * (out0 * PalmAlong + Vector3.down * PalmDown);
                Vector3 to = wrist - shoulder; float d = to.magnitude, full = (a + b) * 0.985f;
                if (d > full) { shoulder += to / d * (d - full); to = wrist - shoulder; d = full; }     // the shoulder is out of sight: let it follow
                Vector3 dir = to / Mathf.Max(d, 1e-4f), bend = Vector3.ProjectOnPlane(hint - shoulder, dir).normalized;
                float up = (a * a - b * b + d * d) / (2f * Mathf.Max(d, 1e-4f));
                elbow = shoulder + dir * up + bend * Mathf.Sqrt(Mathf.Max(0f, a * a - up * up));
            }
            Quaternion upperTurn = Quaternion.FromToRotation(out0, elbow - shoulder);
            Vector3 foreDir = (wrist - elbow).normalized;
            Quaternion foreTurn = Quaternion.FromToRotation(upperTurn * out0, foreDir) * upperTurn;
            // The sleeve turns part of the way with the glove, the wrist bearing does the rest.
            float roll = Vector3.SignedAngle(Vector3.ProjectOnPlane(foreTurn * Vector3.forward, foreDir), Vector3.ProjectOnPlane(hand * Vector3.forward, foreDir), foreDir);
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
