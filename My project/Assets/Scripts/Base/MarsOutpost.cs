using System.Collections.Generic;
using MarsSurvival.World;
using UnityEngine;

namespace MarsSurvival.Base
{
    /// <summary>
    /// The player's outpost: an enterable habitat with a room for each survival system
    /// (see <see cref="MarsOutpostBuilder"/> for the plan). It is built in code at Play,
    /// set on a levelled regolith pad on the terrain with an entry ramp up to the airlock,
    /// stocked with the tool models from Task_assets, and cleared of procedural rocks.
    ///
    /// By default it is placed downhill of where the player starts, with the airlock
    /// facing uphill toward the player, and the view is turned to face it. The pad then
    /// meets the ground at the entrance. Untick <see cref="placeInFrontOfPlayer"/> to
    /// keep this object's own position and heading instead (its height still comes from
    /// the ground, and an apron ramp is added if the front edge of the pad stands proud).
    ///
    /// An outpost is added automatically when a scene with a MarsTerrain starts without
    /// one, so no scene edit is needed. A label at the top of the screen names the room
    /// the astronaut is in and what it is for.
    /// </summary>
    public sealed class MarsOutpost : MonoBehaviour
    {
        public MarsTerrain terrain;

        [Header("Placement")]
        public bool placeInFrontOfPlayer = true;
        [Tooltip("Distance (real metres) from the player start to the centre of the command hub. " +
                 "The airlock is 17 m in front of the hub and the edge of the pad 27 m.")]
        [Min(25f)] public float distanceFromPlayerMeters = 40f;
        [Tooltip("Extra rock-free ground (real metres) around the base.")]
        [Min(0f)] public float rockClearanceMeters = 4f;
        [Tooltip("Height of the top of the pad above the highest ground under it, real metres.")]
        [Min(0.02f)] public float padAboveGroundMeters = 0.05f;
        [Tooltip("On the 1 m HiRISE terrain, grade the ground itself into the pad (cut and fill to the median " +
                 "ground, only under the buildings, with soft shoulders) instead of standing a block pad on it.")]
        public bool gradeTerrain = true;
        [Tooltip("Width of the soft shoulder between the level ground at the walls and the natural ground, real metres.")]
        [Min(2f)] public float gradeShoulderMeters = 12f;

        [Header("Interior")]
        [Tooltip("Brightness of the ceiling lights.")]
        public float interiorLightIntensity = 5f;
        public bool showRoomLabel = true;

        /// <summary>The astronaut's eyes; doors and the room label follow this.</summary>
        public static Transform Viewer { get; private set; }

        public bool IsPlaced { get { return placed; } }
        public IReadOnlyList<MarsOutpostBuilder.Room> Rooms { get { return builder != null ? builder.rooms : null; } }
        /// <summary>The room the astronaut is standing in, or null outside and in tunnels.</summary>
        public MarsOutpostBuilder.Room CurrentRoom { get; private set; }

        /// <summary>World position at the foot of the entry ramp, in front of the airlock.</summary>
        public Vector3 DoorPosition
        {
            get
            {
                float z = builder != null ? builder.RampFootZ + 1f : 22.5f;
                return transform.TransformPoint(new Vector3(0f, MarsOutpostBuilder.PadTop, z));
            }
        }

        private MarsOutpostBuilder builder;
        private bool placed;
        private GUIStyle labelStyle;

        /// <summary>Run by MarsWorldStart each time a scene with a MarsTerrain loads.</summary>
        internal static void AddToTerrainScene()
        {
            if (FindObjectOfType<MarsOutpost>() != null) return;
            if (FindObjectOfType<MarsTerrain>() == null) return;
            MarsOutpost outpost = new GameObject("Mars Outpost").AddComponent<MarsOutpost>();
            // Place now, before the player's Start moves the camera, so "in front of the
            // player" uses the scene's starting view.
            outpost.TryPlace();
        }

        private void Start()
        {
            TryPlace();
        }

