// Dust haze that lies low: thick over the plain, thin above it, so the base sits in clear air, the far ground
// melts into the sky and the mountains stand out of the haze. At night lamps throw beams
// through it. Drawn over the opaque scene by the renderer's Height Fog feature; MarsSky.cs sets the density (zero outside play).
Shader "MarsWeather/HeightFog"
{
    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" }
        ZTest Always ZWrite Off Cull Off
        Pass
        {
            Name "Height Fog"
            Blend One OneMinusSrcAlpha, Zero One
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.core/Runtime/Utilities/Blit.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/DeclareDepthTexture.hlsl"
            #include "MarsSky.hlsl"
            #include "MarsLamps.hlsl"

            half4 frag(Varyings v) : SV_Target
            {
                float depth = SampleSceneDepth(v.texcoord);
                #if UNITY_REVERSED_Z
                bool sky = depth <= 0;
                #else
                bool sky = depth >= 1;
                depth = lerp(UNITY_NEAR_CLIP_VALUE, 1, depth);
                #endif
                if (_MarsHaze.x <= 0) return 0;
                float3 ray = ComputeWorldSpacePosition(v.texcoord, depth, UNITY_MATRIX_I_VP) - _WorldSpaceCameraPos;
                float distance = length(ray);
                float3 d = ray / distance;
                float3 beams = MarsLampBeams(_WorldSpaceCameraPos, d, distance, v.positionCS.xy);
                if (sky) return half4(beams, 0);   // it is already the right colour

                float haze = MarsHazeAlong(ray);
                return half4(MarsSkyColor(normalize(float3(d.x, max(d.y, 0.0), d.z))) * haze + beams, haze);
            }
            ENDHLSL
        }
    }
}
