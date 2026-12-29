using System.Collections.Generic;
using MarsSurvival.Base;
using MarsSurvival.Interaction;
using MarsSurvival.TimeAndWeather;
using MarsSurvival.World;
using UnityEngine;

namespace MarsSurvival.Vehicles
{
    /// <summary>
    /// A drivable battery rover. Walk up to it and press E to board; E again (when nearly
    /// stopped) steps out. W accelerates, S brakes and then reverses, A and D steer,
    /// Space is the handbrake, the mouse orbits the chase camera.
    ///
    /// Driving: the rover follows the terrain under its four wheels (and any solid surface
    /// such as the outpost pad and ramps), pitching and rolling with the ground. Its pull
    /// tails off toward the top speed, slopes speed it up or slow it down under Mars
    /// gravity, and steering is limited by tyre grip, so turns are wide at speed.
    /// Buildings and any step higher than 0.7 m stop it.
    ///
    /// Battery: a fixed capacity in kWh and a fixed use in kWh per kilometre, so a full
    /// battery lasts exactly capacity / use kilometres however it is driven. It starts
    /// full. With an empty battery the motors give nothing and the rover rolls to a stop.
    /// Parked in the hangar it recharges (the charger by the parking bay).
    ///
    /// All speeds and distances are real metres. The rover adds itself to a scene with a
    /// MarsTerrain and parks on the outpost pad.
    /// </summary>
    public sealed class MarsRover : MonoBehaviour
    {
        public MarsTerrain terrain;

        [Header("Performance")]
        [Tooltip("Top speed on level ground.")]
        public float maxSpeedKmh = 50f;
        public float reverseSpeedKmh = 20f;
        [Tooltip("Pull from rest in m/s2. Mars gravity limits tyre grip to roughly this.")]
        public float acceleration = 2.4f;
        [Tooltip("Braking in m/s2 (S while moving forward).")]
        public float braking = 3.2f;
        [Tooltip("Handbrake in m/s2 (Space).")]
        public float handbrake = 4.5f;
        [Tooltip("Slowing with no throttle, m/s2 at rest; it grows with speed.")]
        public float rollingResistance = 0.25f;
        [Tooltip("Sideways tyre grip in m/s2. Sets the tightest turn at speed.")]
        public float lateralGrip = 6f;
        public float maxSteerDegrees = 50f;
        /// <summary>The rear wheels steer the other way by this share of the front angle, so it turns tighter.</summary>
        public float rearSteer = 0.5f;
        [Tooltip("Mars surface gravity, for slopes.")]
        public float gravity = 3.71f;

        [Header("Battery")]
        public float batteryCapacityKwh = 60f;
        [Tooltip("Energy used per kilometre driven. Range on a full battery = capacity / this.")]
        public float consumptionKwhPerKm = 0.5f;
        [Tooltip("Percent of the battery regained per second while parked in the hangar.")]
        public float rechargePercentPerSecond = 1.5f;

        [Header("Boarding and camera")]
        public float boardDistance = 7f;
        [Tooltip("Chase camera distance (metres); the scroll wheel changes it between the limits below.")]
        public float cameraDistance = 14f;
        public float minCameraDistance = 7f;
        public float maxCameraDistance = 30f;

        /// <summary>Forward speed in km/h; negative in reverse.</summary>
        public float SpeedKmh { get { return speed * 3.6f; } }
        public float BatteryKwh { get; private set; }
        public float BatteryPercent { get { return batteryCapacityKwh > 0f ? 100f * BatteryKwh / batteryCapacityKwh : 0f; } }
        /// <summary>Kilometres a full battery lasts.</summary>
        public float FullRangeKm { get { return batteryCapacityKwh / Mathf.Max(0.001f, consumptionKwhPerKm); } }
        public float RangeLeftKm { get { return BatteryKwh / Mathf.Max(0.001f, consumptionKwhPerKm); } }
        public float OdometerKm { get; private set; }
        public bool IsDriven { get { return driven; } }
        public bool IsCharging { get; private set; }
        /// <summary>The astronaut is close enough to climb in (E).</summary>
        public bool PlayerNear { get { return playerNear; } }
        /// <summary>The rover's latest short message ("Battery empty..."), or empty once it has shown.</summary>
        public string Message { get { return Time.time < noticeUntil ? notice : ""; } }
        public bool IsReady { get { return placed; } }

        private const float BodyHalfWidth = 1.45f, BodyHalfLength = 3.05f;

