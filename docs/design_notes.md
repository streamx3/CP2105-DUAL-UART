# CP2105 dual-UART adapter: design notes

Two KiCad 10 boards made by the generators in `tools/`. They share one schematic and one layout and differ only in
the USB input connector.

| Folder | Board label | USB input |
|---|---|---|
| `cp2105-usbc-v0.1` | CP2105-DUAL-UART-C-rA01 | USB-C receptacle. Same land as uartc's Kosmodrom "USB-Type-C-B-229" and the HRO TYPE-C-31-M-12 |
| `cp2105-gh4-v0.1` | CP2105-DUAL-UART-GH-rA01 | JST GH 4-pin side entry, Holybro Pixhawk 6X baseboard "USB" pinout |

Both boards are 48 × 32 mm, 4 layers, 1.6 mm, with an M2 hole 2.75 mm in from each corner. All parts are on the top side,
with hand-solder pad variants for the 0402/0603/0805 parts.

## 1. Requirements and how they are met

| Requirement | Where |
|---|---|
| USB to dual UART, CP2105, bus powered | U1 CP2105-F01-GMR, DS Rev 1.1 Fig. 8 circuit (§3) |
| USB-C input / JST GH 4P input with the Pixhawk 6X baseboard pinout | J1 per board (§2.1) |
| USBLC6 in SOT-23-6 on the input | U2 USBLC6-2SC6 at J1, D+/D- flow through pins 1-6 and 3-4 |
| Two JST GH 6P ports, Pixhawk TELEM pinout from the FC side, not crossed, RTS/CTS | J2 = UART0, J3 = UART1 (§2.2) |
| 5 V from USB only, passed to each port through a cuttable, resolderable jumper | F1 PTC → JP1 (J2 pin 1), JP2 (J3 pin 1), normally closed (§4) |
| Ferrite bead on the power input | FB1 Murata BLM18KG121TN1D, 3 A |
| ~1 A hold PTC | F1 Bourns MF-PSMF110X-2, 1.10 A hold / 2.20 A trip, 0805 |
| VIO 3.3 V class | VIO tied to the CP2105's VDD regulator output: 3.3-3.6 V, 3.45 V typ (DS Table 5) |
| 0603 LEDs: TX and RX of each UART (red), power (green) | D2-D5 red on the CP2105 TX/RX toggle pins, D1 green on +5 V |
| 0402 resistors, 0603 capacitors | all, except C7 (0805, voltage) and C8 (1206, 2 kV), §3 |
| 51 Ω in all 8 UART lines | R2-R9, in a row in front of each port |
| 4× M2 holes in the corners | H1-H4, 2.2 mm NPTH, 5 mm bare-laminate ring on the outer layers |
| Silkscreen: port, LED, jumper and pin names | top only: the GH 6P pin names right behind each connector's pads, and beside pin 1 the port's 5 V jumper and its name UART0/UART1; PWR/TX0/RX0/TX1/RX1; board label; VBUS/D-/D+/GND at the GH4 input (§6.4) |
| JLCPCB 4-layer 1.6 mm, bare PCB | JLC04161H-7628 stackup written into the boards; `tools/make_fab.sh` (§7) |

## 2. Pinouts

### 2.1 USB input (J1)

- **USB-C** (cp2105-usbc): USB 2.0 only. CC1 and CC2 each have 5.1 kΩ to GND (R15, R16), which makes the board a sink at default USB power. Both D+ rows and both D- rows are joined at the connector. The shell goes to GND through R17 1 MΩ ‖ C8 1 nF 2 kV, as on uartc (R1/C1).
- **JST GH 4P** (cp2105-gh4), as the Holybro Pixhawk 6X baseboard "USB" port J21 (docs.holybro.com, Pixhawk Baseboard v2 Ports; schematic RC05/RC14 sheet 7):

| Pin | Signal |
|---|---|
| 1 (red) | VBUS, 5 V from the host |
| 2 | D- |
| 3 | D+ |
| 4 | GND |

Use a 1:1 GH cable from a host-side GH USB port (for example the Holybro Jetson baseboard "Orin USB2.0" port, or ARK Pi6X "Pi USB"). The FC baseboard's own J21 is a device port in parallel with its USB-C, not a host.

### 2.2 UART ports (J2 = UART0, J3 = UART1)

Same pinout as a Pixhawk 6X TELEM1-3 port, seen from the flight controller (DS-009 "Telemetry Port"; Holybro tables). Directions are the adapter's:

| Pin | Signal | Direction | CP2105 pin (via 51 Ω) |
|---|---|---|---|
| 1 (red) | +5 V | out (through JP1 / JP2) | — |
| 2 | TX | out | UART0: 13 TXD_ECI. UART1: 21 TXD_SCI |
| 3 | RX | in | UART0: 12 RXD_ECI. UART1: 20 RXD_SCI |
| 4 | CTS | in | UART0: 10 CTS_ECI. UART1: 18 CTS_SCI |
| 5 | RTS | out | UART0: 11 RTS_ECI. UART1: 19 RTS_SCI |
| 6 | GND | — | — |

