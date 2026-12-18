"""Build the CP2105 dual-UART boards from their schematics.

  KPY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3
  $KPY tools/gen_pcb.py usbc|gh4 [--place-only]

Board: 48 x 28 mm, 4 layers 1.6 mm (JLC04161H-7628), M2 holes 2.75 mm in from each corner.
  left edge   : J1, USB-C (uartc's land, body 0.17 mm over the edge) or JST GH 4P side entry
  top edge    : J3 = UART1 (CP2105 SCI, USB interface 1), JST GH 6P side entry
  bottom edge : J2 = UART0 (CP2105 ECI, USB interface 0)
  top left    : input power (FB1, C1, F1) and the PWR LED
  right end   : activity LEDs TX1, RX1, TX0, RX0
Layers: L1 parts and most routing; L2 solid GND; L3 the SCI TX, ECI CTS/RTS and UART1-LED hops plus +5V_OUT to JP2
and VBUS; L4 the RX hops, +5V, +3V3, +5V_OUT to JP1 and the USB-C D- link. GND pour on L1/L3/L4 where free.
The CP2105's pin order around the package (CTS, RTS, RX, TX) runs against the TELEM order (TX, RX, CTS, RTS), so
every port needs crossings whatever the placement; they are done with 0.3/0.45 mm vias into L3/L4.
Vias: 0.3 mm drill (JLC's no-cost size), tented; JLC plugs 4-layer vias with mask, so every via is kept >= 0.35 mm
from pad openings (rule in the .kicad_dru) and none sits in a pad.

This script rebuilds a board from scratch (it deletes the .kicad_pcb first). It is the record of how the boards
were made: once a board has been edited by hand in KiCad, edit it in KiCad and do not rerun this.
"""
import sys, os, math, re
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pcbnew
from pcbgen import Board, P, mm, r4, F, B, IN1, IN2

VARIANT = sys.argv[1]
PLACE_ONLY = "--place-only" in sys.argv
REPO = os.path.abspath(os.path.join(HERE, ".."))
PRJ = {"usbc": "cp2105-usbc-v0.1", "gh4": "cp2105-gh4-v0.1"}[VARIANT]
LABEL = {"usbc": "CP2105-DUAL-UART-C-rA01", "gh4": "CP2105-DUAL-UART-GH-rA01"}[VARIANT]
PDIR = os.path.join(REPO, PRJ)
OUT = os.path.join(PDIR, PRJ + ".kicad_pcb")
SCH = os.path.join(PDIR, PRJ + ".kicad_sch")

BX0, BY0, BX1, BY1 = 100.0, 100.0, 148.0, 128.0
CY = 114.0
HOLES = [(102.75, 102.75), (145.25, 102.75), (102.75, 125.25), (145.25, 125.25)]
KEEP_R = 2.5                                    # M2 washer (5 mm) on bare laminate, outer layers
L3, L4 = IN2, B                                 # In2.Cu, B.Cu

bd = Board(OUT, SCH, PRJ, {"cp2105": os.path.join(REPO, "lib", "cp2105.pretty")})
b = bd.b
T, V, pad = bd.T, bd.V, bd.pad


def VS(net, x, y):
    """signal via: 0.3 drill / 0.45 pad (JLC no-cost for multilayer), tented"""
    return V(net, x, y, 0.3, 0.45)


def VP(net, x, y):
    """power via: 0.3 drill / 0.6 pad"""
    return V(net, x, y, 0.3, 0.6)


def VG(x, y):
    """GND via next to a small pad: 0.3 drill / 0.5 pad"""
    return V("GND", x, y, 0.3, 0.5)


# ------------------------------------------------------------------ placement
UX, UY = 124.0, CY                               # U1 CP2105
X23 = 133.5                                      # J2 / J3 centre x
J3Y, J2Y = BY0 + 3.0, BY1 - 3.0                  # GH 6P origins: MP tabs 0.3 mm inside the edge
RT, RB = BY0 + 7.7, BY1 - 7.7                    # 51R rows (top: R6-R9, bottom: R2-R5)
LEDX, LEDR = 141.6, 144.8                        # activity LED column and its resistors
LEDY = {"D4": 112.0, "D5": 114.0, "D2": 116.4, "D3": 118.4}     # TX1, RX1, TX0, RX0
LEDRES = {"D4": "R13", "D5": "R14", "D2": "R11", "D3": "R12"}

