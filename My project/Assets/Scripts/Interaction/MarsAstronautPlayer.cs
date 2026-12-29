using MarsSurvival.Base;
using MarsSurvival.World;
using UnityEngine;

namespace MarsSurvival.Interaction
{
    /// <summary>
    /// First-person astronaut. Walks on the streamed terrain using
    /// <see cref="MarsTerrain.GetGroundY"/> (the terrain has no colliders by default),
    /// with Mars gravity. The main camera is moved to the astronaut's eyes and a
    /// procedural suited body (<see cref="MarsAstronautBody"/>) is built underneath it.
    ///
    /// Buildings and other solid objects with colliders (such as the outpost) block the
    /// astronaut and can be stood on; the terrain itself still uses GetGroundY.
    ///
    /// Controls: WASD move, mouse looks, Left Shift sprints, Space jumps, Esc frees the
    /// cursor (click to capture it again), F2 switches to the free inspection camera
    /// and back. All speeds and sizes are in real metres.
    ///
    /// A player is added automatically when a scene with a MarsTerrain starts without
    /// one, so no scene edit is needed.
    /// </summary>
    public sealed class MarsAstronautPlayer : MonoBehaviour
    {
        public MarsTerrain terrain;
        public Camera viewCamera;

        [Header("Movement (real metres, seconds)")]
        [Tooltip("6 km/h, a brisk human walk.")]
        public float walkSpeed = 6f / 3.6f;
        [Tooltip("29 km/h.")]
        public float sprintSpeed = 29f / 3.6f;
        [Tooltip("Speeding up on the ground, m/s². Boots push off the regolith, so this is a firm but finite push.")]
        public float groundAcceleration = 16f;
        [Tooltip("Slowing down or reversing on the ground, m/s². Planting the feet stops you quicker than pushing off starts you.")]
        public float groundBraking = 24f;
        [Tooltip("Below this speed the astronaut reaches walking pace almost at once, the way a first step does.")]
        public float stepOffSpeed = 1.2f;
        public float airAcceleration = 2.5f;
        [Tooltip("Mars surface gravity.")]
        public float gravity = 3.71f;
        [Tooltip("Height of a standing jump under the gravity above.")]
        public float jumpHeight = 1.6f;
        [Tooltip("The astronaut stays stuck to ground that drops by less than this per frame.")]
        public float stepDown = 0.35f;

        [Header("View")]
        [Tooltip("Base mouse look speed; the Camera Sensitivity setting multiplies it.")]
        public float lookSensitivity = 2f;
        [Tooltip("Sideways grip of the boots while changing direction (m/s²). Higher turns tighter at speed.")]
        public float turnGrip = 20f;
        [Range(40f, 100f)] public float fieldOfView = 70f;
        [Tooltip("Eye height of the 1.8 m astronaut.")]
        public float eyeHeight = 1.68f;

        [Header("Collision with buildings (real metres)")]
        public float bodyRadius = 0.35f;
        [Tooltip("Ledges up to this height above the feet are stepped onto rather than blocking.")]
        public float stepUp = 0.45f;

        [Header("Stride length per full cycle (two steps), metres")]
        public float walkStride = 1.55f;
        public float sprintStride = 3.6f;

        public bool IsGrounded { get { return grounded; } }
        public Camera ViewCamera { get { return viewCamera; } }
        /// <summary>True once the astronaut has been set down on the ground at the start.</summary>
        public bool IsReady { get { return placed && neck != null; } }
        /// <summary>True while in the rover (it owns the camera and the controls).</summary>
        public bool IsDriving { get { return driving; } }
        private bool driving;

        /// <summary>
        /// This frame's mouse turn in degrees (x right, y up), already scaled by the camera
        /// sensitivity setting; zero while the mouse is not turning the view. The astronaut
        /// applies it to its own view.
        /// </summary>
        public Vector2 LookDelta { get; private set; }

        /// <summary>True while the cursor is in the game rather than freed with Escape.</summary>
        public bool ScrollFree { get { return !cursorReleased; } }
        /// <summary>The astronaut's eyes: the camera sits here, and tools, reach and the arms you see hang off it.</summary>
        public Transform EyeTransform { get { return eye != null ? eye : (viewCamera != null ? viewCamera.transform : null); } }
        /// <summary>What tools and E aim with: the crosshair.</summary>
        public Transform AimTransform { get { return EyeTransform; } }
        /// <summary>The sleeves and gloves in view.</summary>
        public FirstPersonArms Arms { get { return arms; } }
        private FirstPersonArms arms;
        public bool IsSprinting { get { return sprinting; } }
        /// <summary>The suited body: in play it only casts its shadow.</summary>
        public MarsAstronautBody Body { get { return body; } }
        /// <summary>Horizontal speed in real metres per second.</summary>
        public float Speed { get { return new Vector2(velocity.x, velocity.z).magnitude; } }

