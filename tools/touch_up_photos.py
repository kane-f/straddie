#!/usr/bin/env python3
"""Touch up the guides' room photos: straighter walls, better light, truer colour.
Nothing is added to or removed from a room, and every photo keeps its size.

    python3 tools/touch_up_photos.py [word in the file name ...]

It always starts from the untouched photos, kept in git (see plaques/touch_up.py), so running
it twice doesn't edit a photo twice. It also remakes the small copies in thumbs/.
The house guide (straddie-house) has the same photos: copy docs/assets/images/house
there afterwards. Needs: pip install opencv-python-headless scipy pyyaml
"""

import subprocess
import sys
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "plaques"))
import touch_up as t  # noqa: E402

FOLDER = "docs/assets/images/house"

# Settings are the ones in plaques/touch_up.py, but `windows` is measured on the
# original photo, and:
#   flat: a close-up with no walls to straighten
#   outside: taken outdoors, so only lift the shadows
USUAL = t.USUAL | {"wall": 81, "at": (0.5, 0), "flat": False, "outside": False}
PHOTOS = {
    "balcony-sunset-view": {"sky": True},
    "balcony-outdoor-table-and-bbq": {"flat": True, "outside": True},
    "balcony-table-and-ocean-view": {"flat": True, "outside": True},
    "balcony-weber-bbq-cover": {"flat": True, "outside": True},
    "laundry-backyard-view": {"flat": True, "outside": True},
    "laundry-kangaroo-in-backyard": {"flat": True, "outside": True},
    "upstairs-lounge-bookshelf": {"flat": True},
    "kitchen-cutlery-and-utensil-drawer": {"flat": True},
    "kitchen-kids-plates-and-cutlery-drawer": {"flat": True},
    "kitchen-mugs-and-glasses-drawer": {"flat": True},
    "kitchen-nespresso-machine": {"flat": True},
    "kitchen-plates-and-bowls-cupboard": {"flat": True},
    "kitchen-saucepans-drawer": {"flat": True},
    "kitchen-skillet-pans-drawer": {"flat": True},
    "kitchen-utensils-drawer": {"flat": True},
    "bathroom-bathtub-under-window": {"cast": 1, "colour": 0.55},
    "balcony-kitchen-dining-view": {"windows": [(0, 0.08, 0.07, 0.2), (0.38, 0.14, 0.74, 0.66)]},
    "bathroom-vanity-and-bathtub": {"windows": [(0.44, 0.04, 0.82, 0.5), (0.1, 0.07, 0.23, 0.42)]},
    "cylinder-bedroom-bed-and-balcony-window": {"windows": [(0.61, 0.14, 0.97, 0.74)]},
    "cylinder-bedroom-entry-hallway": {"windows": [(0.85, 0.12, 1, 0.6)]},
    "flinders-bedroom-twin-bed-and-window": {"windows": [(0, 0, 0.25, 0.4)]},
    "frenchmans-bedroom-bed-and-wardrobe": {"windows": [(0, 0.01, 0.58, 0.31)]},
    "frenchmans-bedroom-bed-and-windows": {"windows": [(0, 0.16, 0.42, 0.5), (0.63, 0.17, 1, 0.32)]},
    "frenchmans-bedroom-chair-and-street-view": {"windows": [(0.47, 0.12, 1, 0.5)]},
    "main-bedroom-aircon-and-ensuite-doorway": {"windows": [(0, 0.24, 0.27, 0.43)]},
    "main-bedroom-bed-and-hallway": {"windows": [(0, 0, 0.3, 0.22)]},
    "main-bedroom-ensuite-shower-and-vanity": {"windows": [(0.52, 0.24, 0.88, 0.35)]},
    "main-bedroom-ensuite-toilet": {"cast": 1, "windows": [(0.27, 0.18, 0.39, 0.6)]},
    "dining-open-plan-kitchen-and-lounge": {"windows": [(0.02, 0.22, 0.27, 0.37), (0.54, 0.17, 0.75, 0.28)]},
    "dining-table-and-living-area": {"windows": [(0.01, 0.07, 0.31, 0.78)]},
    "dining-table-with-guitar-and-cabinet": {"windows": [(0.18, 0.03, 0.64, 0.23)]},
    "kitchen-island-and-cooktop": {"windows": [(0.65, 0.13, 0.79, 0.31), (0.91, 0.13, 1, 0.31)]},
    "kitchen-overview": {"at": (0.5, 1), "windows": [(0.29, 0.52, 0.42, 0.71), (0.49, 0.52, 0.62, 0.71)]},
    "kitchen-pantry-cupboard": {"windows": [(0.88, 0.21, 1, 0.42)]},
    "laundry-room-and-yard-door": {"windows": [(0.44, 0.23, 0.87, 0.74)]},
    "downstairs-lounge-entry-console": {"windows": [(0.12, 0.13, 0.32, 0.5)]},
    "downstairs-lounge-sofa-and-coffee-table": {"windows": [(0, 0.28, 0.41, 0.42)]},
    "downstairs-lounge-tv-and-sofa": {"windows": [(0.47, 0.01, 0.91, 0.21)]},
    "upstairs-lounge-sofa-and-ocean-view": {"windows": [(0.1, 0.17, 0.6, 0.55), (0.76, 0.17, 1, 0.65)]},
    "upstairs-lounge-sofa-and-tv": {"windows": [(0.28, 0.27, 0.71, 0.54)]},
}


