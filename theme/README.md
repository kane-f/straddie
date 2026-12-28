# Shared design

The look of both guest guides: the public one (`straddie`) and the one at the
house (`straddie-house`). This folder in `straddie` is the original. Change it
here, then run `scripts/sync_theme.sh` in `straddie-house` to copy it across.
Never edit the copy.

- `lookout.css`: colours, type, and every shared part (cards, tiles, buttons, tabs)
- `site.js`: photo viewer, search, and opening a card from a link
- `main.html`, `404.html`, `icons.html`: page layout and icons
- `hooks.py`: turns each `##` heading of a page into a card, gives each `???`
  card a link of its own, and loads `data/*.yml` for the layouts
- `fonts/`: Barlow Condensed, Nunito Sans, and Yellowtail, all under the
  [SIL Open Font License](https://openfontlicense.org/)

Anything only one site needs goes in that site's `layouts/` and `docs/assets/`.

## Colours

| Name | Value | Use |
| --- | --- | --- |
| Paper | `#fdf0d0` | Page background |
| Card | `#fff8e6` | Cards |
| Ink | `#0e3448` | Text and the tab bar |
| Ocean | `#08628e` | Buttons and links |
| Poster red | `#b91c14` | Titles, warnings, and "off" buttons |
| Sun | `#ffd45c` | Lights that are on, nothing else |

## Page settings

| Setting | What it does |
| --- | --- |
| `title` | The poster title |
| `image` | Header photo, from `docs/`. Without one, the header is the blue sunburst |
| `band`, `color` | The strip under the header, and its colour |
| `back` | Where the back button goes: `{name: House, url: ""}` |