        private MarsRoverModel.Parts parts;
        private readonly List<Object> owned = new List<Object>();
        private MarsAstronautPlayer player;
        private MarsOutpost outpost;
        private MarsDayNightCycle cycle;
        private Light headlights;
        private bool placed, driven;
        private float speed;            // m/s along the heading
        private float heading;          // degrees
        private float steer;            // degrees, current front-wheel angle
        private const float YokeTurn = 1.2f;   // degrees the yoke turns per degree of wheel: 60 at full lock
        private float pitch, roll;      // degrees, smoothed
        private readonly float[] spin = new float[2];   // degrees, front and rear pair
        private MarsRoverTracks tracks;
        private readonly float[] wheelGround = new float[4];
        private readonly float[] nextGround = new float[4];
        private float cameraYaw, cameraPitch = 16f, baseFieldOfView = 70f, boomLength = -1f;
        private bool playerNear;
        private string notice = "";
        private float noticeUntil;
        private readonly RaycastHit[] hits = new RaycastHit[8];
        private readonly Collider[] overlaps = new Collider[16];

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        private static void AddToTerrainScene()
        {
            if (FindObjectOfType<MarsRover>() != null) return;
            if (FindObjectOfType<MarsTerrain>() == null) return;
            new GameObject("Mars Rover").AddComponent<MarsRover>();
        }

        private void Start()
        {
            if (terrain == null) terrain = FindObjectOfType<MarsTerrain>();
            BatteryKwh = batteryCapacityKwh;

            parts = MarsRoverModel.Build(transform, owned);
            tracks = gameObject.AddComponent<MarsRoverTracks>();
            tracks.Init(parts.wheelPivots);

            // What you bump into: the cabin, the frame with its decks, and the wheels.
            Solid(new Vector3(0f, 1.70f, 0.27f), new Vector3(2.26f, 1.40f, 4.75f));
            Solid(new Vector3(0f, 0.78f, 0f), new Vector3(1.9f, 0.40f, 6.2f));
            Solid(new Vector3(0f, 1.65f, -2.45f), new Vector3(1.9f, 1.7f, 0.6f));   // the suits on the back
            for (int end = -1; end <= 1; end += 2) Solid(new Vector3(0f, 0.70f, end * MarsRoverModel.WheelBase * 0.5f), new Vector3(3.42f, 1.30f, 1.30f));

            headlights = parts.headlightAnchor.gameObject.AddComponent<Light>();
            headlights.type = LightType.Spot;
            headlights.spotAngle = 62f;
            headlights.innerSpotAngle = 20f;
            headlights.cookie = BeamPattern();
            headlights.range = 90f;
            headlights.intensity = 480f;
            headlights.color = new Color(1f, 0.95f, 0.85f);
            headlights.shadows = LightShadows.None;
            headlights.enabled = false;
            var beams = headlights.gameObject.AddComponent<MarsWeather.LightHaze>();
            beams.reach = 45f;
            beams.strength = 0.2f;
            beams.lamps = new[] { new Vector3(-0.6f, -1.49f, 0f), new Vector3(0.6f, -1.49f, 0f) };   // the two pairs under the nose
            // The light itself shines from above the nose: from the height of the lamps it only grazes the ground ahead.
            parts.headlightAnchor.localRotation = Quaternion.Euler(5f, 0f, 0f);
        }

        private void Solid(Vector3 center, Vector3 size)
        {
            BoxCollider box = gameObject.AddComponent<BoxCollider>();
            box.center = center; box.size = size;
        }

        /// <summary>The headlights' pattern on the ground: two overlapping pools with a soft cut-off along the top.</summary>
        private Texture2D BeamPattern()
        {
            const int n = 128;
            var picture = new Texture2D(n, n, TextureFormat.RGBA32, true, true) { name = "Rover beam", wrapMode = TextureWrapMode.Clamp };
            var pixels = new Color32[n * n];
            for (int y = 0; y < n; y++)
                for (int x = 0; x < n; x++)
                {
                    float u = (x + 0.5f) / n * 2f - 1f, v = (y + 0.5f) / n * 2f - 1f, sum = 0f;
                    for (int s = -1; s <= 1; s += 2)
                    {
                        float a = u - s * 0.20f, d = Mathf.Sqrt(a * a * 1.1f + (v + 0.05f) * (v + 0.05f) * 2.6f);
                        sum += Mathf.Exp(-d * d * 5f) * (0.90f + 0.10f * Mathf.Cos(d * 42f)) + 0.22f * Mathf.Exp(-d * d * 1.6f);   // faint rings from the reflector
                    }
                    float cut = Mathf.SmoothStep(1f, 0.30f, Mathf.InverseLerp(0.12f, 0.34f, v)), rim = Mathf.SmoothStep(1f, 0f, Mathf.InverseLerp(0.80f, 0.98f, Mathf.Sqrt(u * u + v * v)));
                    byte l = (byte)(255f * Mathf.Clamp01(sum * 0.8f) * cut * rim);
                    pixels[y * n + x] = new Color32(l, l, l, l);
                }
            picture.SetPixels32(pixels); picture.Apply(true, true);
            owned.Add(picture);
            return picture;
        }