        /// <summary>Where the legs are in their stride: 0..2 pi, the left boot landing at 0.</summary>
        public float StridePhase { get { return phase; } }

        private const float NeckHeight = 1.55f;
        private const float EyeForward = 0.10f;

        private Transform neck, eye, rig;
        private float bodyYaw;
        private bool cursorReleased, lookLocked;
        private int relockFrames;
        // Horizontal position kept in double precision, so tiny per-frame steps are never
        // rounded away (which bends the walking line when far from the world origin).
        private double exactX, exactZ;
        private Vector3 lastWritten = new Vector3(float.NaN, 0f, 0f);
        private float relockUntil;
        private MarsAstronautBody body;
        private MarsTerrainFlyCamera flyCamera;
        private Vector3 velocity;          // metres per second, world axes
        private float yaw, pitch;
        private bool grounded, sprinting, placed, flying;
        private float jumpBuffer;
        private float phase, moveBlend, sprintBlend, airBlend;
        private float landDip, cameraDip;
        private CapsuleCollider capsule;
        private readonly Collider[] overlaps = new Collider[16];
        private bool started;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        private static void AddToTerrainScene()
        {
            if (FindObjectOfType<MarsAstronautPlayer>() != null) return;
            if (FindObjectOfType<MarsTerrain>() == null || Camera.main == null) return;
            new GameObject("Astronaut Player").AddComponent<MarsAstronautPlayer>();
        }

        private void Start()
        {
            // While the home screen is up it owns the camera; take over once it closes.
            if (!MarsSurvival.UI.MarsHomeScreen.IsOpen) Begin();
        }

        private void Begin()
        {
            started = true;
            if (terrain == null) terrain = FindObjectOfType<MarsTerrain>();
            if (viewCamera == null) viewCamera = Camera.main;
            if (viewCamera == null)
            {
                Debug.LogError("MarsAstronautPlayer needs a camera tagged MainCamera.", this);
                enabled = false;
                return;
            }

            // Start where the camera was, facing the way it faced.
            Transform cam = viewCamera.transform;
            transform.position = cam.position;
            yaw = bodyYaw = cam.eulerAngles.y;
            transform.rotation = Quaternion.Euler(0f, yaw, 0f);
            transform.localScale = Vector3.one * Units(1f);

            // Trigger, so it never shoves anything; used only to measure overlaps with buildings.
            capsule = gameObject.AddComponent<CapsuleCollider>();
            capsule.isTrigger = true;
            capsule.direction = 1;
            capsule.radius = bodyRadius;
            capsule.height = Mathf.Max(bodyRadius * 2f, 1.85f - stepUp);
            capsule.center = new Vector3(0f, stepUp + capsule.height * 0.5f, 0f);

            neck = new GameObject("Neck").transform;
            neck.SetParent(transform, false);
            neck.localPosition = new Vector3(0f, NeckHeight, 0f);
            eye = new GameObject("Eyes").transform;
            eye.SetParent(neck, false);
            eye.localPosition = EyeLocal;
            // The camera hangs off its own rig, which follows the body into the chair and the bunk.
            rig = new GameObject("Camera Rig").transform;
            rig.SetParent(transform, false);

            flyCamera = viewCamera.GetComponent<MarsTerrainFlyCamera>();
            if (flyCamera != null) flyCamera.enabled = false;
            MountCamera();
            viewCamera.fieldOfView = fieldOfView;
            viewCamera.nearClipPlane = Units(0.05f);
            if (terrain != null) terrain.viewer = cam;

            GameObject bodyObject = new GameObject("Astronaut Body");
            bodyObject.transform.SetParent(transform, false);
            body = bodyObject.AddComponent<MarsAstronautBody>();
            body.Build();
            body.SetHeadVisible(false);     // your own body only casts its shadow; the arms you see are FirstPersonArms
            arms = FirstPersonArms.Create(eye, body.Look);
            gameObject.AddComponent<MarsFootprints>().Init(this);
            PlaceCamera();

            LockCursor(true);
        }

        private void MountCamera()
        {
            Transform cam = viewCamera.transform;
            cam.SetParent(rig, false);
            cam.localPosition = EyeLocal;
            cam.localRotation = Quaternion.identity;
            cam.localScale = Vector3.one;
            if (body != null) PlaceCamera();
        }

        private Vector3 EyeLocal { get { return new Vector3(0f, eyeHeight - NeckHeight, EyeForward); } }

