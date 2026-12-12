// ============================================================================
// CatGuard Unibody "Stealth Cat" Enclosure — 3 Parts, ZERO Screws!
//
// Everything sits cleanly INSIDE one sleek, cat-themed countertop body (zero
// exposed ribbon cables!) and snaps tool-free into a click-detent tilt stand
// so BOTH the camera AND speaker angle down onto your kitchen counter together.
//
// Hardware (100% enclosed inside 01_catguard_body.stl):
//   1. M5Stack LLM630 Compute Kit (SKU: K143)
//      - PCB: 80.0 x 30.0 x 1.6 mm (90.3 x 31.6 x 12.0 mm envelope w/ SMA & RJ45)
//      - Slides horizontally into rear lower bay; all ports accessible on left/right
//   2. Honkyob H002 USB Mini Speaker (Model HK-5002)
//      - Pill body: 79.8 x 45.2 x 30.5 mm (3.14 x 1.78 x 1.20 in)
//      - Front lower acoustic bay with 100% open grille + internal cord routing
//   3. M5Stack CamModule SC850SL (SKU: A157)
//      - PCB: 28.0 x 23.5 x 1.6 mm, 24.0 x 16.0 mm M2 holes, Ø20.0 mm M16 lens
//      - Front upper visor bay on 4x tool-free locating pins (zero 110.8 deg vignetting!)
//      - 200 mm 30-pin FPC ribbon loops smoothly 100% INSIDE the rear chamber!
//
// Only 3 Support-Free Printable Parts — ZERO Screws / Bolts / Nuts Needed:
//   - 01_catguard_body.stl : Unibody stealth cat shell (prints flat on front face)
//   - 02_back_cover.stl    : Slide-in dovetail rear cover w/ click detent & cord cleats
//   - 03_tilt_stand.stl    : Snap-in U-cradle with 15 deg click-detent tilt (-45..+30 deg)
// ============================================================================

// Select what to render:
// "assembly", "exploded", "cutaway", "print_plate",
// "body", "back_cover", "stand"
PART = "assembly";

// Preview tilt angle in "assembly" mode (degrees: -45 down .. +30 up)
PREVIEW_TILT = -15;
SHOW_HARDWARE_MOCKUP = false;

// ============================================================================
// Aesthetic Customization
// ============================================================================
INCLUDE_CAT_EARS = true;        // Sleek geometric cat ears on top corners
LOGO_TEXT        = "CATGUARD";  // Front chin nameplate (customize if desired!)
LOGO_FONT        = "Liberation Sans:style=Bold";

// ============================================================================
// Print & Fit Tolerances (0.4 mm nozzle, 0.20 mm layers)
// ============================================================================
$fn       = 48;
TOL       = 0.35;  // General sliding/fit clearance (mm)
WALL_F    = 2.6;   // Front wall thickness
WALL_SIDE = 3.6;   // Left/right wall thickness (houses recessed tilt detent sockets)
WALL_TB   = 2.8;   // Top/bottom wall thickness
CORNER_R  = 5.0;   // Sleek outer rounding

// ============================================================================
// Component Dimensions (Official M5Stack Drawings + Honkyob H002 Specs)
// ============================================================================
// Honkyob H002 USB Mini Speaker (79.8 x 45.2 x 30.5 mm)
SPK_W        = 80.8;  // Width  (79.8 + 1.0 tol)
SPK_H        = 46.6;  // Height (45.2 + 1.4 tol — smooth slide-in fit)
SPK_D        = 31.4;  // Depth  (30.5 + 0.9 tol)
SPK_BEZEL_W  = 72.0;  // Open acoustic window width
SPK_Z0       = 10.5;  // Speaker bottom Z (leaves clean front chin for CATGUARD badge!)

// M5Stack CamModule SC850SL (28.0 x 23.5 mm PCB, 24 x 16 mm holes, Ø20 mm lens)
CAM_PCB_W    = 28.0;
CAM_PCB_H    = 23.5;
CAM_PCB_T    = 1.6;
CAM_HOLE_DX  = 24.0;
CAM_HOLE_DY  = 16.0;
CAM_LENS_D   = 20.0;
CAM_HOLDER_Y = 13.5;  // Front of lens holder base to front of PCB (15.1 - 1.6)
CAM_TOTAL_L  = 33.9;
CAM_BEZEL_D  = CAM_LENS_D + 1.2; // 21.2 mm (zero 110.8 deg DFoV vignetting!)
CAM_Z_CTR    = 71.5;  // Camera lens vertical center (PCB spans 59.75 .. 83.25 mm)

// M5Stack LLM630 Compute Kit (80.0 x 30.0 x 1.6 mm PCB, 26 x 52 mm M2 holes)
PCB_L        = 80.0;
PCB_W        = 30.0;
PCB_T        = 1.6;
PCB_HOLE_X1  = -38.0; // 2.0 mm from USB-C left edge (-40)
PCB_HOLE_X2  =  14.0; // 52.0 mm from X1
PCB_HOLE_DY  =  13.0; // +/-13.0 mm across 30 mm width
PCB_Z0       = 9.2;   // Bottom of PCB (clears mid-mount RJ45 -3.5 mm & microSD -2.5 mm!)

// ============================================================================
// Unified Body Dimensions (Body Frame: X=left/right, Y=0 front..depth back, Z=0 bot..top)
// ============================================================================
CAV_X        = 82.6;                    // Internal width (fits 80.8 mm spk & 80.0 mm PCB)
BODY_W       = CAV_X + 2 * WALL_SIDE;   // 89.8 mm
BODY_H       = 88.5;                    // Main body height (+ 11.5 mm sculpted cat ears)
BODY_D       = 72.0;                    // Total depth (front Y=0 .. back cover Y=72.0)