        private float Units { get { return terrain != null && terrain.config != null ? terrain.config.ToUnits(1f) : 1f; } }

        private void OnDestroy()
        {
            foreach (Object o in owned)
            {
                if (o != null) Destroy(o);
            }
        }

        // ------------------------------------------------------------------ placement

        private void TryPlace()
        {
            if (terrain == null || !terrain.IsReady) return;
            if (outpost == null) outpost = FindObjectOfType<MarsOutpost>();
            if (outpost != null && !outpost.IsPlaced) return;
            if (player == null) player = FindObjectOfType<MarsAstronautPlayer>();

            Vector3 position;
            if (outpost != null)
            {
                position = outpost.transform.TransformPoint(MarsOutpostBuilder.RoverParking);
                heading = outpost.transform.eulerAngles.y + MarsOutpostBuilder.RoverParkingYaw;
            }
            else
            {
                Camera cam = Camera.main;
                if (cam == null) return;
                Vector3 side = cam.transform.right;
                side.y = 0f;
                position = cam.transform.position + side.normalized * 8f * Units;
                heading = cam.transform.eulerAngles.y;
            }

            transform.localScale = Vector3.one * Units;
            Physics.SyncTransforms();
            // Parked in the garage: look for the floor just above it, not from the sky (that finds the roof).
            position.y = outpost != null ? position.y + 1f * Units : terrain.GetGroundY(position) + 12f * Units;
            transform.SetPositionAndRotation(position, Quaternion.Euler(0f, heading, 0f));
            float sum = 0f;
            for (int i = 0; i < 4; i++)
            {
                wheelGround[i] = GroundAt(WheelWorld(position, heading, i), position.y);
                sum += wheelGround[i];
            }
            position.y = sum * 0.25f;
            transform.position = position;
            Physics.SyncTransforms();
            placed = true;
        }

        private Vector3 WheelWorld(Vector3 position, float headingDegrees, int wheel)
        {
            Vector3 rest = parts.wheelRest[wheel];
            return position + Quaternion.Euler(0f, headingDegrees, 0f) * new Vector3(rest.x, 0f, rest.z) * Units;
        }

        private bool IsObstacle(Collider other)
        {
            if (other == null || other.isTrigger) return false;
            if (other.transform.IsChildOf(transform)) return false;
            return terrain == null || !other.transform.IsChildOf(terrain.transform) || MarsTerrain.IsRock(other);
        }

        /// <summary>
        /// Height of the surface a wheel would stand on: the terrain, or a solid surface above
        /// it (the outpost pad, a ramp) that is no higher than <paramref name="fromY"/>.
        /// </summary>
        private float GroundAt(Vector3 world, float fromY)
        {
            float ground = terrain.GetGroundY(world);
            float reach = fromY - ground;
            if (reach <= 0f) return ground;
            int count = Physics.RaycastNonAlloc(new Vector3(world.x, fromY, world.z), Vector3.down, hits, reach,
                Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore);
            for (int i = 0; i < count; i++)
            {
                if (IsObstacle(hits[i].collider)) ground = Mathf.Max(ground, hits[i].point.y);
            }
            return ground;
        }

        // ------------------------------------------------------------------ driving

