// A dust devil (MarsDustDevil): two turning veils of dust on a tube that sways and flares toward the top.
Shader "Mars/DustDevil"
{
    SubShader
    {
        Tags { "RenderType" = "Transparent" "Queue" = "Transparent-10" "RenderPipeline" = "UniversalPipeline" }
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
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/DeclareDepthTexture.hlsl"
            #include "Assets/MarsWeather/Shaders/MarsSky.hlsl"
            #include "Assets/MarsWeather/Shaders/MarsLamps.hlsl"
            float4 _Devil;   // x its own number, y strength
            struct Varyings { float4 position : SV_POSITION; float3 world : TEXCOORD0; float3 normal : TEXCOORD1; float3 tube : TEXCOORD2; float eyeDepth : TEXCOORD3; };

            Varyings vert(float4 a : POSITION)
            {
                Varyings v;
                float h = a.y, t = _Time.y;
                float flare = lerp(0.55, 1.7, h) + 1.6 * exp(-h * 45);          // a skirt at the foot, a wide top
                float3 p = float3(a.x * flare, h, a.z * flare);
                p.xz += float2(sin(h * 5 + t * 0.5 + _Devil.x), cos(h * 4 - t * 0.37 + _Devil.x)) * h * 1.6;   // the sway grows with height
                v.world = TransformObjectToWorld(p);
                v.normal = normalize(float3(a.x, 0, a.z));
                v.tube = float3(a.x, h, a.z);
                v.position = TransformWorldToHClip(v.world);
                v.eyeDepth = v.position.w;
                return v;
            }

            half4 frag(Varyings v) : SV_Target
            {
                float3 eye = v.world - _WorldSpaceCameraPos, view = normalize(eye);
                float h = v.tube.y, turn = _Time.y * 2.4 - h * 9;
                float2 spin = float2(v.tube.x * cos(turn) - v.tube.z * sin(turn), v.tube.x * sin(turn) + v.tube.z * cos(turn));
                float3 q = float3(spin.x * 2.2, h * 16 - _Time.y * 0.8, spin.y * 2.2) + _Devil.x;
                float dust = MarsLampNoise(q) * 0.6 + MarsLampNoise(q * float3(2.3, 2.1, 2.3)) * 0.4;
                float facing = abs(dot(normalize(view.xz), v.normal.xz));
                float alpha = smoothstep(0.0, 0.75, facing) * lerp(1, smoothstep(0.2, 0.7, dust), smoothstep(0, 0.12, h) * 0.8) * lerp(0.95, 0.40, h) * smoothstep(1.0, 0.4, h);
                float scene = LinearEyeDepth(SampleSceneDepth(GetNormalizedScreenSpaceUV(v.position)), _ZBufferParams);
                alpha *= saturate((scene - v.eyeDepth) * 0.5) * saturate((v.eyeDepth - 1) * 0.3) * _Devil.y;

                Light sun = GetMainLight();
                float toSun = saturate(dot(view, sun.direction));
                float3 light = SampleSH(half3(0, 1, 0)) + sun.color * (0.55 + 0.25 * dot(v.normal, sun.direction) + 0.5 * toSun * toSun * toSun) + MarsLampLight(v.world);
                float3 c = float3(0.78, 0.47, 0.34) * light;
                return half4(lerp(c, MarsSkyColor(normalize(float3(view.x, max(view.y, 0), view.z))), MarsHazeAlong(eye)), alpha);
            }
            ENDHLSL
        }
    }
}
