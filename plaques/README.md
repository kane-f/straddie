# Room plaques

A 5x7" plaque for each room: a photo, the room's name, and a QR code that opens
the room's page in the house guide. They use the same poster style as the guest
guides, with the fonts and colours from [`theme/`](../theme/README.md).

They're for printing only. `mkdocs build` doesn't publish them.

## Make them

Needs a Mac with Google Chrome.

```bash
pip install -r plaques/requirements.txt
python3 plaques/generate.py kitchen     # one room
python3 plaques/generate.py --all       # every room
python3 plaques/generate.py --list      # the room names to use
```

They're saved in `plaques/output/` as 1500x2100px PNGs, which is 5x7" at 300 DPI.

## Change a room

Edit `plaques/rooms.yml`, then make that room again. Keep each title and colour
the same as in the house guide, so the plaque matches the page it opens.

## Touch up a photo

The plaques use touched-up copies in `plaques/photos/`: straighter walls, better
light, and truer colours. Nothing is added to or removed from a room, and the
untouched photos are kept in git. To redo one, or after changing `original` in
`rooms.yml`:

```bash
pip install opencv-python-headless scipy
python3 plaques/touch_up.py kitchen
python3 plaques/generate.py kitchen
```

The settings for each photo are at the top of `touch_up.py`. The plaque's title
covers the bottom left, so keep the best part of the room above it.

## The QR codes

The QR codes open `stay.straddie.link`, which only works on the house Wi-Fi, so
each plaque says to join it first.

## The Wi-Fi plaque

```bash
cp plaques/wifi.example.yml plaques/wifi.local.yml
# put the real network name and password in plaques/wifi.local.yml
python3 plaques/generate.py --wifi
```

**Never commit `wifi.local.yml` or `output/wifi.png`.** This repo is public, and
the picture shows the password. Git ignores both.

## Print them

- Order 5x7" photo prints. Choose matte, because glare can stop a QR code scanning.
- Any 5x7" frame works. The cream edge is there for the frame to cover.