BACK_T       = 2.6;                     // Slide-in dovetail back cover thickness
CAV_Y_BACK   = BODY_D - BACK_T;         // 69.4 mm (interior back plane)
SPK_Y_BACK   = WALL_F + SPK_D;          // 34.0 mm (rear of Honkyob H002)
PCB_Y_CTR    = 52.4;                    // LLM630 PCB spans Y = 37.4 .. 67.4 (RJ45 to 69.0!)

// ============================================================================
// Zero-Screw Click-Detent Side Tilt Pivots (15 deg stops: -40 .. +25 deg!)
// Placed forward at Y=19 mm over the 90 g speaker so ALL rear ports (dual USB-C,
// OTG adapter, RJ45, and SMA Wi-Fi antenna) have wide-open clearance behind arms!
// ============================================================================
PIVOT_Y      = 19.0;  // Forward pivot -> generous USB-C & SMA cable clearance at all angles!
PIVOT_Z      = 47.0;  // Mid-height balance point
SOCKET_D     = 20.4;  // Recessed female detent socket diameter in body side walls
SOCKET_DEPTH = 2.4;   // Socket recess depth
PEG_D        = 19.6;  // Matching male detent boss on U-stand arms (0.4 mm radial gap)
DETENT_TEETH = 24;    // 360 / 24 = crisp 15-degree tilt stops!

// Tilt Stand Geometry
STAND_ARM_T  = 4.2;   // Springy yet rigid U-arm thickness
STAND_GAP    = BODY_W + 0.8; // 90.6 mm inner gap (0.4 mm/side smooth clearance)
STAND_BASE_T = 4.6;
STAND_PIVOT_Z = 60.0; // Pivot height above desk (clears -40 deg downward counter aim!)

// ============================================================================
// Utility & Feline Design Helpers
// ============================================================================
module rrect_2d(sx, sy, r=3) {
    r2 = min(r, min(sx, sy)/2 - 0.05);
    offset(r=r2) offset(r=-r2) square([sx, sy], center=true);
}

module rbox(sx, sy, sz, r=3) {
    linear_extrude(height=sz) rrect_2d(sx, sy, r);
}

// Sculpted low-profile geometric cat ears in X-Z plane (front face profile)
module cat_ear_outer_2d(sx=1) {
    offset(r=1.6) offset(r=-1.6)
        polygon([
            [sx * (BODY_W/2 - 1.2),  BODY_H - 7.0],
            [sx * (BODY_W/2 - 4.2),  BODY_H + 12.2],
            [sx * (BODY_W/2 - 20.5), BODY_H - 1.0]
        ]);
}

module cat_ear_inner_2d(sx=1) {
    offset(r=0.8) offset(r=-0.8)
        polygon([
            [sx * (BODY_W/2 - 4.2),  BODY_H - 1.2],
            [sx * (BODY_W/2 - 5.6),  BODY_H + 7.4],
            [sx * (BODY_W/2 - 15.2), BODY_H - 0.8]
        ]);
}

// 2D radial detent gear/notches for 15-degree click stops
module detent_notches_2d(d, n=DETENT_TEETH, tooth_d=1.6) {
    for (i = [0 : n - 1]) {
        rotate([0, 0, i * 360 / n])
            translate([d/2, 0])
                circle(d=tooth_d, $fn=16);
    }
}

// ============================================================================
// Hardware Mockups (visual fit check when SHOW_HARDWARE_MOCKUP=true)
// ============================================================================
module all_hardware_mockup() {
    // 1. Honkyob H002 Speaker (front lower bay)
    r_end = 45.2 / 2;
    dx = 79.8 / 2 - r_end;
    translate([0, WALL_F + 30.5/2 + 0.3, SPK_Z0 + r_end]) {
        color([0.10, 0.11, 0.13])
            rotate([90, 0, 0])
            hull() {
                translate([-dx, 0, 0]) cylinder(r=r_end, h=30.5, center=true);
                translate([ dx, 0, 0]) cylinder(r=r_end, h=30.5, center=true);
            }
        color([0.22, 0.24, 0.28])
            translate([0, -15.35, 0])
            rotate([90, 0, 0])
            hull() {
                translate([-dx, 0, 0]) cylinder(r=r_end - 2.6, h=0.6, center=true);
                translate([ dx, 0, 0]) cylinder(r=r_end - 2.6, h=0.6, center=true);
            }
    }

    // 2. CamModule SC850SL (front upper bay, lens protruding forward -Y!)
    translate([0, WALL_F, CAM_Z_CTR]) {
        // PCB at Y = CAM_HOLDER_Y .. CAM_HOLDER_Y + 1.6
        color([0.14, 0.22, 0.15])
            translate([-CAM_PCB_W/2, CAM_HOLDER_Y, -CAM_PCB_H/2])
                cube([CAM_PCB_W, CAM_PCB_T, CAM_PCB_H]);
        // Square lens holder + barrel + protruding Ø20 M16 lens
        color([0.14, 0.15, 0.17]) {
            translate([-19.5/2, 6.0, -20.0/2]) cube([19.5, CAM_HOLDER_Y - 6.0, 20.0]);
            rotate([-90, 0, 0]) cylinder(d=18.0, h=CAM_HOLDER_Y);
            translate([0, -8.0, 0]) rotate([-90, 0, 0]) cylinder(d=16.5, h=8.0);
            translate([0, -(CAM_TOTAL_L - 15.1), 0]) rotate([-90, 0, 0]) cylinder(d=CAM_LENS_D, h=11.0);
        }
        // Rear FPC connector
        color([0.92, 0.90, 0.85])
            translate([-9.5, CAM_HOLDER_Y + CAM_PCB_T, 4.5]) cube([19.0, 2.2, 3.8]);
    }