        /// <summary>
        /// Puts the camera at the eyes. Sitting or lying down the body moves on its own, so the view follows the
        /// body's neck instead of the standing one.
        /// </summary>
        private void PlaceCamera()
        {
            if (neck == null || eye == null || rig == null || viewCamera == null || viewCamera.transform.parent != rig) return;
            rig.position = seat > 0f || sleep > 0f ? body.transform.TransformPoint(neck.localPosition) : neck.position;
            rig.rotation = Quaternion.Euler(pitch, yaw, 0f);
            Transform cam = viewCamera.transform;
            cam.localPosition = EyeLocal; cam.localRotation = Quaternion.identity;
            eye.SetPositionAndRotation(cam.position, cam.rotation);
        }

        private float Units(float meters)
        {
            return terrain != null && terrain.config != null ? terrain.config.ToUnits(meters) : meters;
        }

        private bool TerrainReady { get { return terrain != null && terrain.IsReady; } }

        /// <summary>
        /// Highest walkable surface under the feet: the terrain, or the top of a building
        /// collider no more than <see cref="stepUp"/> above the feet (ramps, floors, roofs).
        /// </summary>
        private float GroundY(Vector3 position)
        {
            float ground = TerrainReady ? terrain.GetGroundY(position) : 0f;
            float top = position.y + Units(stepUp);
            float reach = top - ground;
            if (reach <= 0f) return ground;
            RaycastHit hit;
            if (Physics.Raycast(new Vector3(position.x, top, position.z), Vector3.down, out hit, reach,
                                Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore))
            {
                ground = Mathf.Max(ground, hit.point.y);
            }
            return ground;
        }

        private bool IsBuilding(Collider other)
        {
            if (other == capsule || other.isTrigger) return false;
            // Terrain chunk colliders (optional) are handled by GetGroundY, not pushed against.
            return terrain == null || !other.transform.IsChildOf(terrain.transform) || MarsTerrain.IsRock(other);
        }

        /// <summary>True when a building is just above the head (the astronaut is 1.8 m tall).</summary>
        private bool HitsCeiling(Vector3 position)
        {
            RaycastHit hit;
            return Physics.Raycast(position + Vector3.up * Units(1.5f), Vector3.up, out hit, Units(0.45f),
                       Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore) && IsBuilding(hit.collider);
        }

        /// <summary>Pushes the body sideways out of any building it overlaps.</summary>
        private Vector3 ResolveWalls(Vector3 position)
        {
            if (capsule == null) return position;
            for (int pass = 0; pass < 3; pass++)
            {
                transform.position = position;
                float scale = transform.lossyScale.y;
                float half = Mathf.Max(0f, capsule.height * 0.5f - capsule.radius) * scale;
                Vector3 centre = transform.TransformPoint(capsule.center);
                int count = Physics.OverlapCapsuleNonAlloc(centre + Vector3.down * half, centre + Vector3.up * half,
                    capsule.radius * scale, overlaps, Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore);
                bool moved = false;
                for (int i = 0; i < count; i++)
                {
                    Collider other = overlaps[i];
                    if (!IsBuilding(other)) continue;
                    Vector3 direction;
                    float distance;
                    if (!Physics.ComputePenetration(capsule, position, transform.rotation,
                            other, other.transform.position, other.transform.rotation, out direction, out distance)) continue;
                    direction.y = 0f;
                    if (direction.sqrMagnitude < 1e-4f) continue;
                    // Only the sideways part of the push; the height comes from GroundY.
                    position += direction.normalized * (distance + Units(0.001f));
                    moved = true;
                }
                if (!moved) break;
            }
            return position;
        }

        private static void LockCursor(bool locked)
        {
            Cursor.lockState = locked ? CursorLockMode.Locked : CursorLockMode.None;
            Cursor.visible = !locked;
        }

        private void OnDisable()
        {
            LockCursor(false);
        }

        private void OnApplicationFocus(bool focused)
        {
            if (focused) relockFrames = 2;
        }

        /// <summary>
        /// Keeps the cursor in the state the camera mode wants. After a menu, Escape or a focus
        /// change the cursor is taken again a couple of frames later (the mouse is ignored
        /// until then, so the view does not jump).
        ///
        /// In the Unity Editor, pressing Escape in the Game view also switches off cursor
        /// locking for scripts until the Game view is clicked, so Cursor.lockState = Locked is
        /// silently ignored and the pointer roams free. <see cref="AllowEditorCursorLock"/>
        /// switches it back on, the same way that click does. Builds are not affected.
        /// </summary>
        private void ApplyCursor(bool wantLocked)
        {
            if (!wantLocked)
            {
                lookLocked = false;
                if (Cursor.lockState != CursorLockMode.None || !Cursor.visible) LockCursor(false);
                return;
            }
            if (relockFrames > 0)
            {
                // Ignore the mouse for a couple of frames after returning, so the view does not jump.
                relockFrames--;
                lookLocked = false;
                if (relockFrames > 0) return;
                relockUntil = Time.unscaledTime + 1.5f;
                AllowEditorCursorLock(true);
                Cursor.lockState = CursorLockMode.None;
                LockCursor(true);
                return;
            }
            // For a moment after returning to the game, keep re-taking the cursor: the Editor
            // handles the Escape key in its own GUI pass, which can land after our first
            // attempt and switch the lock off again.
            if (Time.unscaledTime < relockUntil)
            {
                AllowEditorCursorLock(true);
                LockCursor(true);
            }
            else if (Cursor.lockState != CursorLockMode.Locked || Cursor.visible)
            {
                AllowEditorCursorLock(false);
                LockCursor(true);
            }
            lookLocked = Cursor.lockState == CursorLockMode.Locked;
        }

