"""Write the project files of both boards: .kicad_pro (rules, net classes), .kicad_dru, lib tables.

  python3 tools/make_projects.py

Rules follow JLCPCB's 4-layer capabilities (jlcpcb.com/capabilities/pcb-capabilities, 2026-12-18) with margin:
0.15 mm clearance/track (JLC min 0.09), 0.3 mm drill vias (JLC's free size), 0.3 mm copper to edge (JLC 0.2 routed,
0.3 recommended), silk text >= 0.8 mm (connector pin names are 0.9 mm, other labels 1.0 mm, JLC's recommended minimum) / 0.15 mm stroke. Settings that are not rules are KiCad's defaults,
taken from adapter-pcbs/16607-fpv-v0.1 (same KiCad 10 version).
"""
import json, os

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
TEMPLATE = os.path.join(REPO, "tools", "template.kicad_pro")
PROJECTS = ["cp2105-usbc-v0.1", "cp2105-gh4-v0.1"]

# USB D+/D- on L1 over the L2 GND plane, JLC04161H-7628 (0.2104 mm 7628 prepreg, Er 4.4): JLC's impedance
# calculator gives 90 ohm coplanar differential at W 9.38 mil / S 6 mil / G 10 mil -> 0.24 / 0.152 / 0.254 mm
# (re-run 2026-12-18 by the verifier; the first run read 9.24 mil). The net class clearance stays 0.15 so the pair
# gap passes DRC; the 0.254 mm to the GND pour is a .kicad_dru rule.
USB_W, USB_GAP, USB_CLR = 0.24, 0.152, 0.15


def netclass(name, track, clearance, prio, dp_w=0.2, dp_gap=0.25, via_d=0.6, via_drill=0.3):
    return {"bus_width": 12, "clearance": clearance, "diff_pair_gap": dp_gap, "diff_pair_via_gap": 0.25,
            "diff_pair_width": dp_w, "line_style": 0, "microvia_diameter": 0.3, "microvia_drill": 0.1, "name": name,
            "pcb_color": "rgba(0, 0, 0, 0.000)", "priority": prio, "schematic_color": "rgba(0, 0, 0, 0.000)",
            "track_width": track, "tuning_profile": "", "via_diameter": via_d, "via_drill": via_drill, "wire_width": 6}


DRU = """(version 1)

# USB D+/D-: 90 ohm coplanar pair needs 0.254 mm (10 mil) to the surrounding GND copper (JLC calculator, 7628 stack).
(rule "usb_pair_to_pour"
  (condition "A.NetClass == 'USB' && B.Type == 'Zone'")
  (constraint clearance (min 0.254mm)))

# JLCPCB 4-layer vias are plugged with solder mask by default: keep via copper >= 0.35 mm from pad mask openings
# (jlcpcb.com/capabilities/pcb-capabilities, "plugged vias"). Applies to every via and every SMD/PTH pad.
(rule "plugged_via_to_pad"
  (condition "A.Type == 'Via' && B.Type == 'Pad'")
  (constraint physical_clearance (min 0.35mm)))

# Thermal reliefs on every GND pad except U1's exposed pad (pad 25): the boards are hand soldered, and small pads
# flooded into four GND layers will not wet with an iron (and tombstone in reflow). U1's GND pin 2 gets reliefs like
# every other pin; the exposed pad stays solid. J1 has its own rule below.
# memberOfFootprint() is required: A.Parent.Reference does not match pads in KiCad 10 (adapter-pcbs handover).
(rule "gnd_pad_reliefs"
  (condition "A.Type == 'Pad' && A.NetName == 'GND' && !(A.memberOfFootprint('U1') && A.Pad_Number == '25') && !A.memberOfFootprint('J1')")
  (constraint zone_connection thermal_reliefs)
  (constraint thermal_relief_gap (min 0.25mm))
  (constraint thermal_spoke_width (min 0.3mm)))

# GND pins of the input connector: reliefs too, but wider spokes (they carry the full return current).
(rule "j1_gnd_reliefs"
  (condition "A.Type == 'Pad' && A.NetName == 'GND' && A.memberOfFootprint('J1') && A.Pad_Type != 'NPTH, mechanical'")
  (constraint zone_connection thermal_reliefs)
  (constraint thermal_relief_gap (min 0.25mm))
  (constraint thermal_spoke_width (min 0.4mm)))
"""

