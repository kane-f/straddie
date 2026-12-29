#!/usr/bin/env python3
"""Make the 5x7" room plaques, in the same poster style as the guest guides.

Usage:
    python3 plaques/generate.py --all
    python3 plaques/generate.py kitchen bedroom-main
    python3 plaques/generate.py --wifi
    python3 plaques/generate.py --list

Google Chrome draws each plaque from HTML, with the fonts and colours in theme/.
See plaques/README.md for the design and how to print.
"""

from __future__ import annotations

import argparse
import base64
import html
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import qrcode
import yaml
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
PLAQUES_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = PLAQUES_DIR / "output"
FONTS = REPO_ROOT / "theme/fonts"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

# 5x7" at 300 DPI: the size a photo lab prints from.
PAGE_W, PAGE_H = 1500, 2100

# Room plaques open the house guide, a separate private site (straddie-house).
HOUSE_GUIDE_URL = "https://stay.straddie.link"

CSS = """
*{box-sizing:border-box;margin:0}
:root{--paper:#fdf0d0;--card:#fff8e6;--ink:#0e3448;--blue:#08628e;--blue2:#0f719d;--red:#b91c14}
body{width:1500px;height:2100px;background:var(--paper);color:var(--ink);font:700 46px/1.35 "Nunito Sans";overflow:hidden;-webkit-print-color-adjust:exact}
.poster{position:absolute;inset:84px;border-radius:44px;overflow:hidden;background:var(--blue)}
.photo{position:absolute;inset:0 0 auto;height:1120px;background:var(--ink)}
.photo img{width:100%;height:100%;object-fit:cover;display:block}
.photo::after{content:"";position:absolute;inset:0;background:linear-gradient(transparent 60%,#0e344855)}
h1{position:absolute;z-index:2;left:60px;bottom:calc(100% - 1120px + 62px);font:italic 900 200px/.92 "Barlow Condensed";text-transform:uppercase;color:var(--red);transform:rotate(-4deg);transform-origin:0 100%;white-space:nowrap;
paint-order:stroke fill;-webkit-text-stroke:26px var(--paper);text-shadow:SHADOW}
.band{position:absolute;left:0;right:0;top:1120px;height:120px;display:flex;align-items:center;justify-content:center;font-size:44px;letter-spacing:.01em}
.burst{position:absolute;inset:1240px 0 0;display:flex;align-items:center;gap:64px;padding:0 66px;color:var(--paper);background:repeating-conic-gradient(from 0deg at 50% 130%,var(--blue) 0 9deg,var(--blue2) 9deg 18deg)}
.qr{flex:none;width:530px;height:530px;padding:42px;border-radius:36px;background:var(--card);box-shadow:12px 14px 0 #063e5c}
.qr svg{display:block;width:100%;height:100%}
.script{font:400 118px/1 Yellowtail;transform:rotate(-4deg);transform-origin:0 100%;margin-bottom:26px;word-spacing:.12em;white-space:nowrap}
.what{font-size:54px;line-height:1.22;font-weight:800}
.small{font-size:36px;font-weight:600;margin-top:26px}
.info{margin-bottom:22px;font-size:54px;line-height:1.15;font-weight:800;overflow-wrap:anywhere}.info small{display:block;font-size:34px;font-weight:600}
"""

CSS = CSS.replace("SHADOW", ",".join(f"{i * .8:.1f}px {i}px var(--paper)" for i in range(1, 25)))


def font_css() -> str:
    faces = [
        ("Barlow Condensed", "italic", "900", "barlow-condensed-900-italic"),
        ("Nunito Sans", "normal", "400 800", "nunito-sans"),
        ("Yellowtail", "normal", "400", "yellowtail"),
    ]
    return "".join(
        f'@font-face{{font-family:"{family}";font-style:{style};font-weight:{weight};'
        f"src:url(data:font/woff2;base64,{base64.b64encode((FONTS / f'{name}.woff2').read_bytes()).decode()})}}"
        for family, style, weight, name in faces
    )


def qr_svg(text: str) -> str:
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, border=0)
    qr.add_data(text)
    qr.make(fit=True)
    rows = qr.get_matrix()
    path = "".join(f"M{x} {y}h1v1h-1z" for y, row in enumerate(rows) for x, on in enumerate(row) if on)
    n = len(rows)
    return f'<svg viewBox="0 0 {n} {n}" shape-rendering="crispEdges"><path fill="#0e3448" d="{path}"/></svg>'


def is_dark(color: str) -> bool:
    r, g, b = (int(color[i : i + 2], 16) for i in (1, 3, 5))
    return (r * 299 + g * 587 + b * 114) / 1000 < 110