        private static float nextEditorAllow;

        /// <summary>
        /// Automated checks only: when set, replaces the WASD keys (x = strafe, y = forward),
        /// so a test can hold "W" without a keyboard.
        /// </summary>
        public static Vector2? SimulatedMove;

        /// <param name="returning">True right after leaving a menu or pressing Escape in the game,
        /// when the Game view is known to be the one in use.</param>
        private static void AllowEditorCursorLock(bool returning)
        {
#if UNITY_EDITOR
            // Otherwise only while the Game view has focus (never grab the pointer from another
            // Editor window), and at most a few times a second.
            if (!returning && !Application.isFocused) return;
            if (Time.unscaledTime < nextEditorAllow) return;
            nextEditorAllow = Time.unscaledTime + (returning ? 0.1f : 0.25f);
            try
            {
                System.Type gameView = typeof(UnityEditor.Editor).Assembly.GetType("UnityEditor.GameView");
                System.Reflection.MethodInfo allow = gameView == null ? null : gameView.GetMethod("AllowCursorLockAndHide",
                    System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Public);
                if (allow != null)
                    foreach (Object view in Resources.FindObjectsOfTypeAll(gameView)) allow.Invoke(view, new object[] { true });
                UnityEditor.Unsupported.SetAllowCursorHide(true);
            }
            catch (System.Exception e)
            {
                Debug.LogWarning("Could not re-enable the Editor cursor lock: " + e.Message);
            }
#endif
        }

        private void Update()
        {
            if (!started)
            {
                if (MarsSurvival.UI.MarsHomeScreen.IsOpen) return;
                Begin();
                if (!enabled) return;
            }
            if (!placed)
            {
                if (terrain != null && !terrain.IsReady) return;
                Vector3 start = transform.position;
                start.y = GroundY(start);
                transform.position = start;
                grounded = true;
                placed = true;
            }

            var mission = MarsSurvival.Gameplay.MarsMissionController.Instance;
#if ENABLE_LEGACY_INPUT_MANAGER
            // Escape opens or closes the pause menu; either way, take the cursor again cleanly afterwards.
            if (Input.GetKeyDown(KeyCode.Escape)) relockFrames = 2;
#endif
            if (seated || seat > 0f)
            {
                bool getUp = false;
#if ENABLE_LEGACY_INPUT_MANAGER
                getUp = Input.GetKeyDown(KeyCode.Space) || Input.GetKey(KeyCode.W) || Input.GetKey(KeyCode.S);   // E is handled by Sit()
#endif
                if (seated && getUp && seat >= 1f) seated = false;
                AnimateSeat(Time.deltaTime);
                if (seated || seat > 0f) { velocity = Vector3.zero; PlaceCamera(); if (arms != null) arms.Step(Vector2.zero, velocity, phase, 0f, 0f, 0f, seat, Time.deltaTime); return; }
            }
            if (arms != null) arms.Show(!driving && !flying && sleep <= 0f);
            if (mission != null && mission.Simulation != null && (mission.Simulation.Asleep || sleep > 0f))
            {
#if ENABLE_LEGACY_INPUT_MANAGER
                if (mission.Simulation.Asleep && Input.GetKeyDown(KeyCode.Space)) mission.Wake();   // jump out of bed
#endif
                AnimateSleep(mission.Simulation.Asleep, Time.deltaTime);
                if (mission.Simulation.Asleep) { velocity = Vector3.zero; PlaceCamera(); return; }
            }
            if (mission != null && mission.InputBlocked)
            {
                // A menu or panel owns the cursor; re-capture it cleanly once it closes.
                velocity = Vector3.zero; sprinting = false; lookLocked = false; relockFrames = 2;
                LookDelta = Vector2.zero;
                return;
            }
            LookDelta = Vector2.zero;

            float forwardInput = 0f, sideInput = 0f;
            bool sprintHeld = false;
#if ENABLE_LEGACY_INPUT_MANAGER
            if (Debug.isDebugBuild && mission == null && Input.GetKeyDown(KeyCode.F2) && flyCamera != null) SetFlying(!flying);
            if (flying) return;

            // The cursor is captured and the mouse turns the view. Escape frees it only where no pause menu takes over.
            if (Input.GetKeyDown(KeyCode.Escape)) cursorReleased = mission == null;
            else if (Input.GetMouseButtonDown(0)) cursorReleased = false;
            ApplyCursor(!cursorReleased);
            if (lookLocked)
            {
                float sensitivity = lookSensitivity * MarsTrainer.UI.CameraPrefs.Sensitivity;
                LookDelta = new Vector2(Input.GetAxisRaw("Mouse X"), Input.GetAxisRaw("Mouse Y")) * sensitivity;
            }
            // In the rover LookDelta turns the driver's head (RoverDriverView).
            if (driving) return;
            yaw += LookDelta.x;
            pitch = Mathf.Clamp(pitch - LookDelta.y, -80f, 80f);
            if (Input.GetKey(KeyCode.W)) forwardInput += 1f;
            if (Input.GetKey(KeyCode.S)) forwardInput -= 1f;
            if (Input.GetKey(KeyCode.D)) sideInput += 1f;
            if (Input.GetKey(KeyCode.A)) sideInput -= 1f;
            sprintHeld = Input.GetKey(KeyCode.LeftShift);
            if (Input.GetKeyDown(KeyCode.Space)) jumpBuffer = 0.15f;
#endif
            if (SimulatedMove.HasValue) { sideInput = SimulatedMove.Value.x; forwardInput = SimulatedMove.Value.y; sprintHeld = SimulatedMove.Value.magnitude > 1.5f; }   // longer than 1: sprint
            float dt = Time.deltaTime;
            // The head pitches about the neck, so looking down also moves the eyes forward.
            neck.localRotation = Quaternion.Euler(pitch, 0f, 0f);

            Move(forwardInput, sideInput, sprintHeld, dt);
            AnimateBody(dt);
            PlaceCamera();
            if (arms != null) arms.Step(LookDelta, velocity, phase, moveBlend * (1f - airBlend), sprintBlend, airBlend, 0f, dt);
            UpdateHelmet(mission);
        }

