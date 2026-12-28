# The Lookout Beach House — public guide

A mobile-first guide for guests planning their stay at The Lookout Beach House, Point Lookout, North
Stradbroke Island — built with [MkDocs](https://www.mkdocs.org/) and our own theme in `theme/`, hosted as a
static site on GitHub Pages.

It covers what guests need **before they arrive**: check-in, getting here, what
to bring, and what the house is like. It's published at
<https://straddie.link/>.

Everything for guests **already at the house** (rooms, appliances, the island,
emergency contacts, checkout) is in the house guide, a separate private repo,
`straddie-house`. That one opens only on the house network, at
`stay.straddie.link`.

Keep drafting notes and open questions out of `docs/`, as everything there is
public. Put them in the pull request instead.

## Repository structure

```
.
├── docs/                  # Site content (source of truth)
│   ├── index.md           # Welcome
│   ├── before-you-come/   # Check-in, parking, what to bring, house rules
│   ├── getting-here/      # Ferries and transport
│   ├── house/             # Short overview of the house
│   ├── gallery/           # Photo gallery
│   └── assets/images/     # Images referenced from docs/ and the plaques
├── plaques/               # Room plaques, linking to the house guide
├── tv-posters/            # Pictures for the Frame TVs
├── tools/skills/          # Specs for the AI skills that maintain this repo
├── scripts/               # check_content.py — link/heading validation
├── ingest/                # Drop source documents here (gitignored)
├── theme/                 # The look of both guides (see theme/README.md)
├── layouts/               # The welcome page's layout
├── .github/workflows/     # Build + deploy to GitHub Pages
├── mkdocs.yml
└── requirements.txt
```

## Local development

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
mkdocs serve
```

Then open <http://127.0.0.1:8000>. Pages reload as you edit.

To check content quality (broken links, missing headings) the same way CI
does:

```bash
python scripts/check_content.py
```

To build the static site into `site/` and check its links (matches what CI
publishes):

```bash
mkdocs build --strict
python theme/check_site.py
```

## The shared look

`theme/` is the one design both guides use, and this repo is its home. Change it
here, then run `scripts/sync_theme.sh` in `straddie-house` to copy it across.

## Content workflow

1. **Never commit directly to `main`.** Create a branch, make changes, open
   a PR. See `CLAUDE.md`.
2. Content lives entirely in `docs/` as Markdown with YAML front matter
   (`title`, `description`, `section`, `tags`, `last_reviewed`, `source`,
   `status`). `status` is one of `draft`, `review`, `published`.
3. Merging to `main` triggers `.github/workflows/deploy.yml`, which
   validates the content, builds the site, and deploys it to GitHub Pages.

## Adding real content (the ingestion workflow)

This is designed so that maintaining the guide is eventually as simple as:

> Drop a document into `ingest/` → review the proposed changes → merge →
> the guide updates.

- `ingest/` is **gitignored** — nothing in it is ever committed. It's a
  local working folder for dropping source material (existing guides,
  appliance manuals, photos) before it's turned into reviewed Markdown
  under `docs/`.
- The intended pipeline and the skills that run it (content ingestion,
  classification, merging, manual summarising, image processing,
  navigation updates, quality checks, and a final human-readable review
  report) are specified in [`tools/skills/`](tools/skills/README.md).
- Nothing from `ingest/` is published without a human reviewing the
  resulting PR — see the Content Reviewer skill.

Ingestion isn't wired up yet.

## Rules

See [`CLAUDE.md`](CLAUDE.md) for the working agreements this repo follows
(branch/PR workflow, no secrets committed — this repo is public).