def level(im, o):
    """Straighten as far as possible while keeping most of the picture."""
    h, w = im.shape[:2]
    if not o["flat"] and not o.get("sky"):
        for strength in (1, 0.85, 0.7, 0.55, 0.4, 0.25, 0.12):
            H, tilt, n = t.straighten(im, o["lens"], strength * o["straighten"])
            x, y, width = t.crop(H, w, h, o["at"], 1, w / h)
            box = np.float32([[[x, y], [x + width, y], [x + width, y + width * h / w], [x, y + width * h / w]]])
            kept = cv2.contourArea(cv2.perspectiveTransform(box, np.linalg.inv(H))) / (w * h)
            if kept > 0.84:
                s = w / width
                return np.array([[s, 0, -x * s], [0, s, -y * s], [0, 0, 1]]) @ H, f"{strength:.0%} straightened, {kept:.0%} kept"
    return np.eye(3), "not straightened"


def outside(im):
    """Daylight is right already: open up the shadows and add a little depth."""
    lab = cv2.cvtColor(im.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
    L = lab[..., 0]
    base = t.guided(L / 100, L / 100, 101, 0.01) * 100
    lab[..., 0] = np.clip(base + 9 * np.exp(-(((base - 30) / 18) ** 2)) + (L - base) * 1.2, 0, 100)
    lab[..., 1:] *= 1.1
    return np.clip(cv2.cvtColor(lab, cv2.COLOR_LAB2BGR) * 255, 0, 255).astype(np.uint8)


def touch_up(name):
    o = USUAL | PHOTOS.get(Path(name).stem, {})
    im = t.original(name)
    h, w = im.shape[:2]
    H, note = level(im, o)
    view = np.zeros((h, w), np.float32)
    for x0, y0, x1, y1 in o["windows"]:
        view[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)] = 1
    view = cv2.GaussianBlur(cv2.warpPerspective(view, H, (w, h)), (0, 0), 9)
    im = cv2.warpPerspective(im, H, (w, h), flags=cv2.INTER_LANCZOS4)
    out = t.finish(outside(im) if o["outside"] else t.light_and_colour(im, o, view))
    path = ROOT / name
    cv2.imwrite(str(path), out, [cv2.IMWRITE_JPEG_QUALITY, 85, cv2.IMWRITE_JPEG_PROGRESSIVE, 1])
    thumb = path.parent / "thumbs" / path.name
    th, tw = cv2.imread(str(thumb)).shape[:2]
    cv2.imwrite(str(thumb), cv2.resize(out, (tw, th), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 82])
    print(f"{path.stem}: {note}", flush=True)


if __name__ == "__main__":
    cv2.setNumThreads(1)
    names = subprocess.run(["git", "ls-tree", "-r", "--name-only", t.ORIGINALS, FOLDER], cwd=ROOT, capture_output=True, check=True, text=True).stdout.split()
    names = [n for n in names if n.endswith(".jpg") and "/thumbs/" not in n]
    with Pool(5) as pool:
        pool.map(touch_up, [n for n in names if len(sys.argv) == 1 or any(word in n for word in sys.argv[1:])], chunksize=1)
