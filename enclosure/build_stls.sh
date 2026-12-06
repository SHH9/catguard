#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SCAD="$DIR/catguard_enclosure.scad"
STL_DIR="$DIR/stl"
IMG_DIR="$DIR/renders"

rm -f "$STL_DIR"/*.stl "$IMG_DIR"/*.png
mkdir -p "$STL_DIR" "$IMG_DIR"

PARTS=(
  "01_catguard_body:body"
  "02_back_cover:back_cover"
  "03_tilt_stand:stand"
)

echo "=== Exporting 3 ready-to-slice, zero-screw STL files ==="
for entry in "${PARTS[@]}"; do
  fname="${entry%%:*}"
  part="${entry##*:}"
  out="$STL_DIR/${fname}.stl"
  echo " -> Building ${fname}.stl (PART=${part})"
  openscad -D "PART=\"${part}\"" -o "$out" "$SCAD"
done

echo "=== Rendering preview images ==="
XVFB=""
if command -v xvfb-run >/dev/null 2>&1; then
  XVFB="xvfb-run -a"
fi

$XVFB openscad --autocenter --viewall --imgsize=1200,900 --colorscheme=Tomorrow \
  -D 'PART="assembly"' -D 'SHOW_HARDWARE_MOCKUP=true' -D 'PREVIEW_TILT=-15' \
  --camera=0,0,58,76,0,355,270 -o "$IMG_DIR/assembly_hero.png" "$SCAD"

$XVFB openscad --autocenter --viewall --imgsize=1200,900 --colorscheme=Tomorrow \
  -D 'PART="assembly"' -D 'SHOW_HARDWARE_MOCKUP=true' -D 'PREVIEW_TILT=-15' \
  --camera=0,0,58,68,0,322,285 -o "$IMG_DIR/assembly_front.png" "$SCAD"

$XVFB openscad --autocenter --viewall --imgsize=1200,900 --colorscheme=Tomorrow \
  -D 'PART="assembly"' -D 'SHOW_HARDWARE_MOCKUP=true' -D 'PREVIEW_TILT=-15' \
  --camera=0,0,58,68,0,142,285 -o "$IMG_DIR/assembly_rear.png" "$SCAD"

$XVFB openscad --autocenter --viewall --imgsize=1200,900 --colorscheme=Tomorrow \
  -D 'PART="cutaway"' -D 'SHOW_HARDWARE_MOCKUP=true' -D 'PREVIEW_TILT=0' \
  --camera=0,0,58,72,0,75,280 -o "$IMG_DIR/assembly_cutaway.png" "$SCAD"

$XVFB openscad --autocenter --viewall --imgsize=1200,900 --colorscheme=Tomorrow \
  -D 'PART="print_plate"' \
  --camera=0,10,0,48,0,340,360 -o "$IMG_DIR/print_plate.png" "$SCAD"

ls -lh "$STL_DIR"/*.stl "$IMG_DIR"/*.png