        /// <summary>The helmet stays sealed everywhere, indoors and out.</summary>
        private void UpdateHelmet(MarsSurvival.Gameplay.MarsMissionController mission)
        {
            if (body != null) body.SetHelmet(true);
        }

        /// <summary>
        /// True when a step would leave the terrain tile or climb onto terrain steeper than
        /// 25 degrees. It never traps the astronaut: steps that stay outside the tile, go
        /// downhill or start from a building floor are always allowed.
        /// </summary>
        private bool TerrainBlocks(Vector3 from, Vector3 to)
        {
            if (!TerrainReady) return false;
            if (!terrain.IsInsideTile(to)) return terrain.IsInsideTile(from);
            float fromGround = terrain.GetGroundY(from);
            float toGround = terrain.GetGroundY(to);
            bool onTerrain = from.y <= fromGround + Units(0.5f);
            return onTerrain && toGround > fromGround && terrain.GetSlopeDegrees(to) > 25f;
        }

        private void Move(float forwardInput, float sideInput, bool sprintHeld, float dt)
        {
            // Keys move relative to where the camera looks (its yaw), never the body's facing.
            Quaternion heading = Quaternion.Euler(0f, yaw, 0f);
            Vector3 wish = heading * new Vector3(sideInput, 0f, forwardInput);
            if (wish.sqrMagnitude > 1f) wish.Normalize();

            bodyYaw = yaw;      // the body faces where you look
            transform.rotation = Quaternion.Euler(0f, bodyYaw, 0f);

            // Sprinting works in any direction you are moving (W, A, S or D); it carries through a jump.
            sprinting = sprintHeld && wish.sqrMagnitude > 0.01f;
            Vector3 target = wish * (sprinting ? sprintSpeed : walkSpeed);
            Vector3 horizontal = new Vector3(velocity.x, 0f, velocity.z);

            // Steering: on the ground the boots redirect momentum toward the new heading instead
            // of carrying the old direction sideways (which made W drift diagonally after
            // turning). The turn rate is limited by boot grip, so walking turns crisply and a
            // sprint carves a wider arc. Reversals (over ~100 degrees) brake instead.
            float speedNow = horizontal.magnitude;
            if (grounded && speedNow > 0.05f && target.sqrMagnitude > 1e-4f && Vector3.Angle(horizontal, target) < 100f)
            {
                float maxTurn = Mathf.Min(12f, turnGrip / speedNow) * dt; // radians this frame
                horizontal = Vector3.RotateTowards(horizontal, target, maxTurn, 0f);
            }
            float rate = airAcceleration;
            if (grounded)
            {
                // Speeding up in the direction of travel uses the push-off rate; stopping,
                // reversing or cutting sideways uses the stronger braking rate. A first step
                // from standing reaches walking pace quickly, as a real step does.
                bool speedingUp = target.sqrMagnitude > horizontal.sqrMagnitude && Vector3.Dot(target, horizontal) >= 0f;
                rate = speedingUp ? groundAcceleration : groundBraking;
                if (speedingUp && horizontal.magnitude < stepOffSpeed) rate *= 2f;
            }
            horizontal = Vector3.MoveTowards(horizontal, target, rate * dt);
            velocity.x = horizontal.x;
            velocity.z = horizontal.z;

            jumpBuffer -= dt;
            if (grounded && jumpBuffer > 0f)
            {
                velocity.y = Mathf.Sqrt(2f * gravity * jumpHeight);
                grounded = false;
                jumpBuffer = 0f;
            }
            if (!grounded) velocity.y -= gravity * dt;
            else velocity.y = 0f;

            Vector3 current = transform.position;
            if (current != lastWritten) { exactX = current.x; exactZ = current.z; } // moved by something else (teleport, vehicle)
            double nextX = exactX + (double)velocity.x * Units(1f) * dt;
            double nextZ = exactZ + (double)velocity.z * Units(1f) * dt;
            Vector3 position = new Vector3((float)nextX, current.y + velocity.y * Units(1f) * dt, (float)nextZ);
            if (TerrainBlocks(current, position))
            {
                position.x = current.x; position.z = current.z;
                nextX = exactX; nextZ = exactZ;
                velocity.x = 0; velocity.z = 0;
            }
            Vector3 beforeWalls = position;
            position = ResolveWalls(position);
            if (position.x != beforeWalls.x || position.z != beforeWalls.z)
            {
                // A wall pushed us: keep its correction exactly.
                nextX += position.x - beforeWalls.x;
                nextZ += position.z - beforeWalls.z;
            }
            if (velocity.y > 0f && HitsCeiling(position))
            {
                // Head under a roof: stop rising instead of passing through it.
                velocity.y = 0f;
                position.y = transform.position.y;
            }
            float ground = GroundY(position);
            if (grounded)
            {
                // Follow slopes; walk off anything steeper than the step-down allowance.
                if (position.y - ground <= Units(stepDown)) position.y = ground;
                else grounded = false;
            }
            else if (position.y <= ground)
            {
                position.y = ground;
                if (velocity.y <= 0f)
                {
                    landDip = Mathf.Min(0.16f, -velocity.y * 0.045f);
                    if (arms != null) arms.Push(new Vector3(0f, velocity.y * 0.16f, 0f), new Vector3(-velocity.y * 9f, 0f, 0f));
                    if (body != null && body.Gait != null) body.Gait.Land(-velocity.y);
                    if (velocity.y < -3f) MarsCameraFeel.Shake(Mathf.InverseLerp(2.5f, 10f, -velocity.y) * 0.6f);
                    velocity.y = 0f;
                    grounded = true;
                }
            }
            transform.position = position;
            exactX = nextX; exactZ = nextZ;
            lastWritten = transform.position;
        }

