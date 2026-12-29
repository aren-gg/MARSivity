// The Martian sky: butterscotch by day, a blue glow round the low Sun, and at night the stars, the Milky Way,
// Earth and the two moons. The properties are the weather's colours, which MarsSky.cs turns into this moment's sky.
Shader "MarsWeather/Atmosphere"
{
    Properties
    {
        _Horizon ("Horizon", Color) = (.80, .60, .51, 1)
        _Zenith ("Zenith", Color) = (.50, .36, .36, 1)
        _SunStrength ("Sun", Float) = 0.45
        _Heat ("Heat", Float) = 0
    }
    SubShader
    {
        Tags { "Queue" = "Background" "RenderType" = "Background" "RenderPipeline" = "UniversalPipeline" }
        Cull Off ZWrite Off
        Pass
        {
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "MarsSky.hlsl"
            struct Attributes { float4 position : POSITION; };
            struct Varyings { float4 position : SV_POSITION; float3 dir : TEXCOORD0; };
            CBUFFER_START(UnityPerMaterial)
            float4 _Horizon, _Zenith;
            float _SunStrength, _Heat;
            CBUFFER_END
            float4x4 _MarsToStars;                         // world direction to the fixed stars
            float4 _MarsPhobos, _MarsDeimos, _MarsEarth;   // xyz direction, w angular radius (radians)

            Varyings vert(Attributes a)
            {
                Varyings v;
                v.position = TransformObjectToHClip(a.position.xyz);
                v.dir = a.position.xyz;
                return v;
            }

            float3 Hash3(float3 p)
            {
                p = frac(p * float3(0.1031, 0.1030, 0.0973));
                p += dot(p, p.yxz + 33.33);
                return frac((p.xxy + p.yxx) * p.zyx);
            }

            float Noise(float3 p)
            {
                float3 i = floor(p), f = frac(p); f = f * f * (3 - 2 * f);
                float4 low = float4(Hash3(i).x, Hash3(i + float3(1, 0, 0)).x, Hash3(i + float3(0, 1, 0)).x, Hash3(i + float3(1, 1, 0)).x);
                float4 high = float4(Hash3(i + float3(0, 0, 1)).x, Hash3(i + float3(1, 0, 1)).x, Hash3(i + float3(0, 1, 1)).x, Hash3(i + 1).x);
                float4 z = lerp(low, high, f.z);
                float2 y = lerp(z.xy, z.zw, f.y);
                return lerp(y.x, y.y, f.x);
            }

            // One star at most per cell of a cube round the viewer. Faint ones far outnumber bright ones.
            float3 Stars(float3 s, float cells, float chance, float faintness, float pixel)
            {
                float3 a = abs(s);
                float3 q = a.x > a.y && a.x > a.z ? float3(s.yz / a.x, s.x > 0 ? 1 : 2) : a.y > a.z ? float3(s.xz / a.y, s.y > 0 ? 3 : 4) : float3(s.xy / a.z, s.z > 0 ? 5 : 6);
                float2 cell = floor(q.xy * cells);
                float3 h = Hash3(float3(cell + 200, q.z * 71 + cells)), k = Hash3(float3(cell + 431, q.z * 37 + cells));
                if (k.x > chance) return 0;
                float away = length(q.xy * cells - cell - 0.5 - (h.xy - 0.5) * 0.7) / cells * dot(a, a / max(a.x, max(a.y, a.z))) ;
                float bright = pow(h.z, faintness);
                float radius = pixel * (0.9 + bright * 0.9);
                float3 tint = lerp(float3(1.0, 0.80, 0.62), float3(0.72, 0.84, 1.0), k.y);
                return tint * bright * smoothstep(radius, radius * 0.2, away);
            }

            // A moon or planet: a small ball lit from the Sun's side.
            float4 Ball(float3 d, float4 body, float3 colour, float pixel)
            {
                float radius = max(body.w, pixel);
                float3 off = d - body.xyz * dot(d, body.xyz);
                float r = length(off) / radius;
                if (dot(d, body.xyz) < 0 || r > 1.3) return 0;
                float3 normal = off / radius - body.xyz * sqrt(saturate(1 - r * r));
                float lit = body.w > pixel ? saturate(dot(normal, _MarsSun.xyz) * 1.5) + 0.04 : 1;
                return float4(colour * lit, smoothstep(1.15, 0.85, r));
            }

            // Thin water ice high up, combed out by the wind. x how thick.
            float Ice(float3 d)
            {
                float2 p = d.xz / (d.y + 0.10);
                float along = dot(p, float2(0.94, 0.34)) - _MarsAir.w, across = dot(p, float2(-0.34, 0.94));
                float bend = Noise(float3(along * 0.7, across * 0.7, 3)) * 1.6;
                float3 q = float3(along * 0.55, across * 2.0 + bend, _MarsAir.w * 3);
                float wisps = Noise(q) * 0.5 + Noise(q * float3(2.1, 2.7, 1) + 7) * 0.28 + Noise(q * float3(4.7, 7.1, 1) + 19) * 0.14 + Noise(q * float3(9, 17, 1)) * 0.08;
                float field = Noise(float3(along * 0.35 + 5, across * 0.35, 9));   // clear stretches between the banks
                return smoothstep(0.42, 0.85, wisps) * smoothstep(0.25, 0.7, field) * smoothstep(0.02, 0.22, d.y);
            }

            float _MarsAurora;   // solar storm strength (MarsStormFront)

            // Mars has no global magnetic field, so its aurora is a glow over the whole sky, with patches where
            // the crust is magnetised. Curtains here, faint, so that it moves.
            float3 Aurora(float3 d)
            {
                float2 p = d.xz / (d.y + 0.22);
                float fold = Noise(float3(p * 0.55, _Time.y * 0.03)) * 3.0;
                float line_ = p.x * 0.8 + p.y * 0.5 + fold;
                float curtain = pow(1 - abs(Noise(float3(line_ * 1.6, 2, _Time.y * 0.05)) * 2 - 1), 3);
                float rays = 0.55 + 0.45 * Noise(float3(line_ * 9, d.y * 2, _Time.y * 0.35));
                float patches = smoothstep(0.35, 0.75, Noise(float3(p * 0.4 + 9, _Time.y * 0.02)));
                float low = smoothstep(0.02, 0.22, d.y), high = smoothstep(0.95, 0.30, d.y);
                float3 c = lerp(float3(0.10, 0.85, 0.52), float3(0.42, 0.25, 0.95), smoothstep(0.22, 0.70, d.y));
                return c * low * (curtain * rays * patches * high * 0.55 + 0.035);
            }

            half4 frag(Varyings v) : SV_Target
            {
                float3 d = normalize(v.dir);
                d.y += sin(d.x * 110 + _Time.y * 1.8) * sin(d.z * 63 + _Time.y) * 0.002 * _Heat;   // heat shimmer
                float3 c = MarsSkyColor(d);
                float above = smoothstep(-0.01, 0.0, d.y);
                float pixel = 2 / (abs(UNITY_MATRIX_P._m11) * _ScreenParams.y);   // radians across one pixel, mid screen

                float night = _MarsSunGlow.w * above;
                if (night > 0.001)
                {
                    float clear = night * smoothstep(0.0, 0.35, d.y);   // the dust near the horizon hides the fainter stars
                    float3 s = mul((float3x3)_MarsToStars, d);
                    float3 stars = Stars(s, 42, 0.45, 5, pixel) * 1.1 + Stars(s, 13, 0.16, 1.6, pixel) * 2.2;
                    float across = dot(s, normalize(float3(-0.87, -0.20, 0.46)));
                    float band = exp(-across * across * 26);
                    float cloud = Noise(s * 6) * 0.45 + Noise(s * 17) * 0.3 + Noise(s * 43) * 0.15 + Noise(s * 97) * 0.10;
                    float lane = smoothstep(0.62, 0.40, Noise(s * 7 + 9) * 0.6 + Noise(s * 19) * 0.4) * exp(-across * across * 220);
                    float3 galaxy = lerp(float3(0.30, 0.34, 0.52), float3(0.62, 0.50, 0.44), cloud) * band * cloud * cloud * (1 - 0.8 * lane) * 0.10;
                    galaxy += Stars(s, 110, 0.8, 3, pixel) * band * cloud * (1 - lane) * 0.45;   // countless faint stars
                    c += (stars + galaxy) * clear;
                    float4 ball = Ball(d, _MarsDeimos, float3(1.0, 0.92, 0.82) * 1.4, pixel * 1.5); c = lerp(c, ball.rgb, ball.a * night);
                    ball = Ball(d, _MarsEarth, float3(0.70, 0.86, 1.0) * 2.4, pixel * 1.7); c = lerp(c, ball.rgb, ball.a * night);
                    ball = Ball(d, _MarsPhobos, float3(0.62, 0.55, 0.50) * (0.8 + 0.5 * Noise(d * 420)), pixel); c = lerp(c, ball.rgb, ball.a * night);
                }

                if (_MarsAurora > 0.01) c += Aurora(d) * _MarsAurora * (0.05 + 0.95 * night);   // by day hardly anything shows

                if (_MarsAir.x > 0.01 && d.y > 0.02)
                {
                    float ice = Ice(d) * _MarsAir.x, ahead = saturate(dot(d, _MarsSun.xyz));
                    float level = dot(MarsSkyColor(normalize(float3(d.x, 0.25, d.z))), 0.3333);
                    float3 lit = level * lerp(float3(1.35, 1.24, 1.16), float3(1.25, 1.45, 1.85), _MarsSun.w) * (1 + 0.6 * ahead * ahead);
                    c = lerp(c, lit, ice * 0.36);
                }

                float fromSun = length(cross(d, _MarsSun.xyz));
                float disk = dot(d, _MarsSun.xyz) > 0 ? smoothstep(_MarsSunGlow.z + pixel, _MarsSunGlow.z - pixel, fromSun) : 0;
                c += disk * above * _MarsSunGlow.y * lerp(float3(9.0, 7.6, 5.6), float3(2.6, 3.1, 3.6), _MarsSun.w);
                return half4(c, 1);
            }
            ENDHLSL
        }
    }
}
