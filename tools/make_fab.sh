#!/bin/sh
# Fabrication outputs for the given board folders, written to <board>/fab/ (deleted and rewritten each run):
#   fab/gerbers/              Gerber X2 with Protel extensions (F/In1/In2/B.Cu, F/B.Paste, F/B.Silkscreen, F/B.Mask,
#                             Edge.Cuts), Excellon drill in mm (PTH and NPTH in separate files), drill map PDF
#   fab/<board>-gerbers.zip   the same files, for the JLCPCB upload
#   fab/<board>-bom.csv       BOM grouped by value and footprint, with MPN, LCSC and Spec fields
#   fab/<board>-assembly-top.pdf  assembly drawing at 3.5x (4x would run into the title block): every part's body and designator (F.Fab) and the outline.
#                             No silk on it: in black and white the silk marks would strike through the small designators
#   fab/<board>-jlcpcb-order.txt  what to upload and what to choose on JLCPCB's order form (bare PCB)
#   fab/<board>-cpl.csv       pick-and-place (KiCad CSV, mm, Gerber origin), only if JLC assembly is ever wanted
# JLCPCB order: 4 layers, 1.6 mm, stackup JLC04161H-7628 (or "no requirement", the same build), ENIG recommended
# (flat pads for the 0.5 mm QFN and USB-C), vias plugged (the 4-layer default). See docs/design_notes.md.
# Run from the repo root (macOS, KiCad 10):  sh tools/make_fab.sh cp2105-usbc-v0.1 cp2105-gh4-v0.1
set -e
K=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
LAYERS="F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts"
for D in "$@"; do
  P=$(pwd)/$D
  F=$P/fab
  rm -rf "$F"; mkdir -p "$F/gerbers"
  (cd "$P" && $K pcb export gerbers --check-zones --subtract-soldermask -l "$LAYERS" -o fab/gerbers/ "$D.kicad_pcb" >/dev/null 2>&1)
  (cd "$P" && $K pcb export drill --format excellon --drill-origin absolute --excellon-units mm \
      --excellon-zeros-format decimal --excellon-oval-format alternate --excellon-separate-th \
      --generate-map --map-format pdf -o fab/gerbers/ "$D.kicad_pcb" >/dev/null 2>&1)
  (cd "$P" && $K sch export bom -o "fab/$D-bom.csv" \
      --fields 'Reference,Value,Footprint,MPN,LCSC,Alt,Spec,${QUANTITY}' \
      --labels 'Refs,Value,Footprint,MPN,LCSC,Alternate,Spec,Qty' \
      --group-by 'Value,Footprint,MPN' --ref-range-delimiter '' "$D.kicad_sch" >/dev/null 2>&1)
  (cd "$P" && $K pcb export pos --format csv --units mm --side both --exclude-dnp \
      -o "fab/$D-cpl.csv" "$D.kicad_pcb" >/dev/null 2>&1)
  # assembly drawing for hand assembly: every part's body and designator (F.Fab) and the outline
  (cd "$P" && $K pcb export pdf --mode-single -l F.Fab,Edge.Cuts --include-border-title --scale 3.5 --black-and-white \
      -o "fab/$D-assembly-top.pdf" "$D.kicad_pcb" >/dev/null 2>&1)
  (cd "$F/gerbers" && rm -f "../$D-gerbers.zip" && zip -q -X "../$D-gerbers.zip" *)
  LABEL=$(sed -n 's/.*(title "\(.*\)").*/\1/p' "$P/$D.kicad_pcb" | head -1)
  cat > "$F/$D-jlcpcb-order.txt" <<EOT
JLCPCB order sheet for $D ($LABEL), bare PCB. Written by tools/make_fab.sh; edit it there.

FILES TO UPLOAD
  PCB:  $D-gerbers.zip   (Gerber X2 with Protel extensions, Excellon mm, PTH and NPTH separate)

PCB ORDER FORM
  Base material      FR-4, 4 layers, 1.6 mm, green, 1 oz outer / 0.5 oz inner copper
  Delivery format    Single PCB (routed outline; no panel, no V-cut: copper is 0.3 mm from the edge)
  Specify stackup    JLC04161H-7628, or "no requirement" (the same build); nothing is impedance controlled
  Surface finish     ENIG (flat pads for the 0.5 mm QFN and the USB-C pins)
  Via covering       Plugged (the 4-layer default)
  Min via hole       0.3 mm (no extra cost)
  Mark on PCB        Remove Mark (keeps JLCPCB's order number off the silkscreen)
  Confirm production file   Yes
  Everything else    default

REMARK (paste into "PCB Remark")
  Single pieces with a routed outline. If rails or a panel are added: mouse bites only, no V-cut.
  Keep the solder mask openings 1:1 as in the files.

CHECK in the production file
  The GH 6P ports' pin names (on the GH board also VBUS/D-/D+/GND at J1) and UART0/UART1 on the top silkscreen are intact (no order number on them).
  The solder jumpers JP1/JP2 show bare copper between their pads (one mask opening each).
EOT
  echo "$D:"; ls "$F" "$F/gerbers" | tr '\n' ' '; echo
done
