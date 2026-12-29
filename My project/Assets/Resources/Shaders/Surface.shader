// Everything solid that is built or lies about on Mars: URP's Lit shading plus what the place does to it. Dust
// settles on top, grime runs down the sides, warm light bounces up off the ground, and the sky catches edges.
// MarsPalette makes materials with it. Glass (transparent) gets brighter edges and smudges.
Shader "Mars/Surface"
{
    Properties
    {
        [MainTexture] _BaseMap("Albedo", 2D) = "white" {}
        [MainColor] _BaseColor("Color", Color) = (1,1,1,1)
        _Smoothness("Smoothness", Range(0, 1)) = 0
        _Metallic("Metallic", Range(0, 1)) = 0
        [HDR] _EmissionColor("Emission", Color) = (0,0,0)
        _EmissionMap("Emission", 2D) = "white" {}
        [ToggleOff] _EnvironmentReflections("Reflections and highlights", Float) = 1

        // Lit's own material layout is kept, so its shadow and depth passes can be used as they are. These of its
        // numbers mean nothing to plain Lit and carry the weathering here.
        _ClearCoatMask("Dust on top", Range(0, 1)) = 0
        _ClearCoatSmoothness("Grime down the sides", Range(0, 1)) = 0
        _DetailAlbedoMapScale("Buried in the soil (rocks: uv.x is metres above ground)", Range(0, 1)) = 0
        _DetailNormalMapScale("Light round the edges", Range(0, 2)) = 0
        _BumpScale("Light through leaves", Range(0, 1)) = 0
        _Parallax("Takes the rover's dirt", Range(0, 1)) = 0

        [HideInInspector] _Cutoff("", Float) = 0.5
        [HideInInspector] _SpecColor("Baked shading in uv, pattern, worn edges, pattern sticks to it", Vector) = (0, 0, 0, 0)
        [HideInInspector] _BumpMap("", 2D) = "bump" {}
        [HideInInspector] _MetallicGlossMap("", 2D) = "white" {}
        [HideInInspector] _OcclusionStrength("", Float) = 1
        [HideInInspector] _OcclusionMap("", 2D) = "white" {}
        [HideInInspector] _DetailMask("", 2D) = "white" {}
        [HideInInspector] _DetailAlbedoMap("", 2D) = "linearGrey" {}
        [HideInInspector] _DetailNormalMap("", 2D) = "bump" {}
        [HideInInspector] _Surface("", Float) = 0
        [HideInInspector] _Blend("", Float) = 0
        _Cull("Cull", Float) = 2
        [HideInInspector] _SrcBlend("", Float) = 1
        [HideInInspector] _DstBlend("", Float) = 0
        [HideInInspector] _ZWrite("", Float) = 1
        [HideInInspector] _MainTex("", 2D) = "white" {}
        [HideInInspector] _Color("", Color) = (1,1,1,1)
    }
    SubShader
    {
        Tags { "RenderType" = "Opaque" "RenderPipeline" = "UniversalPipeline" "UniversalMaterialType" = "Lit" "IgnoreProjector" = "True" }
        LOD 300
        Pass
        {
            Name "ForwardLit"
            Tags { "LightMode" = "UniversalForward" }
            Blend [_SrcBlend] [_DstBlend], One OneMinusSrcAlpha
            ZWrite [_ZWrite]
            Cull [_Cull]
            HLSLPROGRAM
            #pragma target 3.0
            #pragma vertex LitPassVertex
            #pragma fragment SurfaceFragment
            #define _EMISSION 1
            // Materials are made in code, so a build must hold every variant they may ask for.
            #pragma multi_compile_local_fragment _ _ENVIRONMENTREFLECTIONS_OFF
            #pragma multi_compile_local_fragment _ _SURFACE_TYPE_TRANSPARENT
            #if defined(_ENVIRONMENTREFLECTIONS_OFF)
            #define _SPECULARHIGHLIGHTS_OFF 1
            #endif
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE _MAIN_LIGHT_SHADOWS_SCREEN
            #pragma multi_compile _ _ADDITIONAL_LIGHTS_VERTEX _ADDITIONAL_LIGHTS
            #pragma multi_compile_fragment _ _ADDITIONAL_LIGHT_SHADOWS
            #pragma multi_compile_fragment _ _REFLECTION_PROBE_BLENDING
            #pragma multi_compile_fragment _ _REFLECTION_PROBE_BOX_PROJECTION
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH
            #pragma multi_compile_fragment _ _SCREEN_SPACE_OCCLUSION
            #pragma multi_compile_fragment _ _LIGHT_COOKIES
            #pragma multi_compile _ _LIGHT_LAYERS
            #pragma multi_compile _ _FORWARD_PLUS
            #pragma multi_compile_fog
            #pragma multi_compile_instancing
            #pragma instancing_options renderinglayer
            #include "Packages/com.unity.render-pipelines.universal/Shaders/LitInput.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/Shaders/LitForwardPass.hlsl"
            #include "MarsGround.hlsl"
            #include "Assets/MarsWeather/Shaders/MarsLamps.hlsl"

            #include "MarsRooms.hlsl"

            // Smooth random values looked up in a small repeating block (OutpostAtmosphere), one read each. Working
            // them out in the shader made the hub 3 ms a frame slower.
            TEXTURE3D(_MarsNoise); SAMPLER(sampler_MarsNoise);
            float3 Noise3(float3 p) { float3 i = floor(p), f = p - i; f = f * f * (3 - 2 * f); return SAMPLE_TEXTURE3D_LOD(_MarsNoise, sampler_MarsNoise, (i + f + 0.5) / 32, 0).rgb; }
            float Noise(float3 p) { return Noise3(p).r; }

            float _MarsSettled;    // dust a storm has left behind (MarsAir)
            float4 _MarsRover;     // the rover's ground point, w its dirt (MarsRoverTracks)

            // How a surface looks from close by. p: metres in the base's own space. Returns a push for the normal and changes
            // colour, smoothness and shine. Fades out before it is finer than a pixel.
            float3 Pattern(int kind, float3 p, float3 n, float away, inout SurfaceData s)
            {
                float3 a = abs(n); float2 q = a.y > 0.6 ? p.xz : (a.x > a.z ? p.zy : p.xy);
                float3 push = 0; float close = saturate(1.5 - away / 5), mid = saturate(1.6 - away / 16);
                float cloud = Noise(p * 1.7), grain = Noise(p * 34);
                if (kind == 1)       // printed in layers: a soft bead every 4 cm, never quite level
                {
                    float y = (p.y + (Noise(p * float3(1.3, 0.2, 1.3)) - 0.5) * 0.03) / 0.04;
                    mid *= saturate(1.6 - fwidth(p.y / 0.04) * 3);      // gone before the layers crowd into rings
                    push.y = -sin(y * 6.2832) * 0.42 * mid * (1 - a.y);
                    s.albedo *= (0.90 + 0.10 * cos(y * 6.2832) * mid) * (0.86 + 0.22 * cloud) * (0.95 + 0.10 * grain * close);
                }
                else if (kind == 2)  // paint: rolled on, rubbed by hands, smeared
                {
                    float smear = Noise(p * float3(3, 11, 3));
                    s.smoothness *= 0.72 + 0.45 * smear; s.albedo *= 0.93 + 0.09 * cloud;
                    push = (Noise3(p * 90) - 0.5) * 0.05 * close;
                }
                else if (kind == 3)  // woven wall cloth
                {
                    float2 w = q * 760; float over = sin(w.x) * sin(w.y);      // a thread every 8 mm
                    float t = saturate(1.7 - (fwidth(w.x) + fwidth(w.y)) * 0.55);
                    s.albedo *= (1 + 0.16 * over * t) * (0.90 + 0.16 * cloud) * (0.96 + 0.08 * grain);
                    float3 u = a.x > a.z ? float3(0, 0, 1) : float3(1, 0, 0);
                    push = (u * cos(w.x) + float3(0, 1, 0) * cos(w.y)) * 0.12 * t;
                }
                else if (kind == 4)  // deck: raised bars set crosswise, worn bright where people walk
                {
                    if (n.y > 0.6)
                    {
                        float2 c = p.xz / 0.055; float flip = fmod(abs(floor(c.x) + floor(c.y)), 2) * 2 - 1; float2 f = frac(c) - 0.5;
                        float2 d = float2(f.x + f.y * flip, f.x - f.y * flip) * 0.7071; float bar = smoothstep(0.42, 0.30, abs(d.x)) * smoothstep(0.15, 0.05, abs(d.y));
                        float edge = bar * (1 - bar) * 4 * sign(d.y); push = float3(1, 0, -flip) * edge * 0.22 * saturate(1.5 - away / 3.5);
                        float worn = smoothstep(0.35, 0.8, cloud * 0.7 + grain * 0.3);
                        s.smoothness *= 0.62 + 0.55 * worn; s.albedo *= 0.86 + 0.24 * worn + 0.12 * bar * close;
                        float scuff = smoothstep(0.62, 0.9, Noise(p * float3(26, 1, 2.6))) * smoothstep(0.4, 0.8, cloud);
                        s.albedo += 0.03 * scuff * close; s.smoothness -= 0.15 * scuff;
                    }
                }
                else if (kind == 6)
                {
                    float ring = Noise(p * float3(26, 26, 2.2)); s.albedo *= 0.78 + 0.36 * ring; s.smoothness *= 0.8 + 0.3 * ring;
                }
                else if (kind == 7)  // growing soil: crumbs of many sizes, damp in the hollows
                {
                    float crumb = Noise(p * 150), clod = Noise(p * 55); float t = saturate(1.5 - away / 3);
                    push = ((Noise3(p * 150) - 0.5) * 0.55 * t + (Noise3(p * 55) - 0.5) * 0.6 * mid);
                    s.albedo *= (0.62 + 0.5 * clod) * (0.75 + 0.5 * crumb) * (0.85 + 0.3 * cloud);
                    s.smoothness *= 0.35 + 0.9 * smoothstep(0.65, 0.25, clod);
                }
                else if (kind == 8 || kind == 9)  // sawn timber, oiled: grain along the room, or upright
                {
                    float3 g = kind == 8 ? p.yzx : p.xzy;      // z runs with the grain
                    float wander = Noise(g * float3(5, 5, 0.9)) * 2.4; float ring = 0.5 + 0.5 * sin((g.x + g.y) * 95 + wander * 6.2832 );
                    float fibre = Noise(g * float3(210, 210, 7)), tone = Noise(g * float3(3, 3, 0.4)); float t = saturate(1.6 - away / 5);
                    s.albedo *= (0.86 + 0.2 * tone) * lerp(1, 0.80 + 0.26 * ring, 0.75 * mid) * lerp(1, 0.86 + 0.26 * fibre, t);
                    s.smoothness *= 0.75 + 0.35 * ring; push = (Noise3(g * float3(210, 210, 7)) - 0.5) * 0.10 * t;
                }
                else if (kind == 10)  // bare steel: brushed, a little stained
                {
                    float brush = Noise(p * float3(240, 8, 240)); float t = saturate(1.5 - away / 3);
                    s.albedo *= 0.88 + 0.14 * cloud; s.smoothness *= (0.78 + 0.3 * cloud) * lerp(1, 0.85 + 0.3 * brush, t); push = (brush - 0.5) * a.yzx * 0.05 * t;
                }
                else if (kind == 11)  // acoustic sheet: rows of 5 mm holes, 14 mm apart
                {
                    float2 h = q / 0.014; float r = length(frac(h) - 0.5), t = saturate(1.6 - fwidth(h.x + h.y) * 2.8);
                    s.albedo *= (0.94 + 0.08 * cloud) * lerp(0.90, 1 - 0.82 * smoothstep(0.23, 0.16, r), t); s.smoothness *= 0.8 + 0.3 * cloud;
                }
                return push;
            }

            void SurfaceFragment(Varyings input, half facing : VFACE, out half4 outColor : SV_Target0)
            {
                UNITY_SETUP_INSTANCE_ID(input);
                SurfaceData s;
                InitializeStandardLitSurfaceData(input.uv, s);
                InputData i;
                InitializeInputData(input, s.normalTS, i);
                if (facing < 0) i.normalWS = -i.normalWS;
                float3 n = i.normalWS, view = i.viewDirectionWS;
                UNITY_BRANCH if (_SpecColor.r > 0)      // the base's modules
                {
                    float open = saturate(input.uv.x), edge = input.uv.y; int kind = (int)(_SpecColor.g + 0.5);
                    // Carried things (w) keep their pattern on them; the building's runs through every part of it.
                    float3 inBase, level; bool own = _SpecColor.a > 0;
                    if (own) { inBase = TransformWorldToObject(i.positionWS) * length(UNITY_MATRIX_M._m00_m10_m20); level = TransformWorldToObjectDir(n); }
                    else { inBase = mul(_MarsToBase, float4(i.positionWS, 1)).xyz; level = mul((float3x3)_MarsToBase, n); }
                    float away = distance(i.positionWS, _WorldSpaceCameraPos);
                    UNITY_BRANCH if (kind > 0 && away < 60)
                    {
                        if (kind == 5) { s.albedo = MarsGroundVary(float3(0.36, 0.145, 0.105), i.positionWS, float3(0, 1, 0)) * (0.8 + 0.4 * Noise(inBase * 9)); }
                        else { float3 push = Pattern(kind, inBase, level, away, s); n = normalize(n + (own ? mul((float3x3)UNITY_MATRIX_M, push) : mul(push, (float3x3)_MarsToBase))); i.normalWS = n; }
                    }
                    // Corners gather grime as well as shade; outer edges are rubbed down to the metal in places.
                    s.occlusion *= lerp(0.25, 1, open); s.albedo *= lerp(float3(0.70, 0.66, 0.62), 1, smoothstep(0, 0.75, open));
                    float rubbed = _SpecColor.b * smoothstep(0.55, 0.95, edge + (Noise(inBase * 13) - 0.62) * 1.1);
                    s.albedo = lerp(s.albedo, float3(0.55, 0.54, 0.53), rubbed); s.metallic = lerp(s.metallic, 0.8, rubbed); s.smoothness = lerp(s.smoothness, 0.5, rubbed);
                }
                float up = n.y;

                float exposed = _ClearCoatMask + _ClearCoatSmoothness + _DetailAlbedoMapScale + _DetailNormalMapScale + _Parallax;
                float weather = exposed > 0 ? Weather(i.positionWS, n) : 0;
                float cover = 0, broad = 0.5, fine = 0.5;
                #if defined(_SURFACE_TYPE_TRANSPARENT)
                bool marked = true;
                #else
                bool marked = weather > 0 || _Parallax + _DetailAlbedoMapScale > 0;
                #endif
                UNITY_BRANCH if (marked)   // indoors nothing below applies, and the noise is the dear part
                {
                // The object's own space in metres, so the pattern rides along with things that move.
                float3 size = float3(length(UNITY_MATRIX_M._m00_m10_m20), length(UNITY_MATRIX_M._m01_m11_m21), length(UNITY_MATRIX_M._m02_m12_m22));
                float3 own = TransformWorldToObject(i.positionWS) * size;
                broad = Noise(own * 1.1); fine = Noise(own * 6.3);
                const float3 dustColour = float3(0.47, 0.235, 0.165);

                // Rain never washes anything here: fine dust runs in streaks below ledges and seams.
                float streaks = Noise(float3(own.x * 5 + own.z * 5, i.positionWS.y * 0.7, 3)) * 0.6 + broad * 0.4;
                float grime = weather * _ClearCoatSmoothness * smoothstep(0.45, 0.8, streaks) * smoothstep(0.75, 0.2, abs(up));
                s.albedo = lerp(s.albedo, s.albedo * float3(0.66, 0.52, 0.45), grime * 0.6);

                cover = _ClearCoatMask * smoothstep(0.35, 0.95, up + (broad + fine - 1) * 0.45) * (0.55 + 0.45 * fine);
                cover = saturate(cover * (1 + _MarsSettled) + _MarsSettled * _ClearCoatMask * (0.8 * smoothstep(0.1, 0.8, up) + 0.3 * broad));
                cover *= weather;
                if (_Parallax > 0)
                {
                    float height = i.positionWS.y - _MarsRover.y;   // thrown up by the wheels: thick low down, thin above
                    float thrown = smoothstep(2.3, 0.3, height + (broad - 0.5) * 1.5) * 0.85 + smoothstep(0.5, 0.95, up) * 0.6;
                    cover = max(cover, _Parallax * _MarsRover.w * saturate(thrown) * smoothstep(0.1, 0.65, fine * 0.5 + broad * 0.5 + _MarsRover.w * 0.3));
                }
                if (_DetailAlbedoMapScale > 0)
                {
                    float tone = Noise(i.positionWS * 0.9) * 0.6 + Noise(i.positionWS * 3.7) * 0.4;
                    s.albedo *= 0.78 + 0.5 * tone;
                    // The foot of a rock takes the colour of the soil banked against it.
                    float bank = 1 - smoothstep(0.0, 0.10 + 0.16 * fine, input.uv.x);
                    float3 soil = bank > 0.001 ? MarsGroundVary(float3(0.36, 0.145, 0.105), i.positionWS, float3(0, 1, 0)) : 0;
                    s.albedo = lerp(s.albedo, soil, bank * 0.9 * _DetailAlbedoMapScale);
                }
                s.albedo = lerp(s.albedo, dustColour, cover * 0.85);
                s.emission *= 1 - cover * 0.6;
                s.smoothness *= 1 - cover * 0.85;
                s.metallic *= 1 - cover;
                }

                float glance = 1 - saturate(dot(n, view)); glance *= glance; glance *= glance;
                #if defined(_SURFACE_TYPE_TRANSPARENT)
                s.alpha = saturate(lerp(s.alpha, 0.85, glance) + smoothstep(0.5, 0.9, broad * 0.6 + fine * 0.4) * 0.07 * (_ClearCoatMask > 0) + cover * 0.5);
                #endif

                // Out in the open the sunlit ground throws warm light up at whatever hangs over it.
                float outdoors = saturate((_ClearCoatMask + _DetailAlbedoMapScale + _DetailNormalMapScale + _Parallax) * 4) * weather;
                float3 sun = _MainLightColor.rgb * saturate(_MainLightPosition.y);
                float under = saturate(0.55 - 0.45 * up);
                i.bakedGI += outdoors * under * sun * float3(0.13, 0.062, 0.042);
                UNITY_BRANCH if (_DetailNormalMapScale > 0 && glance > 0.004) s.emission += _DetailNormalMapScale * glance * 0.35 * MarsSkyColor(normalize(float3(-view.x, max(0.08, -view.y), -view.z))) * (0.35 + 0.65 * saturate(up + 0.6));

                #if defined(_ADDITIONAL_LIGHTS)
                if (_BumpScale > 0)   // a leaf lit from behind glows
                {
                    float3 through = _MainLightColor.rgb * saturate(-dot(n, _MainLightPosition.xyz)) * MainLightRealtimeShadow(i.shadowCoord);
                    uint count = GetAdditionalLightsCount();
                    for (uint k = 0; k < count && k < 4; k++)
                    {
                        Light lamp = GetAdditionalLight(k, i.positionWS);
                        through += lamp.color * lamp.distanceAttenuation * saturate(-dot(n, lamp.direction));
                    }
                    s.emission += s.albedo * float3(1.1, 1.25, 0.6) * through * _BumpScale;
                }
                #endif

                half4 color = UniversalFragmentPBR(i, s);
                color.rgb = MixFog(color.rgb, i.fogCoord);
                color.a = OutputAlpha(color.a, IsSurfaceTypeTransparent(_Surface));
                outColor = color;
            }
            ENDHLSL
        }
        UsePass "Universal Render Pipeline/Lit/ShadowCaster"
        UsePass "Universal Render Pipeline/Lit/DepthOnly"
        UsePass "Universal Render Pipeline/Lit/DepthNormals"
    }
}
