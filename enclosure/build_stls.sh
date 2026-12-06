#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SCAD="$DIR/catguard_enclosure.scad"
STL_DIR="$DIR/stl"
IMG_DIR="$DIR/renders"

mkdir -p "$STL_DIR" "$IMG_DIR"

PARTS=(
  "01_base:base"
  "02_lid:lid"
  "03_swivel_yoke:yoke"
  "04_cam_pod:cam_pod"
  "05_cam_back:cam_back"
  "06_thumb_knob:thumb_knob"
  "07_standalone_foot:standalone_foot"
)

echo "=== Exporting ready-to-slice STL files ==="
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
  -D 'PART="assembly"' -D 'SHOW_HARDWARE_MOCKUP=true' -D 'PREVIEW_PAN=0' -D 'PREVIEW_TILT=-15' \
  --camera=0,0,46,74,0,355,220 -o "$IMG_DIR/assembly_hero.png" "$SCAD"

$XVFB openscad --autocenter --viewall --imgsize=1200,900 --colorscheme=Tomorrow \
  -D 'PART="assembly"' -D 'SHOW_HARDWARE_MOCKUP=true' -D 'PREVIEW_PAN=14' -D 'PREVIEW_TILT=-20' \
  --camera=0,0,48,64,0,330,255 -o "$IMG_DIR/assembly_front.png" "$SCAD"

$XVFB openscad --autocenter --viewall --imgsize=1200,900 --colorscheme=Tomorrow \
  -D 'PART="assembly"' -D 'SHOW_HARDWARE_MOCKUP=true' -D 'PREVIEW_PAN=14' -D 'PREVIEW_TILT=-20' \
  --camera=0,0,48,64,0,140,255 -o "$IMG_DIR/assembly_rear.png" "$SCAD"

$XVFB openscad --autocenter --viewall --imgsize=1200,900 --colorscheme=Tomorrow \
  -D 'PART="exploded"' -D 'SHOW_HARDWARE_MOCKUP=true' -D 'PREVIEW_PAN=0' -D 'PREVIEW_TILT=0' \
  --camera=0,0,58,64,0,325,350 -o "$IMG_DIR/assembly_exploded.png" "$SCAD"

$XVFB openscad --autocenter --viewall --imgsize=1200,900 --colorscheme=Tomorrow \
  -D 'PART="print_plate"' \
  --camera=10,0,0,48,0,340,340 -o "$IMG_DIR/print_plate.png" "$SCAD"

ls -lh "$STL_DIR"/*.stl "$IMG_DIR"/*.png
