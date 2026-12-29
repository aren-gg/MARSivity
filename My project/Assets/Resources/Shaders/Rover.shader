// The crew rover. One shader, a different finish per part (_Kind): lacquered paint, brushed metal with a stretched
// highlight, crinkled foil, cloth, solar cells and coated glass with thin-film colour, the tyres' open wire mesh, lamps,
// printed labels. The tyres flatten where they stand. Driving throws dust on it: thick low down and at the back, caught
// in corners, rubbed off edges (_MarsRover, MarsRoverTracks).
// Baked in the vertex colours: r open sky, g outer edges, b inner corners.
Shader "Mars/Rover"
{
    Properties
    {
        [MainColor] _BaseColor("Colour", Color) = (1,1,1,1)
        [HDR] _EmissionColor("Light", Color) = (0,0,0)
        _Kind("0 paint 1 brushed 2 foil 3 cloth 4 solar 5 wire mesh 6 glass 7 mirror 8 label 9 spokes at speed", Float) = 0
        _Smoothness("Smoothness", Range(0, 1)) = 0.4
        _Metallic("Metallic", Range(0, 1)) = 0
        _Coat("Lacquer", Range(0, 1)) = 0
        _Worn("Worn edges", Range(0, 1)) = 0
        _Dust("Takes dust", Range(0, 1)) = 1
        _Tint("Glass: light kept back", Range(0, 1)) = 0.5
        _Speed("Wheels: blur", Range(0, 1)) = 0
        _Contact("Tyres: where the ground is (w: 1 flattens)", Vector) = (0, 0, 0, 0)
        _Up("Tyres: which way is up (w: metres it is squeezed)", Vector) = (0, 1, 0, 0)
        _Axle("Tyres: which way the axle points", Vector) = (1, 0, 0, 0)
        _Map("Finish map", 2D) = "bump" {}
        _Wear("Smudges, scratches, specks, stains", 2D) = "black" {}
        [HideInInspector] _Src("", Float) = 1
        [HideInInspector] _Dst("", Float) = 0
        [HideInInspector] _ZWrite("", Float) = 1
        [HideInInspector] _Cull("", Float) = 2
        [HideInInspector] _Cover("", Float) = 0
    }
    SubShader
    {
        Tags { "RenderType" = "Opaque" "RenderPipeline" = "UniversalPipeline" "UniversalMaterialType" = "Lit" "IgnoreProjector" = "True" }
        HLSLINCLUDE
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
        CBUFFER_START(UnityPerMaterial)
            float4 _BaseColor, _EmissionColor, _Contact, _Up, _Axle, _Map_ST, _Wear_ST;
            float _Kind, _Smoothness, _Metallic, _Coat, _Worn, _Dust, _Tint, _Speed, _Src, _Dst, _ZWrite, _Cull, _Cover;
        CBUFFER_END
        TEXTURE2D(_Map); SAMPLER(sampler_Map); TEXTURE2D(_Wear); SAMPLER(sampler_Wear);

        struct Input { float4 position : POSITION; float3 normal : NORMAL; float4 tangent : TANGENT; float2 uv : TEXCOORD0; float4 color : COLOR; };

        // The tyre is squeezed against the ground: whatever would be under it is pushed up level with it, and the walls bulge.
        float3 Squeeze(float3 world)
        {
            if (_Contact.w < 0.5) return world;
            float high = dot(world - _Contact.xyz, _Up.xyz), side = dot(world - _Contact.xyz, _Axle.xyz);
            float low = saturate(1 - high / 0.24);
            world += _Axle.xyz * sign(side) * smoothstep(0.08, 0.24, abs(side)) * low * low * _Up.w * 1.3;
            return world + _Up.xyz * max(0, -high);
        }
        // Printed labels lie on the paint: they throw no shadow and leave no mark in the depth picture.
        float4 Solid(float4 clip) { return _Kind > 7.5 && _Kind < 8.5 ? float4(2, 2, 2, 1) : clip; }
        ENDHLSL

        Pass
        {
            Name "ForwardLit"
            Tags { "LightMode" = "UniversalForward" }
            Blend [_Src] [_Dst], One OneMinusSrcAlpha
            ZWrite [_ZWrite]
            Cull [_Cull]
            AlphaToMask [_Cover]
            HLSLPROGRAM
            #pragma target 3.0
            #pragma vertex Vertex
            #pragma fragment Fragment
            #define _CLEARCOAT 1
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE _MAIN_LIGHT_SHADOWS_SCREEN
            #pragma multi_compile _ _ADDITIONAL_LIGHTS_VERTEX _ADDITIONAL_LIGHTS
            #pragma multi_compile_fragment _ _ADDITIONAL_LIGHT_SHADOWS
            #pragma multi_compile_fragment _ _REFLECTION_PROBE_BLENDING
            #pragma multi_compile_fragment _ _REFLECTION_PROBE_BOX_PROJECTION
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH
            #pragma multi_compile_fragment _ _SCREEN_SPACE_OCCLUSION
            #pragma multi_compile_fragment _ _LIGHT_COOKIES
            #pragma multi_compile_fog
            #include "Assets/MarsWeather/Shaders/MarsSky.hlsl"
            #include "MarsRooms.hlsl"
            #include "MarsMirror.hlsl"
            TEXTURE3D(_MarsNoise); SAMPLER(sampler_MarsNoise);
            float Noise(float3 p) { float3 i = floor(p), f = p - i; f = f * f * (3 - 2 * f); return SAMPLE_TEXTURE3D_LOD(_MarsNoise, sampler_MarsNoise, (i + f + 0.5) / 32, 0).r; }
            float4 _MarsRover;        // the rover's ground point, w its dirt
            float4 _MarsRoverAhead;   // which way it faces

            struct Vary { float4 positionCS : SV_POSITION; float2 uv : TEXCOORD0; float3 world : TEXCOORD1; float3 normal : TEXCOORD2; float4 tangent : TEXCOORD3; float4 baked : TEXCOORD4; float4 own : TEXCOORD5; };
            Vary Vertex(Input v)
            {
                Vary o; VertexNormalInputs n = GetVertexNormalInputs(v.normal, v.tangent);
                o.world = Squeeze(TransformObjectToWorld(v.position.xyz)); o.positionCS = TransformWorldToHClip(o.world);
                o.normal = n.normalWS; o.tangent = float4(n.tangentWS, v.tangent.w * GetOddNegativeScale());
                o.uv = v.uv; o.baked = v.color; o.own = float4(v.position.xyz, ComputeFogFactor(o.positionCS.z));
                return o;
            }

            // Colour from light bouncing between the two faces of a coat thinner than its own wavelength.
            float3 Film(float nanometres, float cosine)
            {
                float inside = sqrt(1 - (1 - cosine * cosine) / (1.9 * 1.9));
                return 0.5 - 0.5 * cos(4 * PI * 1.9 * nanometres * inside / float3(640, 540, 450));
            }

            // Metal brushed along t: the highlight smears across the grain.
            float3 Brushed(float3 n, float3 t, float3 v, Light light, float3 colour)
            {
                float3 b = cross(n, t), h = normalize(v + light.direction); const float along = 0.12, across = 0.55;
                float th = dot(t, h) / along, bh = dot(b, h) / across, nh = saturate(dot(n, h)), d = th * th + bh * bh + nh * nh;
                float shine = 1 / (PI * along * across * d * d + 1e-4);
                return colour * light.color * (light.distanceAttenuation * light.shadowAttenuation * saturate(dot(n, light.direction)) * min(shine, 12) * 0.25);
            }

            float Fuzz(float3 n, float3 v, float3 l)      // the pale edge of cloth
            {
                float3 h = normalize(v + l); float nh = saturate(dot(n, h)), nl = saturate(dot(n, l)), nv = saturate(dot(n, v));
                return (2 + 2.2) * pow(sqrt(max(0.0001, 1 - nh * nh)), 2.2) / (2 * PI) * nl / (4 * (nl + nv - nl * nv) + 0.05);
            }

            half4 Fragment(Vary i, half facing : VFACE) : SV_Target
            {
                int kind = (int)(_Kind + 0.5);
                float open = i.baked.r, edge = i.baked.g, corner = i.baked.b, away = length(_WorldSpaceCameraPos - i.world), close = saturate(1.5 - away * 0.25);
                float3 view = GetWorldSpaceNormalizeViewDir(i.world), ng = normalize(i.normal);
                if (kind == 5 && facing < 0) ng = -ng;
                float3 t = normalize(i.tangent.xyz - ng * dot(i.tangent.xyz, ng) + 1e-5), b = cross(ng, t) * i.tangent.w, own = i.own.xyz;
                float2 uv = i.uv;
                float4 wear = SAMPLE_TEXTURE2D(_Wear, sampler_Wear, uv * 2.5), stain = SAMPLE_TEXTURE2D(_Wear, sampler_Wear, uv * 0.6 + 0.2);
                float outside = Outdoors(i.world), broad = Noise(own * 2.3), fine = Noise(own * 19);

                SurfaceData s = (SurfaceData)0;
                s.albedo = _BaseColor.rgb; s.alpha = 1; s.metallic = _Metallic; s.smoothness = _Smoothness; s.emission = _EmissionColor.rgb; s.occlusion = open;
                s.clearCoatMask = _Coat; s.clearCoatSmoothness = 0.90 - 0.18 * wear.r;
                float3 nt = float3(0, 0, 1); float cover = 1;
                s.albedo *= (0.93 + 0.12 * broad) * (0.84 + 0.16 * open);
                s.smoothness *= 0.75 + 0.45 * wear.r;

                if (kind == 0) nt.xy = (float2(Noise(own * 90), Noise(own * 90 + 7)) - 0.5) * 0.035 * close;      // the faint ripple of sprayed paint
                else if (kind == 1)
                {
                    float grain = SAMPLE_TEXTURE2D(_Wear, sampler_Wear, uv * float2(0.6, 26)).r;       // fine lines along the brushing
                    s.albedo *= 0.86 + 0.24 * grain; s.smoothness *= 0.78 + 0.3 * grain; nt.y = (grain - 0.5) * 0.22 * saturate(1.5 - away * 0.12);
                }
                else if (kind == 2)
                {
                    float4 a = SAMPLE_TEXTURE2D(_Map, sampler_Map, uv * 1.7), c = SAMPLE_TEXTURE2D(_Map, sampler_Map, uv.yx * 4.3 + 0.3);
                    nt = normalize(float3((a.xy * 2 - 1) * 1.1 + (c.xy * 2 - 1) * 0.6, a.z)); s.albedo *= 0.62 + 0.6 * a.a; s.occlusion *= 0.6 + 0.4 * a.a;
                }
                else if (kind == 3)
                {
                    float4 a = SAMPLE_TEXTURE2D(_Map, sampler_Map, uv * 2); nt = normalize(float3((a.xy * 2 - 1) * 0.8, 1)); s.albedo *= 0.82 + 0.24 * a.a;
                }
                else if (kind == 4)
                {
                    // Silicon cells under glass: thin silver fingers, two bus bars, the blue of the coat shifting as you move.
                    float2 cell = frac(uv / float2(0.1225, 0.134)), line_ = abs(cell - 0.5); float wide = fwidth(uv.x) / 0.1225;
                    float bars = saturate(1 - abs(line_.x - 0.22) / max(0.012, wide)) * saturate(0.012 / max(0.012, wide) + 0.3), gap = smoothstep(0.485, 0.495, max(line_.x, line_.y));
                    float fingers = saturate(1 - abs(frac(uv.y / 0.004) - 0.5) * 4) * saturate(1.5 - fwidth(uv.y) / 0.0015);
                    float cosine = saturate(dot(ng, view)); float3 film = Film(62 + 16 * Noise(own * 3.7) + 5 * floor(Noise(floor(own * 8.1)) * 4), cosine);
                    s.albedo = lerp(_BaseColor.rgb * 0.5 + film * float3(0.035, 0.05, 0.16), float3(0.45, 0.45, 0.47), saturate(bars * 0.8 + fingers * 0.22)); s.albedo = lerp(s.albedo, 0.015, gap);
                    s.metallic = 0.25 + 0.5 * bars; s.smoothness = 0.55; s.clearCoatMask = 1; s.clearCoatSmoothness = 0.95;
                }
                else if (kind == 5)
                {
                    float2 w = uv / 0.040; float4 wire = SAMPLE_TEXTURE2D(_Map, sampler_Map, w); float small = max(length(ddx(w)), length(ddy(w)));
                    float far = saturate(max(small * 5 - 0.35, _Speed * 1.4 - 0.2));       // finer than a pixel, or spinning: an even grey
                    cover = lerp(wire.a, 1, far); cover = saturate((cover - 0.5) / max(fwidth(cover), 0.08) + 0.5);
                    nt = normalize(float3((wire.xy * 2 - 1) * (1 - far), 0.8)); s.albedo *= lerp(0.45 + 0.75 * wire.b, 0.50, far); s.smoothness *= lerp(1, 0.6, far);
                    clip(cover - 0.02); if (facing < 0) s.occlusion *= 0.45;
                }
                else if (kind == 8)
                {
                    float4 print = SAMPLE_TEXTURE2D(_Map, sampler_Map, uv); s.albedo = print.rgb * print.rgb * (0.9 + 0.2 * broad); cover = print.a; wear = 0.5; stain = 0.5; edge = corner = 0;
                }
                else if (kind == 9) { cover = _Speed * 0.80 * smoothstep(0, 0.04, uv.y) * smoothstep(1, 0.94, uv.y); s.albedo *= 0.55 + 0.35 * uv.y; clip(cover - 0.004); }

                float3 n = normalize(t * nt.x + b * nt.y + ng * nt.z);

                // Paint and coatings rubbed off the outer edges, down to bare metal.
                float bare = _Worn * saturate(smoothstep(0.45, 0.78, edge + (wear.r - 0.5) * 0.55 + wear.g * 0.25) + wear.g * 0.5 * smoothstep(0.4, 0.85, stain.r));
                s.albedo = lerp(s.albedo, float3(0.60, 0.59, 0.57), bare); s.metallic = lerp(s.metallic, 0.9, bare); s.smoothness = lerp(s.smoothness, 0.58, bare); s.clearCoatMask *= 1 - bare;

                // Dust: thrown up by the wheels, blown onto the back, settled on top, packed into corners.
                float dirt = _MarsRover.w, high = i.world.y - _MarsRover.y;
                float thrown = exp(-max(0, high - 0.15) / 0.50), settled = smoothstep(0.35, 0.95, n.y), behind = saturate(-dot(ng, _MarsRoverAhead.xyz)) * saturate(1.7 - high * 0.55);
                float loose = dirt * (1.05 * thrown + 0.50 * settled + 0.40 * behind + 0.45 * corner + 0.35 * (1 - open) + 0.30 * dirt);
                float dust = _Dust * saturate(smoothstep(0.22, 1.10, loose * 1.25 + (broad - 0.5) * 0.75 * saturate(dirt * 4) + (fine - 0.5) * 0.40 * saturate(dirt * 4) - edge * 0.35));
                float3 dustColour = float3(0.34, 0.145, 0.085) * (0.82 + 0.36 * fine);
                s.albedo = lerp(s.albedo, dustColour, dust * 0.86); s.smoothness *= 1 - dust * 0.85; s.metallic *= 1 - dust; s.clearCoatMask *= 1 - dust; s.emission *= 1 - dust * 0.45;
                n = normalize(lerp(n, ng, dust * 0.6));

                InputData d = (InputData)0;
                d.positionWS = i.world; d.normalWS = n; d.viewDirectionWS = view; d.shadowCoord = TransformWorldToShadowCoord(i.world); d.fogCoord = i.own.w;
                d.bakedGI = SampleSH(n); d.normalizedScreenSpaceUV = GetNormalizedScreenSpaceUV(i.positionCS); d.shadowMask = half4(1, 1, 1, 1);
                float3 sun = _MainLightColor.rgb * saturate(_MainLightPosition.y);
                d.bakedGI += outside * saturate(0.55 - 0.45 * n.y) * sun * float3(0.13, 0.062, 0.042);     // warm light off the ground
                Light light = GetMainLight(d.shadowCoord);

                UNITY_BRANCH if (kind == 6 || kind == 7)
                {
                    float cosine = saturate(dot(ng, view)), f = 0.05 + 0.95 * pow(1 - cosine, 5), smudge = saturate(wear.r * 0.6 + stain.r * 0.5 - 0.35);
                    float3 r = reflect(-view, ng), mirror = lerp(GlossyEnvironmentReflection(r, i.world, 0.10, 1.0, d.normalizedScreenSpaceUV), MarsSurroundings(i.world, r, _MarsRover.xyz, 1.5, 2.5), outside);
                    float rs = saturate(dot(r, light.direction)); float3 glint = light.color * light.shadowAttenuation * (pow(rs, 2200) * 30 + pow(rs, 160) * (0.4 + 1.8 * smudge));
                    #if defined(_ADDITIONAL_LIGHTS)
                    uint many = GetAdditionalLightsCount(); for (uint k = 0; k < many && k < 4; k++) { Light lamp = GetAdditionalLight(k, i.world); glint += lamp.color * lamp.distanceAttenuation * pow(saturate(dot(r, lamp.direction)), 500) * 2; }
                    #endif
                    float3 lit = dustColour * (d.bakedGI + light.color * light.shadowAttenuation * saturate(dot(ng, light.direction)) * 0.32);
                    float3 colour; float a;
                    if (kind == 7) { colour = (mirror + glint) * lerp(_BaseColor.rgb, 1, f * 0.8) * (1 - 0.15 * smudge); a = 1; colour = lerp(colour, lit, dust * 0.5); }
                    else
                    {
                        float3 film = lerp(float3(1, 1, 1), Film(118 + 22 * broad, cosine) * 1.7 + 0.15, 0.65);      // the sun-shield coating: straw to violet at a slant
                        float veil = saturate(dust * 0.42 + smudge * 0.05 * dirt); float3 mirrorish = (mirror * (f * 1.05 + 0.05 * _Tint) + glint) * film;
                        a = saturate(_Tint + f * 0.7); colour = _BaseColor.rgb * _Tint * d.bakedGI + mirrorish; colour = lerp(colour, lit, veil); a = lerp(a, 1, veil);
                    }
                    colour += _EmissionColor.rgb * _Tint;
                    return half4(lerp(unity_FogColor.rgb * a, colour, ComputeFogIntensity(i.own.w)), a);
                }

                half4 color = UniversalFragmentPBR(d, s);
                if (kind == 1 || kind == 3)
                {
                    float3 more = kind == 1 ? Brushed(n, t, view, light, s.albedo) * (1 - dust) : Fuzz(n, view, light.direction) * light.color * light.shadowAttenuation * 0.30;
                    #if defined(_ADDITIONAL_LIGHTS)
                    uint count = GetAdditionalLightsCount();
                    for (uint k = 0; k < count && k < 4; k++) { Light lamp = GetAdditionalLight(k, i.world); more += kind == 1 ? Brushed(n, t, view, lamp, s.albedo) * (1 - dust) : Fuzz(n, view, lamp.direction) * lamp.color * lamp.distanceAttenuation * 0.30; }
                    #endif
                    color.rgb += more * open;
                }
                color.rgb = MixFog(color.rgb, i.own.w);
                return half4(color.rgb, cover);
            }
            ENDHLSL
        }
        Pass
        {
            Name "ShadowCaster"
            Tags { "LightMode" = "ShadowCaster" }
            ColorMask 0
            Cull [_Cull]
            HLSLPROGRAM
            #pragma vertex Vertex
            #pragma fragment Fragment
            #pragma multi_compile_vertex _ _CASTING_PUNCTUAL_LIGHT_SHADOW
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Shadows.hlsl"
            float3 _LightDirection, _LightPosition;
            float4 Vertex(Input v) : SV_POSITION
            {
                float3 world = Squeeze(TransformObjectToWorld(v.position.xyz)), to = _LightDirection;
                #if _CASTING_PUNCTUAL_LIGHT_SHADOW
                to = normalize(_LightPosition - world);
                #endif
                float4 p = TransformWorldToHClip(ApplyShadowBias(world, TransformObjectToWorldNormal(v.normal), to));
                #if UNITY_REVERSED_Z
                p.z = min(p.z, UNITY_NEAR_CLIP_VALUE);
                #else
                p.z = max(p.z, UNITY_NEAR_CLIP_VALUE);
                #endif
                return Solid(p);
            }
            half4 Fragment() : SV_Target { return 0; }
            ENDHLSL
        }
        Pass
        {
            Name "DepthOnly"
            Tags { "LightMode" = "DepthOnly" }
            ColorMask R
            Cull [_Cull]
            HLSLPROGRAM
            #pragma vertex Vertex
            #pragma fragment Fragment
            float4 Vertex(Input v) : SV_POSITION { return Solid(TransformWorldToHClip(Squeeze(TransformObjectToWorld(v.position.xyz)))); }
            half Fragment(float4 p : SV_POSITION) : SV_Target { return p.z; }
            ENDHLSL
        }
        Pass
        {
            Name "DepthNormals"
            Tags { "LightMode" = "DepthNormals" }
            Cull [_Cull]
            HLSLPROGRAM
            #pragma vertex Vertex
            #pragma fragment Fragment
            struct Vary { float4 positionCS : SV_POSITION; float3 normal : TEXCOORD0; };
            Vary Vertex(Input v) { Vary o; o.positionCS = Solid(TransformWorldToHClip(Squeeze(TransformObjectToWorld(v.position.xyz)))); o.normal = TransformObjectToWorldNormal(v.normal); return o; }
            half4 Fragment(Vary i) : SV_Target { return half4(NormalizeNormalPerPixel(i.normal), 0); }
            ENDHLSL
        }
    }
}
