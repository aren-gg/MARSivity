// The view through closing eyes (BunkSequence): two soft curved lids, the upper one doing most of the travelling, and
// the bleary moment before the eyes focus.
Shader "Mars/Eyelids"
{
    Properties { [HideInInspector] _MainTex("", 2D) = "white" {} }
    SubShader
    {
        Tags { "Queue" = "Transparent" "RenderType" = "Transparent" "IgnoreProjector" = "True" }
        Cull Off ZWrite Off ZTest [unity_GUIZTestMode] Blend SrcAlpha OneMinusSrcAlpha
        Pass
        {
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #include "UnityCG.cginc"
            sampler2D _UiGlassTex;
            float _UiGlassOn;
            float4 _Lids;       // x closed 0..1, y bleary 0..1, z dimmed 0..1
            float4 _LidColour;  // what the lids look like from inside: black, or a dull red with light behind them
            struct V { float4 p : SV_POSITION; float2 at : TEXCOORD0; float4 screen : TEXCOORD1; };
            V Vert(float4 p : POSITION, float2 uv : TEXCOORD0) { V o; o.p = UnityObjectToClipPos(p); o.at = uv * 2 - 1; o.screen = ComputeScreenPos(o.p); return o; }
            float4 Frag(V i) : SV_Target
            {
                float shut = _Lids.x, across = i.at.x * 0.8, bow = 1 - across * across;
                // Open, both edges are well off the picture. They meet a little below the middle.
                float upper = lerp(1.55, -0.34, shut) + (bow - 0.6) * 0.55 * (1 - 0.75 * shut);
                float lower = lerp(-1.65, -0.30, shut) - (bow - 0.6) * 0.30 * (1 - shut);
                float soft = lerp(0.34, 0.10, shut);
                float lid = saturate(max(smoothstep(upper - soft, upper + soft * 0.5, i.at.y), smoothstep(lower + soft, lower - soft * 0.5, i.at.y)));
                lid = max(lid, smoothstep(0.93, 1, shut));
                float3 behind = tex2D(_UiGlassTex, i.screen.xy / i.screen.w).rgb;
                float bleary = _Lids.y * _UiGlassOn;
                float dark = _Lids.z;
                // Over the picture: first the blur, then the dimming, then the lids.
                float a = bleary; float3 c = behind;
                float a2 = 1 - (1 - a) * (1 - dark); c = a2 > 1e-4 ? c * a * (1 - dark) / a2 : 0;
                float a3 = 1 - (1 - a2) * (1 - lid);
                c = a3 > 1e-4 ? (c * a2 * (1 - lid) + _LidColour.rgb * lid) / a3 : 0;
                return float4(c, a3);
            }
            ENDHLSL
        }
    }
}
