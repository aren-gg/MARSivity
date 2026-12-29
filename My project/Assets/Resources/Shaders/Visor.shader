// The inside of the helmet, in first person (MarsCameraFeel): a soft dark rim, breath fogging the lower glass,
// specks of dust, and a glint when the Sun strikes it.
Shader "Mars/Visor"
{
    SubShader
    {
        Tags { "RenderType" = "Transparent" "Queue" = "Transparent+400" "RenderPipeline" = "UniversalPipeline" "IgnoreProjector" = "True" }
        Pass
        {
            Tags { "LightMode" = "UniversalForward" }
            Blend One OneMinusSrcAlpha
            ZTest Always ZWrite Off Cull Off
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
            #include "MarsGround.hlsl"
            float4 _Visor;   // x strength, y breath 0..1, z dust, w direct sunlight 0..1
            struct Varyings { float4 position : SV_POSITION; float2 at : TEXCOORD0; };
            Varyings vert(float4 a : POSITION)
            {
                Varyings v;
                v.position = float4(a.xy * 2, UNITY_NEAR_CLIP_VALUE, 1);   // the whole screen, wherever the camera is
                v.at = a.xy * 2;
                #if UNITY_UV_STARTS_AT_TOP
                v.at.y *= _ProjectionParams.x < 0 ? -1 : 1;
                #endif
                return v;
            }
            half4 frag(Varyings v) : SV_Target
            {
                float2 p = v.at * float2(0.92, 1.0);
                float r = length(p * p) ;                       // a rounded square, like the visor opening
                float rim = smoothstep(0.86, 1.32, r);
                float3 view = mul((float3x3)UNITY_MATRIX_I_V, normalize(float3(v.at.x / UNITY_MATRIX_P._m00, v.at.y / abs(UNITY_MATRIX_P._m11), -1)));
                float3 ambient = SampleSH(half3(0, 1, 0)), sun = _MainLightColor.rgb * _Visor.w;

                float mist = MarsGroundNoise(v.at * 3 + 5) * 0.6 + MarsGroundNoise(v.at * 9) * 0.4;
                float2 mouth = (v.at - float2(0, -1.05)) * float2(0.75, 1.35);
                float fog = _Visor.y * smoothstep(0.95, 0.15, length(mouth) + mist * 0.3) * 0.34;

                float2 cell = floor(v.at * float2(46, 28)), inside = frac(v.at * float2(46, 28)) - 0.5;
                float pick = MarsGroundHash(cell + 31);
                float2 off = (float2(MarsGroundHash(cell), MarsGroundHash(cell + 9)) - 0.5) * 0.6;
                float speck = step(1 - 0.05 * _Visor.z, pick) * smoothstep(0.16, 0.05, length((inside - off) * float2(1, 1)));
                speck *= 0.16 * smoothstep(0.1, 0.7, r + 0.15);

                float toSun = saturate(dot(view, _MainLightPosition.xyz));
                float glint = pow(toSun, 60) * 0.10 + pow(toSun, 6) * 0.035 * (0.6 + 0.8 * mist);
                float arc = smoothstep(0.05, 0, abs(r - 0.93)) * pow(toSun, 3) * 0.12;   // the Sun caught in the curved edge

                float3 c = fog * (ambient * 0.9 + 0.25 * sun) + speck * float3(0.6, 0.38, 0.27) * (ambient + sun * 0.7) + (glint + arc) * sun;
                float alpha = saturate(rim * 0.72 + fog + speck);
                c *= 1 - rim * 0.6;
                return half4(c, alpha) * _Visor.x;
            }
            ENDHLSL
        }
    }
}