        private void Update()
        {
            if (!placed)
            {
                TryPlace();
                return;
            }
            var mission = MarsSurvival.Gameplay.MarsMissionController.Instance;
            if (mission != null && mission.InputBlocked) return;
            float dt = Mathf.Min(Time.deltaTime, 0.05f);
            if (player == null) player = FindObjectOfType<MarsAstronautPlayer>();
            if (cycle == null) cycle = FindObjectOfType<MarsDayNightCycle>();

            float throttle = 0f, steerInput = 0f;
            bool handbrakeHeld = false, boardPressed = false, crabHeld = false;
#if ENABLE_LEGACY_INPUT_MANAGER
            boardPressed = Input.GetKeyDown(KeyCode.E);
            if (driven)
            {
                if (Input.GetKey(KeyCode.W)) throttle += 1f;
                if (Input.GetKey(KeyCode.S)) throttle -= 1f;
                if (Input.GetKey(KeyCode.D)) steerInput += 1f;
                if (Input.GetKey(KeyCode.A)) steerInput -= 1f;
                handbrakeHeld = Input.GetKey(KeyCode.Space);
                crabHeld = Input.GetKey(KeyCode.C);
                // The cursor is handled by the astronaut, exactly as on foot: captured with shift
                // lock (and taken back cleanly after Escape or a menu), free without it, with the
                // right mouse button turning the view and the pointer staying where it was clicked.
                // Its mouse turn already includes the camera sensitivity setting.
                if (player != null)
                {
                    Vector2 look = player.LookDelta;
                    cameraYaw += look.x;
                    cameraPitch = Mathf.Clamp(cameraPitch - look.y * 0.75f, 4f, 65f);
                    float scroll = Input.mouseScrollDelta.y;
                    if (player.ScrollFree && Mathf.Abs(scroll) > 0.01f)
                        cameraDistance = Mathf.Clamp(cameraDistance * Mathf.Pow(0.88f, scroll), minCameraDistance, maxCameraDistance);
                }
            }
#endif
            playerNear = !driven && player != null && player.IsReady && !player.IsDriving &&
                         (player.transform.position - transform.position).magnitude < boardDistance * Units;
            if (boardPressed)
            {
                if (driven) TryLeave();
                else if (playerNear) Board();
            }

            Drive(throttle, steerInput, handbrakeHeld, crabHeld, dt);
            Recharge(dt);

            if (headlights != null)
            {
                headlights.enabled = driven && (cycle == null || cycle.SkyLight < 0.6f);
            }
            Gear(throttle, handbrakeHeld, dt);
        }

        private void Board()
        {
            if (!player.BoardVehicle()) return;
            driven = true;
            boomLength = -1f;
            cameraYaw = 0f;
            cameraPitch = 16f;
            if (player.ViewCamera != null) baseFieldOfView = player.ViewCamera.fieldOfView;
        }

        private void TryLeave()
        {
            if (Mathf.Abs(speed) > 2f)
            {
                Notice("Slow down to step out");
                return;
            }
            driven = false;
            speed = 0f;
            Quaternion facing = Quaternion.Euler(0f, heading, 0f);
            Vector3 door = transform.position - facing * Vector3.right * (BodyHalfWidth + 1.1f) * Units;
            player.LeaveVehicle(door + Vector3.up * 0.3f * Units, heading);
        }

        private void Notice(string text)
        {
            notice = text;
            noticeUntil = Time.time + 2.5f;
        }

