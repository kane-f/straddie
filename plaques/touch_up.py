#!/usr/bin/env python3
"""Touch up the room photos for the plaques: straighten the walls, even out the
light, and correct the colour. Nothing is added to or removed from a room.

    python3 plaques/touch_up.py [slug ...]

Reads each room's `original` in rooms.yml and saves plaques/photos/<slug>.jpg,
cropped to the plaque's photo shape. It starts from the untouched photo in git,
not the guide's copy, which tools/touch_up_photos.py has already touched up.
Needs: pip install opencv-python-headless scipy
"""

import subprocess
import sys
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np
import yaml
from scipy.optimize import least_squares

HERE = Path(__file__).resolve().parent
ORIGINALS = "7db639f"  # the last commit with the untouched photos
OUT_W, OUT_H = 1665, 1400  # the photo's shape on the plaque, a little larger

# How each photo differs from the usual treatment.
#   lens: focal length over the long side (0.72 is a phone's main camera)
#   straighten: 1 makes the walls fully upright
#   at: where to crop, 0 is left/top and 1 is right/bottom
#   wall: how bright the walls end up (0-100)
#   size: 1 is the biggest crop that fits, less comes in closer
#   windows: where the view is in the finished photo (left, top, right, bottom),
#     so it isn't washed out
#   cast: how much of the colour cast to remove
USUAL = {"lens": 0.72, "straighten": 1, "at": (0.5, 0.5), "wall": 85, "cast": 0.85, "colour": 1.12, "size": 1, "windows": []}
PHOTOS = {
    "kitchen": {"at": (0.6, 0.3), "size": 0.86, "straighten": 0.8, "wall": 83, "windows": [(0.67, 0, 0.82, 0.2)]},
    "dining": {"windows": [(0.02, 0.17, 0.27, 0.72)]},
    "living-upstairs": {"windows": [(0.08, 0.14, 0.53, 0.5), (0.78, 0.14, 1, 0.6)]},
    "living-downstairs": {"at": (0, 0), "straighten": 0.65, "windows": [(0.48, 0.02, 0.92, 0.17)]},
    "balcony": {"sky": True},
    "bathroom": {"at": (0.5, 0), "straighten": 0.7, "cast": 1, "colour": 0.55, "wall": 83},
    "laundry": {"at": (0.3, 0.45)},
    "bedroom-main": {"at": (0, 0), "straighten": 0.8, "cast": 1, "wall": 84, "windows": [(0, 0, 0.27, 0.14)]},
    "bedroom-flinders": {"at": (0, 0), "straighten": 0.8, "wall": 83, "windows": [(0, 0, 0.3, 0.32)]},
    "bedroom-frenchmans": {"at": (0.5, 0.32), "size": 0.9, "straighten": 0.8, "wall": 83, "windows": [(0, 0, 0.41, 0.46), (0.63, 0, 1, 0.25)]},
    "bedroom-cylinder": {"at": (0.5, 0), "windows": [(0.65, 0.16, 0.96, 0.8)]},
}


def original(path):
    """The photo as it was before any touch-up, from git."""
    data = subprocess.run(["git", "show", f"{ORIGINALS}:{path}"], cwd=HERE, capture_output=True, check=True).stdout
    return cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)


def straighten(im, lens, strength):
    """Turn the camera level: find the upright lines and undo the tilt."""
    h, w = im.shape[:2]
    f, cx, cy = lens * max(w, h), w / 2, h / 2
    K = np.array([[f, 0, cx], [0, f, cy], [0, 0, 1]])
    lines = cv2.createLineSegmentDetector().detect(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY))[0].reshape(-1, 4)
    d = lines[:, 2:] - lines[:, :2]
    size = np.hypot(*d.T)
    keep = (size > h * 0.06) & (np.abs(d[:, 0]) < np.abs(d[:, 1]) * 0.45)
    lines, size = lines[keep], size[keep]
    a = np.c_[lines[:, :2], np.ones(len(lines))]
    b = np.c_[lines[:, 2:], np.ones(len(lines))]

    def H(p):
        return K @ cv2.Rodrigues(np.array([p[0], 0, p[1]]))[0] @ np.linalg.inv(K)

    def lean(p):
        m = H(p)
        A, B = a @ m.T, b @ m.T
        A, B = A[:, :2] / A[:, 2:], B[:, :2] / B[:, 2:]
        return np.degrees(np.arctan((B - A)[:, 0] / (B - A)[:, 1])) * np.sqrt(size / size.max())

    best = min((least_squares(lean, [t, 0], loss="cauchy", f_scale=1.0, bounds=([-0.6, -0.12], [0.6, 0.12])) for t in (-0.3, -0.15, 0, 0.15, 0.3)), key=lambda r: r.cost)
    p = best.x * strength
    return H(p), p, len(lines)


