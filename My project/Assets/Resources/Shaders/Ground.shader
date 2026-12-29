// The 1 m ground round the outpost: URP's terrain shader with two additions. Colour drifts across the land
// (MarsGround.hlsl), and the texture tiles are bent so their repeats do not line up. For at most four layers.
Shader "Mars/Ground"
{
    Properties
    {
        [HideInInspector] [ToggleUI] _EnableHeightBlend("EnableHeightBlend", Float) = 0.0
        _HeightTransition("Height Transition", Range(0, 1.0)) = 0.0
        // Layer count is passed down to guide height-blend enable/disable, due
        // to the fact that heigh-based blend will be broken with multipass.
        [HideInInspector] [PerRendererData] _NumLayersCount ("Total Layer Count", Float) = 1.0

        // set by terrain engine
        [HideInInspector] _Control("Control (RGBA)", 2D) = "red" {}
        [HideInInspector] _Splat3("Layer 3 (A)", 2D) = "grey" {}
        [HideInInspector] _Splat2("Layer 2 (B)", 2D) = "grey" {}
        [HideInInspector] _Splat1("Layer 1 (G)", 2D) = "grey" {}
        [HideInInspector] _Splat0("Layer 0 (R)", 2D) = "grey" {}
        [HideInInspector] _Normal3("Normal 3 (A)", 2D) = "bump" {}
        [HideInInspector] _Normal2("Normal 2 (B)", 2D) = "bump" {}
        [HideInInspector] _Normal1("Normal 1 (G)", 2D) = "bump" {}
        [HideInInspector] _Normal0("Normal 0 (R)", 2D) = "bump" {}
        [HideInInspector] _Mask3("Mask 3 (A)", 2D) = "grey" {}
        [HideInInspector] _Mask2("Mask 2 (B)", 2D) = "grey" {}
        [HideInInspector] _Mask1("Mask 1 (G)", 2D) = "grey" {}
        [HideInInspector] _Mask0("Mask 0 (R)", 2D) = "grey" {}
        [HideInInspector][Gamma] _Metallic0("Metallic 0", Range(0.0, 1.0)) = 0.0
        [HideInInspector][Gamma] _Metallic1("Metallic 1", Range(0.0, 1.0)) = 0.0
        [HideInInspector][Gamma] _Metallic2("Metallic 2", Range(0.0, 1.0)) = 0.0
        [HideInInspector][Gamma] _Metallic3("Metallic 3", Range(0.0, 1.0)) = 0.0
        [HideInInspector] _Smoothness0("Smoothness 0", Range(0.0, 1.0)) = 0.5
        [HideInInspector] _Smoothness1("Smoothness 1", Range(0.0, 1.0)) = 0.5
        [HideInInspector] _Smoothness2("Smoothness 2", Range(0.0, 1.0)) = 0.5
        [HideInInspector] _Smoothness3("Smoothness 3", Range(0.0, 1.0)) = 0.5

        // used in fallback on old cards & base map
        [HideInInspector] _MainTex("BaseMap (RGB)", 2D) = "grey" {}
        [HideInInspector] _BaseColor("Main Color", Color) = (1,1,1,1)

        [HideInInspector] _TerrainHolesTexture("Holes Map (RGB)", 2D) = "white" {}

        [ToggleUI] _EnableInstancedPerPixelNormal("Enable Instanced per-pixel normal", Float) = 1.0
    }

    SubShader
    {
        Tags { "Queue" = "Geometry-100" "RenderType" = "Opaque" "RenderPipeline" = "UniversalPipeline" "UniversalMaterialType" = "Lit" "IgnoreProjector" = "False" "TerrainCompatible" = "True" }
        Pass
        {
            Name "ForwardLit"
            Tags { "LightMode" = "UniversalForward" }
            HLSLPROGRAM
            #pragma target 3.0
            #pragma vertex SplatmapVert
            #pragma fragment GroundFragment
            #define _METALLICSPECGLOSSMAP 1
            #define _SMOOTHNESS_TEXTURE_ALBEDO_CHANNEL_A 1
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE _MAIN_LIGHT_SHADOWS_SCREEN
            #pragma multi_compile _ _ADDITIONAL_LIGHTS_VERTEX _ADDITIONAL_LIGHTS
            #pragma multi_compile _ _LIGHT_LAYERS
            #pragma multi_compile _ _FORWARD_PLUS
            #pragma multi_compile_fragment _ _ADDITIONAL_LIGHT_SHADOWS
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH
            #pragma multi_compile_fragment _ _SCREEN_SPACE_OCCLUSION
            #pragma multi_compile_fragment _ _LIGHT_COOKIES
            #pragma multi_compile_fog
            #pragma multi_compile_instancing
            #pragma instancing_options assumeuniformscaling nomatrices nolightprobe nolightmap
            #pragma shader_feature_local _NORMALMAP
            #pragma shader_feature_local _TERRAIN_INSTANCED_PERPIXEL_NORMAL
            #pragma shader_feature_local_fragment _TERRAIN_BLEND_HEIGHT
            #pragma shader_feature_local_fragment _MASKMAP
            #include "Packages/com.unity.render-pipelines.universal/Shaders/Terrain/TerrainLitInput.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
            #include "MarsGround.hlsl"

            float _GroundMetres;   // edge of the whole patch, set by MarsTerrainInset

            // Tiny crystals: one tilted face in each 2 cm of soil flashes when it lines up with the Sun and the eye.
            float Glints(float3 world, float3 view)
            {
                float away = distance(world, _WorldSpaceCameraPos);
                float low = saturate(_MainLightPosition.y * 8) * smoothstep(0.75, 0.25, _MainLightPosition.y);
                float near = smoothstep(16, 5, away) * low;
                if (near < 0.01) return 0;
                float2 cell = floor(world.xz * 50);
                float a = MarsGroundHash(cell), b = MarsGroundHash(cell + 77.7);
                float3 face = normalize(float3(a - 0.5, 0.55, b - 0.5));
                float line_up = dot(face, normalize(view + _MainLightPosition.xyz));
                float2 inside = frac(world.xz * 50) - 0.5;
                return near * smoothstep(0.985, 0.999, line_up) * step(0.6, MarsGroundHash(cell + 191)) * smoothstep(0.4, 0.1, length(inside));
            }

            half4 GroundPBR(InputData i, half3 albedo, half metallic, half3 specular, half smoothness, half occlusion, half3 emission, half alpha)
            {
                // On cliffs the texture seen from above would smear: bedrock is laid on from the sides instead.
                float cliff = smoothstep(0.88, 0.70, i.normalWS.y);
                if (cliff > 0.001)
                {
                    float scale = _Splat2_ST.x / max(_GroundMetres, 1);
                    float2 side = abs(i.normalWS.xz); side /= side.x + side.y;
                    half3 rock = SAMPLE_TEXTURE2D(_Splat2, sampler_Splat0, i.positionWS.zy * scale).rgb * side.x + SAMPLE_TEXTURE2D(_Splat2, sampler_Splat0, i.positionWS.xy * scale).rgb * side.y;
                    albedo = lerp(albedo, rock * half3(0.8, 0.72, 0.68), cliff);
                }
                emission += Glints(i.positionWS, i.viewDirectionWS) * _MainLightColor.rgb * MainLightRealtimeShadow(i.shadowCoord) * 1.6;
                return UniversalFragmentPBR(i, MarsGroundVary(albedo, i.positionWS, i.normalWS), metallic, specular, smoothness, occlusion, emission, alpha);
            }
            // URP's own terrain code follows, lit through GroundPBR.
            #define UniversalFragmentPBR GroundPBR
            #include "Packages/com.unity.render-pipelines.universal/Shaders/Terrain/TerrainLitPasses.hlsl"

            half4 GroundFragment(Varyings v) : SV_Target
            {
                float2 bend = MarsGroundBend(v.positionWS.xz) / max(_GroundMetres, 1);
                v.uvSplat01 += float4(bend * _Splat0_ST.xy, bend * _Splat1_ST.xy);
                v.uvSplat23 += float4(bend * _Splat2_ST.xy, bend * _Splat3_ST.xy);
                half4 color;
                SplatmapFragment(v, color);
                return color;
            }
            ENDHLSL
        }
        UsePass "Universal Render Pipeline/Terrain/Lit/ShadowCaster"
        UsePass "Universal Render Pipeline/Terrain/Lit/DepthOnly"
        UsePass "Universal Render Pipeline/Terrain/Lit/DepthNormals"
        UsePass "Universal Render Pipeline/Terrain/Lit/SceneSelectionPass"
    }
    Dependency "BaseMapShader" = "Hidden/Mars/Ground (Base Pass)"
    Dependency "BaseMapGenShader" = "Hidden/Universal Render Pipeline/Terrain/Lit (Basemap Gen)"
}
