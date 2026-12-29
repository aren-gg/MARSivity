// Every plate in the interface: one quad, its shape worked out per pixel, so edges stay sharp at any size.
// The mesh (FacetedImage) sends each pixel its place on the plate and the plate's half size.
Shader "Mars/UI Plate"
{
    Properties
    {
        [HideInInspector] _MainTex("", 2D) = "white" {}
        _Cut("Corner cut", Float) = 10
        _Glass("Frosted glass", Range(0, 1)) = 0
        _Shade("Soft shade without an edge", Range(0, 1)) = 0
        _Edge("Edge", Color) = (0.62, 0.68, 0.74, 0.34)
        [HideInInspector] _StencilComp("", Float) = 8
        [HideInInspector] _Stencil("", Float) = 0
        [HideInInspector] _StencilOp("", Float) = 0
        [HideInInspector] _StencilWriteMask("", Float) = 255
        [HideInInspector] _StencilReadMask("", Float) = 255
        [HideInInspector] _ColorMask("", Float) = 15
    }
    SubShader
    {
        Tags { "Queue" = "Transparent" "RenderType" = "Transparent" "IgnoreProjector" = "True" "CanUseSpriteAtlas" = "True" }
        Stencil { Ref [_Stencil] Comp [_StencilComp] Pass [_StencilOp] ReadMask [_StencilReadMask] WriteMask [_StencilWriteMask] }
        Cull Off ZWrite Off ZTest [unity_GUIZTestMode] Blend SrcAlpha OneMinusSrcAlpha ColorMask [_ColorMask]
        Pass
        {
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma target 3.0
            #pragma multi_compile_local _ UNITY_UI_CLIP_RECT
            #include "UnityCG.cginc"
            #include "UnityUI.cginc"
            sampler2D _UiGlassTex;
            float _UiGlassOn, _Cut, _Glass, _Shade; float4 _Edge, _ClipRect;
            struct A { float4 p : POSITION; float4 c : COLOR; float4 at : TEXCOORD0; };
            struct V { float4 p : SV_POSITION; float4 c : COLOR; float4 at : TEXCOORD0; float4 screen : TEXCOORD1; float2 local : TEXCOORD2; };
            V Vert(A v) { V o; o.p = UnityObjectToClipPos(v.p); o.c = v.c; o.at = v.at; o.screen = ComputeScreenPos(o.p); o.local = v.p.xy; return o; }

            // Distance to a box with its top left and bottom right corners cut off; below zero inside.
            float Plate(float2 p, float2 h, float cut)
            {
                float2 d = abs(p) - h; float box = length(max(d, 0)) + min(max(d.x, d.y), 0);
                float corner = (dot(p, float2(-0.7071, 0.7071)) - dot(h, 0.7071)) + cut * 0.7071;
                float other = (dot(p, float2(0.7071, -0.7071)) - dot(h, 0.7071)) + cut * 0.7071;
                return max(box, max(corner, other));
            }
            float4 Frag(V i) : SV_Target
            {
                float2 p = i.at.xy, h = i.at.zw; float4 c = i.c;
                float px = max(fwidth(p.x), 1e-4);
                if (_Shade > 0.5)      // a dark breath behind floating text: gone before its own edge
                {
                    float fall = saturate(1 - length(p / h)); c.a *= fall * fall * (3 - 2 * fall) * 1.25;
                }
                else
                {
                    float d = Plate(p, h, min(_Cut, min(h.x, h.y) * 0.5)), up = p.y / h.y * 0.5 + 0.5;
                    float grain = frac(sin(dot(floor(i.p.xy), float2(12.9898, 78.233))) * 43758.5453) - 0.5;
                    float glass = _Glass * _UiGlassOn;
                    float3 behind = tex2D(_UiGlassTex, i.screen.xy / i.screen.w).rgb;
                    c.rgb = lerp(c.rgb, c.rgb * 0.62 + behind * 0.20, glass); c.a = lerp(c.a, 1, glass * saturate(c.a * 1.2));
                    c.rgb *= 0.88 + 0.24 * up; c.rgb += grain * 0.006;
                    float line_ = smoothstep(1.6 * px + 0.6, 0.6, abs(d + 0.9)) * _Edge.a * (0.45 + 0.85 * up);
                    c.rgb = lerp(c.rgb, _Edge.rgb, line_ * min(1, i.c.a * 3)); c.a = max(c.a, line_ * i.c.a);
                    c.a *= saturate(0.5 - d / px);
                }
                #ifdef UNITY_UI_CLIP_RECT
                c.a *= UnityGet2DClipping(i.local, _ClipRect);
                #endif
                return c;
            }
            ENDHLSL
        }
    }
}
