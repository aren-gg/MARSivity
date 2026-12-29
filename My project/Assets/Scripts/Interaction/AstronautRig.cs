using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Animations;
using UnityEngine.Playables;
using UnityEngine.Rendering;

namespace MarsSurvival.Interaction
{
    /// <summary>
    /// The playable astronaut: a pressure suit built the way a real one is, from a hard upper torso, bellows and
    /// rotating bearings (tools/blender/astronaut_suit.py, Resources/Astronaut/Astronaut), as one skinned mesh.
    /// The helmet never comes off.
    ///
    /// Motion is real motion capture (CMU Graphics Lab Motion Capture Database) for idle, walk, run, sprint and
    /// the airborne pose, re-baked onto this skeleton with exact footfalls (Resources/Astronaut/Astronaut_Clips).
    /// Driven by <see cref="MarsAstronautBody"/>: a playable graph blends the clips from the player's move, sprint
    /// and air blends, then <see cref="AstronautGait"/> fits the result to the ground, the direction of travel
    /// and the view.
    /// </summary>
    public sealed class AstronautRig
    {
        public const string Folder = "Astronaut";
        private const string ModelPath = Folder + "/Astronaut";

        public static bool Available() { return Resources.Load<GameObject>(ModelPath) != null; }

        /// <summary>False when the model did not import as Humanoid (it can't animate); the caller falls back.</summary>
        public bool Usable { get { return animator != null && animator.isHuman && upperArmL != null && upperArmR != null; } }

        public readonly GameObject root;
        private readonly Transform model;
        private readonly Animator animator;
        private PlayableGraph graph;
        private AnimationMixerPlayable locomotion;
        private readonly AnimationClipPlayable[] stride = new AnimationClipPlayable[3];   // walk, run, sprint
        private readonly Transform head, upperArmL, upperArmR, lowerArmL, lowerArmR, handL, handR;
        private readonly List<Object> owned = new List<Object>();
        private readonly AstronautLook look;
        /// <summary>Fits the clips to the ground and the way you move.</summary>
        public readonly AstronautGait gait;
        private Vector3 fistL, fistR;
        private bool headVisible = true;
        private Vector3 headScale = Vector3.one;
        private const float BlendRate = 12f;
        private readonly float[] weight = new float[5], target = new float[5];   // idle, walk, run, sprint, fall
        private bool weightsSet;

        public AstronautRig(Transform parent, AstronautLook look)
        {
            this.look = look;
            root = new GameObject("Astronaut Rig");
            root.transform.SetParent(parent, false);
            GameObject prefab = Resources.Load<GameObject>(ModelPath);
            model = Object.Instantiate(prefab, root.transform, false).transform;
            model.name = prefab.name;
            animator = model.GetComponent<Animator>() ?? model.gameObject.AddComponent<Animator>();
            animator.applyRootMotion = false;
            animator.cullingMode = AnimatorCullingMode.AlwaysAnimate;

            // Humanoid animation already faces the body along the Animator's +Z, so the model is
            // left as imported (turning it by its toes as well makes it walk backwards).
            head = Bone(HumanBodyBones.Head);
            upperArmL = Bone(HumanBodyBones.LeftUpperArm); upperArmR = Bone(HumanBodyBones.RightUpperArm);
            lowerArmL = Bone(HumanBodyBones.LeftLowerArm); lowerArmR = Bone(HumanBodyBones.RightLowerArm);
            handL = Bone(HumanBodyBones.LeftHand); handR = Bone(HumanBodyBones.RightHand);
            if (head != null) headScale = head.localScale;
            // In the rest pose the arms are out with the palms down, so the thumb side of each fist is forward.
            if (handL != null) fistL = Quaternion.Inverse(handL.rotation) * root.transform.forward;
            if (handR != null) fistR = Quaternion.Inverse(handR.rotation) * root.transform.forward;

            if (animator.isHuman) gait = new AstronautGait(root.transform, animator, model);
            Recolour();
            BuildGraph();
        }

        private Transform Bone(HumanBodyBones b)
        {
            return animator != null && animator.isHuman ? animator.GetBoneTransform(b) : null;
        }

        // ------------------------------------------------------------------ animation

        private static AnimationClip Clip(AnimationClip[] clips, string name)
        {
            foreach (AnimationClip c in clips)
                if (c.name == name || c.name.EndsWith("|" + name)) return c;
            return null;
        }