    // 3. M5Stack LLM630 Compute Kit (rear lower horizontal bay)
    translate([0, PCB_Y_CTR, PCB_Z0]) {
        color([0.12, 0.16, 0.14])
            translate([-PCB_L/2, -PCB_W/2, 0]) cube([PCB_L, PCB_W, PCB_T]);
        // 2x USB-C (left edge X=-40)
        color([0.75, 0.75, 0.78]) {
            translate([-41.5, -10.5, PCB_T]) cube([7.5, 9.0, 3.2]);
            translate([-41.5,   1.5, PCB_T]) cube([7.5, 9.0, 3.2]);
        }
        // RJ45 (right-back X=+19..+41.5, Y=+0.5..+16.6, mid-mount drops -3.2)
        color([0.78, 0.78, 0.80])
            translate([19.0, 0.5, -3.2]) cube([22.5, 16.1, 13.5]);
        // SMA Antenna (right-front Y=-10.5, X=+29..+50.3)
        color([0.85, 0.68, 0.20]) {
            translate([29.0, -14.0, PCB_T]) cube([11.0, 7.0, 7.0]);
            translate([40.0, -10.5, PCB_T + 3.5]) rotate([0, 90, 0]) cylinder(d=6.5, h=10.3);
        }
        // AX630C Black Finned Heatsink
        color([0.14, 0.14, 0.16])
            translate([-26.0, -10.5, PCB_T + 2.5]) cube([24.0, 21.0, 11.5]);
        // CAM 30-pin FPC connector (back edge Y=+15)
        color([0.92, 0.90, 0.85])
            translate([-30.5, 11.0, PCB_T]) cube([22.0, 4.0, 2.5]);
        // microSD underside
        color([0.70, 0.70, 0.72])
            translate([4.0, 2.0, -2.2]) cube([15.0, 13.0, 2.2]);
    }

    // 4. Stylized internal 200 mm copper FPC ribbon path (100% INSIDE the shell!)
    color([0.78, 0.42, 0.12, 0.85]) {
        translate([-10, 44, 42])
        rotate([0, 90, 0])
        linear_extrude(height=16, center=true)
            difference() {
                circle(r=23);
                circle(r=22.2);
                translate([-30, -30]) square([60, 30]);
            }
    }
}

