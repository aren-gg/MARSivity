// A soft shaft of light hanging in a room (OutpostAtmosphere): a box or cone that glows where the eye looks
// through its middle and fades toward its edges and its far end. uv.y runs from 1 at the lamp to 0.
Shader "Mars/LightShaft"
{
    Properties { [HDR] _Color ("Color", Color) = (1, 1, 1, 1) }
    SubShader
    {
        Tags { "RenderType" = "Transparent" "Queue" = "Transparent+5" "RenderPipeline" = "UniversalPipeline" }
        Pass
        {
            Tags { "LightMode" = "UniversalForward" }
            Blend One One
            ZWrite Off
            Cull Off
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/DeclareDepthTexture.hlsl"
            #include "Assets/MarsWeather/Shaders/MarsSky.hlsl"
            #include "Assets/MarsWeather/Shaders/MarsLamps.hlsl"
            CBUFFER_START(UnityPerMaterial)
            float4 _Color;
            CBUFFER_END
            struct Attributes { float4 position : POSITION; float3 normal : NORMAL; float2 uv : TEXCOORD0; };
            struct Varyings { float4 position : SV_POSITION; float3 world : TEXCOORD0; float3 normal : TEXCOORD1; float2 uv : TEXCOORD2; float eyeDepth : TEXCOORD3; };
            Varyings vert(Attributes a)
            {
                Varyings v;
                v.world = TransformObjectToWorld(a.position.xyz);
                v.normal = TransformObjectToWorldNormal(a.normal);
                v.position = TransformWorldToHClip(v.world);
                v.uv = a.uv;
                v.eyeDepth = v.position.w;
                return v;
            }
            half4 frag(Varyings v) : SV_Target
            {
                float3 view = normalize(_WorldSpaceCameraPos - v.world);
                float edge = abs(dot(normalize(v.normal), view));
                float motes = 0.75 + 0.5 * MarsLampNoise(v.world * 2.3 + float3(_Time.y * 0.08, _Time.y * -0.05, 0));
                float scene = LinearEyeDepth(SampleSceneDepth(GetNormalizedScreenSpaceUV(v.position)), _ZBufferParams);
                float soft = saturate((scene - v.eyeDepth) * 2) * saturate((v.eyeDepth - 0.4) * 0.8);
                return half4(_Color.rgb * edge * edge * v.uv.y * v.uv.y * motes * soft, 0);
            }
            ENDHLSL
        }
    }
}
