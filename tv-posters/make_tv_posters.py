#!/usr/bin/env python3
"""Turn the posters in originals/ into Frame TV pictures (3840x2160), one set per TV.

Each picture is a poster with a blue panel on the right holding two QR codes:
  upstairs-lounge/    house guide + room controls
  main-beach/         house guide + room controls
  downstairs-lounge/  join the Wi-Fi + room controls

The downstairs set shows the guest Wi-Fi password, so it is git-ignored: this
repo is public. Never commit it.

Needs: pip install pillow numpy segno opencv-python-headless; macOS for the fonts.
Run:   python make_tv_posters.py [set ...]     (WIFI_PASSWORD in the environment, or it asks)
Every code is read back at three sizes; the script fails if one does not scan.
"""
import getpass, io, os, sys
from multiprocessing import Pool
from pathlib import Path
import cv2, numpy as np, segno
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
W, H = 3840, 2160
CREAM, RED = (253, 240, 208), (200, 28, 20)
SSID = "beachhouse"
GUIDE = "https://stay.straddie.link/"
ROOMS = "https://rooms.straddie.link/"
SETS = ("upstairs-lounge", "main-beach", "downstairs-lounge")
FUTURA = "/System/Library/Fonts/Supplemental/Futura.ttc"
CODE_Y = (720, 1735)


def font(size, style):
    for i in range(12):
        f = ImageFont.truetype(FUTURA, size, index=i)
        if f.getname()[1] == style:
            return f
    raise SystemExit(f"no {style} in {FUTURA}")


def rough(size, amp, seed):
    """Smooth noise for worn edges and paper grain."""
    q = np.random.default_rng(seed); o = np.zeros((size[1], size[0]), np.float32)
    for n, a in ((7, .5), (18, .3), (60, .2)):
        o += a * cv2.resize(q.normal(0, 1, (size[1] // n + 2, size[0] // n + 2)).astype(np.float32), size, interpolation=cv2.INTER_CUBIC)
    return o * amp


def wifi_text(password):
    esc = lambda s: "".join("\\" + c if c in '\\;,:"' else c for c in s)
    return f"WIFI:T:WPA;S:{esc(SSID)};P:{esc(password)};;"


def panel(im, aw, name, password):
    """Draw the blue sunburst panel; return the two QR texts, top then bottom."""
    pw = W - aw; x0, y0, x1, y1 = 2, 28, pw - 40, H - 38
    yy, xx = np.mgrid[0:H, 0:pw].astype(np.float32); cx = (x0 + x1) / 2
    ray = (np.floor(np.degrees(np.arctan2(yy - 1080, xx - cx)) / 10) % 2)[..., None]
    col = np.array([8, 98, 142]) * (1 - ray) + np.array([18, 116, 158]) * ray
    col = col + rough((pw, H), 7, 1)[..., None] + np.random.default_rng(83).normal(0, 4, (H, pw, 1))
    m = Image.new("L", (pw, H), 0); ImageDraw.Draw(m).rounded_rectangle((x0, y0, x1, y1), 70, fill=255)
    b = np.asarray(m.filter(ImageFilter.GaussianBlur(9))).astype(np.float32)
    m = Image.fromarray((np.clip((b + rough((pw, H), 48, 2) * (b < 250) - 118) / 20, 0, 1) * 255).astype("uint8"))
    im.paste(Image.fromarray(np.clip(col, 0, 255).astype("uint8")), (aw, 0), m)
    d = ImageDraw.Draw(im); c = round(aw + cx)

    def slanted(text, size, y, block):
        f = font(size, "Condensed ExtraBold"); L = Image.new("RGBA", (1100, 700), (0, 0, 0, 0)); g = ImageDraw.Draw(L)
        for i in range(block, -1, -1):
            g.text((550 + i, 350 + i), text, font=f, fill=CREAM, anchor="mm", stroke_width=9, stroke_fill=CREAM)
        g.text((550, 350), text, font=f, fill=RED, anchor="mm")
        L = L.transform(L.size, Image.AFFINE, (1, .16, -.16 * 350, .10, 1, -.10 * 550), Image.BICUBIC)
        im.paste(L, (c - 550, y - 350), L)

    def code(text, y):
        buf = io.BytesIO(); q = segno.make(text, error="m", micro=False)
        q.save(buf, kind="png", scale=430 // q.symbol_size(border=0)[0], border=0, dark="#0e3448", light="#fdf0d0")
        Q = Image.open(buf).convert("RGB"); h = 246
        d.rounded_rectangle((c - h + 10, y - h + 12, c + h + 10, y + h + 12), 26, fill=(6, 62, 92))
        d.rounded_rectangle((c - h, y - h, c + h, y + h), 26, fill=CREAM)
        im.paste(Q, (c - Q.width // 2, y - Q.height // 2))

    def caption(text, y, size=54):
        d.text((c, y), text, font=font(size, "Medium"), fill=CREAM, anchor="mm")

    if name == "downstairs-lounge":
        slanted("JOIN THE", 128, 180, 10); slanted("WI-FI", 150, 345, 10)
        top = wifi_text(password); caption(SSID, 1008, 50); caption(f"Password: {password}", 1062, 40)
    else:
        slanted("HOUSE", 140, 180, 10); slanted("GUIDE", 140, 345, 10)
        top = GUIDE; caption("stay.straddie.link", 1030)
    code(top, CODE_Y[0])
    d.polygon([(c - 200, 1118), (c + 215, 1088), (c + 205, 1099), (c - 190, 1130)], fill=CREAM)
    slanted("ROOM", 112, 1235, 9); slanted("CONTROLS", 112, 1375, 9)
    code(ROOMS + name, CODE_Y[1]); caption("rooms.straddie.link", 2045)
    return top, ROOMS + name


def make(job):
    src, name, password = job
    art = Image.open(src).convert("RGB"); art = art.resize((round(art.width * H / art.height), H), Image.LANCZOS)
    paper = tuple(int(v) for v in np.median(np.asarray(art)[300:1800, -22:-8].reshape(-1, 3), axis=0))
    im = Image.new("RGB", (W, H), paper); texts = panel(im, art.width, name, password); im.paste(art, (0, 0))
    out = HERE / name / src.name; out.parent.mkdir(exist_ok=True); im.save(out, quality=90, subsampling=0)
    a = cv2.imread(str(out)); bad = []
    for k in (1, .5, .33):
        b = cv2.resize(a, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
        for t, y in zip(texts, CODE_Y):
            got = cv2.QRCodeDetector().detectAndDecode(b[int((y - 270) * k):int((y + 270) * k), int(art.width * k):])[0]
            if got != t:
                bad.append(f"{'top' if y == CODE_Y[0] else 'bottom'} code at {k:g}x")
    return f"{name}/{src.name}", bad


if __name__ == "__main__":
    sets = sys.argv[1:] or SETS
    if set(sets) - set(SETS):
        raise SystemExit(f"sets are: {', '.join(SETS)}")
    pw = ""
    if "downstairs-lounge" in sets:
        pw = os.environ.get("WIFI_PASSWORD") or (getpass.getpass("Guest Wi-Fi password: ") if sys.stdin.isatty() else "")
        if not pw:
            raise SystemExit("set WIFI_PASSWORD to make the downstairs set")
    jobs = [(p, s, pw) for s in sets for p in sorted((HERE / "originals").glob("*.jpg"))]
    with Pool(4) as pool:
        results = pool.map(make, jobs, chunksize=1)
    for f, bad in results:
        print(f, "DOES NOT SCAN: " + ", ".join(bad) if bad else "scans")
    raise SystemExit(any(bad for _, bad in results))
