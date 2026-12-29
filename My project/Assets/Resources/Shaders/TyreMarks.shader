// The rover's tyre marks (MarsRoverTracks): soil pressed down by a wheel, with the tread's bars across it and a low rim
// pushed up along both sides. The shape is worked out as a height and lit from its slope, in the colour of the ground
// it lies on. The boot prints are made the same way.
Shader "Mars/TyreMarks"
{
    Properties { _Soil("Pressed soil", Color) = (0.60, 0.37, 0.33, 1) _Now("Now", Float) = 0 _Life("Life", Float) = 150 }
    SubShader
    {
        Tags { "RenderType" = "Transparent" "Queue" = "Transparent-10" "RenderPipeline" = "UniversalPipeline" }
        Pass
        {
            Blend SrcAlpha OneMinusSrcAlpha
            ZWrite Off
            Cull Off
            Offset -2, -2
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_fog
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE
            #pragma multi_compile_fragment _ _SHADOWS_SOFT
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
            #include "MarsGround.hlsl"
            CBUFFER_START(UnityPerMaterial)
            half4 _Soil;
            float _Now, _Life;
            CBUFFER_END
            // uv: metres across from the middle of the tyre, metres rolled, when it was laid, strength.
            struct Attributes { float4 position : POSITION; float3 normal : NORMAL; float4 tangent : TANGENT; float4 uv : TEXCOORD0; };
            struct Varyings
            {
                float4 position : SV_POSITION; float4 uv : TEXCOORD0; float3 world : TEXCOORD1;
                float3 normal : TEXCOORD2; float3 across : TEXCOORD3; float2 depthFog : TEXCOORD4;
            };
            Varyings vert(Attributes a)
            {
                Varyings v;
                v.world = TransformObjectToWorld(a.position.xyz);
                v.position = TransformWorldToHClip(v.world);
                v.depthFog = float2(v.position.w, ComputeFogFactor(v.position.z));
                v.uv = a.uv; v.normal = a.normal; v.across = a.tangent.xyz;
                return v;
            }

            #define HALF 0.20
            // Metres above the untouched ground.
            float Height(float2 p, float detail)
            {
                float d = abs(p.x) - HALF + (MarsGroundNoise(p * 9) - 0.5) * 0.02;      // the edge crumbles
                float inside = smoothstep(0.012, -0.012, d);
                float bar = abs(frac(p.y / 0.11 + abs(p.x) * 2.6) - 0.5) * 2;            // chevron bars
                float lug = smoothstep(0.45, 0.62, bar) * smoothstep(0.0, -0.03, d) * smoothstep(0.012, 0.024, abs(p.x));
                float rim = exp(-pow((d - 0.028) / 0.022, 2)) * (0.6 + 0.8 * MarsGroundNoise(p * 6 + 9));
                return 0.020 * (-inside * (1 - 0.62 * lug * detail) + rim * 0.55);
            }

            half4 frag(Varyings v) : SV_Target
            {
                float2 p = v.uv.xy;
                float detail = saturate(1.7 - v.depthFog.x / 16);
                const float e = 0.006;
                float h = Height(p, detail);
                float2 slope = float2(Height(p + float2(e, 0), detail) - h, Height(p + float2(0, e), detail) - h) / e;
                float3 up = normalize(v.normal), across = normalize(v.across), along = cross(across, up);
                float3 normal = normalize(up - (across * slope.x + along * slope.y) * 1.2);

                Light sun = GetMainLight(TransformWorldToShadowCoord(v.world));
                float hollow = lerp(1, 0.62, saturate(-h / 0.020));
                half3 light = SampleSH(normal) * hollow + sun.color * sun.shadowAttenuation * saturate(dot(normal, sun.direction)) * hollow;
                light *= 1 + (MarsGroundHash(floor(p * 220)) - 0.5) * 0.16 * detail;

                float d = abs(p.x) - HALF;
                float cover = smoothstep(0.075, 0.015, d) * lerp(0.62, 0.88, smoothstep(0.02, -0.02, d));
                float age = saturate((_Life - (_Now - v.uv.z)) / (_Life * 0.5));
                float far = saturate(2 - v.depthFog.x / 110);
                return half4(MixFog(MarsGroundVary(_Soil.rgb, v.world, up) * light, v.depthFog.y), cover * age * v.uv.w * far);
            }
            ENDHLSL
        }
    }
}
