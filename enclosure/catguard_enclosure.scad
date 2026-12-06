// ============================================================================
// CatGuard All-in-One 3D-Printed Enclosure — "Stealth Feline" Edition
// Tailored specifically for:
//   1. M5Stack LLM630 Compute Kit (SKU: K143)
//      - PCB: 80.0 x 30.0 x 1.6 mm (90.3 x 31.6 x 12.0 mm envelope w/ SMA & RJ45)
//      - 4x M2 (2.0 mm) mounting holes: 26.0 x 52.0 mm pitch, 2.0 mm from USB edge
//   2. Honkyob H002 USB Mini Speaker (Model HK-5002)
//      - Pill body: 79.8 x 45.2 x 30.5 mm (3.14 x 1.78 x 1.20 in)
//      - Full front acoustic grille + rear USB-A cable (connects to USB-OTG)
//   3. M5Stack CamModule SC850SL (SKU: A157)
//      - PCB: 28.0 x 23.5 x 1.6 mm, 24.0 x 16.0 mm M2 holes
//      - M16 lens barrel: Ø20.0 mm, 33.9 mm total length (110.8 deg DFoV)
//
// Design Highlights:
//   - 100% support-free FDM printing (0.20 mm layers, PLA or PETG)
//   - Sculpted geometric cat-ear camera head with recessed inner-ear facets &
//     cheek whisker accents (zero vignetting on the 110.8 deg wide lens!)
//   - 45 deg angled front plinth with crisp debossed "CATGUARD" wordmark
//   - Subtle recessed geometric cat-shield emblem & whisker-slat side accents
//   - 360 deg pan swivel + +/-45 deg tilt gimbal with hand-tightened thumbnut
//   - Front acoustic bay for Honkyob H002 (open grille + side cord channel +
//     rear cord-wrap cleats) + unobstructed top chimney vents over AX630C heatsink
// ============================================================================

// Select what to render:
// "assembly", "exploded", "print_plate",
// "base", "lid", "yoke", "cam_pod", "cam_back", "thumb_knob", "standalone_foot"
PART = "assembly";

// Preview pose for "assembly" mode (degrees)
PREVIEW_PAN  = 14;   // -180 .. +180 deg
PREVIEW_TILT = -20;  // -45 (down toward counter) .. +45 (up)
SHOW_HARDWARE_MOCKUP = false; // Set true to inspect LLM630 + H002 + SC850SL fit

// ============================================================================
// Aesthetic Theme Options (easy to customize!)
// ============================================================================
INCLUDE_CAT_EARS    = true;        // Sleek geometric cat ears on camera pod
LOGO_TEXT           = "CATGUARD";  // Front plinth wordmark (try your cat's name!)
LOGO_FONT           = "Liberation Sans:style=Bold";

// ============================================================================
// Global Print & Hardware Tolerances (tweak for your printer / calipers)
// ============================================================================
$fn = 48;
TOL          = 0.35;  // General fit clearance (mm)
WALL         = 2.4;   // Primary wall thickness (6x 0.4 mm nozzle)
CORNER_R     = 4.5;   // Outer fillet radius

// Fastener geometry (uses standard M3x20 bolts + M3 hex nuts throughout!)
M3_CLEAR_D   = 3.4;   // M3 clearance hole
M3_HEAD_D    = 6.4;   // M3 socket head clearance
M3_NUT_AF    = 5.85;  // M3 hex nut across-flats (std 5.5 + 0.35 tol)
M3_NUT_H     = 2.8;   // M3 hex nut pocket thickness
M2_PILOT_D   = 1.75;  // M2 self-tapping / locating bore
M2_CLEAR_D   = 2.4;   // M2 clearance hole

// ============================================================================
// Honkyob H002 USB Mini Speaker Dimensions (tweak if your unit differs slightly)
// Spec: 3.14 x 1.78 x 1.20 in = 79.8 x 45.2 x 30.5 mm
// ============================================================================
SPK_W        = 80.8;  // Speaker cavity width  (79.8 + 1.0 mm tol)
SPK_H        = 46.0;  // Speaker cavity height (45.2 + 0.8 mm tol)
SPK_D        = 31.4;  // Speaker cavity depth  (30.5 + 0.9 mm tol)
SPK_BEZEL_W  = 72.0;  // Clear front acoustic opening width (retains 80 mm pill)
SPK_LIP_BOT  = 4.2;   // Bottom retaining lip height (clears angled nameplate plinth)

// ============================================================================
// M5Stack LLM630 Compute Kit (K143) Official Dimensions (mm)
// Oriented 90 deg CW inside rear bay:
//   X: -40 (USB-C left) .. +40 (RJ45/SMA right)
//   Y: Y_PCB - 15 (front) .. Y_PCB + 15 (back: CAM FPC, RJ45 overhang, microSD)
// ============================================================================
PCB_L        = 80.0;
PCB_W        = 30.0;
PCB_T        = 1.6;
PCB_HOLE_X1  = -38.0; // 2.0 mm from USB-C edge (-40)
PCB_HOLE_X2  =  14.0; // 52.0 mm from X1
PCB_HOLE_DY  =  13.0; // +/-13.0 mm (26.0 mm pitch)

STANDOFF_H   = 6.0;   // Clears mid-mount RJ45 (-3.5) & microSD (-2.5)
BASE_FLOOR   = 2.8;   // Rigid countertop base floor
PCB_Z0       = BASE_FLOOR + STANDOFF_H; // Bottom surface of LLM630 PCB (8.8 mm)

// Dual-Bay Unified Chassis Layout along Y:
PART_WALL       = 2.4;
CAV_X           = max(PCB_L + 2.4, SPK_W + 1.6); // 82.4 mm (-41.2 .. +41.2)
PCB_CAV_D       = 36.0;

Y_SPK_BACK      = -4.0;
Y_SPK_FRONT     = Y_SPK_BACK - SPK_D;             // -35.4 mm
Y_FRONT_OUT     = Y_SPK_FRONT - WALL;             // -37.8 mm
Y_PCB_CAV_FRONT = Y_SPK_BACK + PART_WALL;         // -1.6 mm
Y_PCB_CAV_BACK  = Y_PCB_CAV_FRONT + PCB_CAV_D;    // +34.4 mm
Y_BACK_OUT      = Y_PCB_CAV_BACK + WALL;          // +36.8 mm
Y_PCB_CTR       = Y_PCB_CAV_FRONT + 17.2;         // +15.6 mm