PLACE = {
    "U1": (UX, UY, 0),
    "J3": (X23, J3Y, 180),                       # UART1, pin 1 (5V) at the right end
    "J2": (X23, J2Y, 0),                         # UART0, pin 1 (5V) at the left end
    # UART1 (SCI) 51R row in front of J3, chip side (pin 1) at the bottom: rot 90
    "R6": (X23 + 1.875, RT, 90), "R7": (X23 + 0.625, RT, 90), "R8": (X23 - 0.625, RT, 90), "R9": (X23 - 1.875, RT, 90),
    # UART0 (ECI) 51R row in front of J2, chip side (pin 1) at the top: rot 270
    "R2": (X23 - 1.875, RB, 270), "R3": (X23 - 0.625, RB, 270), "R4": (X23 + 0.625, RB, 270), "R5": (X23 + 1.875, RB, 270),
    # cuttable 5 V jumpers
    "JP1": (125.0, 124.6, 0),                    # pad 2 (+5V_UART0) on the right, toward J2 pin 1
    "JP2": (140.9, 106.0, 90),                   # pad 2 (+5V_UART1) on top, toward J3 pin 1
    # U1 support: +3V3 caps under the USB pair (pin 1 = +3V3 on top), REGIN caps under pins 7/8
    "C4": (116.2, 117.5, 270), "C5": (117.8, 117.5, 270), "C6": (119.4, 117.5, 270),
    "C3": (121.4, 118.4, 270), "C2": (121.4, 121.8, 270),
    "R1": (123.75, 120.3, 90),                   # RST pull-up, RST (pin 2) on top
    "C7": (129.4, 112.6, 0),                     # VPP
    # input power, top left
    "U2": (114.0, CY, 0),
    "C9": (115.4, 111.2, 180),                   # 100 nF at U2 VBUS (pin 1 = VBUS on the right)
    "FB1": (112.9, 108.6, 0), "C1": (116.3, 108.6, 0), "F1": (116.4, 106.1, 0),
    "R10": (113.4, 106.1, 180), "D1": (110.5, 106.1, 0),
}
for d, y in LEDY.items():
    PLACE[d] = (LEDX, y, 0)                      # K on the left
    PLACE[LEDRES[d]] = (LEDR, y, 180)            # pin 2 (to the anode) on the left
if VARIANT == "usbc":
    PLACE.update({
        "J1": (103.455, CY, 270),                # pads 7.5 mm from the edge, as uartc (7.53)
        "R15": (110.6, 111.7, 90),               # CC1 Rd, CC1 at the bottom pad
        "R16": (110.6, 116.3, 270),              # CC2 Rd, CC2 at the top pad
        "C8": (109.6, 121.0, 0), "R17": (109.6, 123.4, 0),     # shell RC (as uartc)
    })
else:
    PLACE.update({"J1": (103.0, CY, 270)})       # GH 4P: MP tabs 0.3 mm inside the edge

for ref, (x, y, rot) in PLACE.items():
    bd.place(ref, x, y, rot)
for i, (hx, hy) in enumerate(HOLES):
    bd.hole("H%d" % (i + 1), "MountingHole:MountingHole_2.2mm_M2", hx, hy)
missing = [r for r in bd.comps if r not in bd.fps]
assert not missing, missing


def near(a, bb_, tol=1e-3):
    return abs(a[0] - bb_[0]) < tol and abs(a[1] - bb_[1]) < tol


def U(n):
    return pad("U1", str(n))


# orientation checks
assert near(U(1), (UX - 1.975, UY - 1.25)) and near(U(7), (UX - 1.25, UY + 1.975))
assert near(U(13), (UX + 1.975, UY + 1.25)) and near(U(19), (UX + 1.25, UY - 1.975))
assert near(pad("J3", "1"), (X23 + 3.125, J3Y + 1.85)) and near(pad("J2", "1"), (X23 - 3.125, J2Y - 1.85))
assert near(pad("R6", "1"), (X23 + 1.875, RT + 0.598)) and near(pad("R2", "1"), (X23 - 1.875, RB - 0.598))
assert near(pad("C3", "1"), (121.4, 118.4 - 0.863)) and near(pad("R1", "2"), (123.75, 120.3 - 0.598))
assert near(pad("JP1", "2"), (125.65, 124.6)) and near(pad("JP2", "2"), (140.9, 105.35))
assert near(pad("D4", "1"), (LEDX - 0.875, 112.0)) and near(pad("R13", "2"), (LEDR - 0.598, 112.0))
assert near(pad("R10", "1"), (113.998, 106.1)) and near(pad("D1", "2"), (111.375, 106.1))

bd.rect_outline(BX0, BY0, BX1, BY1)
if PLACE_ONLY:
    pcbnew.SaveBoard(OUT, b)
    print("placed", len(bd.fps))
    sys.exit(0)

W_USB, W_SIG, W_PWR = 0.24, 0.2, 0.5