        private void Drive(float throttle, float steerInput, bool handbrakeHeld, bool crabHeld, float dt)
        {
            float top = maxSpeedKmh / 3.6f, topReverse = reverseSpeedKmh / 3.6f;
            bool powered = BatteryKwh > 0f;
            speedBefore = speed;

            // Longitudinal: motor pull that tails off toward top speed, brakes, rolling drag, slope.
            float change = 0f;
            if (handbrakeHeld || !driven)
            {
                speed = Mathf.MoveTowards(speed, 0f, handbrake * dt);
            }
            else if (throttle > 0f)
            {
                if (speed < -0.2f) speed = Mathf.MoveTowards(speed, 0f, braking * dt);
                else if (powered) change += acceleration * Mathf.Clamp01((1f - speed / top) * 2.5f); // full pull to 60% of top speed
            }
            else if (throttle < 0f)
            {
                if (speed > 0.2f) speed = Mathf.MoveTowards(speed, 0f, braking * dt);
                else if (powered) change -= acceleration * 0.6f * Mathf.Clamp01(1f + speed / topReverse);
            }
            if (driven && !handbrakeHeld)
            {
                // Under Mars gravity a slope adds or removes g * sin(pitch). Nose up is negative pitch here.
                change += gravity * Mathf.Sin(pitch * Mathf.Deg2Rad);
                speed += change * dt;
                float drag = rollingResistance * (1f + 2f * Mathf.Abs(speed) / top);
                if (throttle == 0f || !powered || Mathf.Abs(speed) > top) speed = Mathf.MoveTowards(speed, 0f, drag * dt);
            }
            if (Mathf.Abs(speed) < 0.02f && throttle == 0f) speed = 0f;

            // Steering: the wheels turn less at speed, and the turn rate is capped by tyre grip.
            float fraction = Mathf.Clamp01(Mathf.Abs(speed) / top);
            float steerLimit = Mathf.Lerp(maxSteerDegrees, 15f, Mathf.Sqrt(fraction));
            steer = Mathf.MoveTowards(steer, steerInput * steerLimit, 120f * dt);
            // Crab: the rear wheels swing round to match the front, and the rover slides off at an angle without turning.
            crab = Mathf.MoveTowards(crab, crabHeld ? 1f : 0f, 2.5f * dt);
            float rearAngle = Mathf.Lerp(-steer * rearSteer, steer, crab);
            float tanFront = Mathf.Tan(steer * Mathf.Deg2Rad), tanRear = Mathf.Tan(rearAngle * Mathf.Deg2Rad);
            float turnRate = speed / MarsRoverModel.WheelBase * (tanFront - tanRear); // rad/s, four-wheel steer
            float sideways = steer * crab;
            float gripRate = lateralGrip / Mathf.Max(1.5f, Mathf.Abs(speed));
            turnRate = Mathf.Clamp(turnRate, -gripRate, gripRate);
            float newHeading = heading + turnRate * Mathf.Rad2Deg * dt;

            Vector3 forward = Quaternion.Euler(0f, newHeading + sideways, 0f) * Vector3.forward;
            Vector3 position = transform.position + forward * (speed * dt * Units);
            bool moving = Mathf.Abs(speed) > 0.001f;

            // Where the wheels would stand. A sudden step up, or a building in the way, stops the rover.
            float[] ground = nextGround;
            bool blocked = false;
            float reachY = transform.position.y + 1.3f * Units;
            for (int i = 0; i < 4; i++)
            {
                ground[i] = GroundAt(WheelWorld(position, newHeading, i), reachY);
                if (moving && ground[i] - wheelGround[i] > 0.7f * Units) blocked = true;
            }
            if (moving && !blocked) blocked = HitsBuilding(position, newHeading);
            if (blocked)
            {
                if (Mathf.Abs(speed) > 1f)
                {
                    MarsSurvival.Interaction.MarsCameraFeel.Shake(Mathf.InverseLerp(0f, 12f, Mathf.Abs(speed)) * 0.9f);
                    MarsSurvival.Tools.MarsSoundscape.At("thud", transform.position, 0.4f + 0.6f * Mathf.InverseLerp(0f, 12f, Mathf.Abs(speed)));
                }
                speed = -speed * 0.15f;
                position = transform.position;
                newHeading = heading;
                for (int i = 0; i < 4; i++) ground[i] = wheelGround[i];
            }

            float travelled = (position - transform.position).magnitude / Units;
            heading = newHeading;
            for (int i = 0; i < 4; i++) wheelGround[i] = ground[i];

            // Body height, pitch and roll from the four wheel heights.
            float front = (ground[0] + ground[1]) * 0.5f, rear = (ground[2] + ground[3]) * 0.5f;
            float left = (ground[0] + ground[2]) * 0.5f, right = (ground[1] + ground[3]) * 0.5f;
            float targetPitch = -Mathf.Atan2((front - rear) / Units, MarsRoverModel.WheelBase) * Mathf.Rad2Deg;
            float targetRoll = Mathf.Atan2((right - left) / Units, MarsRoverModel.Track) * Mathf.Rad2Deg;
            float ease = 1f - Mathf.Exp(-12f * dt);
            pitch = Mathf.Lerp(pitch, targetPitch, ease);
            roll = Mathf.Lerp(roll, targetRoll, ease);
            position.y = Mathf.Lerp(transform.position.y, (front + rear) * 0.5f, 1f - Mathf.Exp(-18f * dt));
            transform.SetPositionAndRotation(position,
                Quaternion.Euler(0f, heading, 0f) * Quaternion.Euler(pitch, 0f, roll));

            // Wheels. Soft ground gives a little under a pulling tyre, so it turns faster than it travels (slip) and digs in
            // (sinkage); the handbrake locks the rear pair.
            float pull = driven ? Mathf.Abs(speed - speedBefore) / dt : 0f;
            bool pulling = driven && throttle != 0f && powered && !handbrakeHeld && speed * throttle >= 0f;
            slip = Mathf.Lerp(slip, pulling ? Mathf.Clamp01(pull / (gravity * 0.65f)) * 0.30f : 0f, 1f - Mathf.Exp(-6f * dt));
            float degrees = Mathf.Sign(speed) * travelled / MarsRoverModel.WheelRadius * Mathf.Rad2Deg * (1f + slip);
            spin[0] += degrees;
            if (!(handbrakeHeld && driven)) spin[1] += degrees;
            bool soil = tracks == null || !tracks.OnDeck(position);
            sink = Mathf.MoveTowards(sink, soil ? 0.014f + 0.05f * slip : 0f, 0.08f * dt);
            Springs(turnRate, dt);
            float blur = Mathf.InverseLerp(4f, 11f, Mathf.Abs(speed));
            for (int i = 0; i < 4; i++)
            {
                Vector3 rest = parts.wheelRest[i];
                Vector3 plane = transform.TransformPoint(new Vector3(rest.x, 0f, rest.z));
                float squeezed = Mathf.Clamp(0.022f * load[i], 0.004f, 0.055f);
                rest.y += bump[i] - squeezed - sink;
                parts.wheelPivots[i].localPosition = rest;
                parts.wheelPivots[i].localRotation = Quaternion.Euler(0f, WheelAngle(rest, tanFront, tanRear, i < 2 ? steer : rearAngle), 0f);
                parts.wheelSpin[i].localRotation = Quaternion.Euler(spin[i / 2], 0f, 0f);
                plane += transform.up * (bump[i] - sink) * Units;
                MarsRoverModel.Tyre(parts, i, plane, squeezed * Units, i >= 2 && handbrakeHeld ? 0f : blur);
            }
            MarsRoverModel.Pose(parts);

            // Battery: a fixed amount of energy per kilometre covered.
            float km = travelled / 1000f;
            OdometerKm += km;
            if (km > 0f)
            {
                BatteryKwh = Mathf.Max(0f, BatteryKwh - km * consumptionKwhPerKm);
                if (BatteryKwh <= 0f && powered) Notice("Battery empty · park in the hangar to charge");
            }

            if (driven && player != null) player.transform.position = transform.position;
        }