OUTER_X         = CAV_X + 2 * WALL;               // 87.2 mm
OUTER_Y         = Y_BACK_OUT - Y_FRONT_OUT;       // 74.6 mm
OUTER_Y_CTR     = (Y_FRONT_OUT + Y_BACK_OUT) / 2; // -0.5 mm

// Vertical stackup (Z=0 is countertop):
BASE_WALL_H     = 34.0;
LID_INT_H       = 18.0; // Z = 34.0 .. 52.0
LID_TOP_T       = 3.0;  // Z = 52.0 .. 55.0
LID_TOTAL_H     = LID_INT_H + LID_TOP_T;          // 21.0 mm

// Wide anti-tip countertop foot skirt (extra 2.5 mm forward for angled CATGUARD plinth)
FOOT_EXT_X      = 7.0;  // Total width ~101.2 mm
FOOT_EXT_YF     = 9.5;  // Front plinth depth
FOOT_EXT_YB     = 7.5;  // Rear foot depth
FOOT_H          = 4.2;

// 4x Blended architectural M3x20 corner pilasters on front & back flanks
SCREW_EAR_X     = 38.0;
SCREW_EAR_YF    = Y_FRONT_OUT - 3.2;  // -41.0 mm
SCREW_EAR_YB    = Y_BACK_OUT  + 3.2;  // +40.0 mm
NUT_SLOT_Z      = 24.5;

// ============================================================================
// Swivel Turret & Tilt Hinge Geometry (mounted forward at Y_TURRET!)
// ============================================================================
Y_TURRET      = (Y_SPK_FRONT + Y_SPK_BACK) / 2 + 2.0; // -17.7 mm
SWIVEL_SEAT_D = 26.6;
SWIVEL_SEAT_H = 1.6;
SWIVEL_BOSS_D = 25.8;
SWIVEL_DISK_D = 30.0;

YOKE_GAP      = 7.5;
YOKE_PRONG_T  = 4.5;
YOKE_OUTER_W  = YOKE_GAP + 2 * YOKE_PRONG_T; // 16.5 mm
YOKE_PRONG_D  = 12.0;
YOKE_PIVOT_Z  = 19.0;

TONGUE_W      = 7.0;

// ============================================================================
// M5Stack CamModule SC850SL (A157) Official Dimensions (mm)
// Local pod coordinates (print orientation = bezel face at Z=0):
//   X: width  (28.0 mm PCB)
//   Y: height (23.5 mm PCB, +Y = UP matching upright human-figure icon!)
//   Z: depth  (0 = front bezel face, +Z = toward PCB & rear backplate)
// ============================================================================
CAM_PCB_W     = 28.0;
CAM_PCB_H     = 23.5;
CAM_PCB_T     = 1.6;
CAM_HOLE_DX   = 24.0;
CAM_HOLE_DY   = 16.0;
CAM_LENS_D    = 20.0;
CAM_HOLDER_Z  = 13.5;
CAM_TOTAL_L   = 33.9;

POD_WALL      = 2.4;
POD_FRONT_T   = 2.4;
POD_INT_W     = CAM_PCB_W + 2 * TOL;      // 28.7 mm
POD_INT_H     = CAM_PCB_H + 2 * TOL;      // 24.2 mm
POD_OUT_W     = POD_INT_W + 2 * POD_WALL; // 33.5 mm
POD_OUT_H     = POD_INT_H + 2 * POD_WALL; // 29.0 mm
POD_DEPTH     = 21.5;
POD_BEZEL_D   = CAM_LENS_D + 1.2;         // 21.2 mm (zero 110.8 deg DFoV vignetting!)
POD_CORNER_R  = 4.2;
POD_TONGUE_DROP = 7.5;

// ============================================================================
// Utility & Emblem Helpers
// ============================================================================
module rbox(sx, sy, sz, r=3, center_xy=true) {
    r2 = min(r, min(sx, sy)/2 - 0.05);
    translate(center_xy ? [0, 0, 0] : [sx/2, sy/2, 0])
    linear_extrude(height=sz)
        offset(r=r2) offset(r=-r2)
            square([sx, sy], center=true);
}

module hex_nut_pocket(af=M3_NUT_AF, h=M3_NUT_H) {
    r_circ = af / sqrt(3);
    cylinder(r=r_circ, h=h, $fn=6);
}

module keyhole_slot(h=4.0) {
    cylinder(d=7.5, h=h);
    translate([0, 6.0, 0])
        hull() {
            cylinder(d=4.0, h=h);
            translate([0, -6.0, 0]) cylinder(d=4.0, h=h);
        }
}

module teardrop_x(d, len) {
    rotate([0, 90, 0])
    linear_extrude(height=len, center=true)
    union() {
        circle(d=d);
        polygon([
            [-d/2 * 0.707,  d/2 * 0.707],
            [ d/2 * 0.707,  d/2 * 0.707],
            [ 0,            d/2 * 1.414]
        ]);
    }
}

// Minimalist geometric cat-head silhouette (for crisp recessed top-deck emblem)
module cat_emblem_2d(scale_f=1.0) {
    scale([scale_f, scale_f])
    difference() {
        union() {
            // Sleek geometric head hexagon/rounded shield
            offset(r=1.0) offset(r=-1.0)
                polygon([
                    [-5.2,  1.2],
                    [-4.6, -3.0],
                    [ 0.0, -4.8],
                    [ 4.6, -3.0],
                    [ 5.2,  1.2],
                    [ 2.6,  2.6],
                    [-2.6,  2.6]
                ]);
            // Left & right angular cat ears
            for (sx = [-1, 1]) {
                offset(r=0.4) offset(r=-0.4)
                    polygon([
                        [sx * 5.0, 0.8],
                        [sx * 4.4, 5.6],
                        [sx * 1.3, 2.2]
                    ]);
            }
        }
        // Subtle stylized slit eyes (slanted alert feline look!)
        for (sx = [-1, 1]) {
            translate([sx * 2.0, -0.3])
                rotate([0, 0, sx * 16])
                    scale([1.4, 0.65]) circle(r=0.9, $fn=24);
        }
    }
}