This matches the 6-pin port of Holybro's "UART to USB Converter" (SKU 18060, V1.3, FT231XS). Holybro labels it from the converter's own side, and GPS modules on fixed cables plug straight into it. So a cable to an FC TELEM port, or to a DS-009 peripheral, must be **crossed**:

| Adapter pin | | Other end pin |
|---|---|---|
| 1 +5V | jumper cut, or leave this wire out | 1 |
| 2 TX | → | 3 RX |
| 3 RX | ← | 2 TX |
| 4 CTS | ← | 5 RTS |
| 5 RTS | → | 4 CTS |
| 6 GND | — | 6 |

**UART0 = ECI**: USB interface 0, "Enhanced COM Port", 300 bd to 2 Mbd, any rate, 5-8 data bits, break supported.
**UART1 = SCI**: USB interface 1, "Standard COM Port", fixed rates 2400-921600, 8 data bits, 1 stop bit, no break on Linux. Source: CP2105 DS Table 10; Linux `drivers/usb/serial/cp210x.c` (`cp2105_gpioconf_init`: interface 0 = ECI, 1 = SCI; `cp210x_break_ctl` returns -ENOTTY on interface 1). Interfaces probe in order, so on Linux UART0 is the lower `ttyUSBn` of the pair. Use UART0 for MAVLink at 1.5/2 Mbd.

## 3. Circuit (CP2105 DS Rev 1.1, `datasheet/cp2105.pdf`)

- **Supply:** VBUS → FB1 → +5 V → REGIN (pin 7) and VBUS sense (pin 8), tied as in Fig. 8 (bus powered, no divider). REGIN has C2 1 µF (Fig. 8) and C3 100 nF (CP2105-EK C5) at the pins. C1 10 µF 25 V is the bulk cap at the bead. VBUS capacitance is about 11 µF nominal, about 7 µF effective at 5 V.
- **VDD / VIO:** the internal regulator output (pin 6) feeds VIO (pin 5). C4 4.7 µF + C5 100 nF on VDD and C6 100 nF on VIO give 4.9 µF total, inside Fig. 8's 1-5 µF. VDD is 3.3-3.6 V (3.45 V typ) at up to 100 mA, chip included, which leaves about 80 mA. The activity LEDs use at most 4 × ~3 mA of it.
- **/RST:** R1 4.7 kΩ to VIO (Fig. 8 note 2, optional, for noise immunity).
- **VPP (pin 16):** C7 4.7 µF to GND and nothing else (Fig. 8 note 4, Table 2). It is required for the one-time configuration (§5). C7 is a 25 V 0805 part, because VPP reaches 5.75 V to VIO+3.6 V (about 7 V) while the ROM is programmed and a 0603 16 V part loses most of its capacitance there.
- **Unused pins:** 1 and 17 are /SUSPEND push-pull outputs in GPIO mode, and 22 is GPIO.2_SCI. All three are no-connect. The exposed pad is "GND (optional)" (Fig. 2). It joins pin 2 by a stub, and pin 2 has a GND via. There are no vias in the pad (§6.3).
- **USB:** no series resistors and no external pull-up (on-chip, DS p.1 and §5). USBLC6-2SC6 at the connector in place of Fig. 8's SP0503BAHT. Its VBUS pin is on the connector side of FB1, with C9 100 nF right at the pin (ST DS4260 Fig. 17).
- **UART lines:** 51 Ω in each line, between the CP2105 and the connector. They limit the current when two outputs meet on a wrong (uncrossed) cable: 3.45 V / (51+51) Ω is about 34 mA, and with a Pixhawk's own 220 Ω about 13 mA. At 2 Mbd the RC with ~50 pF of cable is ~3 ns. The CP2105's weak pull-ups (~140 kΩ to VIO, on after reset) keep RX and CTS high when nothing is connected. **An unconnected CTS therefore reads "not clear to send": with RTS/CTS flow control enabled on the host, TX stalls until CTS is driven low.**
- **Input levels:** RXD/CTS tolerate 5.8 V while the adapter is powered (VIO > 2.2 V), but only VIO+3.6 V ≈ 3.6 V when it is unpowered (DS Table 1). A powered 3.3 V flight controller on an unpowered adapter is within that.
- **LEDs:** VIO → 470 Ω → LED → CP2105 GPIO, which sinks (DS §8.1 Fig. 5; EK value). ECI: pin 15 GPIO.0 = TX0 (D2), pin 14 GPIO.1 = RX0 (D3). SCI: pin 24 GPIO.0 = TX1 (D4), pin 23 GPIO.1 = RX1 (D5). Red, Vf ≈ 1.8-2.0 V, about 3 mA each. Green and blue were ruled out: their Vf of 2.6-3.6 V leaves no headroom on a 3.3-3.6 V rail. The PWR LED is green on +5 V through 1 kΩ, about 2 mA.

