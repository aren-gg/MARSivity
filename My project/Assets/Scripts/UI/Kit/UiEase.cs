using UnityEngine;

namespace MarsTrainer.UI
{
    /// <summary>
    /// Eases a panel in each time it is shown: it fades in while growing the last few percent to full size.
    /// Runs on real time, so it also works while the game is paused.
    /// </summary>
    public sealed class UiEase : MonoBehaviour
    {
        private const float Seconds = 0.18f;
        private CanvasGroup group;
        private Vector3 rest;
        private float shown;

        public static void On(Component panel) { panel.gameObject.AddComponent<UiEase>(); }

        /// <summary>Moves a shown number towards the real one: quickly at first, always landing on it.</summary>
        public static float Count(float shown, float real)
        {
            float next = Mathf.Lerp(shown, real, 1f - Mathf.Exp(-9f * Time.unscaledDeltaTime));
            return Mathf.Abs(next - real) < 0.5f ? real : next;
        }

        private void Awake()
        {
            group = GetComponent<CanvasGroup>();
            if (group == null) group = gameObject.AddComponent<CanvasGroup>();
            rest = transform.localScale;
        }

        private void OnEnable() { shown = 0f; Show(); }
        private void OnDisable() { shown = 1f; Show(); }

        private void Update()
        {
            if (shown >= 1f) return;
            shown = Mathf.Min(1f, shown + Mathf.Min(Time.unscaledDeltaTime, 0.05f) / Seconds);
            Show();
        }

        private void Show()
        {
            float left = (1f - shown) * (1f - shown) * (1f - shown);
            group.alpha = 1f - left;
            transform.localScale = rest * (1f - 0.04f * left);
        }
    }
}
