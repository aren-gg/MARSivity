// The front of a dust storm (MarsStormFront): a wall of billows kilometres long, lit by the Sun, its top ragged
// and its foot thick. Distance hides it in the haze like everything else, only a little less.
Shader "Mars/StormWall"
{
    SubShader
    {
        Tags { "RenderType" = "Transparent" "Queue" = "Transparent-20" "RenderPipeline" = "UniversalPipeline" }
        Pass
        {
            Tags { "LightMode" = "UniversalForward" }
            Blend SrcAlpha OneMinusSrcAlpha
            ZWrite Off
            Cull Off
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
            #include "Assets/MarsWeather/Shaders/MarsSky.hlsl"
            #include "Assets/MarsWeather/Shaders/MarsLamps.hlsl"
            float4 _Front;   // x strength
            struct Varyings { float4 position : SV_POSITION; float3 world : TEXCOORD0; float2 at : TEXCOORD1; };

            Varyings vert(float4 a : POSITION, float2 uv : TEXCOORD0)
            {
                Varyings v;
                v.world = TransformObjectToWorld(a.xyz);
                v.position = TransformWorldToHClip(v.world);
                #if UNITY_REVERSED_Z
                v.position.z = max(v.position.z, v.position.w * 1e-6);   // past the far plane, but still drawn
                #else
                v.position.z = min(v.position.z, v.position.w * 0.999999);
                #endif
                v.at = uv;   // metres along the front, metres up
                return v;
            }

            // Rounded puffs with soft creases between them, small ones on big ones.
            float Puff(float3 q) { float n = MarsLampNoise(q) * 2 - 1; return sqrt(n * n + 0.02); }
            float Billow(float3 q)
            {
                return Puff(q) * 0.50 + Puff(q * 2.1 + 5) * 0.27 + Puff(q * 4.3 + 11) * 0.15 + MarsLampNoise(q * 9 + 3) * 0.10;
            }

            half4 frag(Varyings v) : SV_Target
            {
                float3 eye = v.world - _WorldSpaceCameraPos, view = normalize(eye);
                float t = _Time.y, up = saturate(v.at.y / 900);
                float3 q = float3(v.at.x / 520 + 60, v.at.y / 380 - t * 0.02 + 20, t * 0.03 + 7);
                q.xy += (float2(MarsLampNoise(q * 0.6), MarsLampNoise(q * 0.6 + 17)) - 0.5) * 1.1;   // the billows roll into one another
                float here = Billow(q), above = Billow(q + float3(0.12, 0.30, 0));
                float crest = 0.52 + 0.26 * MarsLampNoise(float3(v.at.x / 1500 + 9, t * 0.015, 3)) + 0.12 * MarsLampNoise(float3(v.at.x / 420 + 9, t * 0.03, 8));
                float alpha = smoothstep(crest + 0.14, crest - 0.30, up + (0.42 - here) * 0.55);
                alpha *= smoothstep(1, 0.55, abs(v.at.x) / 14000);
                alpha *= saturate((length(eye) - 25) / 260);     // it dissolves as it reaches you: then you are in it

                Light sun = GetMainLight();
                float relief = saturate(0.55 + (here - above) * 0.9);
                float3 towards = float3(-view.x, 0.35, -view.z);
                float facing = saturate(dot(normalize(towards), sun.direction) * 0.5 + 0.5);
                float3 light = SampleSH(half3(0, 1, 0)) * (0.55 + 0.45 * up) + sun.color * relief * lerp(0.25, 0.95, facing) * lerp(0.55, 1, up);
                light += MarsLampLight(v.world);
                float3 c = lerp(float3(0.36, 0.165, 0.105), float3(0.66, 0.34, 0.215), saturate(here * 0.9 + up * 0.35)) * light;
                float3 sky = MarsSkyColor(normalize(float3(view.x, max(view.y, 0), view.z)));
                return half4(lerp(c, sky, MarsHazeAlong(eye) * 0.75), alpha * _Front.x);
            }
            ENDHLSL
        }
    }
}