## 4. Power path and the port 5 V

```
USB VBUS ─ U2 VBUS clamp
   └─ FB1 (3 A) ─ +5V ─┬─ CP2105 REGIN/VBUS, C1/C2/C3, PWR LED
                       └─ F1 PTC 1.1 A hold ─ +5V_OUT ─┬─ JP1 ─ J2 pin 1 (UART0)
                                                        └─ JP2 ─ J3 pin 1 (UART1)
```

- Only the port 5 V goes through F1. F1 protects the cable, the GH contacts and the host port; it does **not** keep the CP2105 running. During a short, or a hot-plug of a target with tens of µF on its 5 V, +5V is pulled down through F1's ~0.1 Ω. The CP2105 then resets and both ports re-enumerate. Plug targets in before USB. A current-limited load switch (AP22802 / TPS2553 class) in place of F1 would keep the chip up; that is a possible rev B change.
- F1 (MF-PSMF110X-2): 1.10 A hold / 2.20 A trip at 23 °C, R1max 0.21 Ω, so about 0.2 V drop at 1 A. Hold current derates to 0.75 A at 60 °C. MF-PSMF075X-2 (0.75 A / 1.5 A) uses the same footprint if you want the trip current under the GH contact rating (1 A per contact).
- Budget: a USB 2.0 host guarantees 500 mA, and a USB-C host at default power (Rd only) the same. Many laptop ports deliver more. The CP2105 descriptor says 100 mA until it is reprogrammed (§5).
- **JP1 / JP2** sit beside pin 1 of their port, between its "5V" pin name and the port name (UART0 / UART1), and connect straight to that pin. They are KiCad "bridged" solder jumpers: two pads joined by a 0.6 mm copper bridge across a 0.3 mm gap, all in one mask opening, so the bridge is bare (ENIG) and visible. Cut across the bridge between the pads with a scalpel to stop 5 V reaching that port's pin 1. Bridge the pads with solder to restore it.
- Port 5 V runs on L1 and L4 (1 oz) and on L3 (0.5 oz, so 1.0 mm wide there), with two vias wherever it changes layer. The USB-C VBUS reaches FB1 through two vias.
- **Cut the jumper whenever the port is wired pin-1-to-pin-1 to a flight controller's TELEM port.** The Pixhawk 6X TELEM 5 V comes from a TI BQ24315 that passes reverse current with no limit (SLUS817A p.15). With the jumper closed, the USB host and the FC's 5 V rail would be paralleled. If the FC is off, the host would power the whole FC through the adapter.

## 5. One-time CP2105 configuration (needed for the activity LEDs)

A blank CP2105 has both interfaces in GPIO mode with every GPIO an **input** (DS Tables 13-14). The TX/RX toggle functions are off, so **the four activity LEDs never light on an unprogrammed part.** The configuration ROM is **one-time programmable** (DS §7-§9, AN721 §5). Each field can be written once, and `CP210x_SetLockValue` locks everything for good.

Write in one session, on a Windows or Linux host (Silicon Labs tools; no verified macOS path):

1. Device mode: ECI = GPIO, SCI = GPIO (the default; `CP210x_SetDeviceMode(GPIO, GPIO)` first, if the tool asks).
2. Port configuration (`CP210x_SetDualPortConfig`). Read the current value back first and change only these bits:
   - ECI: GPIO.0 = TX LED, GPIO.1 = RX LED (EnhancedFxn `EF_GPIO_0_TXLED | EF_GPIO_1_RXLED`, keep `EF_WEAKPULLUP`). This is the ECI config byte 0x13 in the Linux driver's layout.
   - SCI: the same (0x13).
3. USB MaxPower: 500 mA (value 250, in units of 2 mA). This matters if the ports power a radio.
4. Optional: product string (for example "CP2105-DUAL-UART") and a serial number.
5. **Do not lock** unless you are sure.

Tools: Silicon Labs Simplicity Studio "Xpress Configurator" (current), or the legacy "CP21xx Customization Utility" with the CP210xManufacturing library (AN721, `datasheet/silabs-an721-rev1.2.pdf`). dius/cp210x-cfg cannot set the LED port configuration on the CP2105. VPP needs C7 (4.7 µF) fitted and VDD ≥ 3.3 V during programming, which is always true when bus powered. These tools and steps are from AN721 Rev 1.2 and the Linux driver. Silabs' current pages returned 403 to every automated fetch, so check the current Xpress Configurator screens yourself.

## 6. Layout

### 6.1 Stackup and layers

JLC04161H-7628, JLCPCB's default 4-layer 1.6 mm build, at no extra cost: 35 µm outer copper, 0.2104 mm 7628 prepreg (Er 4.4), 15.2 µm inner copper, 1.065 mm core. It is written into each board's setup, with ENIG.