# ================================================================== USB input
if VARIANT == "usbc":
    JX, JRE = 107.5, 108.225
    Y = {k: CY + d for k, d in (("GND1", -3.25), ("VB1", -2.45), ("CC1", -1.25), ("DNb", -0.75), ("DPa", -0.25),
                                ("DNa", 0.25), ("DPb", 0.75), ("CC2", 1.75), ("VB2", 2.45), ("GND2", 3.25))}
    assert near(pad("J1", "A6"), (JX, Y["DPa"])) and near(pad("J1", "B7"), (JX, Y["DNb"]))
    # D- (B7, A7) joined on L4 through two vias under the connector body; D+ (A6, B6) joined on L1 around them
    for k in ("DNb", "DNa"):
        VS("USB_D_N", 105.95, Y[k])
        T("USB_D_N", [(JX, Y[k]), (105.95, Y[k])], 0.2)
    T("USB_D_N", [(105.95, Y["DNb"]), (105.95, Y["DNa"])], 0.2, L4)
    T("USB_D_P", [(JX, Y["DPa"]), (105.25, Y["DPa"]), (105.25, Y["DPb"]), (JX, Y["DPb"])], 0.2)
    # pair to U2 (D+ on pin 1 / top, D- on pin 3 / bottom)
    p1, p3 = pad("U2", "1"), pad("U2", "3")
    T("USB_D_P", [(JX, Y["DPa"]), (110.4, Y["DPa"]), (111.1, p1[1]), p1], W_USB)
    T("USB_D_N", [(JX, Y["DNa"]), (110.4, Y["DNa"]), (111.1, p3[1]), p3], W_USB)
    # CC1 / CC2 Rd right behind their pads, GND vias beside
    T("CC1", [(JX, Y["CC1"]), (110.1, Y["CC1"]), pad("R15", "1")], W_SIG)
    T("CC2", [(JX, Y["CC2"]), pad("R16", "1")], W_SIG)
    VG(110.6, 110.05)
    T("GND", [pad("R15", "2"), (110.6, 110.05)], 0.3)
    VG(110.6, 117.95)
    T("GND", [pad("R16", "2"), (110.6, 117.95)], 0.3)
    # J1 GND pads: top one into R15's GND pad, bottom one to a via
    T("GND", [(JX, Y["GND1"]), (109.9, Y["GND1"]), (110.3, 111.1), pad("R15", "2")], 0.3)
    VP("GND", 108.95, 117.55)
    T("GND", [(JX, Y["GND2"]), (108.6, Y["GND2"]), (108.95, 117.55)], 0.3)
    # VBUS pads: a via behind each, joined on L3 to FB1's via and U2's VBUS via
    VP("VBUS", 108.95, Y["VB1"])
    VP("VBUS", 108.95, Y["VB2"])
    T("VBUS", [(JX, Y["VB1"]), (108.95, Y["VB1"])], W_PWR)
    T("VBUS", [(JX, Y["VB2"]), (108.95, Y["VB2"])], W_PWR)
    T("VBUS", [(108.95, Y["VB2"]), (109.7, 115.7), (109.7, Y["VB1"]), (108.95, Y["VB1"])], W_PWR, L3)
    T("VBUS", [(108.95, Y["VB1"]), (108.95, 109.4), (109.8, 108.6), (110.8, 108.6)], 0.8, L3)
    # shell: the four THT tabs joined on L4, then 1M || 1nF 2kV to GND (C8, R17)
    sh = sorted(bd.pads("J1", "SH"))
    (xl, yt), (xl2, yb), (xr, yt2), (xr2, yb2) = sh[0], sh[1], sh[2], sh[3]
    T("USB_SHIELD", [(xr, yt), (xl, yt), (xl, yb), (xr, yb)], 0.4, L4)
    T("USB_SHIELD", [(xr, yb), (xr, yb + 0.6), (107.4, 120.0), pad("C8", "1")], 0.4)
    T("USB_SHIELD", [pad("C8", "1"), (108.4, 122.6), pad("R17", "1")], 0.3)
    VG(111.2, 122.6)
    T("GND", [pad("C8", "2"), (111.2, 122.6)], 0.4)
    T("GND", [pad("R17", "2"), (111.2, 122.6)], 0.3)
else:
    # JST GH 4P, Holybro baseboard USB pinout: 1 VBUS, 2 D-, 3 D+, 4 GND (pin 1 at the top)
    gv, gn, gp, gg = (pad("J1", str(n)) for n in (1, 2, 3, 4))
    assert near(gv, (104.85, CY - 1.875)) and near(gg, (104.85, CY + 1.875))
    p1, p3 = pad("U2", "1"), pad("U2", "3")
    # D- is above D+ on the connector but below it on U2: D+ crosses under D- on L4
    VS("USB_D_P", 106.4, gp[1])
    T("USB_D_P", [gp, (106.4, gp[1])], W_USB)
    VS("USB_D_P", 108.6, 112.6)
    T("USB_D_P", [(106.4, gp[1]), (108.6, 112.6)], W_USB, L4)
    T("USB_D_P", [(108.6, 112.6), (110.6, 112.6), (111.1, p1[1]), p1], W_USB)
    T("USB_D_N", [gn, (107.4, gn[1]), (109.0, p3[1]), p3], W_USB)
    # VBUS straight up to FB1
    T("VBUS", [gv, (106.6, gv[1]), (109.6, 109.1), (110.8, 108.6), pad("FB1", "1")], W_PWR)
    VP("VBUS", 110.8, 108.6)
    # GND pin and mounting tabs
    VG(106.4, 116.7)
    T("GND", [gg, (106.0, gg[1]), (106.4, 116.7)], 0.4)
    for mp in bd.pads("J1", "MP"):
        vy = mp[1] + (1.75 if mp[1] > CY else -1.75)
        VP("GND", mp[0] + 0.9, vy)
        T("GND", [mp, (mp[0] + 0.9, vy)], 0.4)

# U2: GND pin 2 to a via between the diverged pair, VBUS pin 5 to a via between the outgoing pair (L3 to FB1)
p2, p5 = pad("U2", "2"), pad("U2", "5")
VG(111.5, CY)
T("GND", [p2, (111.5, CY)], 0.3)
# pins 1-6 and 3-4 are joined only inside the USBLC6: a straight trace under the body keeps the line continuous
T("USB_D_P", [pad("U2", "1"), pad("U2", "6")], W_USB)
T("USB_D_N", [pad("U2", "3"), pad("U2", "4")], W_USB)
VS("VBUS", 116.6, CY)
T("VBUS", [p5, (116.6, CY)], 0.3)
T("VBUS", [(116.6, CY), (117.45, 113.15), (117.45, 111.2), (113.2, 111.2), (110.8, 108.8), (110.8, 108.6)], 0.4, L3)
# C9 100 nF right at U2's VBUS (ST DS4260 Fig. 17): VBUS via beside its pin 1, GND via beside pin 2
VP("VBUS", 117.45, 111.2)
T("VBUS", [pad("C9", "1"), (117.45, 111.2)], 0.4)
VG(113.4, 110.3)
T("GND", [pad("C9", "2"), (113.8, 110.7), (113.4, 110.3)], 0.4)
# FB1 input: two vias (all VBUS current changes layer here on the USB-C board)
if VARIANT == "usbc":
    VP("VBUS", 110.8, 108.6)
    T("VBUS", [(110.8, 108.6), pad("FB1", "1")], W_PWR)
