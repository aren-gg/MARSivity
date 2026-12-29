// Kicked-up dust and grit (MarsGroundDust): a procedural puff lit by the sun, the ambient light and lamps, fogged,
// and faded out where it meets the ground or gets too close to the camera.
Shader "Mars/GroundDust"
{
    Properties
    {
        _Grit ("Grit (0 soft puff, 1 solid grain)", Float) = 0
    }
    SubShader
    {
        Tags { "RenderType" = "Transparent" "Queue" = "Transparent" "RenderPipeline" = "UniversalPipeline" }
        Pass
        {
            Tags { "LightMode" = "UniversalForward" }
            Blend SrcAlpha OneMinusSrcAlpha
            ZWrite Off
            Cull Off
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_fog
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/DeclareDepthTexture.hlsl"
            #include "Assets/MarsWeather/Shaders/MarsSky.hlsl"
            #include "Assets/MarsWeather/Shaders/MarsLamps.hlsl"
            CBUFFER_START(UnityPerMaterial)
            float _Grit;
            CBUFFER_END
            // uv.z is the particle's stable random. Its centre is where the light is sampled, so a puff is lit evenly;
            // Unity packs it on from uv.w, x first.
            struct Attributes { float4 position : POSITION; half4 color : COLOR; float4 uv : TEXCOORD0; float2 centreYZ : TEXCOORD1; };
            struct Varyings { float4 position : SV_POSITION; half4 color : COLOR; float3 uv : TEXCOORD0; float eyeDepth : TEXCOORD1; float fog : TEXCOORD2; };

            float Hash(float2 p) { p = frac(p * float2(123.34, 456.21)); p += dot(p, p + 45.32); return frac(p.x * p.y); }
            float Noise(float2 p)
            {
                float2 i = floor(p), f = frac(p); f = f * f * (3 - 2 * f);
                return lerp(lerp(Hash(i), Hash(i + float2(1, 0)), f.x), lerp(Hash(i + float2(0, 1)), Hash(i + 1), f.x), f.y);
            }

            Varyings vert(Attributes a)
            {
                Varyings v;
                float3 world = TransformObjectToWorld(a.position.xyz);
                v.position = TransformWorldToHClip(world);
                v.eyeDepth = v.position.w;
                v.fog = ComputeFogFactor(v.position.z);
                v.uv = a.uv.xyz;
                float3 centre = float3(a.uv.w, a.centreYZ);
                Light sun = GetMainLight(TransformWorldToShadowCoord(centre));
                half3 light = SampleSH(half3(0, 1, 0)) + sun.color * sun.shadowAttenuation * lerp(0.35, 0.8, saturate(sun.direction.y * 2));
                // Dust scatters light forward: it glows when the sun is behind it.
                float toSun = saturate(dot(normalize(centre - _WorldSpaceCameraPos), sun.direction));
                light += sun.color * sun.shadowAttenuation * 0.5 * toSun * toSun * toSun;
                light += MarsLampLight(centre);
                v.color = half4(a.color.rgb * light, a.color.a);
                return v;
            }

            half4 frag(Varyings v) : SV_Target
            {
                float2 p = v.uv.xy * 2 - 1;
                float edge = saturate(1 - dot(p, p));
                float2 n = v.uv.xy * 2.6 + v.uv.z * 57;
                float cloud = Noise(n) * 0.65 + Noise(n * 2.3 + 11) * 0.35;
                float puff = edge * smoothstep(0.15, 0.85, cloud * 0.75 + edge * 0.45);
                float alpha = lerp(puff, step(0.35, edge), _Grit);

                float scene = LinearEyeDepth(SampleSceneDepth(GetNormalizedScreenSpaceUV(v.position)), _ZBufferParams);
                float soft = saturate((scene - v.eyeDepth) * 3.5);
                alpha *= lerp(soft, 1, _Grit) * saturate((v.eyeDepth - 0.4) * 1.2);
                return half4(MixFog(v.color.rgb, v.fog), alpha * v.color.a);
            }
            ENDHLSL
        }
    }
}
