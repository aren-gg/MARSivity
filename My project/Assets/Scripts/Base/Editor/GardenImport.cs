using UnityEditor;

namespace MarsSurvival.Base.EditorTools
{
    /// <summary>The garden art (tools/blender/garden_assets.py): icons import as UI sprites, models keep the normals they were given.</summary>
    public sealed class GardenImport : AssetPostprocessor
    {
        private void OnPreprocessModel()
        {
            if (!assetPath.Contains("/Resources/Garden/")) return;
            var importer = (ModelImporter)assetImporter;
            importer.importNormals = ModelImporterNormals.Import;
            importer.importTangents = ModelImporterTangents.None;
            importer.importAnimation = importer.importCameras = importer.importLights = false;
        }

        private void OnPreprocessTexture()
        {
            if (!assetPath.Contains("/Resources/Garden/Icons/")) return;
            var importer = (TextureImporter)assetImporter;
            importer.textureType = TextureImporterType.Sprite;
            importer.spriteImportMode = SpriteImportMode.Single;
            importer.alphaIsTransparency = true;
            importer.mipmapEnabled = false;
        }
    }
}