        private void BuildGraph()
        {
            // Only humanoid clips retarget onto the body; a generic import would drive the model's
            // root node and lay it flat, so it is ignored (the body stands still).
            AnimationClip[] clips = System.Array.FindAll(Resources.LoadAll<AnimationClip>(Folder + "/Astronaut_Clips"), c => c.humanMotion);
            if (clips.Length == 0 || !animator.isHuman)
            {
                Debug.LogWarning("Astronaut: no humanoid clips in Resources/" + Folder + "/Astronaut_Clips (re-import it as Humanoid); the astronaut stands still.");
                return;
            }
            graph = PlayableGraph.Create("Astronaut");
            graph.SetTimeUpdateMode(DirectorUpdateMode.Manual);
            var output = AnimationPlayableOutput.Create(graph, "Body", animator);

            locomotion = AnimationMixerPlayable.Create(graph, 5);
            Add(locomotion, 0, Clip(clips, "Idle"));
            stride[0] = Add(locomotion, 1, Clip(clips, "Walk"));
            stride[1] = Add(locomotion, 2, Clip(clips, "Run"));
            stride[2] = Add(locomotion, 3, Clip(clips, "Sprint"));
            Add(locomotion, 4, Clip(clips, "Fall"));
            locomotion.SetInputWeight(0, 1f);
            output.SetSourcePlayable(locomotion);
            graph.Play();
        }

        private AnimationClipPlayable Add(AnimationMixerPlayable mixer, int input, AnimationClip clip)
        {
            AnimationClipPlayable p = clip != null ? AnimationClipPlayable.Create(graph, clip) : AnimationClipPlayable.Create(graph, new AnimationClip());
            graph.Connect(p, 0, mixer, input);
            mixer.SetInputWeight(input, 0f);
            return p;
        }

        public void Animate(float phase, float move, float sprint, float air, float vertical, float time, float dt)
        {
            if (!graph.IsValid()) return;
            float ground = 1f - air;
            target[0] = (1f - move) * ground;
            target[1] = move * ground * Mathf.Clamp01(1f - sprint * 2f);
            target[2] = move * ground * (sprint < 0.5f ? sprint * 2f : 2f - sprint * 2f);
            target[3] = move * ground * Mathf.Clamp01(sprint * 2f - 1f);
            target[4] = air;
            // Each clip eases towards its weight (about a fifth of a second), so take-offs, landings
            // and walk-to-run changes cross-fade instead of snapping; the sum is kept at one.
            float ease = weightsSet ? 1f - Mathf.Exp(-BlendRate * dt) : 1f;
            float total = 0f;
            for (int i = 0; i < weight.Length; i++) { weight[i] = Mathf.Lerp(weight[i], target[i], ease); total += weight[i]; }
            weightsSet = true;
            for (int i = 0; i < weight.Length; i++) locomotion.SetInputWeight(i, total > 1e-4f ? weight[i] / total : (i == 0 ? 1f : 0f));

            // The stride clips follow the player's stride phase (one turn = a left and a right step).
            float cycle = Mathf.Repeat(phase / (2f * Mathf.PI), 1f);
            foreach (AnimationClipPlayable p in stride)
                if (p.IsValid() && p.GetAnimationClip() != null) { p.SetSpeed(0); p.SetTime(cycle * p.GetAnimationClip().length); }

            graph.Evaluate(dt);
            ApplyHead();
            if (gait != null) gait.Hands(dt);
        }

        /// <summary>Bends the legs into a seat: thighs forward to level, shins back down (t 0 standing, 1 seated).
        /// Call after <see cref="Animate"/>, which poses the rest of the body.</summary>
        public void Sit(float t)
        {
            if (t <= 0f || animator == null) return;
            Vector3 side = root.transform.right;
            foreach (var (thigh, shin) in new[] { (HumanBodyBones.LeftUpperLeg, HumanBodyBones.LeftLowerLeg), (HumanBodyBones.RightUpperLeg, HumanBodyBones.RightLowerLeg) })
            {
                Transform a = Bone(thigh), b = Bone(shin);
                if (a == null || b == null) continue;
                a.rotation = Quaternion.AngleAxis(-88f * t, side) * a.rotation;
                b.rotation = Quaternion.AngleAxis(88f * t, side) * b.rotation;
            }
        }

