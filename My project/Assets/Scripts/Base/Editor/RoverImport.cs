using UnityEditor;

namespace MarsSurvival.Base.EditorTools
{
    /// <summary>Import settings for the rover (Assets/Resources/Rover, from tools/blender/rover.py and rover_textures.py).</summary>
    public sealed class RoverImport : AssetPostprocessor
    {
        private void OnPreprocessModel()
        {
            if (!assetPath.Contains("/Resources/Rover/")) return;
            var importer = (ModelImporter)assetImporter;
            importer.importAnimation = false;
            importer.animationType = ModelImporterAnimationType.None;
            importer.importCameras = importer.importLights = false;
            importer.importBlendShapes = false;
            importer.importNormals = ModelImporterNormals.Import;
            importer.importTangents = ModelImporterTangents.CalculateMikk;
            importer.materialImportMode = ModelImporterMaterialImportMode.ImportStandard;   // only their names are used
        }

        private void OnPreprocessTexture()
        {
            if (!assetPath.Contains("/Resources/Rover/")) return;
            var importer = (TextureImporter)assetImporter;
            importer.sRGBTexture = false;   // directions and amounts; the labels are squared in the shader
            importer.alphaSource = TextureImporterAlphaSource.FromInput;
            importer.wrapMode = assetPath.Contains("decals") ? UnityEngine.TextureWrapMode.Clamp : UnityEngine.TextureWrapMode.Repeat;
            importer.anisoLevel = 8;
            importer.textureCompression = TextureImporterCompression.CompressedHQ;
        }
    }
}