def render(*, output: Path, title: list[str], photo: Path, color: str, qr_text: str, words: str):
    """Draw one plaque. `words` is the HTML beside the QR code."""
    lines = "<br>".join(html.escape(line) for line in title)
    size = 280 if len(title) == 1 else 208  # shrunk below if a line is too wide
    page = f"""<!doctype html><meta charset="utf-8"><style>{font_css()}{CSS}</style>
<div class="poster"><div class="photo"><img src="{photo.as_uri()}"></div><h1>{lines}</h1>
<div class="band" style="background:{color};color:{'#fdf0d0' if is_dark(color) else '#0e3448'}">The Lookout Beach House</div>
<div class="burst"><div class="qr">{qr_svg(qr_text)}</div><div>{words}</div></div></div>
<script>const h=document.querySelector("h1");let s={size};h.style.fontSize=s+"px";document.fonts.ready.then(()=>{{while(h.offsetWidth>1170&&s>120)h.style.fontSize=(s-=4)+"px"}})</script>"""
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        source, shot = Path(tmp) / "plaque.html", Path(tmp) / "plaque.png"
        source.write_text(page, encoding="utf-8")
        subprocess.run(
            [CHROME, "--headless=new", f"--user-data-dir={tmp}/profile", "--hide-scrollbars", "--force-device-scale-factor=1",
             f"--window-size={PAGE_W},{PAGE_H}", "--virtual-time-budget=5000", f"--screenshot={shot}", source.as_uri()],
            check=True, capture_output=True, timeout=90,
        )
        image = Image.open(shot).convert("RGB")
        if image.size != (PAGE_W, PAGE_H):
            sys.exit(f"{output.name} came out {image.size}, not {(PAGE_W, PAGE_H)}")
        image.save(output, dpi=(300, 300), optimize=True)
    print(f"Wrote {output.relative_to(REPO_ROOT)}")


def render_room(room: dict):
    render(
        output=OUTPUT_DIR / f"{room['slug']}.png",
        title=room["title"],
        photo=PLAQUES_DIR / "photos" / f"{room['slug']}.jpg",
        color=room["color"],
        qr_text=f"{HOUSE_GUIDE_URL}/{room['url']}",
        words=f'<p class="script">Scan for</p><p class="what">{html.escape(room["scan_for"])}</p>'
        '<p class="small">Join the house Wi-Fi first</p>',
    )


def wifi_qr_text(ssid: str, password: str, security: str) -> str:
    def esc(s: str) -> str:
        return re.sub(r'([\\;,:"])', r"\\\1", s)

    if security == "nopass":
        return f"WIFI:T:nopass;S:{esc(ssid)};;"
    return f"WIFI:T:{security};S:{esc(ssid)};P:{esc(password)};;"


def render_wifi():
    config = PLAQUES_DIR / "wifi.local.yml"
    if not config.exists():
        sys.exit(
            f"{config.relative_to(REPO_ROOT)} not found.\n\n"
            "The Wi-Fi plaque needs the real network name and password, which must "
            "never be committed to this public repo. Copy plaques/wifi.example.yml to "
            "plaques/wifi.local.yml (git ignores it), fill it in, and run this again."
        )
    wifi = yaml.safe_load(config.read_text())
    render(
        output=OUTPUT_DIR / "wifi.png",
        title=["Wi-Fi"],
        photo=PLAQUES_DIR / "photos/balcony.jpg",
        color="#EFB88B",
        qr_text=wifi_qr_text(wifi["ssid"], wifi["password"], wifi.get("security", "WPA")),
        words='<p class="script">Scan to join</p>'
        f'<p class="info"><small>Network</small>{html.escape(wifi["ssid"])}</p>'
        f'<p class="info"><small>Password</small>{html.escape(wifi["password"])}</p>',
    )
    print("Never commit plaques/output/wifi.png: it shows the Wi-Fi password.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("slugs", nargs="*", help="rooms from plaques/rooms.yml")
    parser.add_argument("--all", action="store_true", help="make every room plaque")
    parser.add_argument("--wifi", action="store_true", help="make the Wi-Fi plaque")
    parser.add_argument("--list", action="store_true", help="list the rooms and exit")
    args = parser.parse_args()

    rooms = {room["slug"]: room for room in yaml.safe_load((PLAQUES_DIR / "rooms.yml").read_text())["rooms"]}
    if args.list:
        print("\n".join(rooms))
    elif args.wifi:
        render_wifi()
    elif not args.all and not args.slugs:
        parser.error("pass room slugs, --all, --wifi, or --list")
    else:
        unknown = [slug for slug in args.slugs if slug not in rooms]
        if unknown:
            parser.error(f"unknown rooms: {', '.join(unknown)}. See --list")
        with ThreadPoolExecutor(3) as pool:
            list(pool.map(render_room, [rooms[slug] for slug in (rooms if args.all else args.slugs)]))


if __name__ == "__main__":
    main()