VP("VBUS", 110.0, 108.6)
T("VBUS", [(110.0, 108.6), (110.8, 108.6)], W_PWR)
T("VBUS", [(110.0, 108.6), (110.8, 108.6)], 0.8, L3)
# pair U2 -> U1 (pins 3 D+, 4 D-)
p6, p4 = pad("U2", "6"), pad("U2", "4")
T("USB_D_P", [p6, (116.9, p6[1]), (117.6, U(3)[1]), U(3)], W_USB)
T("USB_D_N", [p4, (116.9, p4[1]), (117.6, U(4)[1]), U(4)], W_USB)

# ================================================================== input power (top left)
fb2, c1a, f1a, f1b = pad("FB1", "2"), pad("C1", "1"), pad("F1", "1"), pad("F1", "2")
T("+5V", [fb2, c1a], W_PWR)
T("+5V", [c1a, (c1a[0], 107.4), (f1a[0], 106.6), f1a], W_PWR)
T("+5V", [f1a, pad("R10", "1")], W_PWR)
T("Net-(D1-A)", [pad("R10", "2"), pad("D1", "2")], 0.3)
VG(109.625, 107.3)
T("GND", [pad("D1", "1"), (109.625, 107.3)], 0.3)
VG(118.45, 108.6)
T("GND", [pad("C1", "2"), (118.45, 108.6)], 0.4)
# +5V down to the REGIN caps on L4 (via V5a at the input, V5 beside C2)
VP("+5V", 114.6, 107.5)
T("+5V", [(114.6, 107.5), (c1a[0], 107.5)], W_PWR)
VP("+5V", 120.2, 121.0)
T("+5V", [(114.6, 107.5), (114.6, 121.0), (120.2, 121.0)], W_PWR, L4)
# +5V_OUT: L3 along the top to JP2, L4 down the left side to JP1
# (the inner layers are 0.5 oz: 1.0 mm there, and two vias wherever the port current changes layer)
VO, VO2 = (118.7, f1b[1]), (118.7, f1b[1] - 0.8)
for v_ in (VO, VO2):
    VP("+5V_OUT", *v_)
T("+5V_OUT", [f1b, VO], W_PWR)
T("+5V_OUT", [f1b, (f1b[0] + 0.6, VO2[1]), VO2], W_PWR)
T("+5V_OUT", [VO, VO2], W_PWR)
jp2a = pad("JP2", "1")
VP("+5V_OUT", 140.9, 107.85)
VP("+5V_OUT", 141.6, 108.4)
T("+5V_OUT", [VO2, (119.0, 105.0), (139.9, 105.0), (139.9, 107.3), (140.9, 107.85), (141.6, 108.4)], 1.0, L3)
T("+5V_OUT", [jp2a, (140.9, 107.85), (141.6, 108.4)], W_PWR)
jp1a = pad("JP1", "1")
VP("+5V_OUT", 123.15, jp1a[1])
VP("+5V_OUT", 123.15, jp1a[1] + 0.8)
T("+5V_OUT", [VO, (112.6, VO[1]), (112.6, 124.6), (123.15, 124.6), (123.15, 125.4)], 0.7, L4)
T("+5V_OUT", [(123.15, jp1a[1]), jp1a], W_PWR)
T("+5V_OUT", [(123.15, jp1a[1] + 0.8), (123.7, jp1a[1] + 0.25), jp1a], W_PWR)
# port 5 V from the jumpers to pin 1 of each connector
j2p1, j3p1 = pad("J2", "1"), pad("J3", "1")
T("+5V_UART0", [pad("JP1", "2"), (127.6, 124.6), (129.1, 123.1), (j2p1[0] - 0.3, j2p1[1]), j2p1], W_PWR)
T("+5V_UART1", [pad("JP2", "2"), (137.4, 105.35), (j3p1[0], 105.35), j3p1], W_PWR)

# ================================================================== CP2105 supply pins
# +3V3: pins 5/6 joined, to the C4/C5/C6 tie (pin 1 pads on top), via V33 to L4 (LED bus, R1)
T("+3V3", [U(5), U(6)], 0.25)
c6a, c5a, c4a = pad("C6", "1"), pad("C5", "1"), pad("C4", "1")
T("+3V3", [U(6), (121.2, U(6)[1]), (120.2, c6a[1] - 0.6), c6a], 0.4)
T("+3V3", [c4a, c5a, c6a], 0.4)
VP("+3V3", 118.6, 115.2)
T("+3V3", [(118.6, c5a[1]), (118.6, 115.2)], 0.4)
# GND pads of C4/C5/C6 and vias below
c6b, c5b, c4b = pad("C6", "2"), pad("C5", "2"), pad("C4", "2")
T("GND", [c4b, c5b, c6b], 0.4)
for x in (116.2, 117.8, 119.4):
    VG(x, 119.6)
    T("GND", [(x, c4b[1]), (x, 119.6)], 0.4)