// Sleek sculpted geometric cat ear (2D profile in X-Y for 04_cam_pod.stl)
module cat_ear_outer_2d(sx=1) {
    offset(r=1.2) offset(r=-1.2)
        polygon([
            [sx * (POD_OUT_W/2 - 0.6), POD_OUT_H/2 - 5.5],
            [sx * (POD_OUT_W/2 - 2.6), POD_OUT_H/2 + 8.6],
            [sx * (POD_OUT_W/2 - 11.2), POD_OUT_H/2 - 0.6]
        ]);
}

module cat_ear_inner_2d(sx=1) {
    offset(r=0.6) offset(r=-0.6)
        polygon([
            [sx * (POD_OUT_W/2 - 2.6), POD_OUT_H/2 - 0.6],
            [sx * (POD_OUT_W/2 - 3.6), POD_OUT_H/2 + 5.2],
            [sx * (POD_OUT_W/2 - 8.2), POD_OUT_H/2 - 0.4]
        ]);
}

// ============================================================================
// Hardware Mockups (visual fit inspection when SHOW_HARDWARE_MOCKUP=true)
// ============================================================================
module honkyob_h002_mockup() {
    r_end = 45.2 / 2;
    dx = 79.8 / 2 - r_end;
    translate([0, (Y_SPK_FRONT + Y_SPK_BACK) / 2, BASE_FLOOR + r_end]) {
        color([0.10, 0.11, 0.13])
            rotate([90, 0, 0])
            hull() {
                translate([-dx, 0, 0]) cylinder(r=r_end, h=30.5, center=true);
                translate([ dx, 0, 0]) cylinder(r=r_end, h=30.5, center=true);
            }
        color([0.20, 0.22, 0.25])
            translate([0, -15.35, 0])
            rotate([90, 0, 0])
            hull() {
                translate([-dx, 0, 0]) cylinder(r=r_end - 2.5, h=0.6, center=true);
                translate([ dx, 0, 0]) cylinder(r=r_end - 2.5, h=0.6, center=true);
            }
    }
}

module llm630_mockup() {
    translate([0, Y_PCB_CTR, PCB_Z0]) {
        color([0.12, 0.16, 0.14])
            translate([-PCB_L/2, -PCB_W/2, 0]) cube([PCB_L, PCB_W, PCB_T]);
        color([0.75, 0.75, 0.78]) {
            translate([-41.5, -10.5, PCB_T]) cube([7.5, 9.0, 3.2]);
            translate([-41.5,   1.5, PCB_T]) cube([7.5, 9.0, 3.2]);
        }
        color([0.78, 0.78, 0.80])
            translate([19.0, 0.5, -3.2]) cube([22.5, 16.1, 13.5]);
        color([0.85, 0.68, 0.20]) {
            translate([29.0, -14.0, PCB_T]) cube([11.0, 7.0, 7.0]);
            translate([40.0, -10.5, PCB_T + 3.5]) rotate([0, 90, 0]) cylinder(d=6.5, h=10.3);
        }
        color([0.14, 0.14, 0.16])
            translate([-26.0, -10.5, PCB_T + 2.5]) cube([24.0, 21.0, 11.5]);
        color([0.92, 0.90, 0.85])
            translate([-30.5, 11.0, PCB_T]) cube([22.0, 4.0, 2.5]);
        color([0.70, 0.70, 0.72])
            translate([4.0, 2.0, -2.2]) cube([15.0, 13.0, 2.2]);
    }
}

module sc850sl_mockup() {
    color([0.15, 0.20, 0.15])
        translate([-CAM_PCB_W/2, -CAM_PCB_H/2, CAM_HOLDER_Z])
            cube([CAM_PCB_W, CAM_PCB_H, CAM_PCB_T]);
    color([0.15, 0.15, 0.16]) {
        translate([-19.5/2, -20.0/2, 6.0]) cube([19.5, 20.0, CAM_HOLDER_Z - 6.0]);
        cylinder(d=18.0, h=CAM_HOLDER_Z);
        translate([0, 0, -8.0]) cylinder(d=16.5, h=8.0);
        translate([0, 0, -(CAM_TOTAL_L - 15.1)]) cylinder(d=CAM_LENS_D, h=11.0);
    }
    color([0.92, 0.90, 0.85])
        translate([-9.5, 4.5, CAM_HOLDER_Z + CAM_PCB_T]) cube([19.0, 3.8, 2.2]);
}

// ============================================================================
// PART 1: Dual-Bay Countertop Base with Angled CATGUARD Plinth (`01_base.stl`)
// Prints FLAT on Z=0 with ZERO supports!
// ============================================================================
module part_base() {
    foot_y_len = OUTER_Y + FOOT_EXT_YF + FOOT_EXT_YB;
    foot_y_ctr = ((Y_FRONT_OUT - FOOT_EXT_YF) + (Y_BACK_OUT + FOOT_EXT_YB)) / 2;

