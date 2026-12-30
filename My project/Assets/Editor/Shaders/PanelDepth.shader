// Editor only: how near each pixel is, for the opening's panels (OpeningPanelCamera). 1 / distance in metres.
Shader "Hidden/Mars/Panel Depth"
{
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" }
        ZWrite Off ZTest Always Cull Off Blend Off
        Pass
        {
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment F
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/DeclareDepthTexture.hlsl"
            #include "Packages/com.unity.render-pipelines.core/Runtime/Utilities/Blit.hlsl"
            float4 F(Varyings i) : SV_Target { return 1 / max(0.01, LinearEyeDepth(SampleSceneDepth(i.texcoord), _ZBufferParams)); }
            ENDHLSL
        }
    }
}
