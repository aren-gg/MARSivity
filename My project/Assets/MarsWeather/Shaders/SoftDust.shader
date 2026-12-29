Shader "MarsWeather/SoftDust" {
 Properties { _Opacity("Opacity",Range(0,1))=1 }
 SubShader { Tags { "Queue"="Transparent" "RenderType"="Transparent" "RenderPipeline"="UniversalPipeline" }
 Blend SrcAlpha OneMinusSrcAlpha ZWrite Off Cull Off
 Pass { HLSLPROGRAM
 #pragma vertex vert
 #pragma fragment frag
 #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
 #include "MarsSky.hlsl"
 #include "MarsLamps.hlsl"
 struct A { float4 positionOS:POSITION; float4 color:COLOR; float2 uv:TEXCOORD0; };
 struct V { float4 pos:SV_POSITION; float4 color:COLOR; float2 uv:TEXCOORD0; float3 world:TEXCOORD1; };
 float _Opacity;
 V vert(A i) { V o; o.world=TransformObjectToWorld(i.positionOS.xyz); o.pos=TransformWorldToHClip(o.world); o.color=i.color; o.uv=i.uv; return o; }
 half4 frag(V i):SV_Target { float2 p=i.uv*2-1; float edge=saturate(1-dot(p,p));
 float wisps=.8+.2*sin(p.x*7+sin(p.y*9)); float3 lit=lerp(1,float3(.05,.055,.08),_MarsHaze.w); // no sunlight at night
 lit+=MarsLampLight(i.world);
 return half4(i.color.rgb*lit,i.color.a*edge*edge*wisps*_Opacity); }
 ENDHLSL }
 }
}