        // ------------------------------------------------------------------ sleeping
        private float sleep;   // 0 standing, 1 lying in the bunk
        private const float SleepSeconds = 3f;

        /// <summary>
        /// Getting into the crew bunk, in three beats: walk to the bunk's edge (first third), sit down on the
        /// edge facing the room (second third), then swing the legs in and lie back with the head on the pillow
        /// (last third). Waking plays it backwards. Only the body moves; the astronaut itself stays where it
        /// stood, so waking up puts you back there.
        /// </summary>
        private void AnimateSleep(bool asleep, float dt)
        {
            sleep = Mathf.MoveTowards(sleep, asleep ? 1f : 0f, dt / SleepSeconds);
            Transform b = body.transform;
            if (body.Gait != null) body.Gait.Forget();
            if (sleep <= 0f) { b.localPosition = Vector3.zero; b.localRotation = Quaternion.identity; return; }
            var W = MarsSurvival.Gameplay.MarsWorldTasks.BedFeet;
            Vector3 feet = MarsSurvival.Gameplay.MarsWorldTasks.World(W);
            Vector3 edge = MarsSurvival.Gameplay.MarsWorldTasks.World(W + new Vector3(-0.75f, -0.62f, -0.95f));     // standing at the edge
            Vector3 perch = MarsSurvival.Gameplay.MarsWorldTasks.World(W + new Vector3(-0.75f, -0.4f, -0.45f));    // sitting on the edge
            Vector3 roomward = MarsSurvival.Gameplay.MarsWorldTasks.World(W + Vector3.back) - feet;
            Vector3 headward = MarsSurvival.Gameplay.MarsWorldTasks.World(W + Vector3.left) - feet;   // toward the pillow
            Quaternion facingBed = Quaternion.LookRotation(-roomward, Vector3.up), facingRoom = Quaternion.LookRotation(roomward, Vector3.up);
            Quaternion lying = Quaternion.LookRotation(Vector3.up, headward);
            float walk = Smooth(Mathf.Clamp01(sleep * 3f)), sit = Smooth(Mathf.Clamp01(sleep * 3f - 1f)), lie = Smooth(Mathf.Clamp01(sleep * 3f - 2f));
            Vector3 at = Vector3.Lerp(transform.position, edge, walk);
            at = Vector3.Lerp(at, perch, sit);
            b.position = Vector3.Lerp(at, feet, lie);
            Quaternion turn = Quaternion.Slerp(Quaternion.Slerp(transform.rotation, facingBed, walk), facingRoom, sit);
            b.rotation = Quaternion.Slerp(turn, lying, lie);
            body.Animate(phase, walk > 0f && walk < 1f ? 0.6f : 0f, 0f, 0f, 0f, Time.time);   // a few steps, then still
            body.Sit(sit * (1f - lie));   // knees bend on the edge and straighten as you lie back
        }

