"""Polygon zone geometry and cat-on-surface intersection math."""

from __future__ import annotations

from dataclasses import dataclass

from .config import Point, Zone


@dataclass(frozen=True)
class Detection:
    """Normalized object detection in [0.0, 1.0] image coordinates."""

    label: str
    confidence: float
    x1: float
    y1: float
    x2: float
    y2: float

    @property
    def width(self) -> float:
        return max(0.0, self.x2 - self.x1)

    @property
    def height(self) -> float:
        return max(0.0, self.y2 - self.y1)

    @property
    def area(self) -> float:
        return self.width * self.height

    @property
    def paw_points(self) -> list[tuple[float, float]]:
        """Sample points along the bottom edge (where paws touch the surface)."""
        y_paw = min(1.0, self.y2 - self.height * 0.06)
        return [
            ((self.x1 + self.x2) * 0.5, y_paw),
            (self.x1 + self.width * 0.25, y_paw),
            (self.x1 + self.width * 0.75, y_paw),
        ]

    @property
    def center(self) -> tuple[float, float]:
        return ((self.x1 + self.x2) * 0.5, (self.y1 + self.y2) * 0.5)

    def to_dict(self) -> dict:
        return {
            "label": self.label,
            "confidence": round(self.confidence, 3),
            "bbox": [round(self.x1, 4), round(self.y1, 4), round(self.x2, 4), round(self.y2, 4)],
        }


def point_in_polygon(px: float, py: float, polygon: list[Point]) -> bool:
    """Ray-casting point-in-polygon check in normalized coordinates."""
    n = len(polygon)
    if n < 3:
        return False
    inside = False
    j = n - 1
    for i in range(n):
        xi, yi = polygon[i].x, polygon[i].y
        xj, yj = polygon[j].x, polygon[j].y
        if ((yi > py) != (yj > py)) and (px < (xj - xi) * (py - yi) / ((yj - yi) or 1e-12) + xi):
            inside = not inside
        j = i
    return inside


def bbox_polygon_overlap_ratio(det: Detection, polygon: list[Point], grid: int = 5) -> float:
    """Estimate fraction of detection bbox overlapping a polygon via fast grid sampling."""
    if det.area <= 1e-9 or len(polygon) < 3:
        return 0.0
    hits = 0
    total = grid * grid
    for gx in range(grid):
        fx = det.x1 + (gx + 0.5) / grid * det.width
        for gy in range(grid):
            fy = det.y1 + (gy + 0.5) / grid * det.height
            if point_in_polygon(fx, fy, polygon):
                hits += 1
    return hits / total


def detection_in_zone(
    det: Detection,
    zone: Zone,
    trigger_mode: str = "paws",
    overlap_threshold: float = 0.15,
) -> bool:
    """Return True if a detection triggers the given zone."""
    if not zone.enabled or len(zone.points) < 3:
        return False

    if trigger_mode == "paws":
        # Check bottom-center and left/right paw anchor points first
        if any(point_in_polygon(px, py, zone.points) for px, py in det.paw_points):
            return True
        # Also catch a cat curled up / lying fully inside the polygon
        cx, cy = det.center
        return point_in_polygon(cx, cy, zone.points) and bbox_polygon_overlap_ratio(det, zone.points, grid=4) >= overlap_threshold

    return bbox_polygon_overlap_ratio(det, zone.points, grid=5) >= overlap_threshold


ANIMAL_LABELS: tuple[str, ...] = ("cat", "dog", "bear", "bird", "sheep")

# People and all COCO animal classes displayed on the live YOLO overlay & recorded clips
# (filters out inanimate objects like mugs, bowls, appliances, furniture, etc.)
LIVING_DISPLAY_LABELS: frozenset[str] = frozenset({
    "person",
    "bird",
    "cat",
    "dog",
    "horse",
    "sheep",
    "cow",
    "elephant",
    "bear",
    "zebra",
    "giraffe",
})


def filter_living_detections(detections: list[Detection]) -> list[Detection]:
    """Keep only people and animals (exclude inanimate COCO objects)."""
    return [d for d in detections if d.label.lower() in LIVING_DISPLAY_LABELS]


def evaluate_zones(
    detections: list[Detection],
    zones: list[Zone],
    confidence_threshold: float,
    trigger_mode: str = "paws",
    overlap_threshold: float = 0.15,
    target_labels: tuple[str, ...] = ("cat",),
    max_person_height: float | None = None,
) -> list[tuple[Detection, Zone]]:
    """Filter cat/animal detections against exclusion and deterrent zones.

    Returns list of (detection, matched_deter_zone) pairs.
    """
    exclude_zones = [z for z in zones if z.enabled and z.kind == "exclude"]
    deter_zones = [z for z in zones if z.enabled and z.kind == "deter"]

    matches: list[tuple[Detection, Zone]] = []
    for det in detections:
        lbl = det.label.lower()
        if lbl not in target_labels:
            continue
        if lbl == "person" and max_person_height is not None and det.height > max_person_height:
            continue
        if det.confidence < confidence_threshold:
            continue

        # Skip if the cat's center or paws are inside an exclusion mask
        cx, cy = det.center
        if any(point_in_polygon(cx, cy, ez.points) for ez in exclude_zones):
            continue

        for dz in deter_zones:
            if detection_in_zone(det, dz, trigger_mode=trigger_mode, overlap_threshold=overlap_threshold):
                matches.append((det, dz))
                break

    return matches