FP_TABLE = """(fp_lib_table
\t(version 7)
\t(lib (name "cp2105") (type "KiCad") (uri "${KIPRJMOD}/../lib/cp2105.pretty") (options "") (descr "Project footprints (tools/make_lib.py): USB-C land for a board-edge mount"))
)
"""
SYM_TABLE = """(sym_lib_table
\t(version 7)
\t(lib (name "cp2105") (type "KiCad") (uri "${KIPRJMOD}/../lib/cp2105.kicad_sym") (options "") (descr "Project symbols shared by both CP2105 boards"))
)
"""

if __name__ == "__main__":
    base = json.load(open(TEMPLATE))
    for prj in PROJECTS:
        d = os.path.join(REPO, prj)
        os.makedirs(d, exist_ok=True)
        p = json.loads(json.dumps(base))
        p["meta"]["filename"] = prj + ".kicad_pro"
        p["sheets"] = []
        p["boards"] = []
        ds = p["board"]["design_settings"]
        ds["drc_exclusions"] = []
        p["erc"]["erc_exclusions"] = []
        ds["rules"].update({
            "min_clearance": 0.15, "min_track_width": 0.15, "min_connection": 0.0,
            "min_via_diameter": 0.45, "min_via_annular_width": 0.075, "min_through_hole_diameter": 0.3,
            "min_hole_clearance": 0.2, "min_hole_to_hole": 0.25, "min_copper_edge_clearance": 0.3,
            "min_silk_clearance": 0.0, "min_text_height": 0.8, "min_text_thickness": 0.15,
            "solder_mask_to_copper_clearance": 0.0,
        })
        ds["track_widths"] = [0.0, 0.2, 0.24, 0.3, 0.4, 0.5, 0.8]
        ds["via_dimensions"] = [{"diameter": 0.0, "drill": 0.0}, {"diameter": 0.6, "drill": 0.3},
                                {"diameter": 0.5, "drill": 0.3}]
        ds["diff_pair_dimensions"] = [{"gap": 0.0, "via_gap": 0.0, "width": 0.0},
                                      {"gap": USB_GAP, "via_gap": 0.25, "width": USB_W}]
        p["net_settings"]["classes"] = [
            netclass("Default", 0.2, 0.15, 2147483647),
            netclass("Power", 0.5, 0.2, 0),
            netclass("USB", USB_W, USB_CLR, 1, dp_w=USB_W, dp_gap=USB_GAP),
        ]
        p["net_settings"]["netclass_patterns"] = (
            [{"netclass": "Power", "pattern": n} for n in ("VBUS", "+5V", "/+5V_OUT", "/+5V_UART0", "/+5V_UART1")]
            + [{"netclass": "USB", "pattern": n} for n in ("/USB_D_P", "/USB_D_N")])
        p["net_settings"]["netclass_assignments"] = {}             # as KiCad 10 writes it
        # the template's root sheet entry names the template's schematic: point it at this project's (KiCad rewrote
        # it this way, keeping the entry's uuid, when the USB-C project was opened)
        for sh_ in p["schematic"]["top_level_sheets"]:
            sh_["filename"], sh_["name"] = prj + ".kicad_sch", prj
        with open(os.path.join(d, prj + ".kicad_pro"), "w") as fh:
            json.dump(p, fh, indent=2, sort_keys=True)
            fh.write("\n")
        open(os.path.join(d, prj + ".kicad_dru"), "w").write(DRU)
        open(os.path.join(d, "fp-lib-table"), "w").write(FP_TABLE)
        if os.path.exists(os.path.join(d, "sym-lib-table")):
            os.remove(os.path.join(d, "sym-lib-table"))     # only stock symbols are used
        print("wrote", d)
