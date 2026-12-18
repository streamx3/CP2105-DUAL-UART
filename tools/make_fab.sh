#!/bin/sh
# Fabrication outputs for the given board folders, written to <board>/fab/ (deleted and rewritten each run):
#   fab/gerbers/              Gerber X2 with Protel extensions (F/In1/In2/B.Cu, F/B.Paste, F/B.Silkscreen, F/B.Mask,
#                             Edge.Cuts), Excellon drill in mm (PTH and NPTH in separate files), drill map PDF
#   fab/<board>-gerbers.zip   the same files, for the JLCPCB upload
#   fab/<board>-bom.csv       BOM grouped by value and footprint, with MPN, LCSC and Spec fields
#   fab/<board>-assembly-top.pdf  assembly drawing: all designators (F.Fab), top silk, outline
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
  # assembly drawing for hand assembly: every designator (F.Fab), the top silk and the outline
  (cd "$P" && $K pcb export pdf --mode-single -l F.Fab,F.Silkscreen,Edge.Cuts --include-border-title --scale 4 --black-and-white \
      -o "fab/$D-assembly-top.pdf" "$D.kicad_pcb" >/dev/null 2>&1)
  (cd "$F/gerbers" && rm -f "../$D-gerbers.zip" && zip -q -X "../$D-gerbers.zip" *)
  echo "$D:"; ls "$F" "$F/gerbers" | tr '\n' ' '; echo
done