    difference() {
        union() {
            // Wide anti-tip chamfered countertop foot
            hull() {
                translate([0, foot_y_ctr, 0])
                    rbox(OUTER_X + 2*FOOT_EXT_X, foot_y_len, 1.8, r=7.5);
                translate([0, foot_y_ctr, FOOT_H - 0.8])
                    rbox(OUTER_X + 2*FOOT_EXT_X - 4.0, foot_y_len - 4.0, 0.8, r=6.0);
            }

            // Sleek 45 deg angled front CATGUARD nameplate plinth (between front pilasters!)
            translate([0, Y_FRONT_OUT, 0])
                rotate([0, 90, 0])
                linear_extrude(height=66.0, center=true)
                polygon([
                    [0,     0],
                    [0,    -8.8],
                    [-1.6, -8.8],
                    [-9.0, -1.4],
                    [-9.0,  0.5]
                ]);

            // Main dual-bay enclosure lower body
            translate([0, OUTER_Y_CTR, 0])
                rbox(OUTER_X, OUTER_Y, BASE_WALL_H, r=CORNER_R);

            // 4x Architectural corner screw pilasters (blended smoothly into front/back walls)
            for (sx = [-1, 1]) {
                // Front pilasters
                hull() {
                    translate([sx * SCREW_EAR_X, SCREW_EAR_YF, 0])
                        cylinder(d=9.4, h=BASE_WALL_H);
                    translate([sx * (SCREW_EAR_X - 2.0), Y_FRONT_OUT + 2.5, 0])
                        cylinder(d=9.4, h=BASE_WALL_H);
                }
                // Back pilasters
                hull() {
                    translate([sx * SCREW_EAR_X, SCREW_EAR_YB, 0])
                        cylinder(d=9.4, h=BASE_WALL_H);
                    translate([sx * (SCREW_EAR_X - 2.0), Y_BACK_OUT - 2.5, 0])
                        cylinder(d=9.4, h=BASE_WALL_H);
                }
            }

            // Twin rear cable-wrap cleats (45 deg beveled top flange = zero supports!)
            for (cx = [-18, 18]) {
                translate([cx, Y_BACK_OUT + 2.2, FOOT_H]) {
                    rbox(9.0, 5.2, 16.0, r=1.5);
                    translate([0, 2.2, 0]) rbox(12.5, 2.8, 3.2, r=1.0);
                    hull() {
                        translate([0, 0.8, 10.2]) rbox(9.0, 2.8, 1.0, r=1.0);
                        translate([0, 2.2, 12.5]) rbox(12.5, 2.8, 3.5, r=1.0);
                    }
                }
            }
        }

        // --- ENGRAVED "CATGUARD" WORDMARK ON 45 DEG FRONT PLINTH ---
        // Centered dead-even on the 45 deg bevel face (Y = Y_FRONT_OUT - 5.1, Z = 5.3)
        translate([0, Y_FRONT_OUT - 5.1, 5.3])
            rotate([45, 0, 0])
            translate([0, 0, -0.95])
            linear_extrude(height=2.4) {
                text(LOGO_TEXT, size=5.2, font=LOGO_FONT, halign="center", valign="center", spacing=1.14);
                // Flanking minimalist architectural accent bars
                for (sx = [-1, 1]) {
                    translate([sx * 26.8, 0]) square([5.2, 0.95], center=true);
                }
            }

        // --- SUBTLE "WHISKER" SIDE ACCENT GROOVES (left & right front speaker cheeks) ---
        // 3 sleek 0.7 mm deep acoustic-style horizontal grooves on each front cheek
        for (sx = [-1, 1]) {
            for (iz = [13.5, 19.0, 24.5]) {
                translate([sx * (OUTER_X/2), Y_SPK_FRONT + 14.5, iz])
                    rotate([0, 0, 0])
                    cube([1.6, 18.0, 1.4], center=true);
            }
        }

        // --- FRONT CAVITY: Honkyob H002 Speaker Bay ---
        translate([0, (Y_SPK_FRONT + Y_SPK_BACK) / 2, BASE_FLOOR])
            rbox(SPK_W, SPK_D, BASE_WALL_H + 5.0, r=2.0);

        // --- FRONT ACOUSTIC GRILLE WINDOW (100% open + sleek beveled frame!) ---
        translate([0, Y_FRONT_OUT - 1.5, 0])
            rotate([-90, 0, 0])
            linear_extrude(height=WALL + 4.0)
            polygon([
                [-SPK_BEZEL_W/2 + 8.0, -(BASE_FLOOR + SPK_LIP_BOT)],
                [ SPK_BEZEL_W/2 - 8.0, -(BASE_FLOOR + SPK_LIP_BOT)],
                [ SPK_BEZEL_W/2,       -(BASE_FLOOR + SPK_LIP_BOT + 8.0)],
                [ SPK_BEZEL_W/2,       -(BASE_WALL_H + 5.0)],
                [-SPK_BEZEL_W/2,       -(BASE_WALL_H + 5.0)],
                [-SPK_BEZEL_W/2,       -(BASE_FLOOR + SPK_LIP_BOT + 8.0)]
            ]);

        // --- SPEAKER USB CORD CHANNEL (open-top side slot so USB-A plug needs no threading!) ---
        translate([-8.0, Y_SPK_BACK - 1.5, BASE_FLOOR + 12.0])
            cube([16.0, PART_WALL + 3.0, BASE_WALL_H]);
        translate([-OUTER_X/2 - 2.0, Y_SPK_BACK - 6.5, BASE_FLOOR + 12.0])
            cube([6.5, 6.5, BASE_WALL_H]);

        // --- REAR CAVITY: M5Stack LLM630 Compute Bay ---
        translate([0, (Y_PCB_CAV_FRONT + Y_PCB_CAV_BACK) / 2, BASE_FLOOR])
            rbox(CAV_X, PCB_CAV_D, BASE_WALL_H + 5.0, r=2.0);

        // --- LEFT WALL: Dual USB-C Bay (USB-UART power + USB-OTG speaker!) ---
        translate([-OUTER_X/2 - 2.0, Y_PCB_CTR - 13.5, PCB_Z0 - 2.5])
            cube([6.5, 27.0, 17.5]);

        // --- RIGHT WALL: Open RJ45 Ethernet + SMA Wi-Fi Antenna Bay ---
        translate([OUTER_X/2 - 4.0, Y_PCB_CTR - 15.2, PCB_Z0 - 4.0])
            cube([6.5, 32.8, 22.0]);

        // --- BACK WALL: microSD slot + Lower Cooling Intake Vents ---
        translate([3.0, Y_BACK_OUT - 4.5, PCB_Z0 - 3.6])
            cube([18.5, 8.0, 4.4]);

        for (vx = [-30, -9, 0, 9, 30]) {
            if (vx < 2 || vx > 22) {
                translate([vx - 2.4, Y_BACK_OUT - 4.5, FOOT_H + 2.5])
                    cube([4.8, 8.0, 12.0]);
            }
        }
        for (vx = [-28, -9, 0, 9, 28]) {
            translate([vx - 2.4, Y_BACK_OUT - 4.5, 21.0])
                cube([4.8, 8.0, 9.5]);
        }

        // Bottom convection vents directly beneath LLM630 AX630C
        for (bx = [-24, -14, -4, 6, 16]) {
            translate([bx - 2.4, Y_PCB_CTR - 8.5, -0.5])
                cube([4.8, 17.0, BASE_FLOOR + 1.0]);
        }

        // Bottom 3M Command Strip / rubber pad recesses (0.8 mm deep)
        for (px = [-32, 32]) {
            translate([px, Y_SPK_FRONT + 16.0, -0.1])
                rbox(14.0, 26.0, 0.9, r=2.5);
        }

        // --- 4x M3x20 Screw Holes + Side-Entry Captive M3 Nut Slots ---
        for (sx = [-1, 1]) {
            translate([sx * SCREW_EAR_X, SCREW_EAR_YF, NUT_SLOT_Z - 3.5])
                cylinder(d=M3_CLEAR_D, h=BASE_WALL_H);
            translate([sx * SCREW_EAR_X, SCREW_EAR_YF, NUT_SLOT_Z]) {
                rotate([0, 0, 30]) hex_nut_pocket(M3_NUT_AF, M3_NUT_H + 0.4);
                translate([sx * 3.5, 0, (M3_NUT_H + 0.4)/2])
                    cube([7.5, M3_NUT_AF, M3_NUT_H + 0.4], center=true);
            }
            translate([sx * SCREW_EAR_X, SCREW_EAR_YB, NUT_SLOT_Z - 3.5])
                cylinder(d=M3_CLEAR_D, h=BASE_WALL_H);
            translate([sx * SCREW_EAR_X, SCREW_EAR_YB, NUT_SLOT_Z]) {
                rotate([0, 0, 30]) hex_nut_pocket(M3_NUT_AF, M3_NUT_H + 0.4);
                translate([sx * 3.5, 0, (M3_NUT_H + 0.4)/2])
                    cube([7.5, M3_NUT_AF, M3_NUT_H + 0.4], center=true);
            }
        }
    }