        private static float Smooth(float t) { return t * t * (3f - 2f * t); }

        // ------------------------------------------------------------------ sitting
        private bool seated;
        private float seat;   // 0 standing, 1 seated in the console chair
        /// <summary>True while sitting in the console chair.</summary>
        public bool IsSeated { get { return seated; } }

        /// <summary>E at the console chair: sit down facing the screens; E again, Space or a step gets you up.</summary>
        public void Sit() { if (seated) { if (seat >= 1f) seated = false; } else if (!driving) seated = true; }

        /// <summary>Turns to face the screens, lowers onto the seat and bends the legs (0.8 s); standing up plays it back.</summary>
        private void AnimateSeat(float dt)
        {
            seat = Mathf.MoveTowards(seat, seated ? 1f : 0f, dt / 0.8f);
            Transform b = body.transform;
            if (body.Gait != null) body.Gait.Forget();
            if (seat <= 0f) { b.localPosition = Vector3.zero; b.localRotation = Quaternion.identity; return; }
            float t = Smooth(seat);
            Vector3 centre = MarsSurvival.Gameplay.MarsWorldTasks.World(MarsSurvival.Gameplay.MarsWorldTasks.SeatPoint);
            Vector3 toDesk = MarsSurvival.Gameplay.MarsWorldTasks.World(MarsSurvival.Gameplay.MarsWorldTasks.SeatPoint + Vector3.left) - centre;
            Vector3 sitAt = centre - Vector3.up * Units(0.36f);   // hips on the cushion, feet on the floor
            b.position = Vector3.Lerp(transform.position, sitAt, t);
            b.rotation = Quaternion.Slerp(transform.rotation, Quaternion.LookRotation(toDesk, Vector3.up), t);
            body.Animate(phase, 0f, 0f, 0f, 0f, Time.time);
            body.Sit(t);
        }

        private System.Func<Vector3, float> groundUnder;

        private MarsOutpost home;
        private AirlockSequence airlock;
        private MarsAir air;

        private void GatherDust(float speed, float dt)
        {
            if (home == null) home = FindObjectOfType<MarsOutpost>();
            if (home != null && airlock == null) airlock = home.GetComponent<AirlockSequence>();
            if (air == null) air = MarsAir.Instance;
            body.Soil(home == null || !home.Sheltered(transform.position), airlock != null && airlock.Cycling, speed, air != null ? air.Storm : 0f, dt);
        }

        private void AnimateBody(float dt)
        {
            float speed = Speed;
            GatherDust(speed, dt);
            float blendRate = 1f - Mathf.Exp(-10f * dt);
            moveBlend = Mathf.Lerp(moveBlend, Mathf.Clamp01(speed / walkSpeed), blendRate);
            sprintBlend = Mathf.Lerp(sprintBlend, Mathf.InverseLerp(walkSpeed * 1.2f, sprintSpeed * 0.8f, speed), blendRate);
            airBlend = Mathf.MoveTowards(airBlend, grounded ? 0f : 1f, dt * (grounded ? 8f : 16f));

            float stride = Mathf.Lerp(walkStride, sprintStride, sprintBlend);
            float cadence = speed / Mathf.Max(0.1f, stride);
            AstronautGait gait = body.Gait;
            if (gait != null) phase = gait.Advance(phase, new Vector3(velocity.x, 0f, velocity.z), moveBlend, sprintBlend, grounded, dt);
            else phase = Mathf.Repeat(phase + 2f * Mathf.PI * cadence * dt * (grounded ? 1f : 0.3f), 2f * Mathf.PI);

            float takeOffSpeed = Mathf.Sqrt(2f * gravity * jumpHeight);
            float vertical = grounded ? 0f : Mathf.Clamp(velocity.y / takeOffSpeed, -1f, 1f);
            body.Animate(phase, moveBlend, sprintBlend, airBlend, vertical, Time.time);
            if (gait != null) gait.Pose(groundUnder ?? (groundUnder = GroundY), phase, new Vector3(velocity.x, 0f, velocity.z), airBlend, vertical, yaw, pitch, dt);

            // Head bob: twice per cycle vertically, once side to side; a dip on landing.
            float grip = moveBlend * (1f - airBlend);
            float bobY = -Mathf.Lerp(0.015f, 0.04f, sprintBlend) * grip * (0.5f + 0.5f * Mathf.Cos(2f * phase));
            float bobX = Mathf.Lerp(0.01f, 0.018f, sprintBlend) * grip * Mathf.Sin(phase);
            landDip *= Mathf.Exp(-6f * dt);
            cameraDip = Mathf.Lerp(cameraDip, landDip, 1f - Mathf.Exp(-25f * dt));
            neck.localPosition = new Vector3(bobX, NeckHeight + bobY - cameraDip, 0f);
        }