// ============================================================================
// PART 1: Unibody "Stealth Cat" Main Shell (`01_catguard_body.stl`)
// Built in Body Frame (X=width, Y=0 front..BODY_D back, Z=0 bottom..BODY_H top)
// Exported rotated flat on its FRONT FACE (Y=0 -> Z_print=0) = ZERO SUPPORTS!
// ============================================================================
module part_body() {
    difference() {
        union() {
            // Main sleek rounded unibody shell (extruded along Y from front Y=0 to back BODY_D)
            translate([0, 0, BODY_H/2])
                rotate([-90, 0, 0])
                linear_extrude(height=BODY_D)
                    rrect_2d(BODY_W, BODY_H, r=CORNER_R);

            // Sculpted geometric cat ears on top-left & top-right (tapered smoothly toward rear!)
            if (INCLUDE_CAT_EARS) {
                for (sx = [-1, 1]) {
                    hull() {
                        // Crisp front ear silhouette (Y = 0 .. 18 mm)
                        rotate([-90, 0, 0])
                            linear_extrude(height=18.0)
                                scale([1, -1]) cat_ear_outer_2d(sx);
                        // Swept-back aerodynamic taper into top roof (Y = 34 mm)
                        translate([0, 32.0, 0])
                            rotate([-90, 0, 0])
                            linear_extrude(height=2.0)
                            intersection() {
                                scale([1, -1]) cat_ear_outer_2d(sx);
                                translate([sx * 32, -(BODY_H - 1.5)])
                                    square([30, 5.0], center=true);
                            }
                    }
                }
            }
        }

        // --- HOLLOW INTERIOR CAVITY (open at rear Y = BODY_D!) ---
        translate([0, WALL_F, BODY_H/2])
            rotate([-90, 0, 0])
            linear_extrude(height=BODY_D)
                rrect_2d(CAV_X, BODY_H - 2 * WALL_TB, r=2.8);

        // --- FRONT FACE: Recessed Inner Cat-Ear Shadow Facets (1.4 mm deep on build plate!) ---
        if (INCLUDE_CAT_EARS) {
            for (sx = [-1, 1]) {
                translate([0, -0.1, 0])
                    rotate([-90, 0, 0])
                    linear_extrude(height=1.5)
                        scale([1, -1]) cat_ear_inner_2d(sx);
            }
        }

        // --- FRONT FACE: Engraved "— CATGUARD —" Wordmark on Lower Chin (flat on Z_print=0!) ---
        translate([0, -0.1, 5.3])
            rotate([-90, 0, 0])
            linear_extrude(height=0.95)
            scale([1, -1]) {
                text(LOGO_TEXT, size=5.2, font=LOGO_FONT, halign="center", valign="center", spacing=1.16);
                for (sx = [-1, 1]) {
                    translate([sx * 28.0, 0]) square([7.0, 0.95], center=true);
                }
            }

        // --- FRONT FACE: Sleek "Whisker" Cheek Grooves flanking the SC850SL Camera Lens ---
        for (sx = [-1, 1]) {
            for (iz = [-5.0, 0.0, 5.0]) {
                translate([sx * 26.5, -0.1, CAM_Z_CTR + iz])
                    rotate([-90, 0, 0])
                    linear_extrude(height=0.9)
                    rrect_2d(15.0 - abs(iz)*0.5, 1.5, r=0.6);
            }
        }

        // --- FRONT FACE: SC850SL Zero-Vignette Chamfered Lens Aperture (Ø21.2 mm) ---
        translate([0, -0.5, CAM_Z_CTR])
            rotate([-90, 0, 0])
            cylinder(d=CAM_BEZEL_D, h=WALL_F + 1.5);
        translate([0, -0.05, CAM_Z_CTR])
            rotate([-90, 0, 0])
            cylinder(d1=CAM_BEZEL_D + 2.8, d2=CAM_BEZEL_D, h=1.45);

        // --- FRONT FACE: Printed Sleek Slatted Acoustic Speaker Grille ---
        // Masks the black Honkyob H002 cleanly inside a white enclosure while keeping
        // ~55% open acoustic area so high-frequency deterrents project unmuffled!
        // Prints 100% flat on the build plate (Z_print = 0) with ZERO supports!
        // 1. Subtle recessed 0.65 mm pill frame around the grille
        translate([0, -0.08, SPK_Z0 + SPK_H/2])
            rotate([-90, 0, 0])
            linear_extrude(height=0.75)
            difference() {
                hull() {
                    translate([-(SPK_BEZEL_W/2 - 19.5), 0]) circle(r=20.0);
                    translate([ (SPK_BEZEL_W/2 - 19.5), 0]) circle(r=20.0);
                }
                hull() {
                    translate([-(SPK_BEZEL_W/2 - 19.5), 0]) circle(r=18.6);
                    translate([ (SPK_BEZEL_W/2 - 19.5), 0]) circle(r=18.6);
                }
            }
        // 2. Through-wall vertical acoustic slots (2.4 mm slots on 4.2 mm pitch, clipped cleanly to pill)
        translate([0, -0.5, SPK_Z0 + SPK_H/2])
            rotate([-90, 0, 0])
            linear_extrude(height=WALL_F + 1.5)
            intersection() {
                hull() {
                    translate([-(SPK_BEZEL_W/2 - 18.2), 0]) circle(r=18.0);
                    translate([ (SPK_BEZEL_W/2 - 18.2), 0]) circle(r=18.0);
                }
                union() {
                    for (gx = [-33.6 : 4.2 : 33.6]) {
                        translate([gx, 0]) rrect_2d(2.4, 37.0, r=1.1);
                    }
                }
            }

        // --- SLIDE-IN DOVETAIL CHANNELS FOR ZERO-SCREW BACK COVER (`02_back_cover.stl`) ---
        for (sx = [-1, 1]) {
            translate([sx * (CAV_X/2), CAV_Y_BACK - 0.1, WALL_TB])
                linear_extrude(height=BODY_H)
                polygon([
                    [0,             0],
                    [sx * 2.0,      0],
                    [sx * 2.0,      BACK_T + 0.3],
                    [0,             BACK_T + 0.3]
                ]);
        }
        // Top slot opening in roof rear edge so back cover slides cleanly straight down
        translate([0, CAV_Y_BACK + (BACK_T + 0.3)/2 - 0.1, BODY_H - WALL_TB - 0.5])
            cube([CAV_X + 4.0, BACK_T + 0.4, WALL_TB + 2.0], center=true);

        // --- LEFT WALL: Extra-Generous Open-Back Dual USB-C + OTG Adapter Access Bay ---
        // Wide open from Y = 33.5 .. BODY_D, Z = 5.5 .. 27.5 (22 mm tall!) so chunky
        // USB-C power boots and USB-C-to-USB-A OTG adapters plug/unplug effortlessly!
        translate([-BODY_W/2 - 1.0, 33.5, PCB_Z0 - 3.6])
            cube([WALL_SIDE + 2.5, BODY_D - 33.5 + 1.0, 22.0]);

        // --- RIGHT WALL: Open-Back RJ45 Ethernet + SMA Wi-Fi Antenna Bay ---
        translate([BODY_W/2 - WALL_SIDE - 1.5, 36.5, PCB_Z0 - 4.0])
            cube([WALL_SIDE + 2.5, BODY_D - 36.5 + 1.0, 22.5]);

        // --- TOP ROOF: Wide-Open Chimney Exhaust Vents Directly Over AX630C Heatsink ---
        for (vx = [-28, -20, -12, -4, 4, 12, 20, 28]) {
            translate([vx, 50.5, BODY_H - WALL_TB - 1.0])
                rbox(4.6, 28.0, WALL_TB + 2.5, r=1.8);
        }

        // --- BOTTOM FLOOR: Cool Intake Vents Directly Beneath LLM630 ---
        for (vx = [-24, -14, -4, 6, 16]) {
            translate([vx, 52.0, -0.5])
                rbox(4.8, 22.0, WALL_TB + 1.5, r=1.8);
        }

        // --- LEFT & RIGHT SIDE WALLS: Recessed 15-Degree Click-Detent Tilt Sockets! ---
        // Centered at (Y = PIVOT_Y, Z = PIVOT_Z) — 22 mm above all side ports!
        for (sx = [-1, 1]) {
            translate([sx * (BODY_W/2 - SOCKET_DEPTH), PIVOT_Y, PIVOT_Z])
                rotate([0, sx * 90, 0]) {
                    // Main circular bearing socket
                    cylinder(d=SOCKET_D, h=SOCKET_DEPTH + 1.0);
                    // 24 radial click-detent notches around the perimeter (15 deg steps!)
                    linear_extrude(height=SOCKET_DEPTH + 1.0)
                        detent_notches_2d(SOCKET_D - 0.2, DETENT_TEETH, tooth_d=1.8);
                    // Slight chamfered lead-in rim for smooth snap-in!
                    translate([0, 0, SOCKET_DEPTH - 0.8])
                        cylinder(d1=SOCKET_D, d2=SOCKET_D + 2.0, h=1.0);
                }
        }
    }

