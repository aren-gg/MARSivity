using System;
using MarsSurvival.World;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace MarsSurvival.Integration
{
    /// <summary>
    /// Adds everything the game builds in code to a scene with a <see cref="MarsTerrain"/>, once each time such a scene
    /// loads: when Mars.unity is opened directly, when the opening (MarsOpening) loads it behind its panels, and when
    /// "Try again" loads it anew. (Unity's own RuntimeInitializeOnLoadMethod runs for the first scene only.)
    /// </summary>
    public static class MarsWorldStart
    {
        /// <summary>
        /// In this order: the outpost first, as it chooses where the game starts and turns the scene's camera to it; the
        /// home screen before the astronaut, who waits while it is open.
        /// </summary>
        public static readonly Action[] Steps =
        {
            Base.MarsOutpost.AddToTerrainScene,
            MarsEnvironmentBootstrap.Install,
            UI.MarsHomeScreen.AddToTerrainScene,
            Gameplay.MarsMissionController.Bootstrap,
            Vehicles.MarsRover.AddToTerrainScene,
            Tools.MarsExpedition.Install,
            Tools.MarsSoundscape.Install,
            Interaction.MarsCameraFeel.Install,
            UI.MarsUiBlur.Begin,
            Interaction.MarsAstronautPlayer.AddToTerrainScene,
        };

        /// <summary>Set by whoever loads the scene and will take the <see cref="Steps"/> one at a time instead.</summary>
        public static bool Paced;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ResetStatics() { Paced = false; SceneManager.sceneLoaded -= Loaded; }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        private static void Begin()
        {
            All();
            SceneManager.sceneLoaded += Loaded;
        }

        private static void Loaded(Scene scene, LoadSceneMode mode) { if (!Paced) All(); }

        private static void All()
        {
            if (UnityEngine.Object.FindObjectOfType<MarsTerrain>() == null) return;
            foreach (Action step in Steps) step();
        }
    }
}
