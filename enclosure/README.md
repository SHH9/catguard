# CatGuard Unibody "Stealth Cat" Enclosure — 3 Parts, ZERO Screws!

A sleek, **100% tool-free, zero-screw, support-free** FDM enclosure where **every component — including the 200 mm camera FPC ribbon — stays cleanly enclosed inside one unified cat-themed body** that snaps into a click-detent tilt stand so **both the camera and speaker angle down onto your kitchen counter together**.

![Front Hero View](renders/assembly_hero.png)
![Front 3/4 View](renders/assembly_front.png)
![Internal Cutaway View](renders/assembly_cutaway.png)
![Rear 3/4 View](renders/assembly_rear.png)
![3-Part Print Bed Layout](renders/print_plate.png)

---

## Why This Design Works So Cleanly

- **Built-in printed front acoustic grille:** Sleek vertical slats (~55% open acoustic area, framed in a subtle recessed pill bezel) mask the black Honkyob H002 cleanly when printed in **Matte White** while letting deterrent sounds project unmuffled.
- **Easy USB-C + OTG cable access:** Extra-wide left port bay (`36 × 22 mm`, `14+ mm` clear behind the tilt arm across all tilt angles) fits both your **5 V USB-C power cord (`USB-UART`)** and **USB-C → USB-A OTG adapter (`USB-OTG`)** effortlessly, plus a dedicated bottom-left **rear cord exit notch** in the back cover routes the speaker wire straight to the stand's rear cord-wrap cleats.
- **Zero exposed ribbon cables:** The 200 mm 30-pin FPC cable loops gently **100% inside** the spacious rear chamber between the LLM630 and SC850SL — zero bending/flexing when you tilt, zero cat-chewing hazard!
- **Zero screws, zero bolts, zero nuts:**
  - **SC850SL camera** drops onto 4× built-in locating pins + 4× compliant corner-ear snap clips.
  - **Honkyob H002 speaker** slides into its front acoustic cradle behind 2× retaining tabs.
  - **LLM630 Compute Kit** sits on built-in horizontal rails + locating nubs, gently locked in by tabs on the back cover.
  - **Back cover** slides smoothly down in 45° dovetail channels with a side click-detent.
  - **Tilt stand** snaps onto recessed side sockets with **15° click-detent locking stops** (`-40°` down to `+25°` up!).

---

## Only 3 Printable Parts (All Support-Free)

| File | Description | Pre-Oriented Print Face | Supports |
| --- | --- | --- | --- |
| `stl/01_catguard_body.stl` | Unified "Stealth Cat" shell (sculpted ears, front `— CATGUARD —` chin, cheek whiskers, **printed slatted speaker grille**, zero-vignette camera bezel, wide USB-C/OTG & RJ45/SMA bays, top chimney vents & 15° side tilt sockets) | Flat on front face | **None** |
| `stl/02_back_cover.stl` | Tool-free slide-in dovetail rear cover with top thumb-pull notch, **rear speaker cord exit slot**, microSD slot, rear vents & internal PCB hold-downs | Flat on back face | **None** |
| `stl/03_tilt_stand.stl` | Wide anti-tip countertop U-cradle with flexible 15° click-detent tilt arms, rear USB cord-wrap cleats & bottom Command Strip recesses | Flat on desk base | **None** |

---

## Recommended Print Settings

- **Material:** **Matte White PETG** (ideal for springy zero-screw snap clips + direct kitchen sun + hiding the black speaker cleanly; Matte White PLA also looks great!)
- **Layer height:** `0.20 mm` (`0.4 mm` nozzle)
- **Perimeters / Walls:** `3` (gives ideal spring tension on the U-stand arms and camera clips!)
- **Infill:** `20%` Gyroid or Grid
- **Supports:** **OFF** — all 3 STLs fit together on a standard `220 × 220 mm` print bed.
- **Color combo tip:** Print `01_catguard_body` + `02_back_cover` in **Matte Charcoal / Black** and `03_tilt_stand` in **Copper, Terracotta, or Warm Amber**!

---

## Hardware Needed

- **0 screws, 0 bolts, 0 nuts!**
- **1× USB-C (male) to USB-A (female) OTG adapter** to plug the Honkyob H002 into the LLM630's `USB-OTG` port.
- *(Optional)* Two **3M Command Strips** or thin silicone feet in the recessed bottom pockets of `03_tilt_stand.stl`.

---

## 2-Minute Tool-Free Assembly

1. **Snap in the SC850SL camera (upper front):**
   - Connect the 200 mm FPC ribbon (`SENSOR Facing Up`) to the back of the SC850SL so the ribbon exits downward.
   - Slide the M16 lens straight through the front bezel onto the 4 locating pins and press gently until all four corner clips click behind the gold mounting ears. *(If the live feed appears upside down, tap **Flip 180°** on the Live toolbar or pick **Rotate 180°** in Settings & Hardware — it rotates before YOLO inference so detection stays upright too!)*
2. **Slide in the Honkyob H002 speaker (lower front):**
   - Drop the pill speaker into the front lower cradle (perforated grille facing out the front window) and route its USB cord out the left port bay.
3. **Seat the LLM630 Compute Kit (lower rear):**
   - Feed the brass **SMA antenna stem** out the right-side bay first, tuck the **front edge** of the LLM630 PCB gently under the two built-in **front hold-down lips**, and lower the rear edge onto the rails & locating nubs (both USB-C ports on the **left**, RJ45 + SMA on the **right**, `CAM` FPC slot at the **back**).
   - Plug the free end of the 200 mm FPC cable (`BOARD Facing Out`) into the `CAM` 30-pin slot — the ribbon curls smoothly completely inside the spacious upper-rear chamber!
4. **Slide the back cover shut:**
   - Slide `02_back_cover.stl` straight down the rear dovetail channels until it clicks flush at the top.
5. **Snap into the tilt stand & plug in:**
   - Gently flex the two arms of `03_tilt_stand.stl` apart by ~3 mm and snap the CatGuard body into the side circular sockets. Click it down to `-15°` or `-30°` to frame your kitchen counter!
   - Screw on the **SMA Wi-Fi antenna** on the right, plug **5 V 2 A USB-C power** into **`USB-UART`** (front-left) and the **USB-C OTG adapter + Honkyob H002** into **`USB-OTG`** (back-left), and wind any extra speaker cord around the rear stand cleats.

---

## Customizing

Edit `LOGO_TEXT`, `INCLUDE_CAT_EARS`, `SPK_W` / `SPK_H` / `SPK_D`, or `TOL` at the top of [`catguard_enclosure.scad`](catguard_enclosure.scad) and run `./build_stls.sh`.