        /// <summary>
        /// Ackermann steering: every wheel points square to the line from the one spot the rover turns about, so the inner
        /// wheels turn further than the outer ones and none of them scrubs.
        /// </summary>
        private static float WheelAngle(Vector3 wheel, float tanFront, float tanRear, float middle)
        {
            float spread = tanFront - tanRear;
            if (Mathf.Abs(spread) < 0.01f) return middle;   // straight on, or crabbing
            float radius = MarsRoverModel.WheelBase / spread, centre = MarsRoverModel.WheelBase * 0.5f - radius * tanFront;   // metres to the right, metres ahead
            return Mathf.Atan((wheel.z - centre) / (radius - wheel.x)) * Mathf.Rad2Deg;
        }

        // Pitch, roll (degrees) and heave (metres) of the body on its springs, and how fast each is moving.
        private Vector3 sway, swaySpeed;
        private float lastSpeed, lastHeight, lastRise, corner, slip, sink, crab, speedBefore;
        private readonly float[] bump = new float[4], lastBump = new float[4], load = { 1f, 1f, 1f, 1f };   // wheel height over the rover's ground plane; share of the weight it carries

        /// <summary>
        /// The body is a mass on four coil-overs. Each wheel's bump squeezes its own spring, which lifts that corner; pulling
        /// away, braking and cornering throw weight onto the springs behind, ahead and outside.
        /// </summary>
        private void Springs(float turnRate, float dt)
        {
            if (dt <= 0f) return;
            const float stiffness = 70f, damping = 8f;       // per unit of mass: about 1.3 swings a second, soon damped
            float pull = Mathf.Clamp((speed - lastSpeed) / dt, -14f, 14f), rise = (transform.position.y - lastHeight) / Units / dt;
            corner = Mathf.Clamp(speed * turnRate, -8f, 8f);
            float jolt = Mathf.Clamp((rise - lastRise) / dt, -25f, 25f);
            lastSpeed = speed; lastHeight = transform.position.y; lastRise = rise;
            Vector3 push = new Vector3(-pull * 0.32f, -jolt * 0.004f, corner * 0.75f) * stiffness;   // weight thrown about
            float halfBase = MarsRoverModel.WheelBase * 0.5f, halfTrack = MarsRoverModel.Track * 0.5f;
            for (int i = 0; i < 4; i++)
            {
                Vector3 rest = parts.wheelRest[i];
                float plane = transform.TransformPoint(new Vector3(rest.x, 0f, rest.z)).y;
                lastBump[i] = bump[i];
                bump[i] = Mathf.Clamp((wheelGround[i] - plane) / Units, -0.22f, 0.22f);
                float z = rest.z, x = rest.x;
                float bodyHere = sway.y + (x * sway.z - z * sway.x) * Mathf.Deg2Rad, bodySpeed = swaySpeed.y + (x * swaySpeed.z - z * swaySpeed.x) * Mathf.Deg2Rad;
                float force = (bump[i] - bodyHere) * stiffness + (Mathf.Clamp((bump[i] - lastBump[i]) / dt, -2f, 2f) - bodySpeed) * damping;
                push.y += force * 0.25f;
                push.x += -force * z / (4f * halfBase * halfBase) * Mathf.Rad2Deg;
                push.z += force * x / (4f * halfTrack * halfTrack) * Mathf.Rad2Deg;
                load[i] = Mathf.Lerp(load[i], Mathf.Clamp(1f + force / gravity, 0f, 2.6f), 1f - Mathf.Exp(-14f * dt));
            }
            swaySpeed += push * dt;
            sway += swaySpeed * dt;
            sway = new Vector3(Mathf.Clamp(sway.x, -5f, 5f), Mathf.Clamp(sway.y, -0.10f, 0.10f), Mathf.Clamp(sway.z, -6f, 6f));
            parts.body.localPosition = Vector3.up * (MarsRoverModel.WheelRadius + sway.y);
            parts.body.localRotation = Quaternion.Euler(sway.x, 0f, sway.z);
            parts.yoke.localRotation = Quaternion.AngleAxis(steer * YokeTurn, MarsRoverModel.ColumnAxis);
        }

