using UnityEngine;

namespace MarsTrainer.UI
{
    /// <summary>Put this on a panel that shows the blurred view behind it. The blur is only made while one is on screen.</summary>
    public sealed class UiGlass : MonoBehaviour
    {
        private static int showing;
        public static bool Wanted { get { return showing > 0; } }
        private void OnEnable() { showing++; }
        private void OnDisable() { showing--; }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void Reset() { showing = 0; }
    }
}
