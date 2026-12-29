// Lamps that show in the air: headlights, the base's floodlights, the work lamp. Set by LightHaze.cs.
// Include MarsSky.hlsl first.
#ifndef MARS_LAMPS_INCLUDED
#define MARS_LAMPS_INCLUDED

#define MARS_LAMPS 8
float _MarsLampCount;
float4 _MarsLampPosition[MARS_LAMPS];    // w metres it carries
float4 _MarsLampDirection[MARS_LAMPS];   // w cosine of the cone's edge (below -1: shines all round)
float4 _MarsLampColor[MARS_LAMPS];       // w cosine of the cone's bright core

// Share of a lamp's light reaching a point, apart from its weakening with distance. The view is the way the eye looks:
// dust throws light forward, so it is brightest looking toward the lamp.
float MarsLampShare(int i, float3 world, float3 view)
{
    float3 to = _MarsLampPosition[i].xyz - world;
    float away = max(length(to), 0.01);
    to /= away;
    float fade = away / _MarsLampPosition[i].w; fade = saturate(1 - fade * fade);
    float cone = smoothstep(_MarsLampDirection[i].w, _MarsLampColor[i].w, dot(-to, _MarsLampDirection[i].xyz));
    float ahead = saturate(dot(view, to)); ahead *= ahead;
    return fade * fade * cone * (0.45 + 1.3 * ahead * ahead);
}

// Lamplight on a speck or puff of dust.
float3 MarsLampLight(float3 world)
{
    float3 light = 0, view = normalize(world - _WorldSpaceCameraPos);
    for (int i = 0; i < (int)_MarsLampCount; i++)
    {
        float3 to = _MarsLampPosition[i].xyz - world;
        light += _MarsLampColor[i].rgb * MarsLampShare(i, world, view) / (dot(to, to) + 30);   // softened, so puffs near the lamp do not burn out
    }
    return light * _MarsHaze.w;
}

float MarsLampNoise(float3 p)
{
    float3 i = floor(p), f = frac(p); f = f * f * (3 - 2 * f);
    float4 n = i.x + i.y * 57 + 113 * i.z + float4(0, 57, 113, 170);
    float4 a = lerp(frac(sin(n) * 43758.5453), frac(sin(n + 1) * 43758.5453), f.x);
    float2 b = lerp(a.xz, a.yw, f.y);
    return lerp(b.x, b.y, f.z);
}

// Light scattered to the eye by the haze along a view ray. Steps are spread evenly in angle about each lamp,
// which puts them where it is bright, so a few are enough.
float3 MarsLampBeams(float3 eye, float3 view, float distance, float2 pixel)
{
    const int steps = 10;
    float jitter = frac(52.9829189 * frac(dot(pixel, float2(0.06711056, 0.00583715))));
    float3 light = 0;
    for (int i = 0; i < (int)_MarsLampCount; i++)
    {
        float3 to = _MarsLampPosition[i].xyz - eye;
        float nearest = dot(to, view), reach = _MarsLampPosition[i].w;
        float gap2 = max(dot(to, to) - nearest * nearest, 0), half2 = reach * reach - gap2;
        if (half2 <= 0) continue;
        float start = max(nearest - sqrt(half2), 0), end = min(nearest + sqrt(half2), distance);
        if (end <= start) continue;
        float gap = sqrt(gap2 + 0.06);
        float a = atan((start - nearest) / gap), b = atan((end - nearest) / gap), sum = 0;
        for (int k = 0; k < steps; k++)
        {
            float3 p = eye + view * (nearest + gap * tan(lerp(a, b, (k + jitter) / steps)));
            float drift = 0.55 + 0.9 * MarsLampNoise(p * 0.45 + float3(_Time.y * 0.5, 0, _Time.y * 0.15));   // thin and thick air blowing by
            sum += MarsLampShare(i, p, view) * drift;
        }
        light += _MarsLampColor[i].rgb * sum / steps * (b - a) / gap;
    }
    // Denser haze and storms make the beams stronger. The dust gives them its warm tint.
    return light * float3(1.0, 0.86, 0.74) * _MarsHaze.w * (0.0016 + _MarsHaze.x * 1.2);
}
#endif
