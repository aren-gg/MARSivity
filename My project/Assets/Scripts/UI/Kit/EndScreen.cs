using MarsTrainer.Sim;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

namespace MarsTrainer.UI
{
    public sealed class EndScreen : MonoBehaviour
    {
        [SerializeField] private TMP_Text report;
        [SerializeField] private Button restart;
        public void Show(string reason, double sols)
        {
            gameObject.SetActive(true);
            report.text = reason + "\nYou lasted " + (sols < 1 ? "less than a day. " : sols.ToString("0.0") + " days. ") + Tip(reason);
            restart.Select();
        }
        private static string Tip(string reason)
        {
            return reason.Contains("oxygen") ? "Tip: go back inside when your air is low." : reason.Contains("water") ? "Tip: drink at the water pump." : "Tip: eat the plants you grow.";
        }
        private static void Restart()
        {
            UnityEngine.SceneManagement.SceneManager.LoadScene(UnityEngine.SceneManagement.SceneManager.GetActiveScene().path);
        }
        public static EndScreen Create(Transform parent)
        {
            var panel = StatBar.Frame(parent, "End screen", 0, 0, 1, 1, GameConstants.UiSurface);
            var glass = panel.GetComponent<FacetedImage>(); glass.raycastTarget = true; glass.KeepAlpha = true; glass.Style = FacetedImage.Look.Glass; glass.color = UiTheme.WithAlpha(UiTheme.Panel, 0.94f);
            panel.gameObject.AddComponent<UiGlass>();
            var content = StatBar.Frame(panel, "End content", 0.25f, 0.3f, 0.75f, 0.7f); StatBar.Stack(content);
            UiEase.On(content);
            var view = panel.gameObject.AddComponent<EndScreen>();
            StatBar.Text(content, "Game over", GameConstants.UiTitle, GameConstants.UiCard);
            view.report = StatBar.Text(content, "", height: GameConstants.UiCard);
            view.restart = StatBar.Button(content, "Try again", Restart);
            panel.gameObject.SetActive(false); return view;
        }
    }
}
