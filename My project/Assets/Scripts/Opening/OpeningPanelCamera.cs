#if UNITY_EDITOR
using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using MarsSurvival.Base;
using MarsSurvival.Gameplay;
using MarsSurvival.Interaction;
using MarsSurvival.Simulation;
using MarsSurvival.TimeAndWeather;
using MarsSurvival.Vehicles;
using MarsSurvival.World;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace MarsSurvival.Opening
{
    /// <summary>
    /// Editor only. Takes the opening's pictures in the real game, so they can be made again whenever the base changes:
    /// enter play mode in Mars.unity with --panels=&lt;folder&gt;, then run tools/art/make_opening_panels.py on that folder.
    ///
    /// Each shot (Assets/Editor/opening-shots.txt) is drawn three times at twice its size: all of it, how near every
    /// pixel is, and again with everything nearer than the split left out, which is what the foreground uncovers as
    /// the panel moves.
    /// </summary>
    [DefaultExecutionOrder(31000)]   // after everything that lights and places the scene
    public sealed class OpeningPanelCamera : MonoBehaviour
    {
        private sealed class Shot { public string name; public Vector3 from, at; public float fov, hour, split; public int width, height; public string with; public bool onGround; }

        private string folder;
        private bool preview;
        private Shot shot;
        private MarsAstronautPlayer player;
        private MarsMissionController mission;
        private DepthPass depth;

        private static string Arg(string prefix)
        {
            foreach (string a in Environment.GetCommandLineArgs()) if (a.StartsWith(prefix)) return a.Substring(prefix.Length);
            return null;
        }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        private static void Begin() { if (Arg("--panels=") != null) new GameObject("Opening panel camera").AddComponent<OpeningPanelCamera>(); }

        private IEnumerator Start()
        {
            DontDestroyOnLoad(gameObject);
            folder = Arg("--panels="); preview = Arg("--panels-preview") != null;
            Directory.CreateDirectory(folder);
            UI.MarsHomeScreen home = null;
            while (home == null) { home = FindObjectOfType<UI.MarsHomeScreen>(); yield return null; }
            yield return null; yield return null;
            home.StartMission();
            while (MarsMissionController.Instance == null || !MarsMissionController.Instance.IsRunning) yield return null;
            mission = MarsMissionController.Instance;
            player = FindObjectOfType<MarsAstronautPlayer>();
            mission.ClockScale = 0.01;
            bool effects = MarsTrainer.UI.CameraPrefs.Effects;
            MarsTrainer.UI.CameraPrefs.Effects = false;       // no helmet glass
            Shader depthShader = UnityEditor.AssetDatabase.LoadAssetAtPath<Shader>("Assets/Editor/Shaders/PanelDepth.shader");
            depth = new DepthPass(CoreUtils.CreateEngineMaterial(depthShader));
            Dress();
            string only = Arg("--panels-only=");
            foreach (Shot s in Read(Arg("--panels-list=") ?? "Assets/Editor/opening-shots.txt"))
            {
                if (only != null && !("," + only + ",").Contains("," + s.name + ",")) continue;
                double turn = s.hour - mission.Environment.localHour;
                mission.Simulation.State.startUnix += turn * MissionSettings.HourSeconds;
                mission.ClockScale = 60;                               // the sky is read again as the clock ticks
                for (int i = 0; i < 400 && Mathf.Abs(Mathf.DeltaAngle(((float)mission.Environment.localHour - s.hour) * 15f, 0f)) > 1f; i++) yield return null;
                mission.ClockScale = 0.01;
                if (s.onGround) s.from.y += Ground(s.from);
                player.RestoreMissionPose(MarsWorldTasks.World(s.from) - Vector3.up * 1.68f, 0f);
                Props(s.with);
                shot = s;
                if (s.with.Contains("rover:"))
                {
                    var car = FindObjectOfType<MarsRover>();
                    for (int i = 0; i < 60; i++) yield return null;
                    string wheels = "";
                    foreach (Transform t in car.GetComponentsInChildren<Transform>()) if (t.name.ToLowerInvariant().Contains("wheel")) wheels += " " + t.name + " " + (t.position.y - car.terrain.GetGroundY(t.position)).ToString("F2");
                    Debug.Log("Panel " + s.name + ": rover " + (car.transform.position.y - car.terrain.GetGroundY(car.transform.position)).ToString("F2") + " above the ground;" + wheels);
                }
                for (int i = 0; i < 100; i++) yield return null;       // the eye, the ground and the reflections catch up
                if (s.with.Contains("wait")) yield return new WaitForSeconds(7f);      // the globe in the hub draws itself in
                taking = true;
                while (taking) yield return null;
                shot = null;
            }
            MarsTrainer.UI.CameraPrefs.Effects = effects;
            File.WriteAllText(Path.Combine(folder, "done.txt"), "done");
            UnityEditor.EditorApplication.Exit(0);
        }

        private bool taking;

        private void Dress()
        {
            MissionState s = mission.Simulation.State;
            s.unlockedPlots = MissionSettings.MaxPlots;
            string[] kinds = { "lettuce", "tomato", "watermelon" };
            var random = new System.Random(4);
            for (int i = 0; i < MissionSettings.MaxPlots; i++)
            {
                s.plots[i].seed = kinds[(i / 2 + i / 12) % 3];
                s.plots[i].growth = i % 5 == 3 ? 0.7 : 1; s.plots[i].wetUntil = 0;
            }
        }

        private void Props(string with)
        {
            var rover = FindObjectOfType<MarsRover>();
            var outpost = FindObjectOfType<MarsOutpost>();
            Vector3 Down(Vector3 p) { p.y = rover.terrain.GetGroundY(p) + 0.02f; return p; }
            foreach (string part in with.Split('+'))
                if (part.StartsWith("rover:"))
                {
                    string[] n = part.Substring(6).Split('/');
                    Vector3 at = new Vector3(F(n[0]), 0f, F(n[1])); float yaw = F(n[2]);
                    // Roll it into place, so its wheels leave their marks.
                    for (int k = 40; k >= 0; k--)
                    {
                        Vector3 back = Quaternion.Euler(0f, yaw, 0f) * Vector3.back * (k * 0.45f);
                        rover.RestoreMissionPose(Down(outpost.transform.TransformPoint(at + back)), outpost.transform.eulerAngles.y + yaw, 0);
                        rover.GetComponent<MarsRoverTracks>().SendMessage("LateUpdate", SendMessageOptions.DontRequireReceiver);
                    }
                }
        }

        /// <summary>How high the ground is at a place, in outpost metres.</summary>
        private static float Ground(Vector3 at)
        {
            Vector3 p = MarsWorldTasks.World(at);
            p.y = FindObjectOfType<MarsTerrain>().GetGroundY(p);
            return FindObjectOfType<MarsOutpost>().transform.InverseTransformPoint(p).y;
        }

        private static float F(string s) { return float.Parse(s, CultureInfo.InvariantCulture); }

        private static List<Shot> Read(string path)
        {
            var all = new List<Shot>();
            foreach (string line in File.ReadAllLines(path))
            {
                if (line.Trim().Length == 0 || line[0] == '#') continue;
                string[] w = line.Split(new[] { ' ', '\t' }, StringSplitOptions.RemoveEmptyEntries);
                all.Add(new Shot { name = w[0], from = new Vector3(F(w[1]), F(w[2].TrimStart('g')), F(w[3])), onGround = w[2][0] == 'g', at = new Vector3(F(w[4]), F(w[5]), F(w[6])),
                    fov = F(w[7]), hour = F(w[8]), split = F(w[9]), width = (int)F(w[10]), height = (int)F(w[11]), with = w.Length > 12 ? w[12] : "" });
            }
            return all;
        }

        private void LateUpdate()
        {
            if (shot == null) return;
            Camera cam = player.ViewCamera;
            cam.transform.SetPositionAndRotation(MarsWorldTasks.World(shot.from), Quaternion.LookRotation(MarsWorldTasks.World(shot.at) - MarsWorldTasks.World(shot.from), Vector3.up));
            cam.fieldOfView = shot.fov;
            foreach (Renderer r in player.Arms.GetComponentsInChildren<Renderer>()) r.enabled = false;
            foreach (TMPro.TextMeshPro t in FindObjectsOfType<TMPro.TextMeshPro>()) if (t.name == "Timer" || t.name == "Label") t.GetComponent<Renderer>().enabled = false;
            if (!taking) return;
            int w = preview ? shot.width / 2 : shot.width * 2, h = preview ? shot.height / 2 : shot.height * 2;
            float near = cam.nearClipPlane;
            var rt = new RenderTexture(w, h, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
            var deep = new RenderTexture(w, h, 0, RenderTextureFormat.RFloat, RenderTextureReadWrite.Linear);
            Take(cam, rt, deep, shot.name + "_all", !preview);
            if (!preview)
            {
                cam.nearClipPlane = shot.split;
                Take(cam, rt, deep, shot.name + "_far", true);
                cam.nearClipPlane = near;
                File.WriteAllText(Path.Combine(folder, shot.name + ".txt"), shot.fov + " " + shot.split + " " + shot.width + " " + shot.height);
            }
            rt.Release(); deep.Release(); Destroy(rt); Destroy(deep);
            taking = false;
        }

        private void Take(Camera cam, RenderTexture rt, RenderTexture deep, string name, bool withDepth)
        {
            var old = cam.targetTexture;
            depth.target = deep;
            Action<ScriptableRenderContext, Camera> add = (context, c) => { if (c == cam) c.GetUniversalAdditionalCameraData().scriptableRenderer.EnqueuePass(depth); };
            if (withDepth) RenderPipelineManager.beginCameraRendering += add;
            cam.targetTexture = rt; cam.Render(); cam.targetTexture = old;
            RenderPipelineManager.beginCameraRendering -= add;
            Save(rt, TextureFormat.RGB24, name + ".png", t => t.EncodeToPNG());
            if (withDepth) Save(deep, TextureFormat.RFloat, name + "_near.exr", t => t.EncodeToEXR(Texture2D.EXRFlags.OutputAsFloat));
        }

        private void Save(RenderTexture from, TextureFormat format, string name, Func<Texture2D, byte[]> encode)
        {
            var t = new Texture2D(from.width, from.height, format, false, format == TextureFormat.RFloat);
            RenderTexture.active = from; t.ReadPixels(new Rect(0, 0, from.width, from.height), 0, 0); t.Apply(); RenderTexture.active = null;
            if (format == TextureFormat.RFloat) File.WriteAllBytes(Path.Combine(folder, Path.ChangeExtension(name, ".raw")), t.GetRawTextureData());
            else File.WriteAllBytes(Path.Combine(folder, name), encode(t));
            Destroy(t);
        }

        private sealed class DepthPass : ScriptableRenderPass
        {
            public RenderTexture target;
            private readonly Material material;
            public DepthPass(Material m) { material = m; renderPassEvent = RenderPassEvent.AfterRenderingTransparents; ConfigureInput(ScriptableRenderPassInput.Depth); }
            public override void Execute(ScriptableRenderContext context, ref RenderingData data)
            {
                CommandBuffer cmd = CommandBufferPool.Get("Panel depth");
                cmd.SetRenderTarget(target);
                Blitter.BlitTexture(cmd, new Vector4(1f, 1f, 0f, 0f), material, 0);
                context.ExecuteCommandBuffer(cmd);
                CommandBufferPool.Release(cmd);
            }
        }
    }
}
#endif
