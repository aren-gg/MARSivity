// The globe of light in the hub (HubHologram, Hologram.compute). While whole it is one unbroken relief map, worked out
// per pixel from the height data; shards that come loose carry their piece of the map with them and catch the light.
Shader "Mars/Hologram"
{
    Properties { _Side ("Cull", Float) = 2  _Strength ("Strength", Float) = 1 }
    SubShader
    {
        Tags { "RenderType" = "Transparent" "Queue" = "Transparent" "RenderPipeline" = "UniversalPipeline" }
        Pass
        {
            Tags { "LightMode" = "UniversalForward" }
            Blend One OneMinusSrcAlpha      // light, with a little shade behind it so that it reads in a lit room
            ZWrite Off
            Cull [_Side]
            HLSLPROGRAM
            #pragma target 4.5
            #pragma vertex vert
            #pragma fragment frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/DeclareDepthTexture.hlsl"

            struct Shard { float3 offset; float3 velocity; float angle; float spin; float heat; float wait; };
            StructuredBuffer<Shard> _Shards;
            TEXTURE2D(_Heights); SAMPLER(sampler_Heights);
            TEXTURE3D(_MarsNoise); SAMPLER(sampler_MarsNoise);
            CBUFFER_START(UnityPerMaterial)
            float4x4 _Turn;
            float4 _Site;          // direction of the base on the globe
            float4 _Ghost;         // a colour-split copy during a glitch: its colour, and how far it stands aside; no colour for the picture itself
            float _Side, _Strength, _Radius, _Broken, _Power, _Glitch, _Front;
            CBUFFER_END

            struct Attributes { float4 position : POSITION; float3 centre : NORMAL; float4 data : TEXCOORD0; };   // data: corner, shard, plate, is core
            struct Varyings
            {
                float4 position : SV_POSITION;
                float3 on : TEXCOORD0;             // where on the globe, before it turned
                float3 world : TEXCOORD1;
                float3 normal : TEXCOORD2;         // of the smooth globe, turned with the shard
                float3 corner : TEXCOORD3;
                nointerpolation float4 shard : TEXCOORD4;   // how loose, heat, plate, core
                float scan : TEXCOORD5;
            };

            float3 Spin(float3 v, float3 axis, float a)
            {
                float s, c; sincos(a, s, c);
                return v * c + cross(axis, v) * s + axis * dot(axis, v) * (1 - c);
            }

            float Chance(float a, float b) { return frac(sin(a * 12.9898 + b * 78.233) * 43758.5453); }

            Varyings vert(Attributes a)
            {
                Shard s = _Shards[(uint)(a.data.y + 0.5)];
                Varyings v;
                float k = a.data.z * 97;      // a plate tumbles as one
                float3 axis = normalize(frac(sin(float3(k, k + 0.3, k + 0.7) * 12.9898) * 43758.5453) - 0.5 + 1e-4);
                float loose = saturate(length(s.offset) * 9);
                float shrink = 1 - 0.45 * saturate(length(s.offset) * 0.8) * (0.4 + 0.6 * a.data.z);
                float3 corner = Spin((a.position.xyz - a.centre) * shrink, axis, s.angle);
                float3 middle = mul((float3x3)_Turn, a.centre);

                // Switching on, the globe is drawn from the bottom up: shards arrive small, from the beam in the middle.
                float early = saturate((middle.y + 0.10 * (Chance(a.data.y, 1) - 0.5) - _Front) / 0.30);
                corner *= 1 - early;
                middle *= 1 - 0.35 * early * early;

                // A bad signal: whole slices of the picture jump aside for a moment.
                float beat = floor(_Time.y * 22), slice = floor(middle.y * 8 + Chance(beat, 3) * 5);
                float jump = step(0.62, Chance(slice, beat)) * (Chance(slice, beat + 9) - 0.5) * 0.30;
                float3 aside = mul((float3x3)GetWorldToObjectMatrix(), UNITY_MATRIX_V[0].xyz) * ((jump + _Ghost.w) * _Glitch);

                float3 at = middle + mul((float3x3)_Turn, corner) + s.offset + aside;
                v.on = a.position.xyz;
                v.world = TransformObjectToWorld(at);
                v.normal = TransformObjectToWorldNormal(mul((float3x3)_Turn, Spin(normalize(a.position.xyz), axis, s.angle)));
                v.position = TransformWorldToHClip(v.world);
                int c = (int)(a.data.x + 0.5);
                v.corner = float3(c == 0, c == 1, c == 2);
                v.shard = float4(loose, s.heat, a.data.z, a.data.w);
                v.scan = at.y;
                return v;
            }

            float Height(float2 uv, float lod) { return SAMPLE_TEXTURE2D_LOD(_Heights, sampler_Heights, uv, lod).r * 65.535 - 10; }   // km

            float Lines(float x, float width)      // thin lines at whole numbers, an even width on screen
            {
                float w = max(fwidth(x), 1e-5);
                return saturate(width + 0.5 - abs(frac(x - 0.5) - 0.5) / w) * saturate(1.4 - w * 2.2);
            }

            half4 frag(Varyings v, half facing : VFACE) : SV_Target
            {
                float3 view = normalize(_WorldSpaceCameraPos - v.world), n = normalize(v.normal), d = normalize(v.on);
                float loose = v.shard.x, heat = v.shard.y, facingEye = abs(dot(n, view));
                float3 cw = max(fwidth(v.corner), 1e-5);
                float3 e = v.corner / cw; float seam = saturate(1.6 - min(e.x, min(e.y, e.z)));
                float3 colour; float solid;

                if (v.shard.w > 0.5)               // the core: molten iron, slowly turning over
                {
                    float3 q = d * 3; q.y += _Time.y * 0.12;
                    float3 i = floor(q), f = q - i; f = f * f * (3 - 2 * f);
                    float a = SAMPLE_TEXTURE3D_LOD(_MarsNoise, sampler_MarsNoise, (i + f + 0.5) / 32, 0).r;
                    q = d * 9 - _Time.y * 0.15 + a * 2; i = floor(q); f = q - i; f = f * f * (3 - 2 * f);
                    float b = SAMPLE_TEXTURE3D_LOD(_MarsNoise, sampler_MarsNoise, (i + f + 0.5) / 32, 0).r;
                    float melt = a * 0.6 + b * 0.4;
                    colour = lerp(float3(0.42, 0.05, 0.015), float3(1.5, 0.62, 0.16), smoothstep(0.3, 0.75, melt)) * (0.35 + 0.65 * facingEye);
                    solid = 0.75;
                    colour *= 0.22 + 0.78 * saturate(_Broken * 1.3 + loose);      // hidden under the crust until it opens
                    solid *= 0.3 + 0.7 * saturate(_Broken * 1.3 + loose);
                }
                else
                {
                    float2 uv = float2(atan2(d.z, d.x) / 6.2831853, 0.5 + asin(clamp(d.y, -1, 1)) / 3.14159265);
                    float lod = max(0, log2(length(fwidth(d)) * 1440 / 6.2831853 + 1e-4) - 0.3);
                    float round_ = max(0.05, sqrt(1 - d.y * d.y));
                    float2 px = float2(1.0 / 1440, 1.0 / 720) * exp2(lod);
                    float h = Height(uv, lod), hx = Height(uv + float2(px.x / round_, 0), lod), hy = Height(uv + float2(0, px.y), lod);
                    float2 slope = float2(hx - h, hy - h) / exp2(lod * 0.6);
                    float relief = clamp(1 + slope.x * 0.85 - slope.y * 0.7, 0.12, 3);

                    float t = saturate((h + 6) / 14);                                  // lowlands teal, highlands rust, peaks pale
                    colour = lerp(float3(0.006, 0.055, 0.085), float3(0.24, 0.062, 0.020), smoothstep(0.12, 0.62, t));
                    colour = lerp(colour, float3(0.62, 0.36, 0.19), smoothstep(0.66, 1.0, t)) * relief;
                    // The drawn lines are brighter than white, so they bloom; the map between them stays dark enough to read.
                    float contour = max(Lines(h / 2, 0.35) * 0.12, Lines((h + 0.001) / 6, 0.45) * lerp(1, 0.25, smoothstep(0.35, 0.55, t)));   // craters on the high ground stay quiet
                    colour += lerp(float3(0.02, 0.62, 0.85), float3(1.0, 0.36, 0.06), smoothstep(0.35, 0.41, t)) * contour * 4;
                    float grid = max(Lines(asin(clamp(d.y, -1, 1)) / 0.5235988, 0.2), Lines(atan2(d.z, d.x) / 0.5235988, 0.2) * smoothstep(0.12, 0.3, round_));
                    colour += float3(0.02, 0.50, 0.75) * grid * 2.2;

                    // Where this outpost stands: a ring that beats.
                    float away = acos(clamp(dot(d, _Site.xyz), -1, 1)), aw = fwidth(away), beat = frac(_Time.y * 0.55);
                    float ring = saturate(1.5 - abs(away - 0.035) / aw) + saturate(1.5 - abs(away - 0.035 - beat * 0.11) / aw) * (1 - beat) + saturate(1.5 - away / max(aw, 0.009));
                    colour += float3(1.6, 0.85, 0.22) * ring * (1 - loose);

                    float rim = pow(1 - facingEye, 3);
                    float lean = lerp(0.3, 1, smoothstep(1.2, 2.3, distance(_WorldSpaceCameraPos, TransformObjectToWorld(float3(0, 0, 0))) / _Radius));   // a wide bright rim would drown the room up close
                    colour += float3(0.02, 0.55, 0.80) * (rim * 0.9 + rim * rim * 8) * (1 - loose) * lean;
                    solid = 0.70 + 0.15 * rim;
                }

                // Loose pieces: bright broken edges, and a glint when a face swings through the light.
                float3 warm = lerp(float3(0.10, 0.62, 0.75), float3(1.1, 0.42, 0.10), saturate(heat * 1.2 - 0.25));
                float3 face = normalize(cross(ddx(v.world), ddy(v.world)));
                float glint = pow(saturate(abs(dot(face, normalize(view + float3(0.2, 1, 0.1))))), 24);
                colour += warm * (seam * (0.7 * heat + 0.25) + glint * 0.8) * loose;
                colour *= 1 + loose * 0.35;
                solid = lerp(solid, 0.5, loose);

                // Where the light meets something solid it gathers along the edge, and fades instead of being cut off.
                float gap = LinearEyeDepth(SampleSceneDepth(GetNormalizedScreenSpaceUV(v.position)), _ZBufferParams) - v.position.w;
                float touch = saturate(1 - gap / 0.10);
                colour += float3(0.05, 0.85, 1.15) * (touch * touch * 1.6 * (1 - loose));
                float soft = saturate(gap / 0.02);

                // The edge being drawn while the globe switches on.
                colour += float3(0.10, 1.3, 1.7) * (exp(-abs(v.scan - _Front) * 16) * step(_Front, _Radius * 1.25));

                // The projector draws it in lines, with one brighter line climbing; the picture wavers when the mains do.
                float line_ = v.scan * 95 - _Time.y * 1.5;
                colour *= 1 - 0.20 * (0.5 + 0.5 * sin(line_ * 6.2831853)) * saturate(1.5 - fwidth(line_) * 2.5);
                float climb = frac(_Time.y * 0.11) * 4 - 0.2;
                colour *= 1 + 0.8 * exp(-abs(v.scan - climb) * 22);
                float near_ = saturate((v.position.w - 0.35) * 2.2) * soft;                   // thins out in front of the eye
                float power = _Power * _Strength * near_;
                if (any(_Ghost.rgb > 0)) return half4(max(0, dot(colour, float3(0.3, 0.5, 0.2)) - 0.30) * _Ghost.rgb * power * _Glitch, 0);
                return half4(colour * power, saturate(solid) * near_ * saturate(_Power * 1.4) * (_Strength > 0.9 ? 1 : 0.5));
            }
            ENDHLSL
        }
    }
}
