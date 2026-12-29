// Boot prints (MarsFootprints): soil pressed flat by a sole, with tread bars and a raised rim, drawn as relief
// lit by the sun. It covers the pebbles under it and fades with age and distance.
Shader "Mars/Footprints"
{
    Properties
    {
        _Soil ("Pressed soil", Color) = (0.60, 0.37, 0.33, 1)
    }
    SubShader
    {
        Tags { "RenderType" = "Transparent" "Queue" = "Transparent-10" "RenderPipeline" = "UniversalPipeline" }
        Pass
        {
            Tags { "LightMode" = "UniversalForward" }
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
            // uv.xy: metres from the middle of the sole (x across, y toward the toe); uv.z: when it was made; uv.w: strength.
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
                v.uv = a.uv;
                v.normal = a.normal;
                v.across = a.tangent.xyz;
                return v;
            }

            // Distance outside the sole's outline: a forefoot and a heel joined by a narrower waist.
            float Sole(float2 p)
            {
                float t = saturate((p.y + 0.115) / 0.215);
                float width = lerp(0.052, 0.067, t) - 0.012 * sin(t * 3.14159);
                return length(p - float2(0, lerp(-0.115, 0.10, t))) - width;
            }

            // Metres above the untouched ground.
            float Height(float2 p, float detail)
            {
                float d = Sole(p);
                float inside = smoothstep(0.007, -0.007, d);
                float tread = smoothstep(-0.3, 0.3, sin(p.y * 190)) * smoothstep(-0.008, -0.016, d) * detail;
                float rim = exp(-pow((d - 0.016) / 0.011, 2));
                return 0.012 * (-inside * (1 - 0.4 * tread) + rim * 0.5);
            }

            float Grain(float2 p) { p = frac(p * float2(123.34, 456.21)); p += dot(p, p + 45.32); return frac(p.x * p.y); }

            half4 frag(Varyings v) : SV_Target
            {
                float2 p = v.uv.xy;
                float detail = saturate(1.6 - v.depthFog.x / 7);     // the tread is finer than a pixel further off
                const float e = 0.004;
                float h = Height(p, detail);
                float2 slope = float2(Height(p + float2(e, 0), detail) - h, Height(p + float2(0, e), detail) - h) / e;
                float3 up = normalize(v.normal), across = normalize(v.across), toe = cross(across, up);
                float3 normal = normalize(up - across * slope.x - toe * slope.y);

                Light sun = GetMainLight(TransformWorldToShadowCoord(v.world));
                float hollow = lerp(1, 0.68, saturate(-h / 0.012));  // less sky reaches the bottom of the print
                half3 light = SampleSH(normal) * hollow + sun.color * sun.shadowAttenuation * saturate(dot(normal, sun.direction)) * hollow;

                light *= 1 + (Grain(floor(p * 350) + floor(v.uv.z * 10)) - 0.5) * 0.18 * detail;   // sandy, not smooth

                float d = Sole(p);
                float cover = smoothstep(0.036, 0.004, d) * 0.85;
                float age = saturate((_Life - (_Now - v.uv.z)) / (_Life * 0.4));
                return half4(MixFog(MarsGroundVary(_Soil.rgb, v.world, up) * light, v.depthFog.y), cover * age * v.uv.w * saturate(2 - v.depthFog.x / 25));
            }
            ENDHLSL
        }
    }
}
