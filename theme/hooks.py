"""Shared by both guest guides. See README.md in this folder."""
import hashlib
import html
import json
import re
from pathlib import Path

import yaml
from markdown.extensions.toc import slugify

THEME = Path(__file__).resolve().parent
ROOT = THEME.parent
_search = []
_data = {}


def plain(markup):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", markup))).strip()


def label_cells(match):
    """Give each table cell its column name, so phones can show rows as cards."""
    table = match.group(0)
    names = [plain(h) for h in re.findall(r"<th[^>]*>(.*?)</th>", table, re.S)]

    def row(m):
        i = iter(names)
        return re.sub(r"<td", lambda _: f'<td data-l="{html.escape(next(i, ""))}"', m.group(0))
    return re.sub(r"<tr>.*?</tr>", row, table, flags=re.S)


def on_pre_build(config):
    _search.clear()
    _data.clear()
    for f in sorted((ROOT / "data").glob("*.yml")):
        _data[f.stem] = yaml.safe_load(f.read_text(encoding="utf-8"))


def on_page_markdown(markdown, page, config, files):
    """`room: kitchen` in a page's settings brings in that room's photo and colour."""
    room = page.meta.get("room")
    if room:
        r = _data["rooms"]["rooms"][room]
        page.meta = {"title": r["name"], "band": f"{r['floor']}. {r['about']}", "back": {"name": "House", "url": ""},
                     **{k: r[k] for k in ("image", "color", "light") if k in r}, **page.meta}
    return markdown


def on_page_content(content, page, config, files):
    used = set()

    def card(m):
        slug = base = slugify(plain(m.group(2)), "-")
        n = 2
        while slug in used:
            slug, n = f"{base}-{n}", n + 1
        used.add(slug)
        return f'<details{m.group(1)} id="{slug}"><summary>{m.group(2)}</summary>'
    content = re.sub(r"<details([^>]*)>\s*<summary>(.*?)</summary>", card, content, flags=re.S)
    content = re.sub(r"<table>.*?</table>", label_cells, content, flags=re.S)
    # "{: .tiles }" after a list lands on its last item: move it to the list.
    content = re.sub(r'<ul>((?:(?!</?ul).)*)<li class="tiles">', r'<ul class="tiles">\1<li>', content, flags=re.S)
    # A tap anywhere on a checklist line ticks it.
    content = re.sub(r'(<li class="task-list-item">)(<input[^>]*>)(.*?)</li>',
                     r"\1<label>\2<span>\3</span></label></li>", content, flags=re.S)
    content = re.sub(r"<h1[^>]*>.*?</h1>", "", content, count=1, flags=re.S)

    title = page.title
    out = []
    for part in re.split(r"(?=<h2)", content):
        if not part.strip():
            continue
        head = re.match(r'<h2 id="([^"]*)">(.*?)</h2>', part, re.S)
        name, anchor = (plain(head.group(2)), head.group(1)) if head else (title, "")
        alone = not head and re.fullmatch(r'\s*<div class="admonition.*?</div>\s*', part, re.S)
        out.append(part if alone else f"<section>{part}</section>")
        # Search: one entry per heading, plus one per card that opens.
        rest = re.sub(r"<details.*?</details>", " ", part, flags=re.S)
        _search.append({"p": title, "t": name, "u": page.url + (f"#{anchor}" if anchor else ""), "x": plain(rest)[:900]})
        for d in re.finditer(r'<details[^>]*id="([^"]*)"><summary>(.*?)</summary>(.*?)</details>', part, re.S):
            _search.append({"p": title, "t": plain(d.group(2)), "u": f"{page.url}#{d.group(1)}", "x": plain(d.group(3))[:900]})
    return "\n".join(out)


def on_env(env, config, files):
    layouts = ROOT / "layouts"
    if layouts.is_dir():
        env.loader.searchpath.append(str(layouts))
    env.globals["data"] = _data
    # Places live in data, not in a page, so add them to the search here.
    for p in _data.get("places", {}).get("places", []):
        _search.append({"p": "The island", "t": p["name"], "u": f"island/#{p['id']}", "x": " ".join([p["note"], p["town"], *p["for"]])})

    def asset(path):
        """Add the file's fingerprint, so phones never mix an old style with a new page."""
        file = next(f for f in (THEME / path, ROOT / "docs" / path) if f.exists())
        return f"{path}?v={hashlib.sha1(file.read_bytes()).hexdigest()[:8]}"
    env.filters["asset"] = asset
    return env


def on_post_build(config):
    if config["extra"].get("search"):
        Path(config["site_dir"], "search.json").write_text(json.dumps(_search, ensure_ascii=False), encoding="utf-8")