        private void Update()
        {
            if (!placed)
            {
                TryPlace();
                return;
            }
            var astronaut = FindObjectOfType<MarsSurvival.Interaction.MarsAstronautPlayer>();
            Viewer = astronaut != null ? astronaut.transform : null;
            CurrentRoom = null;
            if (Viewer == null) return;
            Vector3 local = transform.InverseTransformPoint(Viewer.position);
            if (local.y < -0.5f || local.y > 3.5f) return;
            List<MarsOutpostBuilder.Room> rooms = builder.rooms;
            for (int i = 0; i < rooms.Count; i++)
            {
                if (!rooms[i].Contains(local.x, local.z)) continue;
                CurrentRoom = rooms[i];
                break;
            }
        }

        /// <summary>True inside the base: a room, a tunnel or the airlock.</summary>
        public bool Sheltered(Vector3 world)
        {
            Vector3 p = transform.InverseTransformPoint(world);
            if (builder == null || p.y < -0.5f || p.y > 5f) return false;
            foreach (MarsOutpostBuilder.Room room in builder.rooms) if (room.Contains(p.x, p.z)) return true;
            // The tunnels between them.
            return Mathf.Abs(p.x) < 1.2f && p.z > -8f && p.z < 14f || Mathf.Abs(p.z) < 1.2f && p.x > -8f && p.x < 8f;
        }

        private void TryPlace()
        {
            if (placed) return;
            if (terrain == null) terrain = FindObjectOfType<MarsTerrain>();
            if (terrain == null || !terrain.IsReady) return;

            float scale = terrain.config.ToUnits(1f);
            transform.localScale = Vector3.one * scale;

            if (placeInFrontOfPlayer)
            {
                Camera cam = Camera.main;
                if (cam != null)
                {
                    // Start the playable outpost near the documented landing site, away from Mount Sharp's steep centre.
                    Vector3 landing = terrain.LatLonToWorld(MarsSurvival.TimeAndWeather.MarsTime.CuriosityLatitude,
                        MarsSurvival.TimeAndWeather.MarsTime.CuriosityLongitudeEast);
                    cam.transform.position = landing + Vector3.up * terrain.config.ToUnits(1.68f);
                    // The base goes downhill of the player with its airlock facing uphill, toward
                    // them: the pad then meets the ground at the entrance instead of standing above it.
                    Vector3 uphill = UphillDirection(cam.transform.position, terrain.config.ToUnits(10f));
                    if (uphill == Vector3.zero)
                    {
                        uphill = -cam.transform.forward;
                        uphill.y = 0f;
                        uphill = uphill.sqrMagnitude < 1e-4f ? Vector3.back : uphill.normalized;
                    }
                    Vector3 position = cam.transform.position - uphill * terrain.config.ToUnits(distanceFromPlayerMeters);
                    transform.SetPositionAndRotation(position, Quaternion.LookRotation(uphill, Vector3.up));
                    // Start the player looking at the base.
                    cam.transform.rotation = Quaternion.LookRotation(-uphill, Vector3.up) * Quaternion.Euler(4f, 0f, 0f);
                }
            }
            else
            {
                transform.rotation = Quaternion.Euler(0f, transform.eulerAngles.y, 0f);
            }

            // The pad is level and its top sits just above the highest ground under it, so the
            // terrain never shows through; its sides slope down to the lowest ground.
            FloorRect pad = MarsOutpostBuilder.Pad;
            float lowest = float.MaxValue, highest = float.MinValue;
            for (float x = pad.x0; x <= pad.x1 + 1.9f; x += 2f)
            {
                for (float z = pad.z0; z <= pad.z1 + 1.9f; z += 2f)
                {
                    float y = terrain.GetGroundY(transform.TransformPoint(
                        new Vector3(Mathf.Min(x, pad.x1), 0f, Mathf.Min(z, pad.z1))));
                    lowest = Mathf.Min(lowest, y);
                    highest = Mathf.Max(highest, y);
                }
            }
            float riseMeters = (highest - lowest) / scale;
            bool graded = gradeTerrain && TryGradePad(pad, scale);
            float padDepth;
            if (graded)
            {
                padDepth = 1f;
            }
            else
            {
                Vector3 settled = transform.position;
                settled.y = highest + (padAboveGroundMeters - MarsOutpostBuilder.PadTop) * scale;
                transform.position = settled;
                padDepth = riseMeters + padAboveGroundMeters - MarsOutpostBuilder.PadTop + 1f;
            }

            builder = new MarsOutpostBuilder(transform, padDepth, GroundLocalY, interiorLightIntensity, graded);
            builder.Build();
            Physics.SyncTransforms();

            // Rocks are cleared from under the buildings and off the rover's way out; the land's own keep lying elsewhere.
            if (graded)
            {
                Clear(0f, 0f, 8f); Clear(-11.7f, 0f, 7.5f); Clear(14f, 0f, 9.5f); Clear(0f, -12.5f, 8.5f); Clear(0f, 16f, 6.5f); Clear(0f, 23f, 5f); Clear(26f, 0f, 7f); Clear(34f, 0f, 5f);
            }
            else Clear(pad.CentreX, pad.CentreZ, new Vector2(pad.Width, pad.Depth).magnitude * 0.5f + padDepth * 1.6f + rockClearanceMeters);

            placed = true;
            gameObject.AddComponent<OutpostAtmosphere>().Init(this);
            gameObject.AddComponent<AirlockSequence>().Init(this);
            if (builder.toolsMissing > 0)
            {
                Debug.LogWarning("MarsOutpost: " + builder.toolsMissing + " tool model(s) were not found under " +
                                 "Assets/MarsTools/Resources/MarsTools, so those spots are empty.", this);
            }
            Debug.Log("Mars outpost placed: " + builder.rooms.Count + " rooms, " + builder.toolsPlaced +
                      " tools. The ground rises " + riseMeters.ToString("F1") + " m across the pad.", this);
        }