        // ------------------------------------------------------------------ limbs

        /// <summary>Two-bone reach that keeps the knee bending the way it already does.</summary>
        internal static void Bend(Transform thigh, Transform shin, Transform foot, Vector3 goal)
        {
            float a = Vector3.Distance(thigh.position, shin.position), b = Vector3.Distance(shin.position, foot.position);
            Vector3 to = goal - thigh.position;
            float distance = Mathf.Clamp(to.magnitude, Mathf.Abs(a - b) + 1e-4f, (a + b) * 0.9995f);
            Vector3 dir = to.normalized, knee = shin.position - thigh.position;
            Vector3 bend = Vector3.ProjectOnPlane(knee, dir);
            if (bend.sqrMagnitude < 1e-8f) return;
            float along = (a * a - b * b + distance * distance) / (2f * distance);
            Vector3 kneeAt = thigh.position + dir * along + bend.normalized * Mathf.Sqrt(Mathf.Max(0f, a * a - along * along));
            Vector3 footAt = thigh.position + dir * distance;
            thigh.rotation = Quaternion.FromToRotation(shin.position - thigh.position, kneeAt - thigh.position) * thigh.rotation;
            shin.rotation = Quaternion.FromToRotation(foot.position - shin.position, footAt - shin.position) * shin.rotation;
        }

        // ------------------------------------------------------------------ head

        /// <summary>First person hides the head (and the helmet with it) by shrinking the head bone.</summary>
        public void SetHeadVisible(bool visible) { headVisible = visible; ApplyHead(); }

        private void ApplyHead()
        {
            if (head != null) head.localScale = headVisible ? headScale : headScale * 0.001f;
            // First person: the whole suit only casts its shadow, so the torso and pack never block the view.
            var mode = headVisible ? UnityEngine.Rendering.ShadowCastingMode.On : UnityEngine.Rendering.ShadowCastingMode.ShadowsOnly;
            if (renderers == null) renderers = root.GetComponentsInChildren<Renderer>(true);
            foreach (Renderer r in renderers) if (r != null) r.shadowCastingMode = mode;
        }
        private Renderer[] renderers;

        // ------------------------------------------------------------------ holding things

        public Transform Foot(bool right) { return Bone(right ? HumanBodyBones.RightFoot : HumanBodyBones.LeftFoot); }

        public Vector3 ShoulderPosition(bool right) { return (right ? upperArmR : upperArmL).position; }

        public float ArmReach(bool right)
        {
            Transform u = right ? upperArmR : upperArmL, l = right ? lowerArmR : lowerArmL, h = right ? handR : handL;
            return Vector3.Distance(u.position, l.position) + Vector3.Distance(l.position, h.position) + 0.07f * root.transform.lossyScale.y;
        }

        /// <summary>Two-bone IK on the skinned arm so the glove sits on <paramref name="grip"/>.</summary>
        public void ReachArm(bool right, Vector3 grip, Vector3 handleUp, Vector3 elbowHint)
        {
            Transform upper = right ? upperArmR : upperArmL, fore = right ? lowerArmR : lowerArmL, hand = right ? handR : handL;
            if (upper == null || fore == null || hand == null) return;
            Vector3 shoulder = upper.position;
            float palm = 0.07f * root.transform.lossyScale.y;
            float a = Vector3.Distance(shoulder, fore.position), b = Vector3.Distance(fore.position, hand.position) + palm;
            Vector3 toGrip = grip - shoulder;
            float distance = toGrip.magnitude;
            if (distance < 1e-5f) return;
            Vector3 dir = toGrip / distance;
            distance = Mathf.Clamp(distance, Mathf.Abs(a - b) + 1e-4f, (a + b) * 0.9999f);
            float along = (a * a - b * b + distance * distance) / (2f * distance);
            float outward = Mathf.Sqrt(Mathf.Max(0f, a * a - along * along));
            Vector3 hint = elbowHint - shoulder;
            Vector3 bend = hint - dir * Vector3.Dot(hint, dir);
            if (bend.sqrMagnitude < 1e-8f) bend = Vector3.down - dir * Vector3.Dot(Vector3.down, dir);
            Vector3 elbow = shoulder + dir * along + bend.normalized * outward;
            Vector3 target = shoulder + dir * distance;

            upper.rotation = Quaternion.FromToRotation(fore.position - shoulder, elbow - shoulder) * upper.rotation;
            Vector3 palmPoint = hand.position + (hand.position - fore.position).normalized * palm;
            fore.rotation = Quaternion.FromToRotation(palmPoint - fore.position, target - fore.position) * fore.rotation;

            // The wrist bearing turns the glove so its fist runs along the handle, thumb end up; a pressurised
            // wrist bends only a little.
            Vector3 axis = (hand.position - fore.position).normalized, fist = hand.rotation * (right ? fistR : fistL);
            Vector3 from = Vector3.ProjectOnPlane(fist, axis), to = Vector3.ProjectOnPlane(handleUp, axis);
            if (to.sqrMagnitude > 0.02f) hand.rotation = Quaternion.AngleAxis(Mathf.Clamp(Vector3.SignedAngle(from, to, axis), -130f, 130f), axis) * hand.rotation;
            hand.rotation = Quaternion.RotateTowards(Quaternion.identity, Quaternion.FromToRotation(hand.rotation * (right ? fistR : fistL), handleUp), 25f) * hand.rotation;
            if (gait != null) { if (right) gait.holdingRight = true; else gait.holdingLeft = true; }
        }