# GND pin 2 into the exposed pad, and a via
T("GND", [U(2), (UX - 1.35, U(2)[1])], 0.25)
VP("GND", 121.0, 112.5)
T("GND", [U(2), (121.3, U(2)[1]), (121.0, 112.95), (121.0, 112.5)], 0.25)
# REGIN (7) + VBUS sense (8) -> C3 pin 1; C2 pin 1 and V5 on the left side
c3a, c2a = pad("C3", "1"), pad("C2", "1")
T("+5V", [U(8), (U(8)[0], 116.7), (U(7)[0], 116.7)], 0.3)
T("+5V", [U(7), (U(7)[0], 116.7), (c3a[0] + 0.3, c3a[1] - 0.3), c3a], 0.4)
T("+5V", [(120.2, 121.0), c2a], 0.4)
T("+5V", [(120.2, 121.0), (120.4, 120.6), (120.4, 117.9), (120.8, c3a[1]), c3a], 0.4)
VG(122.5, 119.3)
T("GND", [pad("C3", "2"), (122.5, 119.3)], 0.4)
VG(122.55, 122.7)
T("GND", [pad("C2", "2"), (122.55, 122.7)], 0.4)
# /RST -> R1 (pin 2 top), R1 pin 1 (+3V3) via, L4 branch from the +3V3 trunk
T("RST_N", [U(9), (U(9)[0], 118.9), pad("R1", "2")], W_SIG)
VS("+3V3", 123.75, 121.95)
T("+3V3", [pad("R1", "1"), (123.75, 121.95)], 0.3)
T("+3V3", [(118.6, 115.2), (123.2, 115.2), (123.2, 121.4), (123.75, 121.95)], 0.4, L4)
# VPP -> C7
c7a, c7b = pad("C7", "1"), pad("C7", "2")
T("VPP", [U(16), (127.4, U(16)[1]), (127.9, 113.25), c7a], W_SIG)
VG(131.7, c7b[1])
T("GND", [c7b, (131.7, c7b[1])], 0.4)

# ================================================================== UART0 (ECI) -> J2 (bottom)
# TX on L1; RX via L4; CTS and RTS via L3. Column vias 0.35 mm above the resistors' chip-side pads.
rx_, cts_, rts_ = pad("R3", "1"), pad("R4", "1"), pad("R5", "1")
CV0 = 118.75
T("ECI_TXD", [U(13), (130.9, U(13)[1]), (pad("R2", "1")[0], 115.975), pad("R2", "1")], W_SIG)
VS("ECI_RXD", 126.05, 117.0)
T("ECI_RXD", [U(12), (126.05, 117.0)], W_SIG)
VS("ECI_RXD", rx_[0], CV0)
T("ECI_RXD", [(126.05, 117.0), (131.0, 117.0), (rx_[0], CV0)], W_SIG, L4)
T("ECI_RXD", [(rx_[0], CV0), rx_], W_SIG)
VS("ECI_RTS", 124.95, 117.1)
T("ECI_RTS", [U(11), (124.95, 117.1)], W_SIG)
VS("ECI_RTS", rts_[0], CV0)
T("ECI_RTS", [(124.95, 117.1), (125.6, 116.45), (134.6, 116.45), (rts_[0], 117.225), (rts_[0], CV0)], W_SIG, L3)
T("ECI_RTS", [(rts_[0], CV0), rts_], W_SIG)
VS("ECI_CTS", 124.3, 117.9)
T("ECI_CTS", [U(10), (124.3, 117.9)], W_SIG)
VS("ECI_CTS", cts_[0], CV0)
T("ECI_CTS", [(124.3, 117.9), (133.3, 117.9), (cts_[0], CV0)], W_SIG, L3)
T("ECI_CTS", [(cts_[0], CV0), cts_], W_SIG)
# resistor connector sides straight down into J2
for rref, pn in (("R2", "2"), ("R3", "3"), ("R4", "4"), ("R5", "5")):
    rp, jp = pad(rref, "2"), pad("J2", pn)
    T(bd.net_of(rref, "2"), [rp, jp], W_SIG)

# ================================================================== UART1 (SCI) -> J3 (top)
# RTS and CTS on L1; RX via L4; TX via L3.
r9, r8, r7, r6 = pad("R9", "1"), pad("R8", "1"), pad("R7", "1"), pad("R6", "1")
CV1 = 109.3
T("SCI_RTS", [U(19), (U(19)[0], 110.6), (r9[0] - 0.625, 110.6), (r9[0], 109.975), r9], W_SIG)
T("SCI_CTS", [U(18), (127.0, U(18)[1]), (127.0, 111.3), (r8[0] - 0.675, 111.3), (r8[0], 110.625), r8], W_SIG)
VS("SCI_RXD", 124.75, 110.85)
T("SCI_RXD", [U(20), (124.75, 110.85)], W_SIG)
VS("SCI_RXD", r7[0], CV1)
T("SCI_RXD", [(124.75, 110.85), (125.9, 109.7), (r7[0] - 0.4, 109.7), (r7[0], CV1)], W_SIG, L4)
T("SCI_RXD", [(r7[0], CV1), r7], W_SIG)
VS("SCI_TXD", 124.15, 110.2)
T("SCI_TXD", [U(21), (124.15, 110.2)], W_SIG)
VS("SCI_TXD", r6[0], CV1)
T("SCI_TXD", [(124.15, 110.2), (r6[0] - 0.475, 110.2), (r6[0], 109.725), (r6[0], CV1)], W_SIG, L3)
T("SCI_TXD", [(r6[0], CV1), r6], W_SIG)
for rref, pn in (("R6", "2"), ("R7", "3"), ("R8", "4"), ("R9", "5")):
    rp, jp = pad(rref, "2"), pad("J3", pn)
    T(bd.net_of(rref, "2"), [rp, jp], W_SIG)

