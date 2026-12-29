// The thin air round the globe of light (HubHologram): a halo worked out from how close each line of sight passes to
// the globe. Drawn on the far side of a slightly larger ball, so that it is still there when you lean in close.
Shader "Mars/HologramAir"
{
    SubShader
    {
        Tags { "RenderType" = "Transparent" "Queue" = "Transparent" "RenderPipeline" = "UniversalPipeline" }
        Pass
        {
            Tags { "LightMode" = "UniversalForward" }
            Blend One One
            ZWrite Off
            Cull Front
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            CBUFFER_START(UnityPerMaterial)
            float _Radius, _Power, _Front;
            CBUFFER_END
            struct Varyings { float4 position : SV_POSITION; float3 world : TEXCOORD0; };
            Varyings vert(float4 position : POSITION)
            {
                Varyings v;
                v.world = TransformObjectToWorld(position.xyz);
                v.position = TransformWorldToHClip(v.world);
                return v;
            }
            half4 frag(Varyings v) : SV_Target
            {
                float3 middle = TransformObjectToWorld(float3(0, 0, 0)), way = normalize(v.world - _WorldSpaceCameraPos);
                float3 to = middle - _WorldSpaceCameraPos;
                float3 nearest = way * dot(to, way) - to;             // from the middle to where the eye's line passes closest
                float above = length(nearest) - _Radius;
                float edge = _Radius * 0.24;                          // the ball's own rim: the halo is gone by here
                float air = exp(-max(above, 0) / 0.055) * saturate(1 - above / edge) * smoothstep(-0.12, 0.0, above);
                float drawn = saturate((_Front - nearest.y) * 6);     // follows the globe while it is being built
                float outside = smoothstep(1.05, 2.3, length(to) / _Radius);     // not when you lean in: it would drown the room
                return half4(float3(0.02, 0.28, 0.42) * (air * drawn * outside * _Power), 0);
            }
            ENDHLSL
        }
    }
}
