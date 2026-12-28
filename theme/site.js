"use strict";
{
const $ = id => document.getElementById(id), base = document.body.dataset.base.replace(/\/?$/, "/");
const el = (tag, props, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };

// A link to a card that opens: open it, then go there.
function reveal() {
  const t = location.hash && $(decodeURIComponent(location.hash.slice(1)));
  if (t && t.tagName === "DETAILS") { t.open = true; t.scrollIntoView(); }
}
addEventListener("hashchange", reveal); reveal();

// Photo viewer
const photos = [...document.querySelectorAll(".photo-grid img")];
if (photos.length) {
  const img = el("img", {alt: ""}), words = el("p"), box = el("dialog", {id: "viewer"});
  let set = [], at = 0;
  const show = d => { at = (at + d + set.length) % set.length; img.src = set[at].getAttribute("src"); img.alt = words.textContent = set[at].alt; };
  const b = (text, fn) => el("button", {type: "button", onclick: fn}, text);
  box.append(img, words, el("div", {className: "row"}, b("Previous", () => show(-1)), b("Close", () => box.close()), b("Next", () => show(1))));
  box.addEventListener("click", e => { if (e.target === box) box.close(); });
  box.addEventListener("keydown", e => { if (e.key === "ArrowLeft") show(-1); if (e.key === "ArrowRight") show(1); });
  document.body.append(box);
  for (const p of photos) {
    const open = () => { set = [...p.closest(".photo-grid").querySelectorAll("img")]; at = set.indexOf(p); show(0); box.showModal(); };
    p.tabIndex = 0; p.setAttribute("role", "button"); p.addEventListener("click", open);
    p.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(); } });
  }
}

// Search
if ($("search-open")) {
  let index;
  const find = () => {
    const words = $("q").value.toLowerCase().split(/\s+/).filter(Boolean), out = $("found");
    if (!words.length || !index) return out.replaceChildren();
    const score = i => { let n = 0; for (const w of words) { const t = i.t.toLowerCase(), p = i.p.toLowerCase(), x = i.x.toLowerCase(), s = (t.includes(w) ? 10 : 0) + (p.includes(w) ? 4 : 0) + (x.includes(w) ? 2 : 0); if (!s) return 0; n += s; } return n; };
    const hits = index.map(i => [score(i), i]).filter(h => h[0]).sort((a, b) => b[0] - a[0]).slice(0, 12);
    out.replaceChildren(...hits.map(([, i]) => el("a", {className: "tile", href: base + i.u}, el("div", {}, el("b", {}, i.t), el("small", {}, i.p === i.t ? i.x.slice(0, 70) : i.p)))));
    if (!hits.length) out.append(el("p", {className: "sub"}, "Nothing found. Try a simpler word."));
  };
  $("search-open").addEventListener("click", async () => {
    $("search").showModal(); $("q").focus();
    try { index = index || await (await fetch(base + "search.json")).json(); find(); } catch { $("found").textContent = "Search isn’t working right now."; }
  });
  $("q").addEventListener("input", find);
  $("search").addEventListener("click", e => { if (e.target === $("search") || e.target.closest("a")) $("search").close(); });
}
}