# ================================================================== LEDs
# UART0 LEDs (pins 15 TX0, 14 RX0) on L1 to D2 / D3
d2k, d3k, d4k, d5k = pad("D2", "1"), pad("D3", "1"), pad("D4", "1"), pad("D5", "1")
T("LED_TX0", [U(15), (133.7, U(15)[1]), (135.85, d2k[1]), d2k], W_SIG)
T("LED_RX0", [U(14), (133.2, U(14)[1]), (136.85, d3k[1]), d3k], W_SIG)
# UART1 LEDs (pins 24 TX1, 23 RX1): vias above the chip, over the top on L3, down to D4 / D5
VS("LED_TX1", 122.55, 110.2)
T("LED_TX1", [U(24), (122.55, 110.2)], W_SIG)
VS("LED_RX1", 123.3, 110.85)
T("LED_RX1", [U(23), (123.3, 110.85)], W_SIG)
# the vias sit between the LED rows, clear of the TX1/RX1 names printed left of the LEDs
VS("LED_TX1", 138.4, d4k[1] - 0.95)
VS("LED_RX1", 137.6, d5k[1] - 0.95)
T("LED_TX1", [(122.55, 110.2), (122.55, 107.8), (138.4, 107.8), (138.4, d4k[1] - 0.95)], W_SIG, L3)
T("LED_RX1", [(123.3, 110.85), (123.3, 108.5), (137.6, 108.5), (137.6, d5k[1] - 0.95)], W_SIG, L3)
T("LED_TX1", [(138.4, d4k[1] - 0.95), (139.35, d4k[1]), d4k], W_SIG)
T("LED_RX1", [(137.6, d5k[1] - 0.95), (138.55, d5k[1]), d5k], W_SIG)
# anodes to their resistors; resistor pin 1 on a +3V3 bus at the right edge, fed from V33 on L4
for d, rr in LEDRES.items():
    T(bd.net_of(d, "2"), [pad(d, "2"), pad(rr, "2")], 0.3)
bus_x = pad("R13", "1")[0]
T("+3V3", [pad("R13", "1"), pad("R14", "1"), pad("R11", "1"), pad("R12", "1")], 0.4)
VP("+3V3", 146.4, 115.5)
T("+3V3", [(bus_x, 115.5), (146.4, 115.5)], 0.4)
T("+3V3", [(123.2, 115.2), (146.1, 115.2), (146.4, 115.5)], 0.4, L4)

# ================================================================== GND at the connectors
j3g, j2g = pad("J3", "6"), pad("J2", "6")
VG(j3g[0], 106.4)
T("GND", [j3g, (j3g[0], 106.4)], 0.4)
VG(j2g[0], 121.6)
T("GND", [j2g, (j2g[0], 121.6)], 0.4)
for mp in bd.pads("J3", "MP"):
    VG(mp[0], 103.7)
    T("GND", [mp, (mp[0], 103.7)], 0.4)

# ================================================================== zones, keep-outs
full = [(BX0, BY0), (BX1, BY0), (BX1, BY1), (BX0, BY1)]
bd.Z("GND", F, full, 0, name="GND_L1")
bd.Z("GND", IN1, full, 0, name="GND_L2")
bd.Z("GND", L3, full, 0, name="GND_L3")
bd.Z("GND", L4, full, 0, name="GND_L4")
for hx, hy in HOLES:
    bd.keepout(Board.circle_pts(hx, hy, KEEP_R), [F, B], "hole_hw_keepout")
    bd.keepout(Board.circle_pts(hx, hy, 1.1 + 0.5), [IN1, IN2], "hole_inner_clearance")

# ================================================================== silkscreen
S, SB = pcbnew.F_SilkS, pcbnew.B_SilkS
TH = 0.15
bd.text(S, LABEL, 105.3, 101.35, 1.0, TH, hj="left", width=0.85)
bd.text(S, "PWR", pad("D1", "1")[0] + 0.9, 104.35, 1.0, TH)
bd.text(S, "UART1", 127.1, 104.5, 1.0, TH, hj="right")
bd.text(S, "UART0", 139.9, 122.0, 1.0, TH, hj="left")
# jumper names: "U1 5V" = UART1's 5 V ("5V1" would read as 5.1 V)
bd.text(S, "U1 5V", 142.5, 106.0, 1.0, TH, hj="left")
bd.text(S, "U0 5V", 122.5, 124.6, 1.0, TH, hj="right")
for d, name in (("D4", "TX1"), ("D5", "RX1"), ("D2", "TX0"), ("D3", "RX0")):
    bd.text(S, name, pad(d, "1")[0] - 0.95, pad(d, "1")[1], 1.0, TH, hj="right")
