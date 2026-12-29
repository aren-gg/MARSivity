// The astronaut's suit. Cloth: a ripstop weave up close, soft creases, and the pale sheen of its fuzz. Hard parts:
// clear lacquer, scratches, bare metal showing on worn edges. The gold visor mirrors the sky, the ground and your own
// shadow. Dust gathers on the boots and knees first, then on whatever faces up (_MarsSuitDust, AstronautRig).
// The mesh carries baked shading data in its vertex colours: r open sky, g sharp outer edges, b where dust sticks.
Shader "Mars/Suit"
{
    Properties
    {
        [MainTexture] _BaseMap("Albedo", 2D) = "white" {}
        [MainColor] _BaseColor("Color", Color) = (1,1,1,1)
        _Smoothness("Smoothness", Range(0, 1)) = 0.2
        _Metallic("Metallic", Range(0, 1)) = 0
        [HDR] _EmissionColor("Emission", Color) = (0,0,0)
        _EmissionMap("Emission", 2D) = "white" {}
        _BumpMap("Creases (normal, height)", 2D) = "bump" {}
        _DetailNormalMap("Weave (normal, height)", 2D) = "bump" {}
        _DetailMask("Wear: smudges, scratches, specks, stains", 2D) = "black" {}
        // Lit's own numbers, so its shadow and depth passes work as they are:
        _BumpScale("Creases", Range(0, 2)) = 1
        _DetailNormalMapScale("Cloth: weave and sheen", Range(0, 1)) = 1
        _ClearCoatMask("Lacquer", Range(0, 1)) = 0
        _ClearCoatSmoothness("Lacquer smoothness", Range(0, 1)) = 0.9
        _Parallax("Worn edges", Range(0, 1)) = 0
        _DetailAlbedoMapScale("Takes dust", Range(0, 1)) = 1
        _OcclusionStrength("Occlusion", Range(0, 1)) = 1
        [Toggle] _Surface("Mirror visor", Float) = 0
        [HideInInspector] _Cutoff("", Float) = 0.5
        [HideInInspector] _SpecColor("", Color) = (0.2, 0.2, 0.2)
        [HideInInspector] _MetallicGlossMap("", 2D) = "white" {}
        [HideInInspector] _OcclusionMap("", 2D) = "white" {}
        [HideInInspector] _DetailAlbedoMap("", 2D) = "linearGrey" {}
        [HideInInspector] _Cull("", Float) = 2
        [HideInInspector] _MainTex("", 2D) = "white" {}
        [HideInInspector] _Color("", Color) = (1,1,1,1)
    }
    SubShader
    {
        Tags { "RenderType" = "Opaque" "RenderPipeline" = "UniversalPipeline" "UniversalMaterialType" = "Lit" "IgnoreProjector" = "True" }
        Pass
        {
            Name "ForwardLit"
            Tags { "LightMode" = "UniversalForward" }
            HLSLPROGRAM
            #pragma target 3.0
            #pragma vertex SuitVertex
            #pragma fragment SuitFragment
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
            #include "Packages/com.unity.render-pipelines.universal/Shaders/LitInput.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
            #include "Assets/MarsWeather/Shaders/MarsSky.hlsl"
            #include "MarsRooms.hlsl"
            float _MarsSuitDust;    // 0 fresh from the airlock, 1 after a long day out
            float4 _MarsSuitFeet;   // where the wearer stands

            struct Input { float4 position : POSITION; float3 normal : NORMAL; float4 tangent : TANGENT; float2 uv : TEXCOORD0; float4 color : COLOR; };
            struct Vary { float4 positionCS : SV_POSITION; float2 uv : TEXCOORD0; float3 world : TEXCOORD1; float3 normal : TEXCOORD2; float4 tangent : TEXCOORD3; float4 baked : TEXCOORD4; float fog : TEXCOORD5; };

            Vary SuitVertex(Input v)
            {
                Vary o; VertexPositionInputs p = GetVertexPositionInputs(v.position.xyz); VertexNormalInputs n = GetVertexNormalInputs(v.normal, v.tangent);
                o.positionCS = p.positionCS; o.world = p.positionWS; o.normal = n.normalWS; o.tangent = float4(n.tangentWS, v.tangent.w * GetOddNegativeScale());
                o.uv = v.uv; o.baked = v.color; o.fog = ComputeFogFactor(p.positionCS.z);
                return o;
            }

            // What a mirror outdoors would show: sky above, sunlit sand below with the wearer's shadow on it, low hills between.
            float3 Surroundings(float3 from, float3 r)
            {
                float hill = 0.035 + 0.03 * sin(atan2(r.x, r.z) * 3 + 1) + 0.012 * sin(atan2(r.x, r.z) * 11);
                float3 toSun = _MainLightPosition.xyz, sun = _MainLightColor.rgb * saturate(toSun.y);
                float3 sky = MarsSkyColor(normalize(float3(r.x, max(r.y, 0.01), r.z)));
                float3 ambient = MarsSkyColor(float3(0, 1, 0));
                float3 ground = float3(0.36, 0.15, 0.10) * (sun / PI + ambient * 0.6);
                if (r.y < -0.02)
                {
                    float3 hit = from + r * (max(0.2, from.y - _MarsSuitFeet.y) / -r.y); float2 p = hit.xz - _MarsSuitFeet.xz;
                    float2 away = normalize(-toSun.xz + 1e-4); float along = dot(p, away), across = abs(dot(p, float2(-away.y, away.x)));
                    float len = 1.85 * length(toSun.xz) / max(0.08, toSun.y);
                    float shade = smoothstep(0.42, 0.18, across) * smoothstep(-0.3, 0.05, along) * smoothstep(len + 0.25, len - 0.1, along);
                    ground = lerp(ground, float3(0.36, 0.15, 0.10) * ambient * 0.5, shade * 0.9);
                    ground = lerp(sky, ground, exp(length(p) * -0.012));
                }
                float3 hills = lerp(ground * 0.75, sky, 0.45);
                float3 c = lerp(ground, hills, smoothstep(-0.03, 0.0, r.y));
                return lerp(c, sky, smoothstep(hill, hill + 0.012, r.y));
            }

            float3 Reorient(float3 a, float3 b) { a.z += 1; b.xy = -b.xy; return normalize(a * dot(a, b) / a.z - b); }   // lays one normal map over another

            // Light caught by the fuzz of the cloth, strongest at a glance ("Charlie" sheen).
            float Fuzz(float3 n, float3 v, float3 l)
            {
                float3 h = normalize(v + l); float nh = saturate(dot(n, h)), nl = saturate(dot(n, l)), nv = saturate(dot(n, v));
                float inv = 1 / 0.45, s = sqrt(max(0.0001, 1 - nh * nh));
                return (2 + inv) * pow(s, inv) / (2 * PI) * nl / (4 * (nl + nv - nl * nv) + 0.05);
            }

            half4 SuitFragment(Vary i, half facing : VFACE) : SV_Target
            {
                float open = i.baked.r, edge = i.baked.g, sticks = i.baked.b, cloth = _DetailNormalMapScale;
                float3 ng = normalize(i.normal) * (facing < 0 ? -1 : 1), view = GetWorldSpaceNormalizeViewDir(i.world);
                float near = saturate(1.6 - length(_WorldSpaceCameraPos - i.world) * 0.35);
                float2 uv = i.uv;
                float4 crease = SAMPLE_TEXTURE2D(_BumpMap, sampler_BumpMap, uv * 2), broad = SAMPLE_TEXTURE2D(_BumpMap, sampler_BumpMap, uv.yx * 0.63 + 0.37);
                float4 weave = SAMPLE_TEXTURE2D(_DetailNormalMap, sampler_BumpMap, uv / 0.024);
                float4 wear = SAMPLE_TEXTURE2D(_DetailMask, sampler_DetailMask, uv * 2.5), stain = SAMPLE_TEXTURE2D(_DetailMask, sampler_DetailMask, uv * 0.7 + 0.2);

                float3 nt = float3(0, 0, 1);
                float3 c1 = crease.xyz * 2 - 1, c2 = broad.yxz * 2 - 1; c1.xy *= _BumpScale; c2.xy *= _BumpScale * 0.9;
                nt = Reorient(normalize(c2), normalize(c1));
                float3 w = weave.xyz * 2 - 1; w.xy *= cloth * near; nt = Reorient(nt, normalize(w));
                float3 t = normalize(i.tangent.xyz - ng * dot(i.tangent.xyz, ng)), b = cross(ng, t) * i.tangent.w;
                float3 n = normalize(t * nt.x + b * nt.y + ng * nt.z);

                SurfaceData s = (SurfaceData)0;
                s.albedo = _BaseColor.rgb; s.alpha = 1; s.metallic = _Metallic; s.smoothness = _Smoothness; s.emission = _EmissionColor.rgb;
                float cavity = lerp(1, saturate(crease.a * 0.7 + broad.a * 0.5), 0.22 * _BumpScale * cloth);
                s.occlusion = lerp(1, open * cavity, _OcclusionStrength);
                // Cloth: threads shade each other; handled places go slightly grey.
                s.albedo *= lerp(1, 0.86 + 0.2 * weave.a, cloth * near) * (1 - cloth * 0.10 * smoothstep(0.45, 0.85, stain.r));
                s.albedo *= lerp(1, 0.82 + 0.18 * open, 1);
                s.smoothness *= lerp(1, 0.7 + 0.5 * wear.r, 0.8);
                // Hard parts: scratches, and paint rubbed off the edges down to aluminium.
                float bare = _Parallax * saturate(smoothstep(0.42, 0.75, edge + (wear.r - 0.5) * 0.55 + wear.g * 0.25) + wear.g * 0.55 * smoothstep(0.35, 0.8, stain.r));
                s.albedo = lerp(s.albedo, float3(0.62, 0.60, 0.58), bare); s.metallic = lerp(s.metallic, 0.85, bare); s.smoothness = lerp(s.smoothness, 0.55, bare);
                s.clearCoatMask = _ClearCoatMask * (1 - 0.4 * wear.g); s.clearCoatSmoothness = _ClearCoatSmoothness * (0.8 + 0.2 * wear.r);

                // Dust: ground into the boots and knees, then settling on top and in the folds.
                float loose = _MarsSuitDust * (sticks * 1.15 + 0.50 * smoothstep(0.0, 0.9, n.y) + 0.12 * _MarsSuitDust + 0.32 * (1 - open) + 0.22 * (1 - crease.a) * cloth);
                float dust = _DetailAlbedoMapScale * saturate(smoothstep(0.25, 1.35, loose * 1.35 + sticks * 0.30 + (stain.a - 0.5) * 0.9 + (wear.b - 0.5) * 0.5 - edge * 0.35));   // patchy, rubbed off the edges
                float3 dustColour = float3(0.34, 0.145, 0.085) * (0.85 + 0.3 * wear.b);
                s.albedo = lerp(s.albedo, dustColour, dust * 0.80);
                s.smoothness *= 1 - dust * 0.9; s.metallic *= 1 - dust; s.clearCoatMask *= 1 - dust; s.emission *= 1 - dust * 0.5;

                InputData d = (InputData)0;
                d.positionWS = i.world; d.normalWS = n; d.viewDirectionWS = view; d.shadowCoord = TransformWorldToShadowCoord(i.world); d.fogCoord = i.fog;
                d.bakedGI = SampleSH(n); d.normalizedScreenSpaceUV = GetNormalizedScreenSpaceUV(i.positionCS); d.shadowMask = half4(1, 1, 1, 1);
                float outside = Outdoors(i.world);
                float3 sun = _MainLightColor.rgb * saturate(_MainLightPosition.y);
                d.bakedGI += outside * saturate(0.55 - 0.45 * n.y) * sun * float3(0.13, 0.062, 0.042);     // warm light off the ground

                half4 color = UniversalFragmentPBR(d, s);

                if (cloth > 0)
                {
                    Light light = GetMainLight(d.shadowCoord);
                    float3 sheen = Fuzz(n, view, light.direction) * light.color * light.shadowAttenuation;
                    #if defined(_ADDITIONAL_LIGHTS)
                    uint count = GetAdditionalLightsCount();
                    for (uint k = 0; k < count && k < 4; k++) { Light lamp = GetAdditionalLight(k, i.world); sheen += Fuzz(n, view, lamp.direction) * lamp.color * lamp.distanceAttenuation; }
                    #endif
                    float glance = 1 - saturate(dot(n, view)); glance *= glance * glance;
                    color.rgb += cloth * lerp(float3(1, 1, 1), s.albedo, 0.5) * (sheen * 0.30 + d.bakedGI * glance * 0.30 * open) * (1 - dust * 0.6);
                }

                UNITY_BRANCH if (_Surface > 0.5)
                {
                    float3 nv = ng; float smudge = saturate(wear.r * 0.6 + stain.r * 0.5 - 0.35);
                    float3 r = reflect(-view, nv);
                    float3 mirror = lerp(GlossyEnvironmentReflection(r, i.world, 0.12, 1.0, d.normalizedScreenSpaceUV), Surroundings(i.world, r), outside);
                    Light light = GetMainLight(d.shadowCoord);
                    float rs = saturate(dot(r, light.direction));
                    mirror += light.color * light.shadowAttenuation * (pow(rs, 2600) * 40 + pow(rs, 160) * (0.5 + 2.2 * smudge) + pow(rs, 14) * 0.10 * smudge);
                    float f = pow(1 - saturate(dot(nv, view)), 5);
                    float3 film = lerp(_BaseColor.rgb * float3(1.02, 0.95, 0.85), 1, f * 0.8);
                    float3 inside = _BaseColor.rgb * 0.05 * (d.bakedGI + sun * 0.2);
                    color.rgb = lerp(mirror * film * (1 - 0.18 * smudge) + inside, dustColour * (d.bakedGI + sun * 0.3 * saturate(dot(n, _MainLightPosition.xyz))), saturate(dust * 0.35 + smudge * 0.10 * _MarsSuitDust + smoothstep(0.2, 0.9, edge) * 0.0));
                    color.rgb += _EmissionColor.rgb;
                }
                color.rgb = MixFog(color.rgb, i.fog);
                return half4(color.rgb, 1);
            }
            ENDHLSL
        }
        UsePass "Universal Render Pipeline/Lit/ShadowCaster"
        UsePass "Universal Render Pipeline/Lit/DepthOnly"
        UsePass "Universal Render Pipeline/Lit/DepthNormals"
    }
}
