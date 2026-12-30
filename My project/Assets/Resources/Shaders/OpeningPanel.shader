// One panel of the opening (MarsOpening): a picture taken in the game, in two layers that know how far away everything
// in them is. The camera really moves: each pixel is looked up where it would be seen from the new place, so what
// is near slides past what is far, and the far layer has what the foreground was hiding.
Shader "Mars/Opening Panel"
{
    Properties
    {
        [HideInInspector] _MainTex("Far, nearness in alpha", 2D) = "black" {}
        _Near("Foreground, cover in alpha", 2D) = "black" {}
        _NearDepth("Foreground nearness", 2D) = "black" {}
    }
    SubShader
    {
        Tags { "Queue" = "Transparent" "RenderType" = "Transparent" "IgnoreProjector" = "True" }
        Cull Off ZWrite Off ZTest [unity_GUIZTestMode] Blend SrcAlpha OneMinusSrcAlpha
        Pass
        {
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma target 3.0
            #include "UnityCG.cginc"
            sampler2D _MainTex, _Near, _NearDepth;
            float4 _Window;    // the part of the picture shown: x, y, width, height
            float4 _Move;      // the camera's place: right, up, ahead (metres); w: tan of half the view angle
            float4 _Range;     // split and nearest distance (metres), picture aspect, has a foreground
            float4 _Wipe;      // direction x, y, how far 0..1, softness
            float4 _Live;      // clock, dust, haze, fade
            float4 _Lamp;      // a blinking lamp: x, y in the picture, size, strength
            float4 _Size;      // panel size in pixels, corner radius, one pixel
            struct V { float4 p : SV_POSITION; float2 uv : TEXCOORD0; };
            V Vert(float4 p : POSITION, float2 uv : TEXCOORD0) { V o; o.p = UnityObjectToClipPos(p); o.uv = uv; return o; }

            float Hash(float2 p) { return frac(sin(dot(p, float2(127.1, 311.7))) * 43758.5453); }
            float Noise(float2 p)
            {
                float2 i = floor(p), f = frac(p); f = f * f * (3 - 2 * f);
                return lerp(lerp(Hash(i), Hash(i + float2(1, 0)), f.x), lerp(Hash(i + float2(0, 1)), Hash(i + 1), f.x), f.y);
            }
            // Where in the picture a point this near (1 / metres) is, if it is now seen at "at" (-1..1, y up).
            float2 From(float2 at, float nearness)
            {
                float2 lens = _Move.w * float2(_Range.z, 1);
                return at * (1 - _Move.z * nearness) + _Move.xy * nearness / lens;
            }
            float2 UV(float2 at) { return at * 0.5 + 0.5; }
            // How near the picture is, seen at "at": step away from the camera until its depth is met, then close in.
            float Meet(sampler2D depth, float4 channel, float2 at, float most)
            {
                float d = most, over = most;
                [loop] for (int k = 1; k <= 20; k++)
                {
                    if (dot(tex2Dlod(depth, float4(UV(From(at, d)), 0, 0)), channel) * most >= d) break;
                    over = d; d = most * (1 - k / 20.0);
                }
                for (int r = 0; r < 5; r++)
                {
                    float mid = 0.5 * (d + over);
                    if (dot(tex2Dlod(depth, float4(UV(From(at, mid)), 0, 0)), channel) * most >= mid) d = mid; else over = mid;
                }
                return d;
            }

            float4 Frag(V i) : SV_Target
            {
                float2 uv = _Window.xy + i.uv * _Window.zw, at = uv * 2 - 1;
                // The depths are smooth (make_opening_panels.py), so there is one clear place to find in each layer.
                float d = Meet(_MainTex, float4(0, 0, 0, 1), at, 1 / _Range.x);
                float4 far = tex2Dlod(_MainTex, float4(UV(From(at, d)), 0, 0));
                float3 c = far.rgb;

                // Air between the layers: a slow breath of haze, thicker with distance.
                float t = _Live.x, away = saturate(1 - far.a);
                float mist = Noise(uv * float2(3, 5) + float2(t * 0.10, t * 0.02)) * 0.6 + Noise(uv * float2(7, 11) - float2(t * 0.06, 0)) * 0.4;
                float3 tint = lerp(c, max(c, 0.20) * 1.25, 0.6);
                c = lerp(c, tint, _Live.z * away * mist);

                if (_Lamp.w > 0)
                {
                    float2 q = (From(at, d) - (_Lamp.xy * 2 - 1)) * float2(_Range.z, 1);
                    c += float3(1, 0.16, 0.10) * _Lamp.w * exp(-dot(q, q) / (_Lamp.z * _Lamp.z));
                }
                if (_Range.w > 0)
                {
                    float2 s = From(at, Meet(_NearDepth, float4(1, 0, 0, 0), at, 1 / _Range.y));
                    float4 near = tex2Dlod(_Near, float4(UV(s), 0, 0));
                    c = lerp(c, near.rgb, near.a);
                }
                // Dust drifting by, two sizes of it, some nearer than others.
                for (int layer = 0; layer < 2; layer++)
                {
                    float2 g = (at * float2(_Range.z, 1) + _Move.xy * (0.5 + layer)) * (7 + layer * 6) + float2(-t * (0.35 + 0.2 * layer), t * 0.05);
                    float2 cell = floor(g), in_ = frac(g) - 0.5;
                    float pick = Hash(cell + layer * 17);
                    float2 off = (float2(Hash(cell + 3), Hash(cell + 7)) - 0.5) * 0.6 + 0.08 * float2(sin(t + pick * 40), cos(t * 0.8 + pick * 30));
                    float speck = step(0.72, pick) * smoothstep(0.075 - 0.025 * layer, 0, length(in_ - off));
                    c += speck * _Live.y * (0.04 + 0.22 * dot(c, 0.33)) * float3(1, 0.86, 0.72);
                }

                // The panel opens along its direction of travel, inside round corners.
                float along = dot(i.uv - 0.5, _Wipe.xy) / max(1e-3, abs(_Wipe.x) + abs(_Wipe.y)) + 0.5;
                float shown = smoothstep(0, _Wipe.w, _Wipe.z * (1 + _Wipe.w) - along);
                float2 px = abs((i.uv - 0.5) * _Size.xy) - _Size.xy * 0.5 + _Size.z;
                float edge = length(max(px, 0)) + min(max(px.x, px.y), 0) - _Size.z;
                float2 v = i.uv - 0.5;
                c *= 1 - 0.32 * smoothstep(0.25, 0.75, length(v) );
                return float4(c, shown * saturate(0.5 - edge / _Size.w) * _Live.w);
            }
            ENDHLSL
        }
    }
}
