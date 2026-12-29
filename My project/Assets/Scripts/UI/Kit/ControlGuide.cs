namespace MarsTrainer.UI
{
    /// <summary>The keys, as shown in the pause menu.</summary>
    public static class ControlGuide
    {
        public static readonly string[,] Exploration =
        {
            {"W A S D", "Walk (the mouse looks round)"}, {"Shift / Space", "Run / jump"},
            {"Scroll", "Zoom, from first person to third"}, {"Ctrl", "Shift lock on or off"},
            {"1 - 3", "Choose a tool"}, {"Click / R", "Use the tool / next seed"},
            {"E", "Pick up, use, harvest"}, {"Q / B", "Put back this tool / all tools"},
            {"Tab", "Show everything on the display"}, {"F5 / F9", "Save / load"},
            {"Esc / P", "Menu, back"}
        };
    }
}