    // --- 45 deg Corner Cradle Wedges for Rounded Bottom Ends of Honkyob H002 ---
    for (sx = [-1, 1]) {
        translate([sx * (SPK_W/2 - 0.1), (Y_SPK_FRONT + Y_SPK_BACK)/2, BASE_FLOOR - 0.1])
            rotate([90, 0, 0])
            linear_extrude(height=SPK_D - 4.0, center=true)
            polygon([[0, 0], [-sx * 8.0, 0], [0, 8.0]]);
    }

    // --- Internal LLM630 PCB Standoffs (4x M2 at exact K143 hole coordinates!) ---
    for (hx = [PCB_HOLE_X1, PCB_HOLE_X2], hy = [-PCB_HOLE_DY, PCB_HOLE_DY]) {
        translate([hx, Y_PCB_CTR + hy, BASE_FLOOR - 0.1]) {
            difference() {
                union() {
                    cylinder(d1=6.6, d2=4.8, h=2.5);
                    cylinder(d=4.6, h=STANDOFF_H + 0.1);
                }
                translate([0, 0, 1.5]) cylinder(d=M2_PILOT_D, h=STANDOFF_H + 1.0);
            }
        }
    }

    // Rear support saddle under the cantilevered SMA end (clears RJ45 bottom!)
    translate([33.0, Y_PCB_CTR - 10.5, BASE_FLOOR - 0.1]) {
        cylinder(d1=6.5, d2=4.5, h=STANDOFF_H + 0.1);
    }
}

// ============================================================================
// PART 2: Ventilated Lid + Top-Deck Cat Emblem + 360 deg Swivel Seat (`02_lid.stl`)
// Prints UPSIDE-DOWN (top roof flat on Z=0) with ZERO supports!
// ============================================================================
module part_lid() {
    difference() {
        union() {
            // Main lid shell with sleek top outer chamfered bevel
            hull() {
                translate([0, OUTER_Y_CTR, 0])
                    rbox(OUTER_X, OUTER_Y, LID_TOTAL_H - 1.4, r=CORNER_R);
                translate([0, OUTER_Y_CTR, LID_TOTAL_H - 0.5])
                    rbox(OUTER_X - 2.4, OUTER_Y - 2.4, 0.5, r=CORNER_R - 0.8);
            }

            // 4x Matching architectural corner pilasters
            for (sx = [-1, 1]) {
                hull() {
                    translate([sx * SCREW_EAR_X, SCREW_EAR_YF, 0])
                        cylinder(d=9.4, h=LID_TOTAL_H);
                    translate([sx * (SCREW_EAR_X - 2.0), Y_FRONT_OUT + 2.5, 0])
                        cylinder(d=9.4, h=LID_TOTAL_H);
                }
                hull() {
                    translate([sx * SCREW_EAR_X, SCREW_EAR_YB, 0])
                        cylinder(d=9.4, h=LID_TOTAL_H);
                    translate([sx * (SCREW_EAR_X - 2.0), Y_BACK_OUT - 2.5, 0])
                        cylinder(d=9.4, h=LID_TOTAL_H);
                }
            }
        }

        // Hollow front speaker upper cavity
        translate([0, (Y_SPK_FRONT + Y_SPK_BACK) / 2, -0.5])
            rbox(SPK_W, SPK_D, LID_INT_H + 0.5, r=2.0);

        // Hollow rear LLM630 chimney cavity
        translate([0, (Y_PCB_CAV_FRONT + Y_PCB_CAV_BACK) / 2, -0.5])
            rbox(CAV_X, PCB_CAV_D, LID_INT_H + 0.5, r=2.0);

        // --- FRONT ACOUSTIC GRILLE UPPER WINDOW (45 deg top chamfers = zero supports!) ---
        translate([0, Y_FRONT_OUT - 1.5, 0])
            rotate([-90, 0, 0])
            linear_extrude(height=WALL + 4.0)
            polygon([
                [-SPK_BEZEL_W/2,        2.0],
                [ SPK_BEZEL_W/2,        2.0],
                [ SPK_BEZEL_W/2,       -6.0],
                [ SPK_BEZEL_W/2 - 8.0, -13.2],
                [-SPK_BEZEL_W/2 + 8.0, -13.2],
                [-SPK_BEZEL_W/2,       -6.0]
            ]);

        // --- FORWARD 360 deg SWIVEL TURRET SEAT (over front speaker bay!) ---
        translate([0, Y_TURRET, LID_TOTAL_H - SWIVEL_SEAT_H])
            cylinder(d=SWIVEL_SEAT_D, h=SWIVEL_SEAT_H + 0.5);
        translate([0, Y_TURRET, -1.0])
            cylinder(d=M3_CLEAR_D, h=LID_TOTAL_H + 2.0);

        // --- SUBTLE TOP-DECK ARCHITECTURAL FELINE ACCENTS (prints crisp on Z=0 build plate!) ---
        // Left shoulder: crisp recessed minimalist geometric cat-head emblem (0.6 mm deep!)
        translate([-27.5, Y_TURRET, LID_TOTAL_H - 0.65])
            linear_extrude(height=1.0)
                cat_emblem_2d(scale_f=1.35);

        // Right shoulder: 3 sleek geometric whisker-bar accent grooves (mirrors visual balance!)
        for (iy = [-4.2, 0.0, 4.2]) {
            translate([27.5, Y_TURRET + iy, LID_TOTAL_H - 0.65])
                rbox(12.0 - abs(iy)*0.5, 1.5, 1.0, r=0.6);
        }

        // --- 100% UNOBSTRUCTED OPEN-TOP CHIMNEY VENTS OVER LLM630 HEATSINK ---
        for (vx = [-28, -20, -12, -4, 4, 12, 20, 28]) {
            translate([vx, Y_PCB_CTR + 0.5, LID_INT_H - 1.0])
                rbox(4.4, 28.0, LID_TOP_T + 2.0, r=1.6);
        }

        // --- REAR UPPER EXHAUST LOUVERS ---
        for (vx = [0, 9, 18, 27]) {
            translate([vx - 2.6, Y_BACK_OUT - 4.5, 4.0])
                cube([5.2, 8.0, LID_INT_H - 6.5]);
        }

        // --- OPEN-BOTTOM CAM 30-PIN FPC RIBBON ARCH ---
        hull() {
            translate([-30.5, Y_BACK_OUT - 4.5, -0.5])
                cube([23.0, 9.0, 8.0]);
            translate([-28.5, Y_BACK_OUT - 4.5, 9.5])
                cube([19.0, 9.0, 1.5]);
        }

        // --- BUTTON ACCESS HOLES (PWR/BOOT & USER-K) ---
        for (by = [-13.0, 13.0]) {
            translate([-34.5, Y_PCB_CTR + by, LID_INT_H - 1.0])
                cylinder(d=5.2, h=LID_TOP_T + 2.0);
        }

        // --- 4x M3x20 Lid Screw Holes ---
        for (sx = [-1, 1]) {
            for (sy_pos = [SCREW_EAR_YF, SCREW_EAR_YB]) {
                translate([sx * SCREW_EAR_X, sy_pos, -0.5]) {
                    cylinder(d=M3_CLEAR_D, h=LID_TOTAL_H + 1.0);
                    translate([0, 0, 5.5])
                        cylinder(d=M3_HEAD_D, h=LID_TOTAL_H);
                }
            }
        }
    }