    // ========================================================================
    // INTERNAL TOOL-FREE MOUNTING FEATURES (All grow cleanly along +Y, ZERO supports!)
    // ========================================================================

    // 1. Internal socket backing bosses (keeps 2.4 mm solid backing behind side detent sockets!)
    for (sx = [-1, 1]) {
        translate([sx * (CAV_X/2 - 1.4), PIVOT_Y, PIVOT_Z])
            rotate([0, sx * 90, 0])
                cylinder(d=SOCKET_D + 3.0, h=1.6);
    }

    // 2. Honkyob H002 Speaker Cradle (grows straight up along +Y from front wall!)
    // Bottom cradle rails (speaker rests at Z = SPK_Z0 = 10.5 mm)
    for (sx = [-1, 1]) {
        // Lower support ledges + 45 deg corner wedges matching the curved pill ends
        translate([sx * (CAV_X/2 - 0.1), WALL_F - 0.1, WALL_TB - 0.1])
            rotate([-90, 0, 0])
            linear_extrude(height=SPK_D + 0.4)
            polygon([
                [0, 0],
                [-sx * 16.0, 0],
                [-sx * 16.0, -(SPK_Z0 - WALL_TB)],
                [-sx * 8.0,  -(SPK_Z0 - WALL_TB)],
                [0,          -(SPK_Z0 - WALL_TB + 8.0)]
            ]);
        // Upper speaker ceiling rails (embedded cleanly into both left & right side walls!)
        translate([sx * (CAV_X/2 - 2.3), WALL_F - 0.1 + (SPK_D + 0.4)/2, SPK_Z0 + SPK_H + 1.2])
            cube([5.4, SPK_D + 0.4, 2.4], center=true);
    }
    // Center lower speaker support rib (supports flat 35 mm middle of pill bottom)
    translate([-14.0, WALL_F - 0.1, WALL_TB - 0.1])
        cube([28.0, SPK_D, SPK_Z0 - WALL_TB + 0.1]);

    // 3. SC850SL Camera Tool-Free 4-Pin Locating Mount (24.0 x 16.0 mm exact pitch!)
    // Grows straight along +Y from front wall -> ZERO supports, ZERO screws!
    for (sx = [-1, 1], sy = [-1, 1]) {
        difference() {
            union() {
                // Standoff shoulder (stops PCB front at Y = WALL_F + 13.5 mm; d=3.8 clears corner clips!)
                translate([sx * CAM_HOLE_DX/2, WALL_F - 0.1, CAM_Z_CTR + sy * CAM_HOLE_DY/2])
                    rotate([-90, 0, 0])
                        cylinder(d=3.8, h=CAM_HOLDER_Y + 0.1);
                // Ø1.8 mm locating peg slips cleanly through SC850SL's Ø2.0 mm corner hole!
                translate([sx * CAM_HOLE_DX/2, WALL_F + CAM_HOLDER_Y - 0.1, CAM_Z_CTR + sy * CAM_HOLE_DY/2])
                    rotate([-90, 0, 0])
                        cylinder(d1=1.85, d2=1.55, h=2.4);
            }
            // Clip inner X face at |X| <= 10.1 mm so 19.5 mm square lens holder clears cleanly!
            translate([0, WALL_F + CAM_HOLDER_Y/2, CAM_Z_CTR])
                cube([20.2, CAM_HOLDER_Y + 2.0, 30.0], center=true);
        }
    }
    // Internal TOP orientation triangle above camera (match upright white human-figure icon!)
    translate([0, WALL_F - 0.05, CAM_Z_CTR + 13.5])
        rotate([-90, 0, 0])
        linear_extrude(height=1.0)
            polygon([[-2.8, 0], [2.8, 0], [0, -1.8]]);