        /// <summary>Puts the astronaut at a position and heading (mission start or load).</summary>
        public void RestoreMissionPose(Vector3 position, float heading)
        {
            if (driving) LeaveVehicle(position, heading);
            transform.position = position;
            yaw = bodyYaw = heading; pitch = 0; velocity = Vector3.zero; grounded = true;
            transform.rotation = Quaternion.Euler(0f, bodyYaw, 0f);
            MountCamera();
        }

        /// <summary>
        /// Boards a vehicle: the astronaut is hidden and stops responding to input, and the
        /// camera is released for the vehicle to place. Returns false if that is not possible now.
        /// </summary>
        public bool BoardVehicle()
        {
            if (!IsReady || driving) return false;
            if (flying) SetFlying(false);
            driving = true;
            if (GetComponent<MarsSurvival.Vehicles.RoverDriverView>() == null) gameObject.AddComponent<MarsSurvival.Vehicles.RoverDriverView>();
            velocity = Vector3.zero;
            body.gameObject.SetActive(false);
            if (capsule != null) capsule.enabled = false;
            viewCamera.transform.SetParent(null, true);
            return true;
        }

        /// <summary>Steps out of a vehicle at a world position, facing a heading in degrees.</summary>
        public void LeaveVehicle(Vector3 position, float heading)
        {
            if (!driving) return;
            driving = false;
            position.y = GroundY(position);
            transform.position = position;
            yaw = bodyYaw = heading;
            transform.rotation = Quaternion.Euler(0f, bodyYaw, 0f);
            pitch = 0f;
            velocity = Vector3.zero;
            grounded = true;
            body.gameObject.SetActive(true);
            if (capsule != null) capsule.enabled = true;
            MountCamera();
            viewCamera.fieldOfView = fieldOfView;
            LockCursor(true);
        }

        /// <summary>Turns the body and head to look at a world point (used by scripted checks and cut-ins).</summary>
        public void AimAt(Vector3 point)
        {
            if (neck == null) return;
            // The eyes sit ahead of the neck pivot, so refine the aim a few times from the eye.
            for (int pass = 0; pass < 4; pass++)
            {
                Vector3 from = eye != null ? eye.position : neck.position;
                Vector3 d = point - from;
                if (d.sqrMagnitude < 1e-6f) return;
                yaw = Mathf.Atan2(d.x, d.z) * Mathf.Rad2Deg;
                pitch = Mathf.Clamp(-Mathf.Atan2(d.y, new Vector2(d.x, d.z).magnitude) * Mathf.Rad2Deg, -80f, 80f);
                bodyYaw = yaw;
                transform.rotation = Quaternion.Euler(0f, yaw, 0f);
                neck.localRotation = Quaternion.Euler(pitch, 0f, 0f);
                if (eye != null) eye.localRotation = Quaternion.identity;
            }
            PlaceCamera();
        }

        /// <summary>F2: hand the camera to the free inspection camera, or take it back.</summary>
        private void SetFlying(bool fly)
        {
            flying = fly;
            Transform cam = viewCamera.transform;
            body.gameObject.SetActive(!fly);
            if (fly)
            {
                cam.SetParent(null, true);
                flyCamera.terrain = terrain;
                flyCamera.enabled = true;
                LockCursor(false);
                return;
            }

            // Land the astronaut below wherever the inspection camera ended up.
            flyCamera.enabled = false;
            Vector3 position = cam.position;
            position.y = GroundY(position);
            transform.position = position;
            yaw = bodyYaw = cam.eulerAngles.y;
            transform.rotation = Quaternion.Euler(0f, bodyYaw, 0f);
            pitch = 0f;
            velocity = Vector3.zero;
            grounded = true;
            MountCamera();
            LockCursor(true);
        }
    }
}
