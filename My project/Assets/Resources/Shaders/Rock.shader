// The scattered rocks: dark basalt with baked breaks, cracks and bubble holes, close-up grain, and dust lying where it
// would settle. Shapes and textures come from tools/blender/mars_rocks.py, tiles of them from MarsRockBuilder.
Shader "Mars/Rock"
{
    Properties
    {
        [MainColor] _BaseColor("Fresh stone", Color) = (0.42, 0.35, 0.33, 1)
        [NoScaleOffset] _RockNormal("Which way the surface faces", 2D) = "grey" {}
        [NoScaleOffset] _RockMask("Openness, worn edges, holes", 2D) = "white" {}
        [NoScaleOffset] _RockGrain("Grain", 2D) = "grey" {}
        _ClearCoatMask("Dust on top", Range(0, 1)) = 0.8
        _BumpScale("Grain depth", Range(0, 2)) = 0.8
        _Smoothness("Smoothness", Range(0, 1)) = 0.3

        // Lit's own material layout is kept so that its shadow and depth passes can be used as they are.
        [HideInInspector] _BaseMap("", 2D) = "white" {}
        [HideInInspector] _Cutoff("", Float) = 0.5
        [HideInInspector] _Cull("", Float) = 2
    }
    SubShader
    {
        Tags { "RenderType" = "Opaque" "RenderPipeline" = "UniversalPipeline" "UniversalMaterialType" = "Lit" "IgnoreProjector" = "True" }
        LOD 300
        Pass
        {
            Name "ForwardLit"
            Tags { "LightMode" = "UniversalForward" }
            HLSLPROGRAM
            #pragma target 3.0
            #pragma vertex RockVertex
            #pragma fragment RockFragment
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE _MAIN_LIGHT_SHADOWS_SCREEN
            #pragma multi_compile _ _ADDITIONAL_LIGHTS_VERTEX _ADDITIONAL_LIGHTS
            #pragma multi_compile_fragment _ _ADDITIONAL_LIGHT_SHADOWS
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH
            #pragma multi_compile_fragment _ _SCREEN_SPACE_OCCLUSION
            #pragma multi_compile_fragment _ _LIGHT_COOKIES
            #pragma multi_compile _ _LIGHT_LAYERS
            #pragma multi_compile _ _FORWARD_PLUS
            #pragma multi_compile_fog
            #include "Packages/com.unity.render-pipelines.universal/Shaders/LitInput.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
            #include "MarsGround.hlsl"
            #include "Assets/MarsWeather/Shaders/MarsLamps.hlsl"

            TEXTURE2D(_RockNormal); SAMPLER(sampler_RockNormal);
            TEXTURE2D(_RockMask); TEXTURE2D(_RockGrain); SAMPLER(sampler_RockGrain);
            TEXTURE3D(_MarsNoise); SAMPLER(sampler_MarsNoise);      // OutpostAtmosphere
            float _MarsSettled;    // dust a storm has left behind (MarsAir)

            float Noise(float3 p) { float3 i = floor(p), f = p - i; f = f * f * (3 - 2 * f); return SAMPLE_TEXTURE3D_LOD(_MarsNoise, sampler_MarsNoise, (i + f + 0.5) / 32, 0).r; }

            struct RockInput
            {
                float4 positionOS : POSITION;
                float3 normalOS : NORMAL;
                float4 shape : TEXCOORD0;   // the point on the rock with its size evened out (z up), w which shape
                float4 rock : TEXCOORD1;    // metres above the ground, the rock's own random number, cos and sin of its turn
            };
            struct RockVaryings
            {
                float4 positionCS : SV_POSITION;
                float4 shape : TEXCOORD0;
                float4 rock : TEXCOORD1;
                float3 positionWS : TEXCOORD2;
                float4 normalFog : TEXCOORD3;
                float3 positionOS : TEXCOORD4;
            };

            RockVaryings RockVertex(RockInput v)
            {
                RockVaryings o;
                o.positionOS = v.positionOS.xyz;
                o.positionWS = TransformObjectToWorld(v.positionOS.xyz);
                o.positionCS = TransformWorldToHClip(o.positionWS);
                o.normalFog = float4(TransformObjectToWorldNormal(v.normalOS), ComputeFogFactor(o.positionCS.z));
                o.shape = v.shape; o.rock = v.rock;
                return o;
            }

            // Every direction from a rock's middle, laid out flat in its square: square_to_dir in mars_rocks.py, backwards.
            float2 RockSquare(float3 p, float shape)
            {
                float3 d = normalize(p);
                float2 q = d.xy / (sqrt(2 * max(1 + d.z, 0.02)) * 0.966);
                q = clamp(q * 0.5 + 0.5, 0.004, 0.996);
                float row = floor(shape / 4 + 0.01);
                return float2(shape - row * 4 + q.x, row + q.y) / float2(4, 2);
            }

            // The repeating grain laid on from three sides. rgb: push for the normal, tone in w; holes in hole.
            float4 Grain(float3 p, float3 weight, out float hole)
            {
                float4 x = SAMPLE_TEXTURE2D(_RockGrain, sampler_RockGrain, p.zy), y = SAMPLE_TEXTURE2D(_RockGrain, sampler_RockGrain, p.xz), z = SAMPLE_TEXTURE2D(_RockGrain, sampler_RockGrain, p.xy);
                float2 sx = x.rg * 2 - 1, sy = y.rg * 2 - 1, sz = z.rg * 2 - 1;
                hole = dot(float3(x.a, y.a, z.a), weight);
                return float4(float3(0, sx.y, sx.x) * weight.x + float3(sy.x, 0, sy.y) * weight.y + float3(sz.xy, 0) * weight.z, dot(float3(x.b, y.b, z.b), weight));
            }

            half4 RockFragment(RockVaryings v) : SV_Target
            {
                float2 at = RockSquare(v.shape.xyz, round(v.shape.w));
                float3 baked = SAMPLE_TEXTURE2D(_RockNormal, sampler_RockNormal, at).xyz * 2 - 1;
                float3 mask = SAMPLE_TEXTURE2D(_RockMask, sampler_RockNormal, at).rgb;
                float2 turn = normalize(v.rock.zw);
                float3 broadOS = normalize(float3(baked.x * turn.x - baked.z * turn.y, baked.y, baked.x * turn.y + baked.z * turn.x));
                float away = distance(v.positionWS, _WorldSpaceCameraPos), height = v.rock.x, own = v.rock.y;

                // Close-up grain, and finer grain closer still.
                float3 weight = pow(abs(broadOS), 4); weight /= weight.x + weight.y + weight.z;
                float3 place = v.positionOS + own * 17; float hole = 0, tone = 0.5; float3 push = 0;
                float near = saturate(1.5 - away / 40);
                UNITY_BRANCH if (near > 0)
                {
                    float4 g = Grain(place * 0.9, weight, hole); push = g.xyz * near; tone = lerp(0.5, g.w, near); hole *= near;
                    float close = saturate(1.6 - away / 5);
                    UNITY_BRANCH if (close > 0) { float h; float4 f = Grain(place * 4.3 + 0.37, weight, h); push += f.xyz * 0.6 * close; tone += (f.w - 0.5) * 0.7 * close; hole = max(hole, h * 0.7 * close); }
                }
                float3 n = normalize(TransformObjectToWorldNormal(normalize(broadOS + push * _BumpScale * 0.55)));
                float3 broad = normalize(TransformObjectToWorldNormal(broadOS));

                // Stone: no two rocks quite the same dark grey, stained by rust in patches, paler where edges have worn.
                float blotch = Noise(place * 1.9) * 0.6 + Noise(place * 6.1) * 0.4;
                float3 stone = _BaseColor.rgb * lerp(float3(0.80, 0.82, 0.88), float3(1.22, 1.08, 0.98), own);
                stone = lerp(stone, stone * float3(1.35, 0.92, 0.76), smoothstep(0.42, 0.75, blotch + (own - 0.5) * 0.3) * 0.75);
                stone *= 0.45 + 1.1 * tone;
                stone *= lerp(0.70, 1, mask.r) * lerp(0.72, 1.45, mask.g) * (1 - 0.45 * max(hole, mask.b));

                // Dust: thick on level faces, caught in hollows and holes, banked against the foot, and a pale band above
                // that where the soil once stood higher.
                float3 soil = MarsGroundVary(float3(0.36, 0.145, 0.105), v.positionWS, float3(0, 1, 0));
                float ragged = (blotch - 0.5) * 0.7 + (tone - 0.5) * 0.9;
                float lying = smoothstep(0.50, 0.95, broad.y + ragged * 0.8 + (0.5 - mask.g) * 0.5 + _MarsSettled * 0.35);
                float caught = saturate((1 - mask.r) * 1.5 + max(hole, mask.b) * 0.5) * smoothstep(-0.2, 0.5, broad.y) * 0.65;
                float film = 0.08 + 0.14 * blotch;
                float cover = saturate(max(max(lying, caught), film) * _ClearCoatMask * (1 + 0.4 * _MarsSettled));
                float bank = 1 - smoothstep(0.02, 0.09 + 0.30 * blotch * blotch, height + (tone - 0.5) * 0.08);
                float band = (1 - smoothstep(0.10, 0.20 + 0.22 * blotch, height)) * 0.45;
                float3 dust = lerp(float3(0.47, 0.235, 0.165), soil * 1.12, 0.35);
                float3 albedo = lerp(stone, dust, cover);
                albedo = lerp(albedo, dust, band * 0.7); albedo = lerp(albedo, soil, bank * 0.92);
                float dusty = saturate(max(max(lying * _ClearCoatMask, bank), band));
                n = normalize(lerp(n, broad, dusty * 0.55));

                SurfaceData s = (SurfaceData)0;
                s.albedo = albedo; s.alpha = 1; s.normalTS = float3(0, 0, 1);
                s.smoothness = _Smoothness * (0.6 + 0.8 * tone) * (1 - saturate(max(cover, dusty)) * 0.9);
                s.occlusion = mask.r * (1 - 0.6 * max(hole, mask.b)) * (0.8 + 0.2 * smoothstep(0, 0.25, height));

                InputData i = (InputData)0;
                i.positionWS = v.positionWS; i.positionCS = v.positionCS; i.normalWS = n;
                i.viewDirectionWS = GetWorldSpaceNormalizeViewDir(v.positionWS);
                #if defined(_MAIN_LIGHT_SHADOWS_SCREEN)
                i.shadowCoord = ComputeScreenPos(v.positionCS);
                #else
                i.shadowCoord = TransformWorldToShadowCoord(v.positionWS);
                #endif
                i.fogCoord = InitializeInputDataFog(float4(v.positionWS, 1), v.normalFog.w);
                i.bakedGI = SampleSH(n);
                i.normalizedScreenSpaceUV = GetNormalizedScreenSpaceUV(v.positionCS);
                i.shadowMask = half4(1, 1, 1, 1);
                // Sunlit ground throws warm light up at whatever hangs over it.
                float3 sun = _MainLightColor.rgb * saturate(_MainLightPosition.y);
                i.bakedGI += saturate(0.55 - 0.45 * n.y) * sun * float3(0.13, 0.062, 0.042);

                half4 color = UniversalFragmentPBR(i, s);
                color.rgb = MixFog(color.rgb, i.fogCoord);
                return half4(color.rgb, 1);
            }
            ENDHLSL
        }
        UsePass "Universal Render Pipeline/Lit/ShadowCaster"
        UsePass "Universal Render Pipeline/Lit/DepthOnly"
        UsePass "Universal Render Pipeline/Lit/DepthNormals"
    }
}