    // 4. LLM630 Compute Kit Tool-Free Horizontal Mounting Cradle (rear lower bay!)
    // Continuous front & back longitudinal rails along bottom floor (grows cleanly along +Y!)
    // Left rail supports X = -40..-35, Mid-right rail supports X = +11..+17, Far-right SMA rail supports X = +30..+36
    // (Clears underside microSD slot at X=+4..+20, Y=54..67 AND mid-mount RJ45 at X=+19..+41.5, Y=53..69!)
    // Front edge support rail (Y = 37.4 .. 44.0, Z = WALL_TB .. PCB_Z0)
    for (rx = [-38.0, 14.0, 33.0]) {
        translate([rx - 2.6, 37.0, WALL_TB - 0.1])
            cube([5.2, 6.0, PCB_Z0 - WALL_TB + 0.1]);
    }
    // Back edge support rails (X = -38.0 and X = +14.0, safely left of RJ45!)
    for (rx = [-38.0, 14.0]) {
        translate([rx - 2.6, 62.5, WALL_TB - 0.1])
            cube([5.2, 5.5, PCB_Z0 - WALL_TB + 0.1]);
    }
    // 4x Tiny Ø1.75 mm PCB locating nubs at exact K143 mounting holes (front shorter for easy tuck-under!)
    for (hx = [PCB_HOLE_X1, PCB_HOLE_X2]) {
        translate([hx, PCB_Y_CTR - PCB_HOLE_DY, PCB_Z0 - 0.1])
            cylinder(d1=1.8, d2=1.4, h=1.4);
        translate([hx, PCB_Y_CTR + PCB_HOLE_DY, PCB_Z0 - 0.1])
            cylinder(d1=1.8, d2=1.4, h=2.0);
    }
    // Front PCB stop lip at Y = 36.2 mm (prevents LLM630 sliding forward into speaker bay)
    translate([-39.0, 35.4, WALL_TB - 0.1])
        cube([78.0, 1.6, PCB_Z0 + 3.0 - WALL_TB]);
    // 2x Built-in front tuck-under hold-down lips (grow straight along +Y = ZERO supports!)
    // Captures the front edge of the LLM630 PCB (Y=37.4..39.8) so downward USB-C cable weight
    // cannot lever or pop the board off the pegs — even with the back cover open!
    // Left lip (X=-35..-25) clears front-left peg (-38), USB-UART (Y=41.9) & heatsink (Y=41.9).
    // Right lip (X=+4..+11) clears heatsink (X<=-2), front-right peg (+14) & SMA (X>=+29).
    for (lip = [[-35.0, 10.0], [4.0, 7.0]]) {
        // 45-deg support-free gusset from floor (Y=26.3, Z=2.8) up to (Y=37.0, Z=13.5):
        // stays strictly below speaker (Z<=10.5) for Y<=34.0 and behind speaker for Y>=34.0!
        translate([lip[0], 0, 0])
            rotate([90, 0, 90])
            linear_extrude(height=lip[1])
            polygon([
                [26.3, WALL_TB - 0.1],
                [37.0, WALL_TB - 0.1],
                [37.0, PCB_Z0 + PCB_T + 2.8],
                [34.1, SPK_Z0 - 0.1]
            ]);
        // Horizontal tuck-under shelf (2.4 mm over front PCB edge, 0.35 mm above 1.6 mm PCB)
        translate([lip[0], 36.8, PCB_Z0 + PCB_T + 0.35])
            cube([lip[1], 3.0, 2.45]);
    }

    // 5. Twin side click-detent bumps embedded in left/right dovetail walls to latch `02_back_cover.stl`
    for (sx = [-1, 1]) {
        translate([sx * (CAV_X/2 + 1.9), CAV_Y_BACK + BACK_T/2, BODY_H - 12.0])
            rotate([90, 0, 0])
                cylinder(d=1.0, h=BACK_T - 0.4, center=true);
    }
}

// ============================================================================
// PART 2: Press-In Snap-Fit Back Cover (`02_back_cover.stl` — Rev 3)
// Designed to press straight into the existing printed body's rear rabbet
// (86.6 mm wide x 2.7 mm deep) with ZERO body reprint and ZERO screws:
//   - 4x compliant inner side friction flanges + top/side detent notches that
//     click over the body's existing side latch bumps (Z = 76.5 mm)
//   - Bottom floor straddle guide + outer bumper lip (cleanly between stand
//     cleats) so the lower edge seats flush even without a bottom body groove
//   - Photo-verified LLM630 hold-down arms resting over the USB-OTG metal roof
//     + rear-left corner peg (X=-39.6..-34.0) and over the RJ45 metal shield
//     (X=+25.0..+39.0), completely clear of Grove headers, CAM ribbon & buttons
//   - Open RJ45 Ethernet cutout + accurately aligned microSD slot + rear vents
// Prints FLAT on outer back face (Z=0) with ZERO supports!
// ============================================================================
module part_back_cover() {
    // Coordinate mapping into Body Frame (via translate([0, BODY_D, WALL_TB]) rotate([90,0,0])):
    //   X_body = x_c   (-X = USB-C side, +X = RJ45/SMA side)
    //   Y_body = BODY_D - z_c   (z_c = 0 is flush rear face; +z_c points INWARD)
    //   Z_body = WALL_TB + y_c  (y_c = 0 sits right on top of the 2.8 mm bottom floor)
    cov_w = CAV_X + 2.8;            // 85.4 mm (0.6 mm smooth clearance/side inside 86.6 mm rabbet!)
    cov_h = BODY_H - WALL_TB - 0.5; // 85.2 mm (Z_body = 3.0 .. 88.2 mm)
    plate_t = 2.4;                  // Sits flush inside 2.7 mm deep rear rabbet

