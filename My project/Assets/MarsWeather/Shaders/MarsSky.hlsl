// The colour of the Martian sky, shared by the sky itself (Atmosphere.shader) and the height fog
// (HeightFog.shader), so distant ground melts into exactly the sky behind it. Set by MarsSky.cs.
#ifndef MARS_SKY_INCLUDED
#define MARS_SKY_INCLUDED

float4 _MarsHorizon, _MarsZenith;   // linear colours for this moment
float4 _MarsSun;                    // xyz toward the Sun, w how low it is (0 well up, 1 at the horizon)
float4 _MarsSunGlow;                // x glow strength, y disk strength, z disk radius (radians), w stars
float4 _MarsAir;                    // x ice clouds, y sand blowing over the ground, z metres the wind has blown, w cloud drift (MarsAir.cs)
float4 _MarsHaze;                   // x density at the base height (1/m), y falloff height (m), z base height (world y), w night (0 day, 1 dark)

// Share of the light from a point that the haze replaces with sky, for the way there from the eye. Haze thins
// exponentially with height; this is its exact sum.
float MarsHazeAlong(float3 ray)
{
    float from = exp(-clamp((_WorldSpaceCameraPos.y - _MarsHaze.z) / _MarsHaze.y, -1, 60));
    float rise = clamp(ray.y / _MarsHaze.y, -30, 60);
    float along = abs(rise) < 0.001 ? 1 : (1 - exp(-rise)) / rise;
    return 1 - exp(-_MarsHaze.x * from * along * length(ray));
}

// The sky without its disk or stars. Fine dust scatters blue light forward, so the glow round a low Sun is
// blue while the rest of the sky stays butterscotch.
float3 MarsSkyColor(float3 d)
{
    float h = saturate(d.y);
    float low = _MarsSun.w, toSun = dot(d, _MarsSun.xyz), ahead = saturate(toSun);
    float3 c = lerp(_MarsHorizon.rgb, _MarsZenith.rgb, pow(h, 0.55));
    c *= lerp(1, lerp(0.62, 1, saturate(toSun * 0.5 + 0.5)), low);                         // the far side darkens first
    c = lerp(c, dot(c, 0.3333) * float3(1.12, 0.92, 0.90), low * saturate(-toSun) * 0.5);  // and turns dusky rose

    float glow = _MarsSunGlow.x;
    float a2 = ahead * ahead, a4 = a2 * a2, a8 = a4 * a4, a64 = pow(a8, 8);
    float day = 1 - low;
    c += glow * day * float3(1.0, 0.82, 0.62) * (0.10 * a8 + 0.22 * a64 + 0.5 * pow(ahead, 900));
    float3 blue = float3(0.17, 0.34, 0.60);
    c = lerp(c, blue * (0.55 + 0.75 * a8), saturate(glow * low * (0.35 * a2 + 0.60 * a8)));
    c += glow * low * float3(0.42, 0.66, 1.0) * (0.35 * a64 + 0.8 * pow(ahead, 900));
    return c;
}
#endif
