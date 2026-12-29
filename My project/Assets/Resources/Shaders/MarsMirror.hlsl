// Include Lighting.hlsl and MarsSky.hlsl first.
#ifndef MARS_MIRROR_INCLUDED
#define MARS_MIRROR_INCLUDED
// What a mirror outdoors would show: sky above, sunlit sand below with the wearer's shadow on it, low hills between.
// feet: where its wearer or owner stands; wide and tall: the size of the shadow it throws.
float3 MarsSurroundings(float3 from, float3 r, float3 feet, float wide, float tall)
{
    float hill = 0.035 + 0.03 * sin(atan2(r.x, r.z) * 3 + 1) + 0.012 * sin(atan2(r.x, r.z) * 11);
    float3 toSun = _MainLightPosition.xyz, sun = _MainLightColor.rgb * saturate(toSun.y);
    float3 sky = MarsSkyColor(normalize(float3(r.x, max(r.y, 0.01), r.z)));
    float3 ambient = MarsSkyColor(float3(0, 1, 0));
    float3 ground = float3(0.36, 0.15, 0.10) * (sun / PI + ambient * 0.6);
    if (r.y < -0.02)
    {
        float3 hit = from + r * (max(0.2, from.y - feet.y) / -r.y); float2 p = hit.xz - feet.xz;
        float2 away = normalize(-toSun.xz + 1e-4); float along = dot(p, away), across = abs(dot(p, float2(-away.y, away.x)));
        float len = tall * length(toSun.xz) / max(0.08, toSun.y);
        float shade = smoothstep(wide, wide * 0.43, across) * smoothstep(-0.3, 0.05, along) * smoothstep(len + 0.25, len - 0.1, along);
        ground = lerp(ground, float3(0.36, 0.15, 0.10) * ambient * 0.5, shade * 0.9);
        ground = lerp(sky, ground, exp(length(p) * -0.012));
    }
    float3 hills = lerp(ground * 0.75, sky, 0.45);
    float3 c = lerp(ground, hills, smoothstep(-0.03, 0.0, r.y));
    return lerp(c, sky, smoothstep(hill, hill + 0.012, r.y));
}
#endif