    // Swivel pivot reinforcement boss on underside of lid roof (with captive M3 nut pocket!)
    difference() {
        translate([0, Y_TURRET, LID_INT_H - 3.0])
            cylinder(d=14.0, h=3.2);
        translate([0, Y_TURRET, LID_INT_H - 3.5])
            cylinder(d=M3_CLEAR_D, h=5.0);
        translate([0, Y_TURRET, LID_INT_H - 3.1])
            hex_nut_pocket(M3_NUT_AF, 2.6);
    }

    // Gentle speaker hold-down pads on left & right of speaker top
    for (sx = [-1, 1]) {
        translate([sx * 20.0, Y_TURRET, LID_INT_H - 3.0])
            rbox(6.0, 12.0, 3.1, r=1.5);
    }
}

// ============================================================================
// PART 3: 360 deg Swivel + Twin-Prong Tilt Yoke (`03_swivel_yoke.stl`)
// Prints FLAT on bottom disk with ZERO supports!
// ============================================================================
module part_yoke() {
    disk_h  = 4.2;
    prong_x = (YOKE_GAP + YOKE_PRONG_T) / 2;

    difference() {
        union() {
            cylinder(d=SWIVEL_BOSS_D, h=SWIVEL_SEAT_H);
            translate([0, 0, SWIVEL_SEAT_H])
                cylinder(d1=SWIVEL_DISK_D, d2=SWIVEL_DISK_D - 1.4, h=disk_h);

            for (sx = [-1, 1]) {
                translate([sx * prong_x, 0, SWIVEL_SEAT_H + disk_h - 0.5]) {
                    hull() {
                        rbox(YOKE_PRONG_T, YOKE_PRONG_D + 2.4, 2.0, r=1.0);
                        translate([0, 0, YOKE_PIVOT_Z - (SWIVEL_SEAT_H + disk_h - 0.5)])
                            rotate([0, 90, 0])
                                cylinder(d=YOKE_PRONG_D, h=YOKE_PRONG_T, center=true);
                    }
                }
            }
        }

        translate([0, 0, -0.5])
            cylinder(d=M3_CLEAR_D, h=SWIVEL_SEAT_H + disk_h + 1.0);
        translate([0, 0, SWIVEL_SEAT_H + 1.4])
            cylinder(d=M3_HEAD_D, h=disk_h + 2.0);

        translate([0, 0, YOKE_PIVOT_Z])
            teardrop_x(M3_CLEAR_D, YOKE_OUTER_W + 4.0);

        translate([YOKE_OUTER_W/2 - M3_NUT_H, 0, YOKE_PIVOT_Z])
            rotate([0, 90, 0])
                rotate([0, 0, 30])
                    hex_nut_pocket(M3_NUT_AF, M3_NUT_H + 1.0);
    }
}

// ============================================================================
// PART 4: "Stealth Robo-Cat" SC850SL Camera Pod (`04_cam_pod.stl`)
// Sculpted low-profile geometric cat ears + recessed inner ear facets +
// subtle cheek whisker grooves. Prints FLAT on front bezel (Z=0), ZERO supports!
// ============================================================================
module part_cam_pod() {
    tongue_z = 8.4;