        private float look, brake;
        private Vector2 bend, bendSpeed;

        /// <summary>Lamps, the driver, the mast that looks where you do, the dish that keeps facing home, and the whip aerials.</summary>
        private void Gear(float throttle, bool handbrakeHeld, float dt)
        {
            if (parts.driver.activeSelf != driven) parts.driver.SetActive(driven);
            bool on = headlights != null && headlights.enabled, braking = driven && (handbrakeHeld || throttle * speed < -0.1f);
            brake = Mathf.MoveTowards(brake, braking ? 1f : 0f, 8f * dt);
            parts.lamps.SetColor("_EmissionColor", new Color(1f, 0.95f, 0.85f) * (on ? 7f : driven ? 1.6f : 0f));
            parts.tail.SetColor("_EmissionColor", new Color(1f, 0.12f, 0.07f) * (0.15f + (driven ? 0.45f : 0f) + (on ? 0.5f : 0f) + 3f * brake));
            // The ceiling strips light the cabin after dark: a soft glow on its walls and seats, seen through the glass.
            bool dark = cycle != null && cycle.SkyLight < 0.6f;
            parts.cabin.SetColor("_EmissionColor", new Color(1f, 0.84f, 0.62f) * (dark ? 1.4f : 0.8f));
            Color glow = new Color(1f, 0.72f, 0.45f) * (dark ? 0.11f : 0f);
            parts.inside.SetColor("_EmissionColor", glow); parts.seats.SetColor("_EmissionColor", glow * 0.4f);

            float wanted = driven ? Mathf.Clamp(Mathf.DeltaAngle(0f, cameraYaw + steer * 0.6f), -110f, 110f) : 38f * Mathf.Sin(Time.time * 0.21f) * Mathf.SmoothStep(0f, 1f, Mathf.PingPong(Time.time * 0.13f, 1f));
            look = Mathf.MoveTowardsAngle(look, wanted, 70f * dt);
            parts.mast.localRotation = Quaternion.Euler(0f, look, 0f);
            parts.dish.rotation = Quaternion.Euler(0f, 145f, 0f);
            Vector2 shove = new Vector2(-swaySpeed.x, -swaySpeed.z) * 0.9f + new Vector2(-speed * 0.5f, 0f);    // they lag behind the roof and lie back in the wind of driving
            bendSpeed += ((shove - bend) * 160f - bendSpeed * 5f) * dt;
            bend = Vector2.ClampMagnitude(bend + bendSpeed * dt, 24f);
            for (int i = 0; i < parts.whips.Length; i++) parts.whips[i].localRotation = Quaternion.Euler(bend.x, 0f, bend.y * (i == 0 ? 1f : 0.85f));
        }

