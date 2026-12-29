using MarsSurvival.Interaction;
using UnityEngine;

namespace MarsSurvival.Vehicles
{
    /// <summary>
    /// The rover from the driver's seat: the eyes ride on the sprung hull, the mouse looks round the cabin and both
    /// gloves hold the steering wheel and turn with it. The cabin is <see cref="RoverCockpit"/>. It has the last word over the chase camera in <see cref="MarsRover"/>.
    /// </summary>
    [DefaultExecutionOrder(50)]     // after the rover has placed its camera and the wheel has turned, before the arms are posed
    public sealed class RoverDriverView : MonoBehaviour
    {
        private MarsAstronautPlayer player;
        private MarsRover rover;
        private RoverCockpit cockpit;
        private Transform hull;
        private float yaw, pitch;
        private bool aboard;

        private void LateUpdate()
        {
            if (player == null) player = GetComponent<MarsAstronautPlayer>();
            if (rover == null) rover = FindObjectOfType<MarsRover>();
            if (player == null || rover == null || !rover.IsDriven || player.ViewCamera == null) { if (aboard && cockpit != null) cockpit.Show(false); aboard = false; return; }
            if (hull == null) { hull = Find(rover.transform, "Hull"); if (hull == null) return; cockpit = RoverCockpit.Build(rover, hull); }
            if (!aboard)
            {
                aboard = true; yaw = 0f; pitch = 10f;
                if (cockpit != null) cockpit.Show(true);
                // You are the driver: the figure in the seat is for when the rover is seen from outside.
                Transform figure = Find(hull, "Driver");
                if (figure != null) foreach (Renderer r in figure.GetComponentsInChildren<Renderer>(true)) r.forceRenderingOff = true;
            }
            Vector2 look = Time.deltaTime > 0f ? player.LookDelta : Vector2.zero;
            yaw = Mathf.Clamp(yaw + look.x, -140f, 140f);
            pitch = Mathf.Clamp(pitch - look.y, -60f, 60f);

            Transform cam = player.ViewCamera.transform;
            cam.SetPositionAndRotation(hull.TransformPoint(RoverCockpit.Eyes), hull.rotation * Quaternion.Euler(pitch, yaw, 0f));
            FirstPersonArms arms = player.Arms;
            if (arms == null || cockpit == null) return;
            player.EyeTransform.SetPositionAndRotation(cam.position, cam.rotation);
            arms.Show(true);
            arms.Step(look, Vector3.zero, 0f, 0f, 0f, 0f, 1f, Time.deltaTime);
            for (int s = -1; s <= 1; s += 2)
                arms.Hold(s > 0, cockpit.Wheel.TransformPoint(RoverCockpit.Grip(s)), cockpit.Wheel.TransformDirection(RoverCockpit.Thumb(s)), 0.95f);
        }

        private static Transform Find(Transform under, string name)
        {
            foreach (Transform t in under.GetComponentsInChildren<Transform>(true)) if (t.name == name) return t;
            return null;
        }
    }
}