    difference() {
        union() {
            // 1. Main flat vented rear plate (sits cleanly inside top & side rabbets)
            translate([0, 0.2 + cov_h/2, 0])
                rbox(cov_w, cov_h, plate_t, r=1.4);

            // 2. Top-roof inner alignment & friction tab (slips cleanly under 85.7 mm ceiling,
            //    clear of top chimney vents at Y<=64.5 since z_c<=8.0 -> Y_body>=64.0!)
            for (tx = [-22.0, 22.0]) {
                translate([tx, (BODY_H - WALL_TB - 1.1) - WALL_TB, plate_t - 0.2])
                    rbox(12.0, 1.8, 5.4, r=0.5);
            }

            // 3. Bottom inner floor registration tab (rests on white floor under LLM630,
            //    X=-25..-7 clears both rails, microSD, RJ45, and USB-C!)
            translate([-16.0, 1.3, plate_t - 0.2])
                rbox(18.0, 2.2, 5.4, r=0.6);

            // 4. 4x Compliant inner snap/friction flanges along left & right inner walls
            //    (body cavity walls at X=+/-41.3, solid above Z_body=27.7 -> y_c>=25)
            for (sx = [-1, 1]) {
                for (fy = [42.0, 71.0]) {
                    // Main vertical flange beam (outer face at +/-40.95 -> 0.35 mm slip clearance)
                    translate([sx * (CAV_X/2 - 1.25), fy, plate_t - 0.2])
                        rbox(1.8, 15.0, 6.6, r=0.5);
                    // Subtle rounded friction bead near inner tip for a snug click-in hold
                    translate([sx * (CAV_X/2 - 0.35), fy, plate_t + 4.2])
                        rotate([90, 0, 0])
                            cylinder(d=0.9, h=11.0, center=true, $fn=16);
                }
            }

            // 5. LLM630 USB-Side Anti-Lever Hold-Down Arm (X = -39.6 .. -34.0)
            //    - Upper shelf sits 0.4 mm above silver USB-OTG metal roof (Z_body = 14.4..17.4)
            //      blocking the USB-C end from ever lifting under power cable weight!
            //    - Lower rear step presses right over rear-left gold mounting corner (X=-39.6..-36.4,
            //      Z_body = 11.3..14.6, Y_body = 65.4..70.0), clear of button & USB-C shell!
            translate([-39.6, (14.4 - WALL_TB), plate_t - 0.2])
                cube([5.6, 3.0, 10.6]);
            translate([-39.6, (11.3 - WALL_TB), plate_t - 0.2])
                cube([3.2, 3.3, 4.6]);

            // 6. LLM630 RJ45-Side Hold-Down Pad (X = +25.0 .. +39.0)
            //    Rests cleanly 0.4 mm above the flat metal RJ45 shield (Z_body = 20.1..23.1),
            //    100% clear of the red/blue Grove headers (X=+17..+23.5) and SMA antenna!
            translate([25.0, (20.1 - WALL_TB), plate_t - 0.2])
                cube([14.0, 3.0, 7.6]);
        }

        // Ergonomic top thumb-pull notch (pop cover open in 1 second with a fingertip)
        translate([0, cov_h + 1.6, -0.5])
            cylinder(d=14.0, h=plate_t + 2.0);

        // Side detent dimples matching the existing body's side latch bumps (Z_body = BODY_H - 12.0)
        for (sx = [-1, 1]) {
            translate([sx * (cov_w/2 + 0.1), (BODY_H - 12.0) - WALL_TB, plate_t/2])
                rotate([90, 0, 0])
                    cylinder(d=2.4, h=3.2, center=true, $fn=16);
        }

        // Open RJ45 Ethernet port window (X = +24.0 .. +41.0, Z_body = 6.0 .. 19.8)
        // Guarantees zero interference with the yellow RJ45 jack & allows rear Ethernet plug-in!
        translate([32.5, (12.9 - WALL_TB), -0.5])
            rbox(17.0, 13.8, plate_t + 2.0, r=1.4);

        // Photo-verified microSD card access slot (under white DSI connector: X = -2.5 .. +12.0)
        translate([4.75, (8.3 - WALL_TB), -0.5])
            rbox(14.5, 4.0, plate_t + 2.0, r=1.0);

        // Generous rear chimney ventilation slots (keeps AX630C cool!)
        for (vx = [-28, -20, -12, -4, 4, 12, 20, 28]) {
            translate([vx, 54.0, -0.5])
                rbox(4.6, 46.0, plate_t + 2.0, r=1.8);
        }
        // Lower intake vent slots right above the LLM630 board (clear of hold-down arms & RJ45)
        for (vx = [-24, -14, -4, 6, 16]) {
            translate([vx, 22.0, -0.5])
                rbox(4.6, 10.0, plate_t + 2.0, r=1.6);
        }
    }
}

// ============================================================================
// PART 3: Zero-Screw Click-Detent Tilt Cradle (`03_tilt_stand.stl`)
// Flex the two spring arms slightly to snap `01_catguard_body.stl` in;
// tilt smoothly by hand in crisp 15-degree locking click stops (-40..+25 deg)!
// Prints FLAT on its wide countertop base (Z=0) with ZERO supports!
// ============================================================================
module part_stand() {
    base_w = STAND_GAP + 2 * STAND_ARM_T + 10.0; // 109.0 mm wide anti-tip foot
    base_d = 84.0;                               // 84.0 mm deep anti-tip foot
    arm_x  = STAND_GAP/2 + STAND_ARM_T/2;        // +/-47.4 mm arm center
    arm_w  = 21.0;                               // Sleek arms (clears USB-C & SMA by 14+ mm!)
    base_y_off = 15.0;                           // Balanced countertop footprint under CG