        // ------------------------------------------------------------------ colours

        private void Recolour()
        {
            var bySlot = new Dictionary<string, Material>();
            foreach (Renderer r in model.GetComponentsInChildren<Renderer>(true))
            {
                Material[] slots = r.sharedMaterials;
                for (int i = 0; i < slots.Length; i++)
                {
                    if (slots[i] == null) continue;
                    string key = Strip(slots[i].name);
                    Material m;
                    if (!bySlot.TryGetValue(key, out m)) { m = Suit(key, look); bySlot[key] = m; owned.Add(m); }
                    slots[i] = m;
                }
                r.sharedMaterials = slots;
                r.shadowCastingMode = ShadowCastingMode.On;
                if (r is SkinnedMeshRenderer s) s.updateWhenOffscreen = true;
            }
        }

        internal static string Strip(string name)
        {
            name = name.Replace(" (Instance)", "");
            int dot = name.LastIndexOf('.');
            return dot > 0 && dot >= name.Length - 4 ? name.Substring(0, dot) : name;
        }

        /// <summary>The suit's materials: woven cloth tinted by the wardrobe, lacquered and painted hard parts, rubber, and the mirror visor.</summary>
        internal static Material Suit(string slot, AstronautLook look)
        {
            Color suit = Color.Lerp(new Color32(0xE6, 0xE3, 0xDB, 255), look.Suit, 0.35f);
            switch (slot)
            {
                //                                            colour, smooth, metal, creases, cloth, lacquer, worn, dust
                case "Helmet Shell": return Make(slot, suit, 0.45f, 0f, 0.05f, 0f, 0.8f, 0.25f, 0.6f);
                case "Accent": return Make(slot, look.Accent * 0.92f, 0.25f, 0f, 0.6f, 0.8f, 0f, 0f, 1f);
                case "Trim": return Make(slot, new Color32(0x3B, 0x3F, 0x46, 255), 0.5f, 0.35f, 0.06f, 0f, 0f, 1f, 0.9f);
                case "Joint": return Make(slot, Color.Lerp(new Color32(0x8F, 0x8C, 0x86, 255), look.Suit, 0.15f), 0.18f, 0f, 0.4f, 1f, 0f, 0f, 1f);
                case "Glove": return Make(slot, new Color32(0x3A, 0x3B, 0x3F, 255), 0.3f, 0f, 0.7f, 0.6f, 0f, 0f, 0.35f);   // the palms rub themselves clean
                case "Boot": return Make(slot, new Color32(0x37, 0x37, 0x3A, 255), 0.3f, 0f, 0.35f, 0f, 0f, 0f, 1f);
                case "Pack": return Make(slot, Color.Lerp(new Color32(0xD6, 0xD3, 0xCB, 255), look.Suit, 0.25f), 0.35f, 0f, 0.15f, 0f, 0.25f, 0.5f, 0.9f);
                case "Under": return Make(slot, new Color32(0x2C, 0x2C, 0x30, 255), 0.28f, 0f, 0.55f, 0.55f, 0f, 0f, 0.8f);
                case "Strap": return Make(slot, new Color32(0x3C, 0x35, 0x2E, 255), 0.25f, 0f, 0.2f, 0.8f, 0f, 0f, 1f);
                case "Bronze": return Make(slot, new Color32(0x86, 0x6E, 0x50, 255), 0.55f, 0.75f, 0.05f, 0f, 0f, 1f, 0.9f);
                case "Nozzle": return Make(slot, new Color32(0x7A, 0x6A, 0x66, 255), 0.62f, 0.9f, 0.05f, 0f, 0f, 0.8f, 0.8f);
                case "Hose": return Make(slot, new Color32(0x5E, 0x30, 0x27, 255), 0.4f, 0f, 0.1f, 0f, 0f, 0f, 1f);
                case "Amber Light": return Make(slot, Color.black, 0.6f, 0f, 0f, 0f, 0f, 0f, 0.3f, new Color(1f, 0.70f, 0.18f) * 1.6f);
                case "Red Light": return Make(slot, new Color(0.10f, 0.01f, 0.01f), 0.85f, 0f, 0f, 0f, 0.8f, 0f, 0.3f, new Color(1f, 0.20f, 0.14f) * 0.5f);
                case "Blue Light": return Make(slot, new Color(0.01f, 0.04f, 0.10f), 0.85f, 0f, 0f, 0f, 0.8f, 0f, 0.3f, new Color(0.22f, 0.55f, 1f) * 0.5f);
                case "Helmet Screen": return Make(slot, new Color(0.03f, 0.08f, 0.06f), 0.85f, 0f, 0f, 0f, 0.8f, 0f, 0.3f, new Color(0.36f, 0.90f, 0.66f) * 0.7f);
                case "Comfort Cap": return Make(slot, new Color32(0x4A, 0x4E, 0x57, 255), 0.15f, 0f, 0.5f, 1f, 0f, 0f, 0f);
                case "Flag Red": return Make(slot, new Color32(0xB4, 0x23, 0x2A, 255), 0.25f, 0f, 0.4f, 1f, 0f, 0f, 1f);
                case "Visor":
                    // The sealed helmet's visor is always mirrored: the "clear" choice becomes a dark smoked visor.
                    Material visor = Make(slot, look.ClearVisor ? new Color(0.22f, 0.24f, 0.27f) : Color.Lerp(look.Visor, new Color(0.62f, 0.47f, 0.27f), look.Visor.r > look.Visor.b + 0.3f ? 0.8f : 0f), 0.95f, 0.9f, 0f, 0f, 0f, 0f, 0.8f);
                    visor.SetFloat("_Surface", 1f);
                    return visor;
                case "Screen": return Make(slot, new Color(0.05f, 0.08f, 0.11f), 0.85f, 0f, 0f, 0f, 0f, 0f, 0.4f, new Color(0.37f, 0.83f, 1f) * 0.8f);
                case "Lamp": return Make(slot, Color.black, 0.5f, 0f, 0f, 0f, 0f, 0f, 0.3f, new Color(1f, 0.94f, 0.84f) * 2.2f);
                default: return Make(slot, suit, 0.22f, 0f, 0.6f, 1f, 0f, 0f, 1f);   // "Suit" and any other white cloth
            }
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

        // ------------------------------------------------------------------ dust

        /// <summary>How dusty the suit is: 0 clean, 1 after a long day out. The airlock blows most of it off.</summary>
        public static float Dust { get; set; } = 0.25f;

        /// <summary>Gathers dust outdoors, faster on the move and in a storm; cleaned while the airlock changes its air.</summary>
        public void Soil(bool outdoors, bool airlock, float speed, float storm, float dt)
        {
            if (airlock) Dust = Mathf.MoveTowards(Dust, 0.12f, dt * 0.35f);
            else if (outdoors) Dust = Mathf.MoveTowards(Dust, 1f, dt * (0.0008f + 0.0009f * Mathf.Min(speed, 8f) + 0.012f * storm));
            Shader.SetGlobalFloat("_MarsSuitDust", Dust);
            Shader.SetGlobalVector("_MarsSuitFeet", root.transform.position);
        }

        public void Destroy()
        {
            if (graph.IsValid()) graph.Destroy();
            foreach (Object o in owned) if (o != null) Object.Destroy(o);
            owned.Clear();
            if (root != null) Object.Destroy(root);
        }
    }
}
