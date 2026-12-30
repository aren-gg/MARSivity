using UnityEditor;

/// <summary>
/// How the opening's pictures are stored (Assets/Resources/Opening, made by tools/art/make_opening_panels.py): their
/// alpha is distance or cover, not see-through colour, and they are shown at about their own size.
/// </summary>
public sealed class OpeningPictures : AssetPostprocessor
{
    private void OnPreprocessTexture()
    {
        if (!assetPath.StartsWith("Assets/Resources/Opening/")) return;
        bool depth = assetPath.EndsWith("_near_depth.png");
        var t = (TextureImporter)assetImporter;
        t.mipmapEnabled = false; t.isReadable = false; t.npotScale = TextureImporterNPOTScale.None;
        t.wrapMode = UnityEngine.TextureWrapMode.Clamp; t.filterMode = UnityEngine.FilterMode.Bilinear;
        t.sRGBTexture = !depth; t.alphaIsTransparency = false;
        t.alphaSource = depth ? TextureImporterAlphaSource.None : TextureImporterAlphaSource.FromInput;
        t.SetPlatformTextureSettings(new TextureImporterPlatformSettings
        {
            name = "Standalone", overridden = true, maxTextureSize = 2048,
            format = depth ? TextureImporterFormat.BC4 : TextureImporterFormat.BC7, compressionQuality = 100
        });
    }
}
