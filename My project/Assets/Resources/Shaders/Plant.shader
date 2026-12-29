// Leaves, stems and fruit (tools/blender/garden_plants.py). A leaf is thin: light from behind comes through it, greener and
// warmer. Its veins are drawn from its own coordinates, so they stay sharp up close. Fruit is thick and waxy: light creeps
// round the edge of the shadow.
// Mesh data: colour = surface colour (linear); uv0 = across and along the leaf, or round and along a fruit;
// uv1 = baked ambient occlusion, how freely that point moves.
Shader "Mars/Plant"
{
    Properties
    {
        _Kind("0 leaf, 1 fruit, 2 melon rind", Float) = 0
        _Smoothness("Smoothness", Range(0, 1)) = 0.45
        _Through("Light through", Range(0, 2)) = 0.9
        _Air("How much the air moves it, metres", Range(0, 0.05)) = 0.012
        _Young("Unripe rind", Range(0, 1)) = 0
    }
    SubShader
    {
        Tags { "RenderType" = "Opaque" "RenderPipeline" = "UniversalPipeline" "Queue" = "Geometry" }
        Cull Off

        HLSLINCLUDE
        #pragma target 3.0
        #pragma multi_compile_instancing
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
        CBUFFER_START(UnityPerMaterial)
        float _Kind, _Smoothness, _Through, _Air, _Young;
        CBUFFER_END

        struct Attributes { float4 vertex : POSITION; float3 normal : NORMAL; float4 colour : COLOR; float2 uv : TEXCOORD0; float2 shade : TEXCOORD1; UNITY_VERTEX_INPUT_INSTANCE_ID };

        // Triangle waves smoothed into curves: cheaper than sines and never quite regular when several are mixed.
        float4 Wave(float4 x) { x = abs(frac(x + 0.5) * 2 - 1); return x * x * (3 - 2 * x) - 0.5; }

        // Two scales of movement: the whole plant leans, and each leaf flutters in its own time.
        float3 Moved(float3 world, float3 n, float loose)
        {
            float3 root = float3(UNITY_MATRIX_M._m03, UNITY_MATRIX_M._m13, UNITY_MATRIX_M._m23);
            float own = dot(root, float3(0.71, 0.33, 0.57)); float leaf = dot(world - root, float3(5.1, 3.7, 6.3));
            float4 w = Wave(float4(0.21, 0.13, 0.47, 0.83) * _Time.y + float4(own, own * 1.7, own + leaf, own * 2.1 + leaf * 1.6));
            world.xz += (w.xy * 1.4) * loose * _Air;
            return world + n * ((w.z + w.w * 0.5) * loose * _Air);
        }
        ENDHLSL

        Pass
        {
            Name "ForwardLit"
            Tags { "LightMode" = "UniversalForward" }
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE _MAIN_LIGHT_SHADOWS_SCREEN
            #pragma multi_compile _ _ADDITIONAL_LIGHTS_VERTEX _ADDITIONAL_LIGHTS
            #pragma multi_compile_fragment _ _ADDITIONAL_LIGHT_SHADOWS
            #pragma multi_compile_fragment _ _REFLECTION_PROBE_BLENDING
            #pragma multi_compile_fragment _ _REFLECTION_PROBE_BOX_PROJECTION
            #pragma multi_compile_fragment _ _SHADOWS_SOFT
            #pragma multi_compile_fragment _ _SCREEN_SPACE_OCCLUSION
            #pragma multi_compile _ _FORWARD_PLUS
            #pragma multi_compile_fog

            struct Varyings
            {
                float4 position : SV_POSITION; float3 world : TEXCOORD0; float3 normal : TEXCOORD1; float4 colour : COLOR;
                float4 data : TEXCOORD2; float fog : TEXCOORD3;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };

            Varyings Vert(Attributes v)
            {
                Varyings o = (Varyings)0;
                UNITY_SETUP_INSTANCE_ID(v); UNITY_TRANSFER_INSTANCE_ID(v, o);
                o.normal = TransformObjectToWorldNormal(v.normal);
                o.world = Moved(TransformObjectToWorld(v.vertex.xyz), o.normal, v.shade.y);
                o.position = TransformWorldToHClip(o.world);
                o.colour = v.colour; o.data = float4(v.uv, v.shade); o.fog = ComputeFogFactor(o.position.z);
                return o;
            }

            float Hash(float2 p) { return frac(sin(dot(p, float2(127.1, 311.7))) * 43758.5453); }
            float Noise(float2 p)
            {
                float2 i = floor(p), f = p - i; f = f * f * (3 - 2 * f);
                return lerp(lerp(Hash(i), Hash(i + float2(1, 0)), f.x), lerp(Hash(i + float2(0, 1)), Hash(i + 1), f.x), f.y);
            }
            // A line of the given half width where x is 0, never thinner than a pixel (it fades instead).
            float Line(float x, float width, float pixel) { float w = max(width, pixel); return (1 - smoothstep(w * 0.5, w * 1.5, abs(x))) * saturate(width / w); }

            half4 Frag(Varyings i, bool front : SV_IsFrontFace) : SV_Target
            {
                UNITY_SETUP_INSTANCE_ID(i);
                float3 n = normalize(i.normal), view = GetWorldSpaceNormalizeViewDir(i.world);
                float2 uv = i.data.xy; float open = i.data.z;
                SurfaceData s = (SurfaceData)0;
                s.albedo = i.colour.rgb; s.smoothness = _Smoothness; s.occlusion = open; s.alpha = 1; s.normalTS = float3(0, 0, 1);
                float through = _Through;

                if (_Kind < 0.5)
                {
                    // Flat pieces only know their face; make the shading normal agree with the side being looked at.
                    if (!front) n = -n;
                    if (uv.y >= 0)      // a blade; stems carry -1
                    {
                        float x = uv.x * 2 - 1, side = abs(x), along = uv.y, px = fwidth(x), py = fwidth(along);
                        float midrib = Line(x, 0.055 * (1.15 - along), px);
                        float rank = along * 7 - side * 1.5; float vein = Line(frac(rank) - 0.5, 0.055, fwidth(rank)) * step(0.02, side) * smoothstep(1.0, 0.75, side);
                        float net = Noise(float2(x * 9, along * 22)) * saturate(1.5 - py * 45);
                        float ribs = saturate(max(midrib, vein * 0.6));
                        s.albedo = lerp(s.albedo * (0.86 + 0.24 * net), s.albedo * 1.35 + float3(0.035, 0.05, 0.012), ribs * 0.55);
                        s.smoothness *= 0.80 + 0.35 * net;
                        // The blade puffs up between its veins.
                        float3 across = normalize(ddx(i.world) * ddy(uv.y) - ddy(i.world) * ddx(uv.y) + 1e-6);
                        n = normalize(n + across * sin(frac(rank) * 6.2832) * 0.13 * saturate(1.3 - fwidth(rank) * 5) * sign(x));
                        through *= 1 - 0.45 * ribs;
                        if (!front) { s.albedo = lerp(s.albedo, dot(s.albedo, float3(0.3, 0.6, 0.1)) * float3(1.0, 1.15, 0.8), 0.35) * 1.12; s.smoothness *= 0.55; }
                    }
                    else { s.smoothness *= 0.7; through *= 0.35; }
                }
                else if (_Kind < 1.5)
                {
                    float fleck = Noise(uv * float2(90, 60)); s.albedo *= 0.94 + 0.12 * fleck * saturate(1.4 - fwidth(uv.x) * 60);
                }
                else
                {
                    // Watermelon: dark bands with ragged edges on a pale rind, and a fine net of veins between them.
                    float wobble = (Noise(uv * float2(26, 15)) - 0.5) * 0.55 + (Noise(uv * float2(70, 44)) - 0.5) * 0.35;
                    float ends = sin(uv.y * 3.14159); float band = abs(frac(uv.x * 9 + wobble * ends) - 0.5) * 2;
                    float dark = 1 - smoothstep(0.36, 0.52, band + (1 - smoothstep(0.04, 0.16, min(uv.y, 1 - uv.y))) * -0.35);
                    float net = smoothstep(0.55, 0.8, Noise(uv * float2(60, 30) + wobble * 3));
                    float3 pale = lerp(float3(0.28, 0.43, 0.13), float3(0.40, 0.55, 0.22), _Young), deep = lerp(float3(0.018, 0.085, 0.022), float3(0.13, 0.30, 0.07), _Young);
                    s.albedo *= lerp(lerp(pale, deep, net * 0.45), deep * (0.8 + 0.5 * net), dark);
                }

                InputData d = (InputData)0;
                d.positionWS = i.world; d.positionCS = i.position; d.normalWS = n; d.viewDirectionWS = view;
                d.shadowCoord = TransformWorldToShadowCoord(i.world); d.fogCoord = i.fog; d.bakedGI = SampleSH(n);
                d.normalizedScreenSpaceUV = GetNormalizedScreenSpaceUV(i.position); d.shadowMask = 1;

                // Light from behind. For a leaf it comes straight through; for fruit it creeps past the edge of the shadow.
                float3 behind = 0; Light sun = GetMainLight(d.shadowCoord);
                #define BEHIND(l) { float3 lit = l.color * l.distanceAttenuation * l.shadowAttenuation; float b = _Kind < 0.5 ? saturate(-dot(n, l.direction)) + 0.35 * pow(saturate(dot(view, -l.direction)), 4) : saturate((dot(n, l.direction) + 0.45) / 1.45) - saturate(dot(n, l.direction)); behind += lit * max(0, b); }
                BEHIND(sun)
                #if defined(_ADDITIONAL_LIGHTS)
                uint count = GetAdditionalLightsCount(); InputData inputData = d;
                LIGHT_LOOP_BEGIN(count)
                    Light lamp = GetAdditionalLight(lightIndex, i.world, half4(1, 1, 1, 1));
                    BEHIND(lamp)
                LIGHT_LOOP_END
                #endif
                float3 tint = _Kind < 0.5 ? float3(1.15, 1.30, 0.45) : float3(1.3, 0.75, 0.55);
                s.emission = s.albedo * tint * behind * through * lerp(0.35, 1, open);

                // Colour bounces between leaves packed close together, so their folds go deep green, not grey.
                s.albedo *= lerp(s.albedo / max(0.02, max(s.albedo.r, max(s.albedo.g, s.albedo.b))) * 0.55, 1, smoothstep(0.0, 0.7, open));
                half4 colour = UniversalFragmentPBR(d, s);
                colour.rgb = MixFog(colour.rgb, d.fogCoord);
                return half4(colour.rgb, 1);
            }
            ENDHLSL
        }

        Pass
        {
            Name "ShadowCaster"
            Tags { "LightMode" = "ShadowCaster" }
            ColorMask 0
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile_vertex _ _CASTING_PUNCTUAL_LIGHT_SHADOW
            float3 _LightDirection, _LightPosition;
            float4 Vert(Attributes v) : SV_POSITION
            {
                UNITY_SETUP_INSTANCE_ID(v);
                float3 n = TransformObjectToWorldNormal(v.normal), world = Moved(TransformObjectToWorld(v.vertex.xyz), n, v.shade.y);
                #if _CASTING_PUNCTUAL_LIGHT_SHADOW
                float3 to = normalize(_LightPosition - world);
                #else
                float3 to = _LightDirection;
                #endif
                float4 p = TransformWorldToHClip(world + to * _ShadowBias.x);
                #if UNITY_REVERSED_Z
                p.z = min(p.z, UNITY_NEAR_CLIP_VALUE);
                #else
                p.z = max(p.z, UNITY_NEAR_CLIP_VALUE);
                #endif
                return p;
            }
            half4 Frag() : SV_Target { return 0; }
            ENDHLSL
        }
        Pass
        {
            Name "DepthOnly"
            Tags { "LightMode" = "DepthOnly" }
            ColorMask R
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            float4 Vert(Attributes v) : SV_POSITION { UNITY_SETUP_INSTANCE_ID(v); return TransformWorldToHClip(Moved(TransformObjectToWorld(v.vertex.xyz), TransformObjectToWorldNormal(v.normal), v.shade.y)); }
            half4 Frag(float4 p : SV_POSITION) : SV_Target { return p.z; }
            ENDHLSL
        }
        Pass
        {
            Name "DepthNormals"
            Tags { "LightMode" = "DepthNormals" }
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            struct Seen { float4 position : SV_POSITION; float3 normal : TEXCOORD0; };
            Seen Vert(Attributes v) { UNITY_SETUP_INSTANCE_ID(v); Seen o; o.normal = TransformObjectToWorldNormal(v.normal); o.position = TransformWorldToHClip(Moved(TransformObjectToWorld(v.vertex.xyz), o.normal, v.shade.y)); return o; }
            half4 Frag(Seen i, bool front : SV_IsFrontFace) : SV_Target { float3 n = normalize(i.normal); return half4(front ? n : -n, 0); }
            ENDHLSL
        }
    }
}