        private bool HitsBuilding(Vector3 position, float headingDegrees)
        {
            float u = Units;
            Vector3 centre = position + Vector3.up * 1.5f * u;
            Vector3 half = new Vector3(BodyHalfWidth, 0.75f, BodyHalfLength) * u;
            int count = Physics.OverlapBoxNonAlloc(centre, half, overlaps, Quaternion.Euler(0f, headingDegrees, 0f),
                Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore);
            for (int i = 0; i < count; i++)
            {
                if (IsObstacle(overlaps[i])) return true;
            }
            return false;
        }

        public void ApplyMissionBattery(float value)
        {
            BatteryKwh = Mathf.Clamp(value, 0, batteryCapacityKwh);
        }

        public void RestoreMissionPose(Vector3 position, float yaw, double odometer)
        {
            speed = 0;
            if (driven) TryLeave();
            heading = yaw;
            transform.SetPositionAndRotation(position, Quaternion.Euler(0, yaw, 0));
            OdometerKm = (float)odometer;
        }
        public void RestoreDriving() { if (!driven && player != null) Board(); }

        private void Recharge(float dt)
        {
            IsCharging = false;
            if (outpost == null || Mathf.Abs(speed) > 0.1f || BatteryKwh >= batteryCapacityKwh) return;
            Vector3 local = outpost.transform.InverseTransformPoint(transform.position);
            if (!MarsOutpostBuilder.Utilities.Contains(local.x, local.z)) return;   // parked in the hangar
            IsCharging = true;
            BatteryKwh = Mathf.Min(batteryCapacityKwh, BatteryKwh + batteryCapacityKwh * rechargePercentPerSecond * 0.01f * dt);
        }

        // ------------------------------------------------------------------ camera and HUD

        private float followHeading;

        private void LateUpdate()
        {
            if (!driven || player == null || player.ViewCamera == null) return;
            Camera cam = player.ViewCamera;
            float u = Units;
            Vector3 target = transform.position + Vector3.up * 1.7f * u;
            // The camera swings round a little after the rover, and leans into its turns.
            followHeading = boomLength < 0f || !MarsTrainer.UI.CameraPrefs.Effects ? heading : Mathf.LerpAngle(followHeading, heading, 1f - Mathf.Exp(-7f * Time.deltaTime));
            MarsSurvival.Interaction.MarsCameraFeel.Lean = -corner * 0.45f;
            Quaternion orbit = Quaternion.Euler(cameraPitch, followHeading + cameraYaw, 0f);
            Vector3 back = -(orbit * Vector3.forward);
            float wanted = cameraDistance * u;
            // Pull in at once when a building or the outpost is between the camera and the rover,
            // and ease back out, so the camera never sits inside walls and does not pop.
            // The outpost's roofs are one-sided mesh colliders; seen from a module's open end the
            // ray only meets their inner faces, so back faces must count here.
            float allowed = wanted;
            bool backfaces = Physics.queriesHitBackfaces;
            Physics.queriesHitBackfaces = true;
            for (int pass = 0; pass < 2; pass++)
            {
                int count = pass == 0
                    ? Physics.SphereCastNonAlloc(target, 0.3f * u, back, hits, wanted, Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore)
                    : Physics.RaycastNonAlloc(target, back, hits, wanted, Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore);
                for (int i = 0; i < count; i++)
                {
                    if (hits[i].collider == null || hits[i].collider.transform.IsChildOf(transform)) continue;
                    if (terrain != null && hits[i].collider.transform.IsChildOf(terrain.transform)) continue;
                    if (hits[i].distance > 0f) allowed = Mathf.Min(allowed, Mathf.Max(0f, hits[i].distance - 0.3f * u));
                }
            }
            Physics.queriesHitBackfaces = backfaces;
            if (boomLength < 0f || allowed <= boomLength) boomLength = allowed;
            else boomLength = Mathf.Min(allowed, boomLength + 20f * u * Time.deltaTime);
            Vector3 position = target + back * boomLength;
            float floor = terrain.GetGroundY(position) + 0.6f * u;
            if (position.y < floor) position.y = floor;
            cam.transform.SetPositionAndRotation(position, Quaternion.LookRotation(target - position, Vector3.up));
            // A wider view at speed.
            float fraction = Mathf.Clamp01(Mathf.Abs(speed) / (maxSpeedKmh / 3.6f));
            cam.fieldOfView = Mathf.Lerp(cam.fieldOfView, baseFieldOfView + 14f * fraction, 1f - Mathf.Exp(-4f * Time.deltaTime));
        }
    }
}
