# CatGuard All-in-One 3D-Printed Enclosure ("Stealth Feline" Edition)

Parametric, **support-free** FDM enclosure custom-fitted for your exact CatGuard hardware with sleek, modern feline industrial styling:

1. **M5Stack LLM630 Compute Kit (`SKU: K143`)** — `80.0 × 30.0 mm` PCB (`26.0 × 52.0 mm` M2 holes), top aluminum heatsink, dual USB-C, RJ45, SMA Wi-Fi antenna, microSD, and `PWR/USER` buttons.
2. **Honkyob H002 USB Mini Speaker (`HK-5002`)** — `79.8 × 45.2 × 30.5 mm` pill speaker in a dedicated **front acoustic bay** (100% open front grille, 45° engraved **`— CATGUARD —`** nameplate plinth, whisker-slat side accents, open-top side cord channel, rear cord-wrap cleats, and 90 g anti-tip counterweight!).
3. **M5Stack CamModule SC850SL (`SKU: A157`)** — `28.0 × 23.5 mm` PCB (`24.0 × 16.0 mm` M2 holes) + `Ø20.0 mm` M16 wide-angle lens (`110.8°` DFoV, chamfered zero-vignette bezel) inside a **sculpted geometric cat-ear camera pod** on a **360° pan + ±45° tilt** gimbal turret.

![Front Hero View](renders/assembly_hero.png)
![Front 3/4 Assembly](renders/assembly_front.png)
![Rear 3/4 Assembly](renders/assembly_rear.png)
![Exploded View](renders/assembly_exploded.png)
![Print Bed Layout](renders/print_plate.png)

> **Filament Color Tip:** Looks awesome printed in **Matte Charcoal / Black** body (`01_base`, `02_lid`, `04_cam_pod`, `05_cam_back`, `06_thumb_knob`) paired with a **Copper, Terracotta, or Amber** swivel yoke (`03_swivel_yoke`)! You can also customize `LOGO_TEXT` (e.g. your cat's name!) or toggle `INCLUDE_CAT_EARS` at the top of `catguard_enclosure.scad`.

---

## STL Files (All Support-Free)

| File | Description | Orientation (Already Set in STL) | Supports |
| --- | --- | --- | --- |
| `stl/01_base.stl` | Dual-bay countertop chassis (front Honkyob H002 bay + rear LLM630 bay + cable-wrap cleats) | Flat on bottom | **None** |
| `stl/02_lid.stl` | Ventilated chimney lid + open-bottom CAM FPC arch + forward 360° swivel seat | Flat upside-down (roof on bed) | **None** |
| `stl/03_swivel_yoke.stl` | 360° swivel hub + twin-prong ±45° tilt clevis | Flat on bottom disk | **None** |
| `stl/04_cam_pod.stl` | SC850SL housing with zero-vignette chamfered bezel + integral tilt hinge tongue | Flat on front bezel | **None** |
| `stl/05_cam_back.stl` | Camera backplate with curved bottom FPC exit slot + thermal-pad vents | Flat on back face | **None** |
| `stl/06_thumb_knob.stl` | Knurled M3 thumbnut (press-fit an M3 nut for tool-free tilt locking) | Flat on bottom | **None** |
| `stl/07_standalone_foot.stl` | *(Optional bonus)* Standalone desk/wall-keyhole foot if you ever mount the camera detached | Flat on bottom | **None** |

---

## Recommended Print Settings

- **Material:** **PETG** (recommended if sitting in direct afternoon kitchen sun; PLA works great in shade too)
- **Layer height:** `0.20 mm` (`0.4 mm` nozzle)
- **Perimeters / Walls:** `3` (or `4` for extra hinge stiffness)
- **Infill:** `20%` Gyroid or Grid
- **Supports:** **OFF** (every overhang, chamfer, and teardrop pivot hole is engineered for support-free printing!)
- **Bed size:** All 7 parts fit on a standard `220 × 220 mm` bed.

---

## Hardware Needed

- **5× M3×20 mm screws + 5× M3 hex nuts** (4× lid-to-base, 1× camera tilt hinge)
- **1× M3×12 mm screw + 1× M3 hex nut** (360° pan swivel pivot; tighten for desired rotation friction)
- *(Optional)* **4–8× M2×6 / M2×8 mm screws** to fasten the LLM630 and SC850SL PCBs (both bays also work screwless via locating bosses + lid/backplate clamping!)
- **1× USB-C (male) to USB-A (female) OTG adapter** to plug the Honkyob H002 into the LLM630's `USB-OTG` port
- *(Optional)* Two small **3M Command Strips** or silicone feet for the bottom recesses (extra cat-swat protection!)

---

## Assembly Steps

1. **Pre-load captive M3 nuts:**
   - Slide 4× M3 hex nuts into the 4 side-entry nut slots on the outer screw ears of `01_base.stl`.
   - Press 1× M3 hex nut into the underside center pocket of `02_lid.stl`.
   - Press 1× M3 hex nut into `06_thumb_knob.stl`.
2. **Attach swivel yoke to lid:**
   - Drop `03_swivel_yoke.stl` into the recessed circular seat on top of `02_lid.stl`, drop an **M3×12 mm** screw down through the center between the prongs into the captive nut underneath, and tighten until it swivels smoothly with firm resistance.
3. **Mount SC850SL camera right-side-up:**
   - **Check orientation:** Look for the small white **human-figure icon** on the front-left of the SC850SL PCB (legs down, head up) and match it to the embossed `▲` arrow inside the top wall of `04_cam_pod.stl`.
   - Connect the 200 mm FPC ribbon (`SENSOR Facing Up`) to the back of the SC850SL so the ribbon exits downward, slide the lens barrel through `04_cam_pod.stl`, and attach `05_cam_back.stl` (4× M2×8 screws or snug friction-fit) with the ribbon exiting smoothly out the bottom slot.
4. **Mount camera pod to tilt yoke:**
   - Slide the camera pod's lower tongue between the prongs of `03_swivel_yoke.stl`.
   - Insert an **M3×20 mm** screw from the right prong and thread `06_thumb_knob.stl` onto the left side.
5. **Install LLM630 & Honkyob H002 in `01_base.stl`:**
   - Drop the **LLM630 Compute Kit** onto the 4× M2 standoffs in the rear bay (USB-C ports on the **left**, RJ45 + SMA on the **right**, `CAM` FPC connector facing the **back**). Optionally secure with M2×6 screws.
   - Plug the other end of the 200 mm FPC cable (`BOARD Facing Out`) into the `CAM` 30-pin slot.
   - Drop the **Honkyob H002** into the front acoustic bay (grille facing forward), route its cord out the open-top left side notch, and wrap any excess cord neatly around the twin rear cleats.
6. **Close the lid & wire up:**
   - Lower `02_lid.stl` over the base (the open-bottom rear arch slides cleanly over the CAM FPC ribbon without unplugging it!) and fasten with 4× **M3×20 mm** screws.
   - Screw on the 2.4 GHz **SMA Wi-Fi antenna** on the right.
   - On the left: plug **5V 2A USB-C power** into **`USB-UART`** (front-left USB-C) and plug the **USB-C OTG adapter + Honkyob H002** into **`USB-OTG`** (back-left USB-C).

---

## Tweaking Dimensions

If your printer tolerances or speaker batch differ slightly, edit the top of [`catguard_enclosure.scad`](catguard_enclosure.scad) (`TOL`, `SPK_W`, `SPK_H`, `SPK_D`) and re-run:

```bash
./build_stls.sh
```