    difference() {
        union() {
            // Main rounded camera housing
            rbox(POD_OUT_W, POD_OUT_H, POD_DEPTH, r=POD_CORNER_R);

            // Sleek sculpted geometric cat ears (grow cleanly up from Z=0, tapered back!)
            if (INCLUDE_CAT_EARS) {
                for (sx = [-1, 1]) {
                    hull() {
                        // Crisp front ear silhouette (Z = 0 .. 9.5 mm)
                        linear_extrude(height=9.5)
                            cat_ear_outer_2d(sx);
                        // Smooth swept-back aerodynamic root at Z = 15.0 mm
                        translate([0, 0, 14.5])
                            linear_extrude(height=1.0)
                            intersection() {
                                cat_ear_outer_2d(sx);
                                translate([sx * 10, POD_OUT_H/2 - 1.5])
                                    square([24, 5.0], center=true);
                            }
                    }
                }
            }

            // Integral lower tilt hinge tongue (flush with Z=0 build plate!)
            hull() {
                translate([0, -POD_OUT_H/2 + 2.0, tongue_z/2])
                    cube([TONGUE_W, 4.0, tongue_z], center=true);
                translate([0, -(POD_OUT_H/2 + POD_TONGUE_DROP), tongue_z/2])
                    rotate([0, 90, 0])
                        cylinder(r=tongue_z/2, h=TONGUE_W, center=true);
            }

            // 45 deg reinforcing gussets on tongue root
            for (sx = [-1, 1]) {
                translate([sx * (TONGUE_W/2 - 0.1), -POD_OUT_H/2, 0])
                linear_extrude(height=tongue_z)
                    polygon([[0, 0], [sx * 2.5, 0], [0, -2.5]]);
            }
        }

        // Recessed inner-ear triangular facets on front face (1.4 mm deep, crisp shadow catch!)
        if (INCLUDE_CAT_EARS) {
            for (sx = [-1, 1]) {
                translate([0, 0, -0.1])
                    linear_extrude(height=1.5)
                        cat_ear_inner_2d(sx);
            }
        }

        // Subtle side "whisker" accent grooves on left & right cheeks of camera head
        for (sx = [-1, 1]) {
            for (iy = [-4.0, 0.0, 4.0]) {
                translate([sx * POD_OUT_W/2, iy, 6.2])
                    cube([1.6, 1.3, 6.5], center=true);
            }
        }

        // Hollow internal cavity for SC850SL PCB + lens holder
        translate([0, 0, POD_FRONT_T])
            rbox(POD_INT_W, POD_INT_H, POD_DEPTH, r=1.8);

        // Rear rabbet step for `05_cam_back.stl`
        translate([0, 0, POD_DEPTH - 2.4])
            rbox(POD_INT_W + 1.6, POD_INT_H + 1.6, 3.0, r=2.2);

        // Front Ø21.2 mm lens aperture + 45 deg chamfer (zero 110.8 deg DFoV vignetting!)
        translate([0, 0, -0.5])
            cylinder(d=POD_BEZEL_D, h=POD_FRONT_T + 1.5);
        translate([0, 0, -0.05])
            cylinder(d1=POD_BEZEL_D + 2.6, d2=POD_BEZEL_D, h=1.35);

        // Bottom FPC exit notch in rear rim
        translate([0, -POD_OUT_H/2, POD_DEPTH - 5.5])
            rbox(20.5, 8.0, 6.5, r=1.2);

        // Top sensor ventilation slots (centered between the cat ears!)
        for (vx = [-4.5, 0, 4.5]) {
            translate([vx - 1.2, POD_OUT_H/2 - 4.0, POD_FRONT_T + 2.5])
                cube([2.4, 6.0, 8.0]);
        }

        // Horizontal M3 tilt pivot hole through hinge tongue
        translate([0, -(POD_OUT_H/2 + POD_TONGUE_DROP), tongue_z/2])
            teardrop_x(M3_CLEAR_D, TONGUE_W + 4.0);
    }

    // 4x Internal M2 Standoffs (24.0 x 16.0 mm pitch, Z = 2.4 .. 13.5 mm)
    for (sx = [-1, 1], sy = [-1, 1]) {
        difference() {
            translate([sx * CAM_HOLE_DX/2, sy * CAM_HOLE_DY/2, POD_FRONT_T - 0.1])
                cylinder(d=4.4, h=CAM_HOLDER_Z - POD_FRONT_T + 0.1);
            translate([0, 0, POD_FRONT_T - 0.5])
                cube([20.2, 30.0, CAM_HOLDER_Z + 1.0], center=true);
            translate([sx * CAM_HOLE_DX/2, sy * CAM_HOLE_DY/2, POD_FRONT_T + 1.5])
                cylinder(d=M2_PILOT_D, h=CAM_HOLDER_Z);
        }
    }

    // Internal TOP orientation triangle (matches SC850SL upright human-figure icon!)
    translate([0, POD_INT_H/2 - 1.6, POD_FRONT_T])
        linear_extrude(height=0.8)
            polygon([[-2.5, 0], [2.5, 0], [0, 1.5]]);
}

// ============================================================================
// PART 5: SC850SL Camera Backplate (`05_cam_back.stl`)
// Prints FLAT on back face with ZERO supports!
// ============================================================================
module part_cam_back() {
    plate_w = POD_INT_W + 1.2;
    plate_h = POD_INT_H + 1.2;
    plate_t = 2.4;
    pillar_h = (POD_DEPTH - plate_t) - (CAM_HOLDER_Z + CAM_PCB_T);

    difference() {
        union() {
            rbox(plate_w, plate_h, plate_t, r=2.0);
            translate([0, 0, plate_t - 0.1])
                difference() {
                    rbox(POD_INT_W - 0.3, POD_INT_H - 0.3, 2.2, r=1.6);
                    translate([0, 0, -0.5])
                        rbox(POD_INT_W - 3.0, POD_INT_H - 3.0, 3.2, r=1.0);
                    translate([0, -POD_INT_H/2, -0.5])
                        cube([21.0, 6.0, 4.0], center=true);
                }

            for (sx = [-1, 1], sy = [-1, 1]) {
                translate([sx * CAM_HOLE_DX/2, sy * CAM_HOLE_DY/2, plate_t - 0.1])
                    cylinder(d=4.4, h=pillar_h + 0.1);
            }
        }

        for (sx = [-1, 1], sy = [-1, 1]) {
            translate([sx * CAM_HOLE_DX/2, sy * CAM_HOLE_DY/2, -0.5]) {
                cylinder(d=M2_CLEAR_D, h=plate_t + pillar_h + 1.0);
                cylinder(d=4.2, h=1.4);
            }
        }

        translate([0, -plate_h/2 + 2.2, -0.5])
            rbox(20.5, 5.2, plate_t + 3.0, r=1.5);

        for (vx = [-6, 0, 6]) {
            translate([vx, 2.5, -0.5])
                rbox(3.2, 10.0, plate_t + 1.5, r=1.2);
        }
    }
}