        private void Clear(float x, float z, float radius) { terrain.ClearRocks(transform.TransformPoint(new Vector3(x, 0f, z)), radius); }

        /// <summary>
        /// Settles the base into the 1 m terrain: it is lowered to the median ground under it, and the soil is levelled
        /// only beneath the buildings and their doorsteps. There is no separate pad, so boots, tyres and dust meet the
        /// same ground here as anywhere else. Returns false where the terrain cannot be graded (no 1 m patch here).
        /// </summary>
        private bool TryGradePad(FloorRect pad, float scale)
        {
            float shoulder = gradeShoulderMeters + 4f;
            Vector3[] corners =
            {
                transform.TransformPoint(new Vector3(pad.x0 - shoulder, 0f, pad.z0 - shoulder)),
                transform.TransformPoint(new Vector3(pad.x1 + shoulder, 0f, pad.z0 - shoulder)),
                transform.TransformPoint(new Vector3(pad.x0 - shoulder, 0f, pad.z1 + shoulder)),
                transform.TransformPoint(new Vector3(pad.x1 + shoulder, 0f, pad.z1 + shoulder)),
            };
            Vector3 min = corners[0], max = corners[0];
            for (int i = 1; i < 4; i++) { min = Vector3.Min(min, corners[i]); max = Vector3.Max(max, corners[i]); }
            if (!terrain.CanGrade(min, max)) return false;

            // Median ground under the pad.
            List<float> samples = new List<float>(800);
            for (float x = pad.x0; x <= pad.x1; x += 2f)
                for (float z = pad.z0; z <= pad.z1; z += 2f)
                    samples.Add(terrain.GetGroundY(transform.TransformPoint(new Vector3(x, 0f, z))));
            samples.Sort();
            float top = samples[samples.Count / 2];
            Vector3 settled = transform.position;
            settled.y = top - MarsOutpostBuilder.PadTop * scale;
            transform.position = settled;

            float s = gradeShoulderMeters;
            return terrain.Grade(min, max,
                world =>
                {
                    Vector3 p = transform.InverseTransformPoint(world);
                    float d = FromWalls(p);
                    // Level right under the base; outside, the land's own shape comes back over an uneven distance.
                    float reach = s * (0.8f + 0.5f * Mathf.PerlinNoise(p.x * 0.09f + 40f, p.z * 0.09f + 7f));
                    float natural = Mathf.SmoothStep(0f, 1f, Mathf.Clamp01((d - LevelMargin) / reach));
                    // Ground people have worked on is never a billiard table, and sand banks up a little against the walls.
                    float outside = Mathf.Clamp01((d - 1f) / 2f);
                    float uneven = (Mathf.PerlinNoise(p.x * 0.35f, p.z * 0.35f) - 0.5f) * 0.10f + (Mathf.PerlinNoise(p.x * 0.11f + 9f, p.z * 0.11f) - 0.5f) * 0.16f;
                    return Mathf.Lerp(top + Mathf.Min(uneven, 0.05f) * outside * scale, world.y, natural);
                },
                world =>
                {
                    // Trodden and swept close to the walls, in patches: the soil stays the land's own.
                    Vector3 p = transform.InverseTransformPoint(world);
                    float trodden = Mathf.Clamp01(1f - FromWalls(p) / 5f) * Mathf.SmoothStep(0f, 1f, Mathf.PerlinNoise(p.x * 0.3f + 3f, p.z * 0.3f) * 1.6f - 0.4f);
                    return new Vector2(trodden * 0.35f, 0f);
                });
        }