- **L1:** parts and most routing, GND pour.
- **L2:** solid GND, the reference for every L1 route.
- **L3:** the SCI TX hop, the ECI CTS/RTS hops, the two UART1 LED lines, VBUS (the USB-C VBUS pads to FB1, U2 pin 5) and +5V_OUT to JP2. GND pour.
- **L4:** the ECI RX and SCI RX hops, +5V to the REGIN caps, +3V3 to R1 and the LED resistors, +5V_OUT to JP1, the USB D+/D- crossings and the USB-C shell links. GND pour.

### 6.2 Routing notes

- **USB:** the D+/D- pair is 0.24 mm wide with a 0.15-0.26 mm gap on L1 over the solid L2. JLC's calculator gives 90 Ω coplanar for 0.24 / 0.152 mm with 0.254 mm to the pour. A `.kicad_dru` rule keeps the pour 0.254 mm away. The pair is full speed (12 Mb/s) and about 17 mm long, so impedance is not critical. On the USB-C board the inner pads A6 (D+) and A7 (D-) run straight on as the pair. The outer B7 (D-, above the pair) and B6 (D+, below it) each drop into a via 0.6 / 1.3 mm behind the pad row, cross the other line on L4 (1 mm) and rise into a via on their own line. Nothing runs under the connector body, and the pair then splits symmetrically to U2 pins 1 and 3. At 12 Mb/s (edges of several ns) the stubs and the 0.7 mm difference are irrelevant, but the structure is the short, symmetric one. On the GH4 board D+ crosses under D- on L4 through two vias past the pin names, because the connector has D- above D+ while U2 and the CP2105 have D+ on top. Pins 1-6 and 3-4 of U2 are joined by a trace under its body: the chip joins them only internally.
- **Crossings:** going around the CP2105 the pins come in the order CTS, RTS, RXD, TXD, while the TELEM order is TX, RX, CTS, RTS. So every port needs crossings, whatever the placement:
  - UART0 (ECI): TX stays on L1, RX hops on L4, CTS and RTS hop on L3.
  - UART1 (SCI): CTS and RTS stay on L1, RX hops on L4, TX on L3.
  - Each hop has its two vias next to the chip and next to the 51 Ω resistor.
