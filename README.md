# CP2105-DUAL-UART
USB to dual UART adapter based on the Silicon Labs CP2105, with two JST GH 6-pin ports in the Pixhawk TELEM pinout.

KiCad 10 projects, made by the generators in `tools/` (KiCad's bundled Python with `pcbnew`).

| Folder | Board label | USB input |
|---|---|---|
| `cp2105-usbc-v0.1` | CP2105-DUAL-UART-C-rA01 | USB-C |
| `cp2105-gh4-v0.1` | CP2105-DUAL-UART-GH-rA01 | JST GH 4-pin, Holybro Pixhawk 6X baseboard USB pinout (1 VBUS, 2 D-, 3 D+, 4 GND) |

- 48 x 32 mm, 4 layers 1.6 mm (JLCPCB JLC04161H-7628), 4x M2 holes, all parts on top, hand-solder pads.
- **UART0** (J2, bottom edge) = CP2105 ECI, up to 2 Mbd. **UART1** (J3, top edge) = SCI, up to 921600 Bd.
- Ports: 1 +5V, 2 TX out, 3 RX in, 4 CTS in, 5 RTS out, 6 GND. This is the flight controller's own pinout (not crossed), as on Holybro's UART-to-USB converter, so a cable to an FC must swap 2/3 and 4/5.
- 5 V on pin 1 of each port comes from USB through a 1.1 A PTC and a cuttable jumper, the pad pair beside that port's "5V" pin name. Cut it when the port goes to an FC's TELEM 5 V.
- **The TX/RX LEDs need a one-time CP2105 configuration** (GPIO.0/1 as TX/RX LED on both interfaces), see `docs/design_notes.md` §5.

Design notes: [docs/design_notes.md](docs/design_notes.md). Fab outputs: `sh tools/make_fab.sh cp2105-usbc-v0.1 cp2105-gh4-v0.1` writes `<board>/fab/`.

Regenerate (macOS, KiCad 10):
```
python3 tools/make_projects.py && python3 tools/make_lib.py && python3 tools/gen_sch.py
KPY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3
$KPY tools/gen_pcb.py usbc && $KPY tools/gen_pcb.py gh4
$KPY tools/check_geometry.py cp2105-usbc-v0.1/cp2105-usbc-v0.1.kicad_pcb   # acute angles, pad entries (beyond DRC)
$KPY tools/check_geometry.py cp2105-gh4-v0.1/cp2105-gh4-v0.1.kicad_pcb
sh tools/make_fab.sh cp2105-usbc-v0.1 cp2105-gh4-v0.1   # always after the last board change: fab/ is committed
```
JLCPCB: upload `<board>/fab/<board>-gerbers.zip` and set the order form as in `<board>/fab/<board>-jlcpcb-order.txt`.
Once a board has been edited by hand in KiCad, edit it there and do not rerun the generators.