    difference() {
        union() {
            // Wide weighted anti-tip countertop base with sleek chamfered edge
            translate([0, base_y_off, 0])
            hull() {
                rbox(base_w, base_d, 1.8, r=8.0);
                translate([0, 0, STAND_BASE_T - 0.8])
                    rbox(base_w - 4.0, base_d - 4.0, 0.8, r=6.5);
            }

            // Twin sleek vertical spring U-arms (centered on pivot Y=0!)
            for (sx = [-1, 1]) {
                hull() {
                    translate([sx * arm_x, 0, STAND_BASE_T - 0.5])
                        rbox(STAND_ARM_T, arm_w + 5.0, 2.0, r=1.5);
                    translate([sx * arm_x, 0, STAND_PIVOT_Z])
                        rotate([0, 90, 0])
                            cylinder(d=arm_w, h=STAND_ARM_T, center=true);
                }

                // Subtle root gusset on OUTER face of arm for sturdy base attachment
                translate([sx * (arm_x + STAND_ARM_T/2 - 0.1), 0, STAND_BASE_T - 0.5])
                    rotate([90, 0, 0])
                    linear_extrude(height=arm_w + 2.0, center=true)
                    polygon([[0, 0], [sx * 4.2, 0], [0, 8.5]]);

                // Inward-facing male click-detent trunnion peg (45 deg support-free chamfer!)
                translate([sx * (STAND_GAP/2 + 0.1), 0, STAND_PIVOT_Z])
                    rotate([0, -sx * 90, 0]) {
                        hull() {
                            cylinder(d=PEG_D, h=0.4);
                            translate([0, 0, SOCKET_DEPTH - 0.4])
                                cylinder(d=PEG_D - 1.2, h=0.6);
                        }
                        // 4x crisp radial click-detent teeth (engage body's 24-tooth 15 deg ring!)
                        for (a = [0, 90, 180, 270]) {
                            rotate([0, 0, a])
                                translate([PEG_D/2 - 0.4, 0, 0])
                                    cylinder(d1=1.7, d2=1.2, h=SOCKET_DEPTH - 0.2, $fn=16);
                        }
                    }
            }

            // Twin sleek rear cord-wrap cleats on back edge of stand base
            for (cx = [-24, 24]) {
                translate([cx, base_y_off + base_d/2 - 5.5, STAND_BASE_T - 0.2]) {
                    rbox(10.0, 5.5, 11.0, r=1.5);
                    hull() {
                        translate([0, 0, 7.5]) rbox(10.0, 5.5, 1.0, r=1.2);
                        translate([0, 1.2, 10.5]) rbox(14.5, 7.5, 2.5, r=1.2);
                    }
                }
            }
        }

        // Subtle recessed 3M Command Strip / silicone pad pockets on bottom (0.8 mm deep)
        for (px = [-32, 32]) {
            translate([px, base_y_off, -0.1])
                rbox(16.0, 48.0, 0.9, r=3.0);
        }

        // Clean center weight-relief & bottom airflow cutout
        translate([0, base_y_off, -0.5])
            rbox(44.0, 32.0, STAND_BASE_T + 1.5, r=6.0);
    }
}

module part_body_complete() {
    part_body();

    // 4x Compliant zero-screw snap clips aligned directly to the SC850SL's 4 full-width
    // 28.0 mm gold corner mounting ears (Z = CAM_Z_CTR +/- 8.0 mm, X = +/-14.25 mm).
    // (The middle waist of the SC850SL PCB is notched inward to 23.6 mm around two M2
    // hex screws, so clamping all 4 corner ears avoids both the notch and the screws!)
    for (sx = [-1, 1], sy = [-1, 1]) {
        clip_h = CAM_HOLDER_Y + CAM_PCB_T + 4.4;
        translate([sx * (CAM_PCB_W/2 + 0.25), WALL_F - 0.4, CAM_Z_CTR + sy * CAM_HOLE_DY/2]) {
            translate([sx * 0.7, clip_h/2, 0])
                cube([1.4, clip_h, 5.0], center=true);
            translate([0, CAM_HOLDER_Y + CAM_PCB_T + 0.35, -2.5])
                linear_extrude(height=5.0)
                polygon([
                    [sx * 0.2,  0.0],
                    [-sx * 1.4, 1.4],
                    [-sx * 1.4, 2.2],
                    [sx * 0.2,  3.8]
                ]);
        }
    }

    // 2x Smooth rounded retaining ribs behind the Honkyob H002 speaker (anchored in side walls!)
    // Projects 1.3 mm per side (80.0 mm throat vs 79.8 mm speaker) so the pill pops in smoothly
    // with one gentle thumb press and still sits completely rattle-free!
    for (sx = [-1, 1]) {
        translate([sx * (CAV_X/2 + 0.3), SPK_Y_BACK + 1.0, SPK_Z0 + SPK_H/2])
            cylinder(d=3.2, h=SPK_H - 18.0, center=true, $fn=24);
    }
}

// ============================================================================
// Assemblies, Cutaway & Print Plate Layouts (Matte White + Warm Accent Preview!)
// ============================================================================
module render_assembly(explode=0, cutaway=false) {
    // 3. Click-Detent Tilt Stand (Matte White / Warm Stone accent)
    color([0.84, 0.85, 0.87])
        part_stand();

    // 1 & 2. Unibody CatGuard Body + Slide-In Back Cover (Crisp Matte White!)
    translate([0, 0, STAND_PIVOT_Z + explode * 32])
    rotate([-PREVIEW_TILT, 0, 0])
    translate([0, -PIVOT_Y, -PIVOT_Z]) {
        difference() {
            union() {
                color([0.95, 0.95, 0.96])
                    part_body_complete();

                color([0.91, 0.92, 0.94])
                    translate([0, BODY_D, WALL_TB + explode * 36])
                        rotate([90, 0, 0])
                            part_back_cover();
            }
            if (cutaway) {
                translate([0, -25, -10]) cube([80, 130, 140]);
            }
        }

        if (SHOW_HARDWARE_MOCKUP)
            all_hardware_mockup();
    }
}

module render_print_plate() {
    // All 3 ZERO-SCREW, SUPPORT-FREE parts laid flat on a standard 220x220 mm bed!
    color([0.95, 0.95, 0.96])
        translate([-56, -10, 0])
            rotate([90, 0, 0])
                part_body_complete();

    color([0.91, 0.92, 0.94])
        translate([56, -98, 0])
            part_back_cover();

    color([0.84, 0.85, 0.87])
        translate([0, 56, 0])
            part_stand();
}

// ============================================================================
// Entrypoint Dispatch
// ============================================================================
if (PART == "assembly") {
    render_assembly(explode=0, cutaway=false);
} else if (PART == "exploded") {
    render_assembly(explode=1, cutaway=false);
} else if (PART == "cutaway") {
    render_assembly(explode=0, cutaway=true);
} else if (PART == "print_plate") {
    render_print_plate();
} else if (PART == "body") {
    // Export ready-to-print flat on FRONT FACE (Z=0)!
    rotate([90, 0, 0]) part_body_complete();
} else if (PART == "back_cover") {
    part_back_cover();
} else if (PART == "stand") {
    part_stand();
}