// ============================================================================
// PART 6: Knurled M3 Thumbnut (`06_thumb_knob.stl`)
// ============================================================================
module part_thumb_knob() {
    knob_d = 16.5;
    knob_h = 6.5;
    n_ribs = 12;

    difference() {
        union() {
            cylinder(d=knob_d, h=knob_h);
            for (i = [0 : n_ribs - 1]) {
                rotate([0, 0, i * 360 / n_ribs])
                    translate([knob_d/2 - 0.4, 0, 0])
                        cylinder(d=2.6, h=knob_h);
            }
        }
        translate([0, 0, -0.5])
            cylinder(d=M3_CLEAR_D, h=knob_h + 1.0);
        translate([0, 0, 2.2])
            hex_nut_pocket(M3_NUT_AF, knob_h);
        translate([0, 0, knob_h - 0.8])
            difference() {
                cylinder(d=knob_d + 5, h=2.0);
                cylinder(d1=knob_d + 1.2, d2=knob_d - 2.0, h=1.0);
            }
    }
}

// ============================================================================
// PART 7 (BONUS): Standalone Camera Desk Foot (`07_standalone_foot.stl`)
// ============================================================================
module part_standalone_foot() {
    foot_d = 54.0;
    foot_h = 7.2;

    difference() {
        union() {
            cylinder(d1=foot_d, d2=foot_d - 4.0, h=foot_h);
            translate([0, 0, foot_h - 0.5])
                cylinder(d=SWIVEL_SEAT_D + 5.5, h=1.8);
        }
        translate([0, 0, foot_h + 1.3 - SWIVEL_SEAT_H])
            cylinder(d=SWIVEL_SEAT_D, h=SWIVEL_SEAT_H + 1.0);
        translate([0, 0, -0.5])
            cylinder(d=M3_CLEAR_D, h=foot_h + 3.0);
        translate([0, 0, -0.1])
            hex_nut_pocket(M3_NUT_AF, 3.4);
        translate([0, 0, -0.1])
            cylinder(d=36.0, h=0.9);
        translate([0, -14.0, -0.1])
            keyhole_slot(h=3.8);
    }
}

// ============================================================================
// Assemblies & Print Bed Layout
// ============================================================================
module render_assembly(explode=0) {
    // 1. Base
    color([0.20, 0.23, 0.27])
        part_base();

    if (SHOW_HARDWARE_MOCKUP) {
        honkyob_h002_mockup();
        llm630_mockup();
    }

    // 2. Lid
    lid_z = BASE_WALL_H + explode * 24;
    color([0.27, 0.31, 0.36])
        translate([0, 0, lid_z])
            part_lid();

    // 3. Swivel Yoke (warm copper/amber accent!)
    yoke_z = lid_z + LID_TOTAL_H - SWIVEL_SEAT_H + explode * 20;
    translate([0, Y_TURRET, yoke_z])
    rotate([0, 0, PREVIEW_PAN]) {
        color([0.86, 0.50, 0.22])
            part_yoke();

        // 6. Thumbnut (matching copper/dark accent)
        color([0.16, 0.18, 0.21])
            translate([-(YOKE_OUTER_W/2 + explode * 12), 0, YOKE_PIVOT_Z])
                rotate([0, -90, 0])
                    part_thumb_knob();

        // 4 & 5. Stealth Robo-Cat Camera Pod + Backplate
        translate([0, 0, YOKE_PIVOT_Z + explode * 14])
        rotate([-PREVIEW_TILT, 0, 0])
        rotate([0, 0, 180])
        rotate([90, 0, 0])
        translate([0, POD_OUT_H/2 + POD_TONGUE_DROP, -4.2]) {
            color([0.22, 0.26, 0.31])
                part_cam_pod();

            if (SHOW_HARDWARE_MOCKUP)
                sc850sl_mockup();

            color([0.32, 0.36, 0.42])
                translate([0, 0, POD_DEPTH + explode * 14])
                    rotate([0, 180, 0])
                        part_cam_back();
        }
    }
}

module render_print_plate() {
    color([0.22, 0.26, 0.31])
        translate([-50, -58, 0]) part_base();

    color([0.29, 0.33, 0.39])
        translate([-50, 52, LID_TOTAL_H])
            rotate([180, 0, 0])
                part_lid();

    color([0.86, 0.50, 0.22])
        translate([34, -46, 0]) part_yoke();

    color([0.22, 0.26, 0.31])
        translate([36, 4, 0]) part_cam_pod();

    color([0.34, 0.38, 0.44])
        translate([36, 52, 0]) part_cam_back();

    color([0.16, 0.18, 0.21])
        translate([78, -46, 0]) part_thumb_knob();

    color([0.44, 0.48, 0.53])
        translate([90, 18, 0]) part_standalone_foot();
}

// ============================================================================
// Entrypoint Dispatch
// ============================================================================
if (PART == "assembly") {
    render_assembly(explode=0);
} else if (PART == "exploded") {
    render_assembly(explode=1);
} else if (PART == "print_plate") {
    render_print_plate();
} else if (PART == "base") {
    part_base();
} else if (PART == "lid") {
    translate([0, 0, LID_TOTAL_H]) rotate([180, 0, 0]) part_lid();
} else if (PART == "yoke") {
    part_yoke();
} else if (PART == "cam_pod") {
    part_cam_pod();
} else if (PART == "cam_back") {
    part_cam_back();
} else if (PART == "thumb_knob") {
    part_thumb_knob();
} else if (PART == "standalone_foot") {
    part_standalone_foot();
}
