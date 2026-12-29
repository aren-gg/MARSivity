using UnityEditor;

namespace MarsSurvival.Base.EditorTools
{
    /// <summary>
    /// Import settings for the astronaut's arms and the suit's textures
    /// (Assets/Resources/Astronaut, from tools/blender/astronaut_suit.py and suit_textures.py).
    /// </summary>
    public sealed class AstronautImport : AssetPostprocessor
    {
        /// <summary>Bumped when these settings change, so Unity re-imports the astronaut files.</summary>
        public override uint GetVersion() { return 10; }

        private void OnPreprocessModel()
        {
            if (!assetPath.Contains("/Resources/Astronaut/")) return;
            var importer = (ModelImporter)assetImporter;
            importer.animationType = ModelImporterAnimationType.Human;
            importer.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
            importer.importAnimation = false;
            importer.useFileScale = true;
            importer.importCameras = false;
            importer.importLights = false;
            importer.materialImportMode = ModelImporterMaterialImportMode.ImportStandard;
        }

        /// <summary>The suit's maps hold directions and amounts, not colours.</summary>
        private void OnPreprocessTexture()
        {
            if (!assetPath.Contains("/Resources/Astronaut/")) return;
            var importer = (TextureImporter)assetImporter;
            importer.sRGBTexture = false;
            importer.alphaSource = TextureImporterAlphaSource.FromInput;
            importer.wrapMode = UnityEngine.TextureWrapMode.Repeat;
            importer.anisoLevel = 6;
            importer.textureCompression = TextureImporterCompression.CompressedHQ;
        }
    }
}
