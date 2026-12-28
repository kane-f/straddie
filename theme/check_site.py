#!/usr/bin/env python3
"""After a build: every link, photo and #anchor inside site/ must lead somewhere."""
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

SITE = Path(__file__).resolve().parent.parent / "site"
pages = {p: p.read_text(encoding="utf-8") for p in SITE.rglob("*.html")}
ids = {p: set(re.findall(r'\bid="?([^"\s>]+)', t)) for p, t in pages.items()}
bad = []
for page, text in pages.items():
    links = re.findall(r'\b(?:href|src)="([^"]*)"', text)
    links += [u.strip().split(" ")[0] for s in re.findall(r'\bsrcset="([^"]*)"', text) for u in s.split(",")]
    for link in links:
        url = urlsplit(link)
        if url.scheme or url.netloc:
            continue
        path = unquote(url.path)
        target = (SITE / path.lstrip("/") if path.startswith("/") else page.parent / path).resolve() if path else page
        if target.is_dir():
            target /= "index.html"
        if not target.exists():
            bad.append(f"{page.relative_to(SITE)}: broken link -> {link}")
        elif url.fragment and target in ids and unquote(url.fragment) not in ids[target]:
            bad.append(f"{page.relative_to(SITE)}: no such place on the page -> {link}")
print("\n".join(sorted(set(bad))) or f"{len(pages)} pages checked, all links work.")
sys.exit(bool(bad))
