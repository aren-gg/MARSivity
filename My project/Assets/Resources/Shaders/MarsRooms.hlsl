// Which places the weather reaches. Set by OutpostAtmosphere.cs.
#ifndef MARS_ROOMS_INCLUDED
#define MARS_ROOMS_INCLUDED
float4x4 _MarsToBase;  // world to the base's own metres (OutpostAtmosphere)
float4 _MarsRooms[8];  // x0, z0, x1, z1 of each room there
float _MarsRoomCount;

// 0 on faces that look into a room, where no weather reaches; the same wall's outside gets 1.
float Weather(float3 world, float3 normal)
{
    float3 p = mul(_MarsToBase, float4(world, 1)).xyz, n = mul((float3x3)_MarsToBase, normal);
    for (int r = 0; r < (int)_MarsRoomCount; r++)
    {
        float2 middle = (_MarsRooms[r].xy + _MarsRooms[r].zw) * 0.5, half_ = (_MarsRooms[r].zw - _MarsRooms[r].xy) * 0.5 + 0.2;
        if (all(abs(p.xz - middle) < half_) && p.y > -0.5 && p.y < 7 && dot(n, float3(middle.x, 1.3, middle.y) - p) > 0) return 0;
    }
    return 1;
}

// 1 out in the open, 0 anywhere inside the base.
float Outdoors(float3 world)
{
    float3 p = mul(_MarsToBase, float4(world, 1)).xyz;
    for (int r = 0; r < (int)_MarsRoomCount; r++)
        if (p.x > _MarsRooms[r].x && p.x < _MarsRooms[r].z && p.z > _MarsRooms[r].y && p.z < _MarsRooms[r].w && p.y > -0.5 && p.y < 7) return 0;
    return 1;
}
#endif
