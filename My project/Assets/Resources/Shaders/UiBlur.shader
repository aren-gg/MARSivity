// The blurred view behind the menus: dual Kawase blur (Bjorge, ARM, 2015). Each step works at half the size of the last.
Shader "Hidden/Mars/UI Blur"
{
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" }
        ZWrite Off ZTest Always Cull Off Blend Off
        HLSLINCLUDE
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
        #include "Packages/com.unity.render-pipelines.core/Runtime/Utilities/Blit.hlsl"
        float4 _BlitTexture_TexelSize;
        float3 T(float2 uv) { return SAMPLE_TEXTURE2D_X(_BlitTexture, sampler_LinearClamp, uv).rgb; }
        ENDHLSL
        Pass
        {
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment F
            half4 F(Varyings i) : SV_Target
            {
                float2 u = i.texcoord, o = _BlitTexture_TexelSize.xy;
                float3 c = min(T(u), 4) * 4 + min(T(u - o), 4) + min(T(u + o), 4) + min(T(u + float2(o.x, -o.y)), 4) + min(T(u - float2(o.x, -o.y)), 4);
                return half4(c / 8, 1);
            }
            ENDHLSL
        }
        Pass
        {
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment F
            half4 F(Varyings i) : SV_Target
            {
                float2 u = i.texcoord, o = _BlitTexture_TexelSize.xy * 0.5;
                float3 c = T(u + float2(-o.x * 2, 0)) + T(u + float2(o.x * 2, 0)) + T(u + float2(0, o.y * 2)) + T(u + float2(0, -o.y * 2))
                    + 2 * (T(u + o) + T(u - o) + T(u + float2(o.x, -o.y)) + T(u + float2(-o.x, o.y)));
                return half4(c / 12, 1);
            }
            ENDHLSL
        }
    }
}
