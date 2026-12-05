# Flix micro-drone PCB frame (KiCad 9)

A PCB that is also the frame of a ~100 mm micro quadcopter. It carries:

- **ESP32 D1 mini** as the flight controller, plugged in on pin headers;
- **GY-521** (MPU-6050) IMU, plugged in on a pin header;
- **4 × brushed 8520 motors**, press-fitted into 8.6 mm holes in the arms;
- **4 × AO3400A** low-side motor switches.

The firmware is [Flix](https://github.com/okalachev/flix), an open-source Arduino flight controller. You fly with a phone (QGroundControl) over Wi-Fi.

The plan is to build the drone first on wires and modules, then move it onto this board. All parts are cheap modules: no fine-pitch soldering, no assembly service needed.

![3D view](docs/img/3d_iso.png)

| Parameter | Value |
|---|---|
| Size | 98.6 × 98.6 mm (fits the cheapest 100 × 100 mm PCB tier), motor-to-motor 117 mm diagonal |
| PCB | 2 layers, FR-4 1.6 mm, ~14 g |
| Battery | 1S LiPo 952540 (1000 mAh, 25C), mounted under the board |
| Motors and props | 8520 coreless, rated **3.7 V**; 55 mm props (2 × A, 2 × B) |
| Checks | ERC 0, DRC 0 violations, 0 unconnected, schematic ↔ PCB parity OK ([erc.rpt](docs/erc.rpt), [drc.rpt](docs/drc.rpt)) |

## Schematic

![Schematic](docs/img/schematic.png)

- **ESP32 pins.** Only the 16 pins that match the classic Wemos D1 mini layout are used. That allows the standard KiCad footprint and keeps every signal on boot-safe GPIOs:

| D1 mini pin | ESP32 GPIO | Function |
|---|---|---|
| D0 | IO26 | front-left motor |
| D3 | IO17 | front-right motor |
| D7 | IO23 | rear-left motor |
| D4 | IO16 | rear-right motor |
| D2 | IO21 | SDA |
| D1 | IO22 | SCL |
| 5V | — | battery + (feeds the module's regulator) |
| 3V3 | — | GY-521 VCC |

- **Motor channel.** AO3400A (rated for 2.5 V gate drive, so it switches fully from 3.3 V GPIO) plus an SS14 flyback diode. A 10 kΩ gate pull-down keeps the motors off while the ESP32 boots.
- **Bulk capacitance.** C1 (47 µF) sits at the battery pads and C2 (10 µF) at the ESP32 supply pin, to ride through motor start-up current spikes.

## PCB

| Top (+BATT pour) | Bottom (GND pour, mirrored) |
|---|---|
| ![top](docs/img/pcb_top.png) | ![bottom](docs/img/pcb_bottom.png) |

- **Copper layers.**
  - Top: one +BATT copper pour feeds all four motors.
  - Bottom: solid GND.
  - The four gate signals run on the bottom from the through-hole header pads, so the top pour stays unbroken along every arm.
- **Arm layout.** Each arm, from the centre outwards: 10 kΩ pull-down → AO3400A → SS14 → motor solder pads (+ / −) → 8.6 mm motor hole. Arms are 10 mm wide; the motor ring outer diameter is 15.6 mm.
- **Antenna.** A keep-out (no copper on either layer) under the ESP32 antenna, at the front of the frame.
- **Net classes.**
  - Power (+BATT, GND, motor minus): 0.8 mm tracks, 0.25 mm clearance.
  - Signals: 0.25–0.3 mm.
- The outline was generated with Shapely: centre body, diagonal arms and motor rings, merged and filleted.

## Firmware setup (Flix parameters)

```
IMU_MODEL   = 3     # MPU-6050
IMU_BUS     = 1     # I2C
IMU_PIN_SDA = 21
IMU_PIN_SCL = 22
MOT_PIN_FL  = 26
MOT_PIN_FR  = 17
MOT_PIN_RL  = 23
MOT_PIN_RR  = 16
```

Motor directions follow Flix:

| Motor | Rotation | Prop | Wires |
|---|---|---|---|
| FL | CW | A | blue / red |
| FR | CCW | B | black / white |
| RL | CCW | B | black / white |
| RR | CW | A | blue / red |

Red or white goes to the "+" pad. Check directions with `mfl` / `mfr` / `mrl` / `mrr` **without props**. The IMU orientation is set with `IMU_ROT_*` (the GY-521 sits chips-up, header at the rear).

## Build notes

1. **ESP32 headers.** Solder pin headers to the ESP32 D1 mini **only on the 2 × 8 D1-mini-compatible pins**, not on the extra ESP32-only pins.
2. **Order of assembly.**
   - Solder the SMD parts first: AO3400A, 0805 resistors and capacitors, SS14, 1206 capacitor.
   - Then the headers.
   - Then plug in the modules.
3. **Motors.** Push them into the arm holes. A drop of glue or a strip of tape stops vibration. Cut the leads short and solder them to the +/− pads.
4. **Battery.** Strap it under the centre with a rubber band or velcro; solder an MX2.0 pigtail to BAT+ / BAT−.
5. **First power-up.** Do it on a current-limited supply set to 3.7 V and ~1 A, with no props.

## Manufacturing

- `production/flix_frame-gerbers.zip`: Gerber + Excellon, ready for JLCPCB or PCBWay. Board size is under 100 × 100 mm.
- `production/flix_frame-bom.csv`, `production/flix_frame-pos.csv`: BOM and pick-and-place.
- `production/flix_frame.step`: full assembly with modules, motors and props (simplified models in `hardware/3d/`, made with CadQuery).

## Repository

```
hardware/     KiCad 9 project + local footprint (Drone.pretty/Motor_8520) + 3D models
production/   Gerbers, drill, BOM, CPL, STEP
docs/         schematic / PCB PDFs, ERC / DRC reports, renders
scripts/      Python generators: schematic, frame outline (Shapely), placement and routing (pcbnew API), 3D models (CadQuery)
```

Status: design v1.0, not yet manufactured. The next step is to order boards and test fly.

Author: Oleksandr Pokryshchuk