- **Power traces:** port 5 V 0.5 mm on L1, 0.7 mm on L4, 1.0 mm on L3 (0.5 oz); VBUS 0.5 mm on L1 and 0.8 mm into FB1 on L3 (0.5 mm for the second USB-C VBUS pad, 0.3-0.4 mm to U2 pin 5 and C9); +5V and +3V3 0.4-0.5 mm.
- **Vias** (0.3 mm drill, JLC's no-cost size): power 0.6 mm; signal 0.45 mm, also for two low-current taps (+3V3 at R1, VBUS at U2 pin 5); GND 0.5 mm beside small pads and 0.6 mm elsewhere. A pair of power vias is joined by one straight track on each layer it serves, and the feeds meet the pair at 90°.
- **+5V_OUT to JP1** runs 0.7 mm on L4 down the left side and along the bottom (about 43 mm). Every shorter path crosses the CP2105's hop zone: +3V3 and +5V on L4, the ECI CTS/RTS and LED hops on L3.
- **LED lines** run along the gaps between the LED names and drop into each cathode from above, so no name is printed over copper: TX0, RX0 and RX1 through a 0.2 mm 45° step and then 0.33-0.53 mm straight into the pad, TX1 straight down from its via.
- **CP2105 pins:** tracks are no wider than the pin (0.25 mm) for the first 0.3 mm out of it. REGIN (pin 7) and the VBUS sense (pin 8) join in a symmetric Y under the package (arms 90° apart, no wedge between the pins), which continues down and round into C3.
- **GND stitching:** 0.6 mm vias on a 2.5 mm grid wherever there is room (clear of parts, tracks, holes and silk text), plus six placed by hand round U1, between the UART1 51 Ω pads and by the LEDs (the owner's, §13; the one between R9 and R8 is 0.5 mm, to keep 0.35 mm from their pads).
- **L2 under the USB vias:** the four D+/D- crossing vias' antipads merge into a void of about 1.2 × 2 mm in the GND plane under the pair. That is irrelevant at 12 Mb/s.
- **Geometry:** a track meets a pad along the pad's axis, square to its side or along a radius of a rounded edge (the 5 V traces into the jumpers aim at the centre of the pad's rounded corner), and branches leave at 90° or 180° (the REGIN/VBUS-sense Y at 135°): no acute angle anywhere (acid traps, and the wedges between a slanted track and a pad edge). Bends are 45°: every right-angle corner is chamfered (the owner's rule, §13), and a track runs straight far enough out of a pad that the bend's inner corner stays ≥ 0.15 mm from it (no notch between the slanted edge and the pad). The CP2105 pins go straight out into their vias (staggered 0.6 mm where they are neighbours). `tools/check_geometry.py` checks every junction, bend and pad entry on every copper layer against the pads' real outlines, which KiCad's DRC does not.

### 6.3 Vias and pads (JLCPCB)

JLCPCB plugs 4-layer vias with solder mask by default, and plugged vias must stay ≥ 0.35 mm from any mask opening. A `.kicad_dru` rule enforces 0.35 mm physical clearance from every via to every pad. So no via sits in a pad, including the CP2105 exposed pad: that pad is "GND (optional)" and joins pin 2, which has its own GND via. GND pads take thermal reliefs (0.25 mm gap, 0.3-0.4 mm spokes) for hand soldering, U1's GND pin 2 included. Only U1's exposed pad (pad 25) joins the pour solid.

### 6.4 Silkscreen

Top side only. Labels are 1.0 mm high, the connector pin names 0.9 mm (1.05 mm of ink on the 1.25 mm pitch), all with
a 0.15 mm stroke. The board label is 0.85 mm wide.

- **Ports:** behind each GH 6P's pads, a strip with the pin names 5V TX RX CTS RTS GND, one under each pin, reading
  upward, then the port's 51 Ω row. The board was made 4 mm taller (48 × 32 mm) for these strips. Beside pin 1: the
  port's 5 V jumper, then its name (UART1 right of J3, UART0 left of J2).
- **Other:** board label, PWR over the power LED, TX1/RX1/TX0/RX0 left of the activity LEDs; on the GH4 board
  VBUS/D-/D+/GND behind J1's pads.
- No reference designators and no group labels: they are on F.Fab, and `fab/<board>-assembly-top.pdf` (3.5×) shows
  every part with its designator for hand assembly. Nothing on the bottom.
- Silk over copper (all under mask, so it prints normally): the TX/RX/CTS/RTS names sit over their own pin's trace.
  On a 1.25 mm pitch with the trace in the middle of each column there is no free gap, and their ink is 0.2 mm apart.
  The GH4 input names likewise sit over the traces leaving J1's pads. The GH footprint's pin-1 tick crosses the 5 V
  trace to the jumper. The LED names and port names are clear of copper.

## 7. Fabrication

`sh tools/make_fab.sh cp2105-usbc-v0.1 cp2105-gh4-v0.1` writes `<board>/fab/`:

- Gerbers: X2, Protel extensions, 11 layers.
- Excellon drill in mm with PTH and NPTH in separate files, plus drill maps.
- The zip for upload.
- A BOM (MPN, LCSC, Spec).
- A pick-and-place file, only for a possible JLC assembly later.
- An assembly drawing (`<board>-assembly-top.pdf`, 3.5× on A4): every part's fab outline with its designator, sized to fit inside the body (0.3 mm on an 0402), and the outline. No silk on it, so nothing strikes through the small designators.
- An order sheet (`<board>-jlcpcb-order.txt`): the file to upload and the order-form choices below.

The boards' saved plot settings also use Protel extensions and subtract mask from silk, so a plot from the KiCad GUI matches.

JLCPCB order:

| Setting | Value |
|---|---|
| Layers | 4 |
| Thickness | 1.6 mm |
| Layer stackup | JLC04161H-7628 (or "no requirement", the same build) |
| Surface finish | ENIG recommended (flat pads for the 0.5 mm QFN and USB-C pins) |
| Via covering | plugged (the 4-layer default) |
| Mark on PCB | Remove Mark (keeps JLCPCB's order number off the silkscreen, as on the owner's other boards) |
| Min via | 0.3 mm (no extra cost) |
| Impedance control | not needed |

## 8. BOM and sourcing

See `<board>/fab/<board>-bom.csv`. LCSC numbers were checked on jlcpcb.com and lcsc.com on 2026-12-18.

| Ref | Part | LCSC | Note |
|---|---|---|---|
| U1 | Silicon Labs CP2105-F01-GMR, QFN-24 4×4 | C109102 | |
| U2 | ST USBLC6-2SC6, SOT-23-6 | C7519 | |
| J1 (C) | Kosmodrom "USB-Type-C-B-229" (uartc's part) | — | alternate HRO TYPE-C-31-M-12 (C165948), same land; in the BOM "Alternate" column |
| J1 (GH) | JST SM04B-GHS-TB(LF)(SN) | C189895 | |
| J2, J3 | JST SM06B-GHS-TB(LF)(SN) | C133065 | many "1.25 mm" clones are Molex PicoBlade, not GH |
| FB1 | Murata BLM18KG121TN1D, 0603, 3 A | C85831 | |
| F1 | Bourns MF-PSMF110X-2, 0805 | C89658 | alt. MF-PSMF075X-2 (C116173) |
| C1 | 10 µF 25 V X5R 0603 | C96446 | |
| C2 | 1 µF 0603 | C15849 | |
| C3, C5, C6, C9 | 100 nF 0603 | C14663 | |
| C4 | 4.7 µF 16 V 0603 | C19666 | |
| C7 | 4.7 µF 25 V X5R **0805** | C1779 | VPP |
| C8 (C) | 1 nF 2 kV X7R **1206** | C9196 | shell |
| R1 | 4.7 kΩ 0402 | C25900 | |
| R2-R9 | 51 Ω 0402 | C25125 | |
| R10 | 1 kΩ 0402 | C11702 | |
| R11-R14 | 470 Ω 0402 | C25117 | |
| R15, R16 (C) | 5.1 kΩ 0402 | C25905 | |
| R17 (C) | 1 MΩ 0402 | C26083 | |
| D1 | green 0603 NationStar NCD0603G1 | C84267 | |
| D2-D5 | red 0603 KENTO KT-0603R | C2286 | |

## 9. Assembly (hand)

1. CP2105 first, with hot air or a hot plate. Its exposed pad is optional (GND through pin 2), so solder the perimeter pins at least. Check the 0.5 mm pins for bridges.
2. USBLC6 and the USB connector. The USB-C shell tabs are through-hole; solder them from both sides.
3. Passives, LEDs (cathode mark toward the left on the LED column, toward D1's left on the PWR LED), then the GH connectors.
4. Leave JP1/JP2 closed unless a port must not supply 5 V.

## 10. Bring-up

1. Before fitting U1: plug USB and check +5 V on C1 and +5 V_OUT on both port pin 1s (F1 and jumpers).
2. Fit U1. Check VDD = 3.3-3.6 V on C5, then that it enumerates (VID 10C4, PID EA70, two interfaces) and that the PWR LED is on.
3. Program the configuration once (§5). Unplug and replug: TX/RX LEDs now blink at 7.5 Hz during transfers.
4. Loopback each port with a cable joining pin 2 to pin 3 and pin 4 to pin 5. Test at 115200 and 921600 on both, and at 2 Mbd on UART0. Then test with RTS/CTS on.
5. Cut a jumper and check that pin 1 of that port is dead.

## 11. Verification

- ERC 0 on both schematics. DRC with schematic parity, refilled zones and all severities: 0 violations, 0 unconnected, 0 parity issues on both boards (kicad-cli 10.0.7). `tools/check_geometry.py`: 0 acute junctions, 0 right-angle corners, 0 slanted pad entries and 0 notches beside pads on both boards. The drill files hold one 0.3 mm hole per via (124 on the USB-C board, 127 on the GH4 board).
- Board images: `tools/make_images.py` writes `<board>/images/<board>-{top,bottom,angle}.png` (kicad-cli raytraced renders, shown in the README). KiCad 10 has no 3D model of the HRO TYPE-C-31-M-12, so `tools/make_lib.py` writes a simplified one (shell, mouth, tongue, rear legs, from the data sheet's dimensions) to `lib/cp2105.3dshapes` and the footprint points at it. Nor is there a model under the CP2105 footprint's name (its 2.75 mm exposed-pad land, DS Table 9), so the board shows KiCad's QFN-24 EP 2.7 mm model, which is the CP2105's own package (4 × 4 mm, exposed pad 2.70 mm typ, DS Table 8; the model is 0.77 mm high, the chip 0.75 mm typ). Both are for the 3D view only; `make_images.py` stops if any part's model file is missing.
- Every area of both boards was rendered at 50-80 px/mm (copper with and without the pours, mask + silk) and inspected.
- Research and its independent verification (2026-12-18): CP2105 DS Rev 1.1, AN721 Rev 1.2, CP2105-EK Rev 0.5, Holybro baseboard docs and schematics, DS-009, JLCPCB capability, impedance and assembly pages, LCSC/JLC part data. The verifiers confirmed every critical fact. Their one correction was the USB width (9.38 mil rather than 9.24 mil), which is applied.
- Data sheets: `datasheet/` (see `docs/third-party-files.md`).

## 12. Review (2026-12-18)

After the first layout, four independent reviewers checked the design: electrical against the data sheets, layout and SI/PI, manufacturability and hand soldering, and requirements traceability. A second agent then tried to refute each finding. No critical findings. Outcome:

| Finding | Severity | Action |
|---|---|---|
| No designators on the silk of a hand-assembled board, no assembly drawing | major | Designators added (0.8 mm, auto-placed), group labels for the resistor rows, assembly PDF in `make_fab.sh`. **Superseded by §13:** designators and group labels removed, assembly PDF kept |
| Port 5 V on the 0.5 oz inner layer at 0.5 mm, single vias at layer changes; VBUS to FB1 through one via | minor | 1.0 mm on L3, 0.7 mm on L4, two vias at every change; VBUS L3 0.8 mm into two vias at FB1 |
| No capacitor at U2's VBUS pin (ST Fig. 17) | minor | C9 100 nF at the pin |
| Bottom pin names 0.1 mm apart | minor | odd/even staggered. **Superseded by §13:** pin names moved to the top, in one row with a 0.2 mm ink gap (§6.4) |
| LED names touching the LED polarity bars; text over stitching vias | minor | names moved 0.3 mm left; stitching kept clear of all text |
| "5V0"/"5V1" reads as 5.0 V / 5.1 V | minor | renamed "U0 5V" / "U1 5V". **Superseded by §13:** no jumper names; each jumper sits by its port's 5V pin |
| J1 BOM row mixed the Kosmodrom MPN with the HRO LCSC number | minor | MPN Kosmodrom, no LCSC; HRO + C165948 in the new "Alternate" column |
| Notes claimed the CP2105 survives a port short | minor | corrected (§4) |
| Saved plot settings had Protel extensions off | minor | turned on |
| No reverse blocking on the port 5 V (back-feed with an FC's TELEM 5 V while the jumper is closed) | minor | kept as specified: the jumper is the control, and a diode would cost 0.3-0.4 V on pin 1. Documented (§4) |
| Activity LEDs need the one-time CP2105 configuration | minor | kept; procedure in §5. The alternative is to drive the LEDs from the UART lines (VIO, 1 kΩ, LED to the chip side of each 51 Ω), which works on blank parts |
| USB-C D± row joins run under the connector body, insulated only by mask | minor | kept, as on uartc with the same connector. **Superseded by §13:** redone behind the pad row |
| USB-C overhang 0.2 mm vs 0.46 mm in the HRO drawing | minor | kept at 0.2 mm (0.195; uartc about 0.17 mm, its pads 7.53 mm from the edge); check the first boards with a thick-overmold cable |
| Decoupling 3-8 mm from U1; one GND via at U1 | minor | kept: the plugged-via rule rules out vias in the exposed pad. It is a 12 Mb/s part with on-chip regulation |

## 13. Owner review (2026-12-18)

The owner's review of the first layout, and what changed:

| Finding | Action |
|---|---|
| Designators and the "R2-R5" / "R9-R6" / "R11-R14" labels are clutter, while the JST pinouts were missing from the top | All designators and group labels removed (F.Fab and the assembly PDF keep them). The pin names went to the top, directly behind each GH 6P's pads; the board grew from 28 to 32 mm for them. Bottom silk removed |
| "U1 5V" / "U0 5V" is confusing (U1 is the CP2105) | No jumper names. Each jumper sits beside pin 1 of its port, next to that pin's "5V", with the port name next to it |
| Two +5V_OUT vias joined at an acute angle at JP1 (acid trap) | Each power via pair is now joined by one straight track per layer, fed at 90° (§6.2). Every junction and pad entry was redone at 90° / 180° or along the pad axis (C1-F1, C3/C2/REGIN, C6/+3V3, VPP/C7, CC1/CC2, the CP2105 pins, shell RC, VBUS on L3). `tools/check_geometry.py` added; it found 27 such spots in the first layout and finds 0 now |
| USB-C D+ looped around the D- vias under the connector: not how a pair is matched | Redone (§6.2): B7/B6 cross on L4 through vias right behind the pad row; A6/A7 run straight on as the pair |
| Port 5 V trace and GND via under the GH silk bracket (found while checking the above) | Both moved onto the inner half of the pin pads, clear of the bracket's long edge; the footprint's pin-1 tick still crosses the 5 V trace (§6.4) |
| The USB-C project's root sheet pointed at the template's schematic (KiCad fixed it on open) | `make_projects.py` now writes the right sheet, as KiCad does |

An independent review of that rework then found the following (all checked against the board geometry):

| Finding | Action |
|---|---|
| §13 claimed the 5 V trace was clear of the GH silk; the pin-1 tick still crosses it | Wording corrected. The tick stays (it is the connector's pin-1 mark, silk over mask) |
| LED names printed over their own traces; the UART1 LED vias 0.15 mm from the names | All four LED lines rerouted into the cathodes from above, in the gaps between the names; the UART1 LED vias moved clear |
| Pin names over their traces and 0.2 mm apart; the GH4 input names over their traces | Kept: structural on a 1.25 mm pitch (§6.4) |
| The JP1/JP2 via pairs are fed at 90°, not "in line" as the notes said | Wording corrected (§6.2); no acute angle |
| Tracks wider than the CP2105's 0.25 mm pins (+3V3 0.4, +5V 0.3) | Necked to 0.25 mm for the first 0.3 mm |
| J2's mounting tabs had no via while J3's had | J2's tabs get a via each, as J3's |
| Long +5V_OUT route to JP1 | Kept; reason in §6.2 |
| L2 void under the USB-C D+/D- vias | Kept; irrelevant at 12 Mb/s (§6.2) |

A three-lens verification (copper and manufacturability, silkscreen and usability, docs and fab outputs), with each
finding then checked by a separate agent trying to refute it, added:

| Finding | Action |
|---|---|
| Fab outputs older than the boards | Regenerated; README's regenerate block now ends with `make_fab.sh` |
| 0402 designators unreadable in the assembly PDF (0.6 mm text in a 0.5 mm body, silk marks striking through) | Each fab designator sized to its body (0.3 mm on 0402); the drawing plots F.Fab and the outline only, at 3.5× so it clears the title block |
| U1 pin 2 flooded solid: the relief rule exempted all of U1 | Rule now exempts only pad 25 (the exposed pad); pin 2 gets reliefs |
| USB-C B-row crossing tracks 0.2 mm while the pair is 0.24 mm | 0.24 mm |
| §4 said the jumper bridge is under mask; it is bare | Corrected |
| §6.2 sizes, a stale §12 row and §13 row 3 out of date | Corrected |
| No "Mark on PCB" setting: JLCPCB's order number could land on the pin names | "Remove Mark" in §7 and in each board's order sheet |
| L3 VBUS run 0.8 mm (refuted: documented choice, about 5 mΩ); GND pour under the USB-C shell (refuted: not a rule here, harmless) | Kept |

The owner then edited the USB-C board in KiCad (2026-12-18). The edits are ported into `tools/gen_pcb.py` and applied
to both boards:

| Edit | Ported as |
|---|---|
| 14 of the 16 right-angle track corners chamfered to 45° (USB-C shell, +5V on L1 and L4, VBUS on L3, SCI RTS/CTS, the LED lines on L1 and L3) | As drawn, on both boards, except the three L1 LED lines (next row) and the chamfer beside C3, whose 0.36 mm leg left a notch against the pad (now 0.2 mm, so 0.33 mm of straight track leaves the pad). The two corners left at REGIN/VBUS sense under the CP2105 are now a symmetric Y (§6.2). `check_geometry.py` now flags any right-angle corner |
| LED lines cut diagonally into their cathode pads (45° pad entry) | A 0.2 mm 45° step, then 0.33-0.53 mm straight into the pad |
| SCI CTS moved to one 45° jog at y 111.4 | As drawn |
| +3V3 LED-bus via moved onto the bus, between R14 and R11 | As drawn |
| Six GND stitching vias round U1, the UART1 51 Ω row and the LEDs | Kept. The one between R9 and R8 was 0.30 mm from their pads (rule 0.35, DRC error): now 0.5 mm and 0.05 mm lower. The one at (138.8, 114.1) sat under the RX1 name: moved left of it, to (136.0, 114.1) |

A three-lens review of that port (copper, images and 3D models, docs and fab outputs), each finding then checked by
a separate agent trying to refute it, found:

| Finding | Action |
|---|---|
| The 0.4 mm LED steps ended 0.125 mm above the D3/D5 pads: their inner corner was 0.08 mm from the pad, a notch | 0.2 mm steps (0.33 mm straight into D3/D5, 0.53 mm into D2) |
| The owner's chamfer beside C3 left the same notch (0.08 mm) | Shorter chamfer (§13 above) |
| The port 5 V traces bent 0.3 mm above the jumper pads, leaving a narrow slot over the pads' corner (older than this change) | They now run at 45° straight at the centre of the jumper pad's rounded corner (r 0.5 mm), meeting its edge square |
| `check_geometry.py` judged pad entries on the pads' bounding boxes and missed such notches | It now uses the pads' real outlines and checks rule 4: a 45° bend next to a pad keeps its inner corner ≥ 0.15 mm from it |
| `make_images.py` would render a part whose model file is missing without it and without an error | It checks every model path first and stops |
| The angled view changed on every run (perspective), and hid the "0" of UART0 | Orthographic and turned less: identical files for an unchanged board, UART0 and PWR readable |
| The QFN stand-in was described as 0.9 mm high and the CP2105 as having a 2.75 mm pad | Corrected (§11): the model is 0.77 mm, the chip 0.75 mm with a 2.70 mm pad; 2.75 mm is the land |
| The receptacle model's legs reached 0.9 mm behind the shell (drawing: 0.40) and its docstring said 16 legs and 7.3 mm | Legs 0.45 mm; docstring describes what is drawn |
| USB-C overhang given as 0.17, 0.2 and 0.22 mm in different places | 0.2 mm (0.195) everywhere |
| §6.2 / §13 wording on the LED entries, the 90/180° branch rule (the Y is at 135°) | Corrected |
| Order sheets said "the four GH ports" | Corrected in `make_fab.sh` |
| README's regenerate steps had no DRC/ERC | Added (both must report 0) |
| A 0.2 mm GND pour strip between SCI RTS and CTS where the owner moved CTS (refuted: at the zone's minimum width, anchored at both ends, DRC clean) | Kept |
