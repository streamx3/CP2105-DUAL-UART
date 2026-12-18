"""Build the CP2105 dual-UART boards from their schematics.

  KPY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3
  $KPY tools/gen_pcb.py usbc|gh4 [--place-only]

Board: 48 x 32 mm, 4 layers 1.6 mm (JLC04161H-7628), M2 holes 2.75 mm in from each corner.
  left edge   : J1, USB-C (uartc's land, body 0.2 mm over the edge) or JST GH 4P side entry
  top edge    : J3 = UART1 (CP2105 SCI, USB interface 1), JST GH 6P side entry
  bottom edge : J2 = UART0 (CP2105 ECI, USB interface 0)
  behind each GH 6P: a strip with the pin names, then its 51R row; the port's 5 V jumper and name beside pin 1
  top left    : input power (FB1, C1, F1) and the PWR LED
  right end   : activity LEDs TX1, RX1, TX0, RX0
Layers: L1 parts and most routing; L2 solid GND; L3 the SCI TX, ECI CTS/RTS and UART1-LED hops plus +5V_OUT to JP2
and VBUS; L4 the RX hops, +5V, +3V3, +5V_OUT to JP1 and the USB D+/D- crossings. GND pour on L1/L3/L4 where free.
USB-C D+/D-: A6/A7 run straight on as the pair; B7 and B6 each drop into a via right behind the pad row, cross the
other line on L4 and rise into a via on their own line (nothing under the connector body).
Silkscreen (top only): board name, PWR, TX1/RX1/TX0/RX0, the GH 6P pin names (5V TX RX CTS RTS GND) in a strip behind
the pads, and beside pin 1 of each port its 5 V jumper and the port name. Designators are on F.Fab only.
Geometry is checked beyond DRC by tools/check_geometry.py (no acute junctions, tracks meet pads square, 45-deg bends,
no notch between a bend and a pad).
The CP2105's pin order around the package (CTS, RTS, RX, TX) runs against the TELEM order (TX, RX, CTS, RTS), so
every port needs crossings whatever the placement; they are done with 0.3/0.45 mm vias into L3/L4.
Vias: 0.3 mm drill (JLC's no-cost size), tented; JLC plugs 4-layer vias with mask, so every via is kept >= 0.35 mm
from pad openings (rule in the .kicad_dru) and none sits in a pad.

This script rebuilds a board from scratch (it deletes the .kicad_pcb first). It is the record of how the boards
were made, so rerunning it discards edits made in KiCad: port them in here first. The owner's KiCad edits of
2026-12-18 (45-deg chamfers on the right-angle corners, GND stitching round U1 and the LEDs) are ported.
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

BX0, BY0, BX1, BY1 = 100.0, 98.0, 148.0, 130.0
CY = 114.0
HOLES = [(BX0 + 2.75, BY0 + 2.75), (BX1 - 2.75, BY0 + 2.75), (BX0 + 2.75, BY1 - 2.75), (BX1 - 2.75, BY1 - 2.75)]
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
# 0.25 mm, a 2.55 mm pin-name strip ("GND" at 0.9 mm reading upward), 0.25 mm, then the 51R pads
RT, RB = BY0 + 9.7, BY1 - 9.7                    # 51R rows (top: R6-R9, bottom: R2-R5)
LBL_T, LBL_B = J3Y + 2.95, J2Y - 2.95            # pin-name strip edges at the connector pads (pads end 2.7 in)
JPX = 2.175                                      # jumper x offset from pin 1 (outside the pin row, clear of the GH courtyard)
JPDY = 3.85                                      # jumper centre: pad 2 level with the pin pads' inner end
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
    # cuttable 5 V jumpers beside pin 1 of their port, pad 2 (port side) toward the connector
    "JP1": (X23 - 3.125 - JPX, J2Y - JPDY, 270),
    "JP2": (X23 + 3.125 + JPX, J3Y + JPDY, 90),
    # U1 support: +3V3 caps under the USB pair (pin 1 = +3V3 on top), REGIN caps under pins 7/8
    "C4": (116.2, 117.5, 270), "C5": (117.8, 117.5, 270), "C6": (119.4, 117.5, 270),
    "C3": (121.4, 118.4, 270), "C2": (121.4, 121.8, 270),
    "R1": (123.75, 120.3, 90),                   # RST pull-up, RST (pin 2) on top
    "C7": (129.4, 113.25, 0),                    # VPP, pad 1 level with the jog out of pin 16
    # input power, top left
    "U2": (114.0, CY, 0),
    "C9": (115.4, 111.2, 180),                   # 100 nF at U2 VBUS (pin 1 = VBUS on the right)
    "FB1": (112.9, 108.6, 0), "C1": (116.2375, 108.6, 0), "F1": (116.4, 106.1, 0),     # C1 pad 1 under F1 pad 1
    "R10": (113.4, 106.1, 180), "D1": (110.5, 106.1, 0),
}
for d, y in LEDY.items():
    PLACE[d] = (LEDX, y, 0)                      # K on the left
    PLACE[LEDRES[d]] = (LEDR, y, 180)            # pin 2 (to the anode) on the left
if VARIANT == "usbc":
    PLACE.update({
        "J1": (103.455, CY, 270),                # pads 7.5 mm from the edge, as uartc (7.53)
        "R15": (110.6, 112.0, 90),               # CC1 Rd, CC1 at the bottom pad (level with A5)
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
assert near(pad("JP1", "2"), (128.2, 123.8)) and near(pad("JP2", "2"), (138.8, 104.2))
assert near(pad("D4", "1"), (LEDX - 0.875, 112.0)) and near(pad("R13", "2"), (LEDR - 0.598, 112.0))
assert near(pad("R10", "1"), (113.998, 106.1)) and near(pad("D1", "2"), (111.375, 106.1))

bd.rect_outline(BX0, BY0, BX1, BY1)
if PLACE_ONLY:
    pcbnew.SaveBoard(OUT, b)
    print("placed", len(bd.fps))
    sys.exit(0)

W_USB, W_SIG, W_PWR = 0.24, 0.2, 0.5
# Routing conventions (checked by tools/check_geometry.py): a track meets a pad along the pad's axis, square to its
# side or along a radius of a rounded edge, and runs straight >= 0.3 mm out of it before a bend; branches leave at 90
# or 180 deg (the REGIN/VBUS-sense Y at 135); bends are 45 deg (right-angle corners chamfered); paired vias sit on
# one straight line with the track they carry.

# ================================================================== USB input
if VARIANT == "usbc":
    JX = 107.5
    Y = {k: CY + d for k, d in (("GND1", -3.25), ("VB1", -2.45), ("CC1", -1.25), ("DNb", -0.75), ("DPa", -0.25),
                                ("DNa", 0.25), ("DPb", 0.75), ("CC2", 1.75), ("VB2", 2.45), ("GND2", 3.25))}
    assert near(pad("J1", "A6"), (JX, Y["DPa"])) and near(pad("J1", "B7"), (JX, Y["DNb"]))
    # D+/D-: the inner pads A6 (D+) / A7 (D-) run straight on as the pair. The outer B7 (D-, above the pair) and
    # B6 (D+, below it) each drop into a via right behind the pad row, cross under the other line on L4 and come
    # back up into a via on their own line: 0.6 / 1.3 mm stubs, nothing under the connector body.
    XN, XP = 108.85, 109.55
    VS("USB_D_N", XN, Y["DNb"]); VS("USB_D_N", XN, Y["DNa"])
    VS("USB_D_P", XP, Y["DPb"]); VS("USB_D_P", XP, Y["DPa"])
    T("USB_D_N", [(JX, Y["DNb"]), (XN, Y["DNb"])], W_USB)
    T("USB_D_N", [(XN, Y["DNb"]), (XN, Y["DNa"])], W_USB, L4)
    T("USB_D_P", [(JX, Y["DPb"]), (XP, Y["DPb"])], W_USB)
    T("USB_D_P", [(XP, Y["DPb"]), (XP, Y["DPa"])], W_USB, L4)
    # the pair to U2 (D+ pin 1 on top, D- pin 3 at the bottom), splitting symmetrically around U2's GND via
    p1, p3 = pad("U2", "1"), pad("U2", "3")
    T("USB_D_P", [(JX, Y["DPa"]), (XP, Y["DPa"]), (111.0, Y["DPa"]), (111.7, p1[1]), p1], W_USB)
    T("USB_D_N", [(JX, Y["DNa"]), (XN, Y["DNa"]), (111.0, Y["DNa"]), (111.7, p3[1]), p3], W_USB)
    # CC1 / CC2 straight into the side of their Rd; Rd GND pads to a via on their far end
    T("CC1", [(JX, Y["CC1"]), (pad("R15", "1")[0], Y["CC1"])], W_SIG)
    T("CC2", [(JX, Y["CC2"]), (pad("R16", "1")[0], Y["CC2"])], W_SIG)
    r15g, r16g = pad("R15", "2"), pad("R16", "2")
    VG(r15g[0], 110.25)
    T("GND", [r15g, (r15g[0], Y["GND1"]), (r15g[0], 110.25)], 0.3)
    VG(r16g[0], 117.95)
    T("GND", [r16g, (r16g[0], 117.95)], 0.3)
    # J1 GND pads: the top one runs into R15's GND stub, the bottom one to its own via
    T("GND", [(JX, Y["GND1"]), (r15g[0], Y["GND1"])], 0.3)
    VG(109.3, Y["GND2"])
    T("GND", [(JX, Y["GND2"]), (109.3, Y["GND2"])], 0.3)
    # VBUS pads: a via behind each; L3 joins them (right of the D+/D- vias) and takes VBUS up to FB1's vias
    VP("VBUS", 108.95, Y["VB1"])
    VP("VBUS", 108.95, Y["VB2"])
    T("VBUS", [(JX, Y["VB1"]), (108.95, Y["VB1"])], W_PWR)
    T("VBUS", [(JX, Y["VB2"]), (108.95, Y["VB2"])], W_PWR)
    T("VBUS", [(108.95, Y["VB2"]), (109.75, Y["VB2"]), (110.4, Y["VB2"] - 0.65), (110.4, Y["VB1"] + 0.65),
               (109.75, Y["VB1"]), (108.95, Y["VB1"])], W_PWR, L3)
    T("VBUS", [(108.95, Y["VB1"]), (108.95, 109.65), (110.0, 108.6)], 0.8, L3)
    # shell: the four THT tabs joined on L4; the lower right tab straight down to 1 nF 2 kV (C8) and 1M (R17)
    sh = sorted(bd.pads("J1", "SH"))
    (xl, yt), (xl2, yb), (xr, yt2), (xr2, yb2) = sh[0], sh[1], sh[2], sh[3]
    T("USB_SHIELD", [(xr, yt), (xl, yt), (xl, yb), (xr, yb)], 0.4, L4)
    c8a, c8b, r17a, r17b = pad("C8", "1"), pad("C8", "2"), pad("R17", "1"), pad("R17", "2")
    T("USB_SHIELD", [(xr, yb), (xr, c8a[1]), (xr, r17a[1] - 1.115), (xr + 1.115, r17a[1]), r17a], 0.4)
    T("USB_SHIELD", [(xr, c8a[1]), c8a], 0.4)
    VG(c8b[0], 122.5)
    T("GND", [c8b, (c8b[0], 122.5)], 0.4)
    VG(c8b[0], r17b[1])
    T("GND", [r17b, (c8b[0], r17b[1])], 0.3)
    # FB1 input: VBUS arrives on L3 at two vias in line with FB1 pad 1
    VP("VBUS", 110.0, 108.6)
    VP("VBUS", 110.8, 108.6)
    T("VBUS", [(110.0, 108.6), (110.8, 108.6), pad("FB1", "1")], W_PWR)
else:
    # JST GH 4P, Holybro baseboard USB pinout: 1 VBUS, 2 D-, 3 D+, 4 GND (pin 1 at the top)
    gv, gn, gp, gg = (pad("J1", str(n)) for n in (1, 2, 3, 4))
    assert near(gv, (104.85, CY - 1.875)) and near(gg, (104.85, CY + 1.875))
    p1, p3 = pad("U2", "1"), pad("U2", "3")
    # D- is above D+ on the connector but below it on U2: D- goes down on L1 at 45 deg, D+ hops under it on L4
    # (vias clear of the pin names printed behind the pads)
    XV = 108.85
    VS("USB_D_P", XV, gp[1])
    VS("USB_D_P", XV, p1[1])
    T("USB_D_P", [gp, (XV, gp[1])], W_USB)
    T("USB_D_P", [(XV, gp[1]), (XV, p1[1])], W_USB, L4)
    T("USB_D_P", [(XV, p1[1]), p1], W_USB)
    T("USB_D_N", [gn, (XV - 0.45, gn[1]), (XV - 0.45 + (p3[1] - gn[1]), p3[1]), p3], W_USB)
    # VBUS up at 45 deg into a straight run through FB1's two vias into FB1 pad 1
    dy = gv[1] - 108.6
    T("VBUS", [gv, (109.6 - dy, gv[1]), (109.6, 108.6), (110.0, 108.6), (110.8, 108.6), pad("FB1", "1")], W_PWR)
    VP("VBUS", 110.0, 108.6)
    VP("VBUS", 110.8, 108.6)
    # GND pin to a via past its name; mounting tabs to a via straight out of their inner end
    VG(109.3, gg[1])
    T("GND", [gg, (109.3, gg[1])], 0.4)
    for mp in bd.pads("J1", "MP"):
        x0_, y0_, x1_, y1_ = bd.pad_bbox("J1", "MP", mp)
        vy = y1_ + 0.65 if mp[1] > CY else y0_ - 0.65
        VG(mp[0], vy)
        T("GND", [mp, (mp[0], vy)], 0.4)
T("VBUS", [(110.0, 108.6), (110.8, 108.6)], 0.8, L3)

# U2: GND pin 2 to a via between the split pair, VBUS pin 5 to a via between the outgoing pair (L3 to FB1's via)
p2, p5 = pad("U2", "2"), pad("U2", "5")
VG(111.5, CY)
T("GND", [p2, (111.5, CY)], 0.3)
# pins 1-6 and 3-4 are joined only inside the USBLC6: a straight trace under the body keeps the line continuous
T("USB_D_P", [pad("U2", "1"), pad("U2", "6")], W_USB)
T("USB_D_N", [pad("U2", "3"), pad("U2", "4")], W_USB)
VS("VBUS", 116.6, CY)
T("VBUS", [p5, (116.6, CY)], 0.3)
# C9 100 nF right at U2's VBUS (ST DS4260 Fig. 17): VBUS via beside its pin 1, GND via beside pin 2
c9a, c9b = pad("C9", "1"), pad("C9", "2")
VP("VBUS", 117.5, c9a[1])
T("VBUS", [c9a, (117.5, c9a[1])], 0.4)
VG(113.4, c9b[1])
T("GND", [c9b, (113.4, c9b[1])], 0.4)
T("VBUS", [(116.6, CY), (117.5, CY - 0.9), (117.5, c9a[1]), (117.5, 110.4), (117.1, 110.0), (111.4, 110.0),
           (110.8, 109.4), (110.8, 108.6)], 0.4, L3)
# pair U2 -> U1 (pins 3 D+, 4 D-)
p6, p4 = pad("U2", "6"), pad("U2", "4")
T("USB_D_P", [p6, (116.9, p6[1]), (117.6, U(3)[1]), U(3)], W_USB)
T("USB_D_N", [p4, (116.9, p4[1]), (117.6, U(4)[1]), U(4)], W_USB)

# ================================================================== input power (top left)
fb2, c1a, f1a, f1b = pad("FB1", "2"), pad("C1", "1"), pad("F1", "1"), pad("F1", "2")
assert abs(c1a[0] - f1a[0]) < 1e-3
T("+5V", [fb2, c1a], W_PWR)
T("+5V", [c1a, (c1a[0], 107.5), f1a], W_PWR)
T("+5V", [f1a, pad("R10", "1")], W_PWR)
T("Net-(D1-A)", [pad("R10", "2"), pad("D1", "2")], 0.3)
VG(pad("D1", "1")[0], 107.3)
T("GND", [pad("D1", "1"), (pad("D1", "1")[0], 107.3)], 0.3)
VG(118.45, 108.6)
T("GND", [pad("C1", "2"), (118.45, 108.6)], 0.4)
# +5V down to the REGIN caps on L4 (via V5a beside C1 / F1, V5 left of C2)
VP("+5V", 114.6, 107.5)
T("+5V", [(114.6, 107.5), (c1a[0], 107.5)], W_PWR)
c2a = pad("C2", "1")
V5 = (119.6, c2a[1])
VP("+5V", *V5)
T("+5V", [(114.6, 107.5), (114.6, V5[1] - 0.7875), (114.6 + 0.7875, V5[1]), V5], W_PWR, L4)
# +5V_OUT: two vias in line behind F1; L3 along the top to JP2, L4 down the left and along the bottom to JP1
# (the inner layers are 0.5 oz: 1.0 / 0.7 mm there, and two vias wherever the port current changes layer)
VO, VO2 = (118.7, f1b[1]), (119.5, f1b[1])
for v_ in (VO, VO2):
    VP("+5V_OUT", *v_)
T("+5V_OUT", [f1b, VO, VO2], W_PWR)
jp2a, jp1a = pad("JP2", "1"), pad("JP1", "1")
JV2 = jp2a[1] + 0.5 + 0.35 + 0.4                 # below JP2 pad 1, clear of its silk outline
JV1 = jp1a[1] - 0.5 - 0.35 - 0.4                 # above JP1 pad 1
VP("+5V_OUT", jp2a[0], JV2); VP("+5V_OUT", jp2a[0] - 0.8, JV2)
T("+5V_OUT", [jp2a, (jp2a[0], JV2), (jp2a[0] - 0.8, JV2)], W_PWR)
d_ = JV2 - VO2[1]
T("+5V_OUT", [VO, VO2, (VO2[0] + d_, JV2), (jp2a[0] - 0.8, JV2), (jp2a[0], JV2)], 1.0, L3)
VP("+5V_OUT", jp1a[0], JV1); VP("+5V_OUT", jp1a[0] - 0.8, JV1)
T("+5V_OUT", [jp1a, (jp1a[0], JV1), (jp1a[0] - 0.8, JV1)], W_PWR)
XL, YL = 112.5, 125.0
T("+5V_OUT", [VO2, VO, (XL + 0.6, VO[1]), (XL, VO[1] + 0.6), (XL, YL - 0.6), (XL + 0.6, YL),
              (jp1a[0] - 1.4, YL), (jp1a[0] - 0.8, YL - 0.6), (jp1a[0] - 0.8, JV1), (jp1a[0], JV1)], 0.7, L4)
# port 5 V: out of the side of pin 1 (on the inner half of the pad, clear of the GH silk bracket), along the pin
# row, then at 45 deg into the jumper's port-side pad. That pad's outer corners are rounded (r 0.5 mm): the trace
# aims at the centre of the near corner's arc, so it meets the pad edge square and leaves no notch beside it.
YT, YB = J3Y + 2.2, J2Y - 2.2                    # pin pads run J3Y+1.0..J3Y+2.7 / J2Y-2.7..J2Y-1.0
JP_R = 0.5                                       # corner radius of SolderJumper-2_P1.3mm_Bridged_RoundedPad1.0x1.5mm
j2p1, j3p1 = pad("J2", "1"), pad("J3", "1")
x0_, y0_, x1_, y1_ = bd.pad_bbox("JP2", "2")
ARC2 = (x0_ + JP_R, y0_ + JP_R)                  # JP2 pad 2: rounded side up, J3 pin 1 to its left
x0_, y0_, x1_, y1_ = bd.pad_bbox("JP1", "2")
ARC1 = (x1_ - JP_R, y1_ - JP_R)                  # JP1 pad 2: rounded side down, J2 pin 1 to its right
T("+5V_UART1", [(j3p1[0], YT), (ARC2[0] - (ARC2[1] - YT), YT), ARC2], W_PWR)
T("+5V_UART0", [(j2p1[0], YB), (ARC1[0] + (YB - ARC1[1]), YB), ARC1], W_PWR)

# ================================================================== CP2105 supply pins
# +3V3: pins 5/6 joined; pin 6 left along its axis to a tee: down into C6, on to V33 (L4: LED bus, R1)
T("+3V3", [U(5), U(6)], 0.25)
c6a, c5a, c4a = pad("C6", "1"), pad("C5", "1"), pad("C4", "1")
V33 = (118.6, U(6)[1])
NECK6 = (U(6)[0] - 0.7, U(6)[1])                 # 0.25 mm (the pin's width) until 0.3 mm past the pad
T("+3V3", [U(6), NECK6], 0.25)
T("+3V3", [NECK6, (c6a[0], U(6)[1]), c6a], 0.4)
T("+3V3", [(c6a[0], U(6)[1]), V33], 0.4)
T("+3V3", [c4a, c5a, c6a], 0.4)
VP("+3V3", *V33)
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
# REGIN (7) + VBUS sense (8): straight down out of the pins, then 45 deg in to a Y midway between them (arms 90 deg
# apart, so no wedge between the pins); down from the Y and round into C3's right side; C3's left side round to C2, V5
c3a, c3b, c2b = pad("C3", "1"), pad("C3", "2"), pad("C2", "2")
YJ = ((U(7)[0] + U(8)[0]) / 2, 116.7)
T("+5V", [U(7), (U(7)[0], YJ[1] - 0.25), YJ], 0.25)    # the pins' width up to the Y, 0.4 mm on
T("+5V", [U(8), (U(8)[0], YJ[1] - 0.25), YJ], 0.25)
T("+5V", [YJ, (YJ[0], c3a[1] - 0.4), (YJ[0] - 0.4, c3a[1]), c3a], 0.4)
T("+5V", [c3a, (120.4 + 0.2, c3a[1]), (120.4, c3a[1] + 0.2), (120.4, c2a[1]), c2a], 0.4)    # 0.325 straight
T("+5V", [(120.4, c2a[1]), V5], 0.4)
VG(122.5, c3b[1])
T("GND", [c3b, (122.5, c3b[1])], 0.4)
VG(c2b[0], 123.8)
T("GND", [c2b, (c2b[0], 123.8)], 0.4)
# /RST straight down into R1; R1 pin 1 (+3V3) to a via, an L4 branch from the +3V3 trunk
T("RST_N", [U(9), pad("R1", "2")], W_SIG)
VS("+3V3", 123.75, 121.95)
T("+3V3", [pad("R1", "1"), (123.75, 121.95)], 0.3)
T("+3V3", [V33, (123.2, V33[1]), (123.2, 121.4), (123.75, 121.95)], 0.4, L4)
# VPP -> C7 (pad 1 level with the jog out of pin 16)
c7a, c7b = pad("C7", "1"), pad("C7", "2")
assert near(c7a, (c7a[0], U(16)[1] - 0.5))
T("VPP", [U(16), (127.0, U(16)[1]), (127.5, c7a[1]), c7a], W_SIG)
VG(131.7, c7b[1])
T("GND", [c7b, (131.7, c7b[1])], 0.4)

# ================================================================== UART0 (ECI) -> J2 (bottom)
# TX on L1; RX via L4; CTS and RTS via L3. Each pin straight down into its own via (staggered 0.6 mm), the column
# vias 0.35 mm above the resistors' chip-side pads.
rx_, cts_, rts_ = pad("R3", "1"), pad("R4", "1"), pad("R5", "1")
CV0 = 118.75
T("ECI_TXD", [U(13), (130.9, U(13)[1]), (pad("R2", "1")[0], 115.975), pad("R2", "1")], W_SIG)
EV = {12: 117.0, 11: 117.6, 10: 118.2}           # RXD, RTS, CTS
for pin, net in ((12, "ECI_RXD"), (11, "ECI_RTS"), (10, "ECI_CTS")):
    VS(net, U(pin)[0], EV[pin])
    T(net, [U(pin), (U(pin)[0], EV[pin])], W_SIG)
for net, col in (("ECI_RXD", rx_), ("ECI_RTS", rts_), ("ECI_CTS", cts_)):
    VS(net, col[0], CV0)
    T(net, [(col[0], CV0), col], W_SIG)
T("ECI_RXD", [(U(12)[0], EV[12]), (rx_[0] - (CV0 - EV[12]), EV[12]), (rx_[0], CV0)], W_SIG, L4)
T("ECI_RTS", [(U(11)[0], EV[11]), (rts_[0] - (CV0 - EV[11]), EV[11]), (rts_[0], CV0)], W_SIG, L3)
T("ECI_CTS", [(U(10)[0], EV[10]), (cts_[0] - (CV0 - EV[10]), EV[10]), (cts_[0], CV0)], W_SIG, L3)
# resistor connector sides straight down into J2
for rref, pn in (("R2", "2"), ("R3", "3"), ("R4", "4"), ("R5", "5")):
    rp, jp = pad(rref, "2"), pad("J2", pn)
    T(bd.net_of(rref, "2"), [rp, jp], W_SIG)

# ================================================================== UART1 (SCI) -> J3 (top)
# RTS and CTS on L1; RX via L4; TX via L3. Pins straight up into their vias.
r9, r8, r7, r6 = pad("R9", "1"), pad("R8", "1"), pad("R7", "1"), pad("R6", "1")
CV1 = 109.3
T("SCI_RTS", [U(19), (U(19)[0], 110.6 + 0.85), (U(19)[0] + 0.85, 110.6), (r9[0] - 0.625, 110.6), (r9[0], 109.975), r9],
  W_SIG)
YCTS = 111.4
T("SCI_CTS", [U(18), (126.9, U(18)[1]), (126.9 + U(18)[1] - YCTS, YCTS), (r8[0] - (YCTS - 110.625), YCTS),
              (r8[0], 110.625), r8], W_SIG)
VS("SCI_RXD", U(20)[0], 110.85)
T("SCI_RXD", [U(20), (U(20)[0], 110.85)], W_SIG)
VS("SCI_RXD", r7[0], CV1)
T("SCI_RXD", [(U(20)[0], 110.85), (U(20)[0] + 1.15, 109.7), (r7[0] - 0.4, 109.7), (r7[0], CV1)], W_SIG, L4)
T("SCI_RXD", [(r7[0], CV1), r7], W_SIG)
VS("SCI_TXD", U(21)[0], 110.2)
T("SCI_TXD", [U(21), (U(21)[0], 110.2)], W_SIG)
VS("SCI_TXD", r6[0], CV1)
T("SCI_TXD", [(U(21)[0], 110.2), (r6[0] - 0.475, 110.2), (r6[0], 109.725), (r6[0], CV1)], W_SIG, L3)
T("SCI_TXD", [(r6[0], CV1), r6], W_SIG)
for rref, pn in (("R6", "2"), ("R7", "3"), ("R8", "4"), ("R9", "5")):
    rp, jp = pad(rref, "2"), pad("J3", pn)
    T(bd.net_of(rref, "2"), [rp, jp], W_SIG)

# ================================================================== LEDs
# Every LED line drops into its cathode pad from above, along the gap between two LED names, so no name is printed
# over copper. UART0 LEDs (pins 15 TX0, 14 RX0) on L1 all the way.
d2k, d3k, d4k, d5k = pad("D2", "1"), pad("D3", "1"), pad("D4", "1"), pad("D5", "1")
KX = d4k[0]                                      # the cathodes' column
LANE = {"D5": (d4k[1] + d5k[1]) / 2, "D2": (d5k[1] + d2k[1]) / 2, "D3": (d2k[1] + d3k[1]) / 2}
KC = 0.2                                         # lane -> cathode: a 45-deg step, then >= 0.3 mm straight into the pad
T("LED_TX0", [U(15), (133.7, U(15)[1]), (133.7 + LANE["D2"] - U(15)[1], LANE["D2"]), (KX - KC, LANE["D2"]),
              (KX, LANE["D2"] + KC), d2k], W_SIG)
T("LED_RX0", [U(14), (133.2, U(14)[1]), (133.2 + LANE["D3"] - U(14)[1], LANE["D3"]), (KX - KC, LANE["D3"]),
              (KX, LANE["D3"] + KC), d3k], W_SIG)
# UART1 LEDs (pins 24 TX1, 23 RX1): straight up into vias, over the top on L3, down beside the LED names into vias
tx1x, rx1x = U(24)[0], U(23)[0]
VS("LED_TX1", tx1x, 110.2)
T("LED_TX1", [U(24), (tx1x, 110.2)], W_SIG)
VS("LED_RX1", rx1x, 110.85)
T("LED_RX1", [U(23), (rx1x, 110.85)], W_SIG)
TX1V = (KX, d4k[1] - 1.4)                        # above D4's cathode
RX1V = (136.6, LANE["D5"])                       # left of the RX1/TX1 names, on D5's lane
VS("LED_TX1", *TX1V)
VS("LED_RX1", *RX1V)
T("LED_TX1", [(tx1x, 110.2), (tx1x, 107.8 + 1.45), (tx1x + 1.45, 107.8), (KX - 0.925, 107.8), (KX, 107.8 + 0.925),
              TX1V], W_SIG, L3)
T("LED_RX1", [(rx1x, 110.85), (rx1x, 108.5 + 1.15), (rx1x + 1.15, 108.5), (RX1V[0] - 0.6, 108.5), (RX1V[0], 108.5 + 0.6),
              RX1V], W_SIG, L3)
T("LED_TX1", [TX1V, d4k], W_SIG)
T("LED_RX1", [RX1V, (KX - KC, LANE["D5"]), (KX, LANE["D5"] + KC), d5k], W_SIG)
# anodes to their resistors; resistor pin 1 on a +3V3 bus at the right edge, fed from the L4 trunk
for d, rr in LEDRES.items():
    T(bd.net_of(d, "2"), [pad(d, "2"), pad(rr, "2")], 0.3)
bus_x = pad("R13", "1")[0]
T("+3V3", [pad("R13", "1"), pad("R14", "1"), (bus_x, V33[1]), pad("R11", "1"), pad("R12", "1")], 0.4)
VP("+3V3", bus_x, V33[1])                         # on the bus, between R14 and R11
T("+3V3", [(123.2, V33[1]), (bus_x, V33[1])], 0.4, L4)

# ================================================================== GND at the connectors
# pin 6 out of its side to a via beside the pin row (level with the 5 V exit, clear of the silk bracket's long edge);
# each mounting tab to a via
j3g, j2g = pad("J3", "6"), pad("J2", "6")
VG(j3g[0] - 1.075, YT)
T("GND", [(j3g[0], YT), (j3g[0] - 1.075, YT)], 0.4)
VG(j2g[0] + 1.075, YB)
T("GND", [(j2g[0], YB), (j2g[0] + 1.075, YB)], 0.4)
for mp in bd.pads("J3", "MP"):
    VG(mp[0], mp[1] + 2.05)
    T("GND", [mp, (mp[0], mp[1] + 2.05)], 0.4)
for mp in bd.pads("J2", "MP"):
    VG(mp[0], mp[1] - 2.05)
    T("GND", [mp, (mp[0], mp[1] - 2.05)], 0.4)

# ================================================================== zones, keep-outs
full = [(BX0, BY0), (BX1, BY0), (BX1, BY1), (BX0, BY1)]
bd.Z("GND", F, full, 0, name="GND_L1")
bd.Z("GND", IN1, full, 0, name="GND_L2")
bd.Z("GND", L3, full, 0, name="GND_L3")
bd.Z("GND", L4, full, 0, name="GND_L4")
for hx, hy in HOLES:
    bd.keepout(Board.circle_pts(hx, hy, KEEP_R), [F, B], "hole_hw_keepout")
    bd.keepout(Board.circle_pts(hx, hy, 1.1 + 0.5), [IN1, IN2], "hole_inner_clearance")

# ================================================================== silkscreen (top only)
# Board name, PWR, the activity LED names, each port's name beside its 5 V jumper, and the connector pin names in a
# strip right behind the pads. No reference designators: they are on F.Fab and in the assembly PDF.
S = pcbnew.F_SilkS
TH = 0.15
PIN_H = 0.9                                      # pin names: 1.05 mm of ink on a 1.25 mm pitch
bd.text(S, LABEL, BX0 + 5.6, BY0 + 1.75, 1.0, TH, hj="left", width=0.85)
bd.text(S, "PWR", pad("D1", "1")[0] + 0.9, 104.35, 1.0, TH)
for d, name in (("D4", "TX1"), ("D5", "RX1"), ("D2", "TX0"), ("D3", "RX0")):
    bd.text(S, name, pad(d, "1")[0] - 0.95, pad(d, "1")[1], 1.0, TH, hj="right")
# pin names read upward; J3's hang from its pads (top), J2's stand on its pads (bottom)
NAMES = ["5V", "TX", "RX", "CTS", "RTS", "GND"]
for n, nm in enumerate(NAMES, 1):
    bd.text(S, nm, pad("J3", str(n))[0], LBL_T, PIN_H, TH, angle=90, hj="right")
    bd.text(S, nm, pad("J2", str(n))[0], LBL_B, PIN_H, TH, angle=90, hj="left")
# port names on the far side of the jumper (outline +-1.06 mm across)
bd.text(S, "UART1", pad("JP2", "1")[0] + 1.06 + 0.35, J3Y + JPDY, 1.0, TH, hj="left")
bd.text(S, "UART0", pad("JP1", "1")[0] - 1.06 - 0.35, J2Y - JPDY, 1.0, TH, hj="right")
if VARIANT == "gh4":
    for n, nm in enumerate(["VBUS", "D-", "D+", "GND"], 1):
        p_ = pad("J1", str(n))
        bd.text(S, nm, p_[0] + 0.85 + 0.25, p_[1], PIN_H, TH, hj="left")


def bbox_mm(item):
    bb = item.BBox() if isinstance(item, pcbnew.SHAPE_POLY_SET) else item.GetBoundingBox()
    return (pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom()))


TEXTBB = [bbox_mm(t) for t in b.GetDrawings() if t.GetClass() == "PCB_TEXT" and t.GetLayer() == S]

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

# ================================================================== GND stitching
# by hand first (added in KiCad on 2026-12-18 where the grid finds no room: round U1, the SCI 51R row, the LEDs;
# the one between R9 and R8 is 0.5 mm to keep 0.35 mm from their pads, the one by the LEDs sits left of the RX1
# name instead of under it), then on a grid where free
for gx, gy in ((126.7, 111.5), (129.4, 112.1), (130.6, 116.1), (136.3, 116.4), (136.0, 114.1)):
    VP("GND", gx, gy)
VG(132.25, 109.15)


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
# KiCad 10 has no 3D model under the footprint's EP2.75 name (2.75 mm is the land): show the EP2.7 one, which is the
# CP2105's own package (4 x 4 mm, exposed pad 2.70 typ; the model is 0.77 mm high, the chip 0.75 typ)
txt = txt.replace("QFN-24-1EP_4x4mm_P0.5mm_EP2.75x2.75mm.step", "QFN-24-1EP_4x4mm_P0.5mm_EP2.7x2.7mm.step")
open(OUT, "w").write(txt)
bfill = pcbnew.LoadBoard(OUT)
bfill.BuildConnectivity()
pcbnew.ZONE_FILLER(bfill).Fill(bfill.Zones())
pcbnew.SaveBoard(OUT, bfill)
print("saved", OUT, "footprints", len(bd.fps), "vias", len(bd.vias))