# group designators for the 51R rows (single ones do not fit at a 1.25 mm pitch)
bd.text(S, "R2-R5", pad("R2", "1")[0] - 0.75, RB, 0.8, TH, hj="right", width=0.75)
bd.text(S, "R9-R6", pad("R9", "1")[0] - 0.75, RT, 0.8, TH, hj="right", width=0.75)
# pin names on the bottom side, under each pin column (the top side has the 51R rows behind the pads);
# odd and even pins staggered so that neighbouring names do not touch
NAMES = ["5V", "TX", "RX", "CTS", "RTS", "GND"]
for jref, ys in (("J3", (102.0, 105.0)), ("J2", (126.0, 123.0))):
    for n, nm in enumerate(NAMES, 1):
        x = pad(jref, str(n))[0]
        bd.text(SB, nm, x, ys[(n - 1) % 2], 1.0, TH, angle=90, mirror=True)
bd.text(SB, "UART1", 119.5, 102.9, 1.0, TH, mirror=True)
bd.text(SB, "UART0", 119.5, 125.1, 1.0, TH, mirror=True)
if VARIANT == "gh4":
    for n, nm in enumerate(["VBUS", "D-", "D+", "GND"], 1):
        p_ = pad("J1", str(n))
        bd.text(SB, nm, 107.0 if n % 2 else 111.0, p_[1], 1.0, TH, hj="left", mirror=True)

# ================================================================== reference designators on the top silk, where they fit
def bbox_mm(item):
    bb = item.BBox() if isinstance(item, pcbnew.SHAPE_POLY_SET) else item.GetBoundingBox()
    return (pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom()))


def overlap(a, b_, gap=0.0):
    return not (a[2] + gap <= b_[0] or b_[2] + gap <= a[0] or a[3] + gap <= b_[1] or b_[3] + gap <= a[1])


PADS = []
for fp in b.GetFootprints():
    for p_ in fp.Pads():
        if p_.IsOnLayer(F) or p_.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH):
            PADS.append(bbox_mm(p_))
SILK = [bbox_mm(t) for t in b.GetDrawings() if t.GetClass() == "PCB_TEXT" and t.GetLayer() == S]
FPSILK = {}
for fp in b.GetFootprints():
    FPSILK[fp.GetReference()] = [bbox_mm(g) for g in fp.GraphicalItems() if g.GetLayer() == S]
REF_FREE = []                                    # refs that found no place (they are on F.Fab and the assembly PDF)


def _fits(bb, ref):
    if bb[0] < BX0 + 0.4 or bb[1] < BY0 + 0.4 or bb[2] > BX1 - 0.4 or bb[3] > BY1 - 0.4:
        return False
    if any(overlap(bb, pb, 0.15) for pb in PADS):
        return False
    if any(overlap(bb, sb, 0.15) for sb in SILK):
        return False
    if any(overlap(bb, g, 0.1) for r_, gs in FPSILK.items() if r_ != ref for g in gs):
        return False
    if any(math.hypot(max(bb[0] - hx, 0, hx - bb[2]), max(bb[1] - hy, 0, hy - bb[3])) < 1.4 for hx, hy in HOLES):
        return False
    return True


def try_ref(ref):
    fp = bd.fps[ref]
    cy_ = fp.GetCourtyard(F)
    x0, y0, x1, y1 = bbox_mm(cy_) if cy_.OutlineCount() else bbox_mm(fp)
    cx, cyy = (x0 + x1) / 2, (y0 + y1) / 2
    cands = [((cx, y0 - 0.55), "center"), ((cx, y1 + 0.55), "center"), ((x0 - 0.15, cyy), "right"),
             ((x1 + 0.15, cyy), "left"), ((x0, y0 - 0.55), "left"), ((x1, y0 - 0.55), "right"),
             ((x0, y1 + 0.55), "left"), ((x1, y1 + 0.55), "right"),
             ((cx, y0 - 0.8), "center"), ((cx, y1 + 0.8), "center")]
    # rotated (reading upward) above / below the part, for parts packed side by side in a row
    for yy in (y1 + 0.2, y0 - 0.2):
        cands.append(((cx, yy), "rot"))
    t = bd.text(S, ref, 0, 0, 0.8, TH, width=0.75)
    for (x, y), hj in cands:
        if hj == "rot":
            t.SetTextAngleDegrees(90)
            t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_RIGHT if y > cyy else pcbnew.GR_TEXT_H_ALIGN_LEFT)
            t.SetPosition(P(x, y))
            bb = bbox_mm(t)
            if not _fits(bb, ref):
                continue
            SILK.append(bb)
            return True
        t.SetTextAngleDegrees(0)
        t.SetPosition(P(x, y))
        t.SetHorizJustify({"left": pcbnew.GR_TEXT_H_ALIGN_LEFT, "right": pcbnew.GR_TEXT_H_ALIGN_RIGHT,
                           "center": pcbnew.GR_TEXT_H_ALIGN_CENTER}[hj])
        bb = bbox_mm(t)
        if not _fits(bb, ref):
            continue
        SILK.append(bb)
        return True
    b.Remove(t)
    REF_FREE.append(ref)
    return False


