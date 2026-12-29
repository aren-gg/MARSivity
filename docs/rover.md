# Rover

A drivable, pressurised crew rover (`Assets/Scripts/Vehicles/`, model in `Assets/Resources/Rover/`). It parks in the garage, facing the big door.

## Driving

| Key | Action |
| --- | --- |
| E | Board when within 7 m; step out when below about 7 km/h |
| W | Accelerate |
| S | Brake, then reverse |
| A / D | Steer |
| C | Crab: hold it and the rear wheels turn with the front, so the rover slides off at an angle without turning |
| Space | Handbrake (locks the rear wheels) |
| Mouse | Orbit the chase camera |

| Setting (`MarsRover`) | Default | Meaning |
| --- | --- | --- |
| `maxSpeedKmh` | 50 | Top speed on level ground |
| `reverseSpeedKmh` | 20 | Top speed in reverse |
| `acceleration` | 2.4 m/s² | Pull from rest; full up to 30 km/h, then tailing off to nothing at top speed |
| `braking`, `handbrake` | 3.2, 4.5 m/s² | Slowing with S and with Space |
| `lateralGrip` | 6 m/s² | Sideways grip; sets how tightly it turns at speed |
| `batteryCapacityKwh` | 60 kWh | Battery size; the rover starts full |
| `consumptionKwhPerKm` | 0.5 kWh/km | Energy per kilometre driven |
| `rechargePercentPerSecond` | 1.5 | Recharge rate while parked in the garage |

- **Speed:** about 3.5 s to 30 km/h and about 12 s until the display reads 50 km/h on level ground. Slopes add or remove speed under Mars gravity (3.71 m/s²), so it can run a little over 50 downhill.
- **Battery:** range is capacity divided by consumption: 60 / 0.5 = 120 km on a full battery, however it is driven. The display shows percent and kilometres left. At 0% the motors give nothing and the rover rolls to a stop.
- **Recharging:** stopped in the garage, it regains 1.5% per second (about 67 s from empty). This is a game convenience, not a modelled charger.
- **Ground:** the rover follows the terrain under its four wheels, pitching and rolling with it, and drives onto the pad and ramps. Buildings, boulders and any step higher than 0.7 m stop it. It does not leave the ground over crests.
- **Turning:** the front wheels turn up to 50° at walking pace and 15° at top speed, and the rear wheels turn the other way by half as much. Each wheel has its own angle, square to the spot the rover turns about (Ackermann steering). Grip caps the turn rate, so the turning circle at 50 km/h is about 64 m across.
- **Suspension:** the body is a mass on four springs and dampers. A bump squeezes the spring at that wheel; pulling away, braking and cornering shift weight onto the others, and a loaded tyre flattens more.
- **Soft ground:** a pulling tyre turns up to 30% faster than it travels and sinks up to 3 cm. This is what you see; it does not change the speed.
- **Headlights** come on in twilight and at night while it is driven.

The acceleration and grip figures are chosen to be plausible for tyres under Mars gravity; they are not taken from a real vehicle.

## Model

An original design, 6.3 m long, 3.5 m wide and 3.0 m to the top of its camera mast (the aerials reach 3.2 m, under the garage's 3.6 m door). `tools/blender/rover.py` draws it, `rover_textures.py` makes its maps, `MarsRoverModel.cs` puts it together and `MarsRover.cs` drives it.

| Part | What is there |
| --- | --- |
| Cabin | Rounded pressure hull under bevelled panels; tinted windscreen and side windows with two seats, screens and a driver behind them |
| Back | Two suits hung on suitports, an awning, a porch with steps |
| Roof | Radiator, solar cells, light bar, camera mast that looks where you look, dish, two aerials |
| Frame | Ladder frame, skid plate, foil insulation, battery box, gas tanks |
| Front | Two pairs of headlights, hazard cameras, a folded sampling arm, winch |
| Each wheel | Woven wire tyre with metal grousers, hub motor, two wishbones, coil-over, steering rod, mudguard |

- **Moving parts** are separate objects drawn at their own pivots. Their mounting points are written in both `rover.py` and `MarsRoverModel.cs`; change them together.
- **Shader** (`Mars/Rover`): one shader with a finish per part. It shares the suit's wear maps, dust colour and ground reflections, so the two look like one set of equipment. Dust builds up over 1.8 km of driving and comes off in 25 s in the garage.
- **Detail levels:** three, switched by size on screen. Each tyre has its own materials, because each one flattens at its own spot.

For other systems: `rover.SpeedKmh`, `rover.BatteryPercent`, `rover.RangeLeftKm`, `rover.OdometerKm`, `rover.IsDriven`, `rover.IsCharging`.