        private const float LevelMargin = 2.5f;   // level ground kept outside the walls, metres
        // The rover's way out of the garage and the foot of the airlock's ramp, kept level too.
        private static readonly FloorRect GarageApron = new FloorRect(21f, -3f, 29f, 3f), DoorApron = new FloorRect(-2.5f, 16f, 2.5f, 24f);

        /// <summary>Metres from an outpost-local point to the nearest building or doorstep (0 inside).</summary>
        private static float FromWalls(Vector3 p)
        {
            float d = new Vector2(p.x, p.z).magnitude - 6.1f;
            d = Mathf.Min(d, Outside(MarsOutpostBuilder.Storage, p), Outside(MarsOutpostBuilder.Utilities, p));
            d = Mathf.Min(d, Outside(MarsOutpostBuilder.Greenhouse, p), Outside(MarsOutpostBuilder.Airlock, p));
            d = Mathf.Min(d, Outside(GarageApron, p), Outside(DoorApron, p));
            return Mathf.Max(0f, d);
        }

        private static float Outside(FloorRect r, Vector3 p)
        {
            float x = Mathf.Max(r.x0 - p.x, p.x - r.x1, 0f), z = Mathf.Max(r.z0 - p.z, p.z - r.z1, 0f);
            return Mathf.Sqrt(x * x + z * z);
        }

        /// <summary>Horizontal unit vector pointing up the slope at a world position, or zero on level ground.</summary>
        private Vector3 UphillDirection(Vector3 world, float step)
        {
            float dx = terrain.GetGroundY(world + Vector3.right * step) - terrain.GetGroundY(world - Vector3.right * step);
            float dz = terrain.GetGroundY(world + Vector3.forward * step) - terrain.GetGroundY(world - Vector3.forward * step);
            Vector3 gradient = new Vector3(dx, 0f, dz);
            return gradient.magnitude < step * 0.004f ? Vector3.zero : gradient.normalized;
        }

        /// <summary>Terrain height under an outpost-local x, z, as an outpost-local y (0 = floor).</summary>
        private float GroundLocalY(float x, float z)
        {
            Vector3 world = transform.TransformPoint(new Vector3(x, 0f, z));
            return (terrain.GetGroundY(world) - transform.position.y) / transform.lossyScale.y;
        }

        private void OnGUI()
        {
            if (!showRoomLabel || CurrentRoom == null) return;
            if (labelStyle == null)
            {
                labelStyle = new GUIStyle(GUI.skin.box);
                labelStyle.alignment = TextAnchor.UpperCenter;
                labelStyle.wordWrap = true;
                labelStyle.richText = true;
                labelStyle.fontSize = 14;
                labelStyle.padding = new RectOffset(12, 12, 8, 8);
                labelStyle.normal.textColor = MarsPalette.PalePink;
            }
            string text = "<b>" + CurrentRoom.name + "</b>\n" + CurrentRoom.feature;
            if (!string.IsNullOrEmpty(CurrentRoom.tools)) text += "\nTools here: " + CurrentRoom.tools;
            float width = Mathf.Min(560f, Screen.width - 40f);
            float height = labelStyle.CalcHeight(new GUIContent(text), width);
            GUI.Box(new Rect((Screen.width - width) * 0.5f, 10f, width, height), text, labelStyle);
        }

        private void OnDestroy()
        {
            if (builder == null) return;
            foreach (Object o in builder.owned)
            {
                if (o != null) Destroy(o);
            }
        }
    }
}