gl = bd.text(S, "R11-R14", 147.2, (LEDY["D4"] + LEDY["D3"]) / 2, 0.8, TH, angle=90, width=0.75)
SILK.append(bbox_mm(gl))
ORDER = ["U1", "U2", "J1", "J2", "J3", "C6", "C5", "C4", "C3", "C2", "R15", "R16", "F1", "FB1", "C1", "C7", "C8",
         "C9", "R1", "R10", "R17", "D1", "JP1", "JP2"]
for ref in ORDER:
    if ref in bd.fps:
        try_ref(ref)
print("refs without a silk place:", REF_FREE)
TEXTBB = SILK + [bbox_mm(t) for t in b.GetDrawings() if t.GetClass() == "PCB_TEXT" and t.GetLayer() == SB]

# ================================================================== title block, aux origin
tb = b.GetTitleBlock()
tb.SetTitle(LABEL); tb.SetRevision("A01"); tb.SetDate("2026-12-18")
tb.SetComment(0, "CP2105 USB to dual UART, Pixhawk TELEM pinout. Generated by tools/gen_pcb.py")
b.SetTitleBlock(tb)
b.GetDesignSettings().SetAuxOrigin(P(BX0, BY1))
po = b.GetPlotOptions()
po.SetUseGerberProtelExtensions(True)
po.SetSubtractMaskFromSilk(True)
po.SetOutputDirectory("fab/gerbers/")
b.SetPlotOptions(po)

# ================================================================== GND stitching on a grid, where free
def blocked(x, y):
    if not (BX0 + 0.9 <= x <= BX1 - 0.9 and BY0 + 0.9 <= y <= BY1 - 0.9):
        return True
    for hx, hy in HOLES:
        if math.hypot(x - hx, y - hy) < KEEP_R + 0.6:
            return True
    for vx, vy, vd in bd.vias:
        if math.hypot(x - vx, y - vy) < 1.3:
            return True
    for sb in TEXTBB:
        if sb[0] - 0.45 <= x <= sb[2] + 0.45 and sb[1] - 0.45 <= y <= sb[3] + 0.45:
            return True
    pt = P(x, y)
    for fp in b.GetFootprints():
        if fp.GetReference().startswith("H"):
            continue
        cy_ = fp.GetCourtyard(F)
        bb = cy_.BBox() if cy_.OutlineCount() else fp.GetBoundingBox(False)
        bb.Inflate(mm(0.35))
        if bb.Contains(pt):
            return True
    for t in b.GetTracks():
        if t.Type() == pcbnew.PCB_TRACE_T:
            a_, b_ = t.GetStart(), t.GetEnd()
            ax, ay, bx, by = (pcbnew.ToMM(v) for v in (a_.x, a_.y, b_.x, b_.y))
            L2 = (bx - ax) ** 2 + (by - ay) ** 2
            u = 0 if L2 == 0 else max(0, min(1, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / L2))
            d = math.hypot(x - (ax + u * (bx - ax)), y - (ay + u * (by - ay)))
            if d < 0.3 + pcbnew.ToMM(t.GetWidth()) / 2 + 0.3:
                return True
    return False


STEP = 2.5
for i in range(int((BX1 - BX0) / STEP) + 1):
    for j in range(int((BY1 - BY0) / STEP) + 1):
        x, y = round(BX0 + 1.25 + i * STEP, 3), round(BY0 + 1.25 + j * STEP, 3)
        if not blocked(x, y):
            VP("GND", x, y)

# ================================================================== save, stackup, fill
pcbnew.SaveBoard(OUT, b)
STACKUP = """		(stackup
			(layer "F.SilkS" (type "Top Silk Screen"))
			(layer "F.Paste" (type "Top Solder Paste"))
			(layer "F.Mask" (type "Top Solder Mask") (color "Green") (thickness 0.01))
			(layer "F.Cu" (type "copper") (thickness 0.035))
			(layer "dielectric 1" (type "prepreg") (thickness 0.2104) (material "7628") (epsilon_r 4.4) (loss_tangent 0.02))
			(layer "In1.Cu" (type "copper") (thickness 0.0152))
			(layer "dielectric 2" (type "core") (thickness 1.065) (material "FR4") (epsilon_r 4.6) (loss_tangent 0.02))
			(layer "In2.Cu" (type "copper") (thickness 0.0152))
			(layer "dielectric 3" (type "prepreg") (thickness 0.2104) (material "7628") (epsilon_r 4.4) (loss_tangent 0.02))
			(layer "B.Cu" (type "copper") (thickness 0.035))
			(layer "B.Mask" (type "Bottom Solder Mask") (color "Green") (thickness 0.01))
			(layer "B.Paste" (type "Bottom Solder Paste"))
			(layer "B.SilkS" (type "Bottom Silk Screen"))
			(copper_finish "ENIG")
			(dielectric_constraints no)
		)
"""
txt = open(OUT).read()
txt = re.sub(r"\(stackup.*?\n\t\t\)\n", "", txt, flags=re.S)
txt = txt.replace("\t(setup\n", "\t(setup\n" + STACKUP, 1)
open(OUT, "w").write(txt)
bfill = pcbnew.LoadBoard(OUT)
bfill.BuildConnectivity()
pcbnew.ZONE_FILLER(bfill).Fill(bfill.Zones())
pcbnew.SaveBoard(OUT, bfill)
print("saved", OUT, "footprints", len(bd.fps), "vias", len(bd.vias))