def crop(H, w, h, at, size, ratio=OUT_W / OUT_H):
    """The biggest plaque-shaped piece with no empty corners, times `size`."""
    corners = cv2.perspectiveTransform(np.float32([[[0, 0], [w, 0], [w, h], [0, h]]]), H)[0]
    x0, y0 = corners.min(0)
    x1, y1 = corners.max(0)
    biggest = None
    edge = np.roll(corners, -1, 0) - corners
    for width in np.linspace(min(x1 - x0, (y1 - y0) * ratio), w * 0.3, 160):
        height = width / ratio
        spots = np.stack(np.meshgrid(np.linspace(x0, x1 - width, 40), np.linspace(y0, y1 - height, 40)), -1).reshape(-1, 2)
        inside = np.ones(len(spots), bool)
        for dx, dy in ((0, 0), (width, 0), (0, height), (width, height)):
            v = spots[:, None] + [dx, dy] - corners
            inside &= (edge[:, 0] * v[..., 1] - edge[:, 1] * v[..., 0] >= 0).all(1)
        if inside.any():
            biggest = biggest or width
            if width <= biggest * size + 1:
                spots = spots[inside]
                break
    x, y = spots[np.argmin(((spots - (spots.min(0) + np.ptp(spots, 0) * at)) ** 2).sum(1))]
    return x, y, width


def guided(guide, src, r, eps):
    mean = lambda v: cv2.blur(v, (r, r), borderType=cv2.BORDER_REFLECT)
    mg, ms = mean(guide), mean(src)
    a = (mean(guide * src) - mg * ms) / (mean(guide * guide) - mg * mg + eps)
    return mean(a) * guide + mean(ms - a * mg)


def light_and_colour(im, o, view):
    """`view` is 1 where the picture shows outside through a window."""
    lab = cv2.cvtColor(im.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
    L, ab = lab[..., 0], lab[..., 1:]
    if o.get("sky"):
        base = guided(L / 100, L / 100, 81, 0.01) * 100
        lift = 13 * np.exp(-(((base - 16) / 16) ** 2))
        L = np.clip(base + lift + (L - base) * 1.25, 0, 100)
        L = L + 3.5 * np.sin((L / 100 - 0.5) * 2 * np.pi) * 0.8
        ab = ab * 1.14
    else:
        # Walls and linen: bright, nearly colourless areas say what "white" is here.
        chroma = np.hypot(ab[..., 0], ab[..., 1])
        white = (chroma < 16) & (L > np.percentile(L, 45)) & (L < 97)
        cast = np.median(ab[white], 0) - np.array([0.3, 1.8])
        ab = ab - cast * o["cast"] * np.clip(L / 60, 0.35, 1)[..., None]
        base = guided(L / 100, L / 100, 101, 0.006) * 100
        wall = np.percentile(L[white], 60)
        g = np.log(o["wall"] / 100) / np.log(wall / 100)  # curve that puts the wall at the target
        g = np.clip(g, 0.35, 1)
        up = 100 * (np.clip(base, 0.1, 100) / 100) ** g
        up = np.where(base < 30, base + (up - base) * (0.45 + 0.55 * base / 30), up)  # keep blacks black
        # Outside is already bright, so mostly leave the view through the windows alone.
        up = up + (base - up) * 0.75 * view
        L = up + (L - base) * 1.3
        L = L - 2.2 * np.sin(np.clip(L, 0, 100) / 100 * 2 * np.pi)
        ab = ab * o["colour"]
    lab = np.dstack([np.clip(L, 0, 100), ab]).astype(np.float32)
    return np.clip(cv2.cvtColor(lab, cv2.COLOR_LAB2BGR) * 255, 0, 255).astype(np.uint8)


def finish(im):
    im = cv2.fastNlMeansDenoisingColored(im, None, 2, 4, 5, 15)
    return np.clip(im * 1.45 - cv2.GaussianBlur(im, (0, 0), 1.3) * 0.45, 0, 255).astype(np.uint8)


def touch_up(room):
    o = USUAL | PHOTOS.get(room["slug"], {})
    im = original(room["original"])
    h, w = im.shape[:2]
    H, tilt, n = (np.eye(3), (0, 0), 0) if o.get("sky") else straighten(im, o["lens"], o["straighten"])
    x, y, width = crop(H, w, h, o["at"], o["size"])
    s = OUT_W / width
    view = np.zeros((OUT_H, OUT_W), np.float32)
    for x0, y0, x1, y1 in o["windows"]:
        view[int(y0 * OUT_H):int(y1 * OUT_H), int(x0 * OUT_W):int(x1 * OUT_W)] = 1
    view = cv2.GaussianBlur(view, (0, 0), 9)
    H = np.array([[s, 0, -x * s], [0, s, -y * s], [0, 0, 1]]) @ H
    out = finish(light_and_colour(cv2.warpPerspective(im, H, (OUT_W, OUT_H), flags=cv2.INTER_LANCZOS4), o, view))
    (HERE / "photos").mkdir(exist_ok=True)
    cv2.imwrite(str(HERE / "photos" / f"{room['slug']}.jpg"), out, [cv2.IMWRITE_JPEG_QUALITY, 92])
    print(f"{room['slug']}: tilt {np.degrees(tilt[0]):.1f}, roll {np.degrees(tilt[1]):.1f} from {n} lines, crop {width:.0f}px wide", flush=True)


if __name__ == "__main__":
    cv2.setNumThreads(1)
    rooms = yaml.safe_load((HERE / "rooms.yml").read_text())["rooms"]
    with Pool(4) as pool:
        pool.map(touch_up, [r for r in rooms if len(sys.argv) == 1 or r["slug"] in sys.argv[1:]], chunksize=1)
