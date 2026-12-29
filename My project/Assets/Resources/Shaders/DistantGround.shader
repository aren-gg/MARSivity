// The 200 m ground out to the horizon (MarsChunkMeshJob): flat facets, coloured per corner and varied like the
// near ground. Matte.
Shader "Mars/DistantGround"
{
    SubShader
    {
        Tags { "RenderType" = "Opaque" "RenderPipeline" = "UniversalPipeline" "UniversalMaterialType" = "Lit" }
        Pass
        {
            Name "ForwardLit"
            Tags { "LightMode" = "UniversalForward" }
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #define _SPECULARHIGHLIGHTS_OFF 1
            #define _ENVIRONMENTREFLECTIONS_OFF 1
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE _MAIN_LIGHT_SHADOWS_SCREEN
            #pragma multi_compile _ _ADDITIONAL_LIGHTS_VERTEX _ADDITIONAL_LIGHTS
            #pragma multi_compile _ _LIGHT_LAYERS
            #pragma multi_compile _ _FORWARD_PLUS
            #pragma multi_compile_fragment _ _ADDITIONAL_LIGHT_SHADOWS
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH
            #pragma multi_compile_fragment _ _SCREEN_SPACE_OCCLUSION
            #pragma multi_compile_fragment _ _LIGHT_COOKIES
            #pragma multi_compile_fog
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
            #include "MarsGround.hlsl"
            struct Attributes { float4 position : POSITION; float3 normal : NORMAL; half4 color : COLOR; };
            struct Varyings
            {
                float4 position : SV_POSITION; half3 color : COLOR; float3 world : TEXCOORD0;
                half3 normal : TEXCOORD1; half4 vertexLightFog : TEXCOORD2;
            };

            Varyings vert(Attributes a)
            {
                Varyings v;
                v.world = TransformObjectToWorld(a.position.xyz);
                v.position = TransformWorldToHClip(v.world);
                v.normal = TransformObjectToWorldNormal(a.normal);
                v.color = SRGBToLinear(a.color.rgb);
                v.vertexLightFog = half4(VertexLighting(v.world, v.normal), ComputeFogFactor(v.position.z));
                return v;
            }

            half4 frag(Varyings v) : SV_Target
            {
                InputData i = (InputData)0;
                i.positionWS = v.world;
                i.positionCS = v.position;
                i.normalWS = normalize(v.normal);
                i.viewDirectionWS = GetWorldSpaceNormalizeViewDir(v.world);
                i.shadowCoord = TransformWorldToShadowCoord(v.world);
                i.vertexLighting = v.vertexLightFog.rgb;
                i.bakedGI = SampleSH(i.normalWS);
                i.normalizedScreenSpaceUV = GetNormalizedScreenSpaceUV(v.position);
                i.shadowMask = 1;
                half4 c = UniversalFragmentPBR(i, MarsGroundVary(v.color, v.world, i.normalWS), 0, half3(0, 0, 0), 0, 1, half3(0, 0, 0), 1);
                return half4(MixFog(c.rgb, v.vertexLightFog.w), 1);
            }
            ENDHLSL
        }
        UsePass "Universal Render Pipeline/Lit/ShadowCaster"
        UsePass "Universal Render Pipeline/Lit/DepthOnly"
        UsePass "Universal Render Pipeline/Lit/DepthNormals"
    }
}
