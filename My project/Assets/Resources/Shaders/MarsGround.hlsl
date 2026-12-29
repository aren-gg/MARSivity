// Slow changes of colour across the land, from a few metres to a few kilometres. The near ground, the distant
// ground and the boot prints all use this one pattern, so they match where they meet.
#ifndef MARS_GROUND_INCLUDED
#define MARS_GROUND_INCLUDED
#include "Assets/MarsWeather/Shaders/MarsSky.hlsl"

float MarsGroundHash(float2 p)
{
    float3 q = frac(p.xyx * 0.1031);
    q += dot(q, q.yzx + 33.33);
    return frac((q.x + q.y) * q.z);
}

float MarsGroundNoise(float2 p)
{
    float2 i = floor(p), f = p - i;
    f = f * f * (3 - 2 * f);
    return lerp(lerp(MarsGroundHash(i), MarsGroundHash(i + float2(1, 0)), f.x),
                lerp(MarsGroundHash(i + float2(0, 1)), MarsGroundHash(i + 1), f.x), f.y);
}

// -1..1, two octaves. The second is turned so the grid does not show.
float MarsGroundPatches(float2 p)
{
    return (MarsGroundNoise(p) * 0.65 + MarsGroundNoise(float2(p.x * 1.6 + p.y * 1.2, p.y * 1.6 - p.x * 1.2) + 17.3) * 0.35) * 2 - 1;
}

// Metres to push the texture tiles about, so their repeats do not line up in a grid.
float2 MarsGroundBend(float2 p)
{
    return (float2(MarsGroundNoise(p / 19), MarsGroundNoise(p / 19 + 61.7)) - 0.5) * 5;
}

float3 MarsGroundVary(float3 albedo, float3 world, float3 normal)
{
    float2 p = world.xz;
    float away = distance(world, _WorldSpaceCameraPos);
    // Each size of patch goes before it is too small to draw cleanly.
    float region = MarsGroundPatches(p / 2600);
    float field = MarsGroundPatches(p / 420) * (1 - smoothstep(9000, 22000, away));
    float patch = MarsGroundPatches(p / 55) * (1 - smoothstep(900, 2800, away));
    float fine = MarsGroundPatches(p / 7) * (1 - smoothstep(90, 320, away));
    // Bright dust combed into streaks by the wind.
    float2 wind = float2(p.x * 0.94 + p.y * 0.34, p.y * 0.94 - p.x * 0.34);
    float streak = smoothstep(0.15, 0.7, MarsGroundPatches(wind / float2(210, 17))) * (1 - smoothstep(700, 2200, away));

    float level = saturate(normal.y * normal.y * 1.6 - 0.6);   // dust settles on level ground
    float dusty = region * 0.35 + field * 0.45 + patch * 0.40 + fine * 0.20 + streak * 0.55 * level;
    float3 dark = float3(0.74, 0.72, 0.80), pale = float3(1.20, 1.13, 1.06);   // basalt sand, bright dust
    albedo *= dusty < 0 ? lerp(1, dark, saturate(-dusty)) : lerp(1, pale, saturate(dusty));
    float rust = MarsGroundPatches(p / 900 + 40);
    albedo *= lerp(1, float3(1.07, 0.95, 0.86), saturate(rust));

    // Layered rock shows as level bands on the slopes, as on Mount Sharp.
    float bed = world.y + MarsGroundNoise(p / 700) * 60;
    float layers = MarsGroundNoise(float2(bed / 38, 3.5)) * 0.6 + MarsGroundNoise(float2(bed / 13, 9.5)) * 0.4 * (1 - smoothstep(5000, 14000, away));
    albedo *= 1 + (layers - 0.5) * 0.42 * smoothstep(0.012, 0.07, 1 - normal.y);

    // Thin sheets of sand slide downwind over level ground, more in a storm.
    float near = 1 - smoothstep(90, 260, away);
    if (_MarsAir.y * near * level > 0.01)
    {
        float2 s = float2(wind.x - _MarsAir.z, wind.y + MarsGroundNoise(p / 14) * 5);
        float sheet = MarsGroundNoise(s / float2(16, 1.7)) * 0.6 + MarsGroundNoise((s - float2(_MarsAir.z * 0.35, 0)) / float2(6, 0.55)) * 0.4;
        float gust = MarsGroundNoise((p - float2(0.94, 0.34) * _MarsAir.z * 0.6) / 45);
        sheet = smoothstep(0.52, 0.86, sheet) * smoothstep(0.35, 0.7, gust + _MarsAir.y * 0.25);
        albedo = lerp(albedo, float3(0.60, 0.36, 0.26), sheet * _MarsAir.y * near * level * 0.55);
    }
    return albedo;
}
#endif
