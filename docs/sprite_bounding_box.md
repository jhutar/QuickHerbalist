# Choosing sprite bounding boxes with inspect-sprites

`inspect-sprites` is a standalone CLI that reports, in rows and columns,
how much of a sprite frame is transparent. It computes the tight bounding
box of visible pixels plus per-row / per-column visible-pixel counts, so
an agent can decide on a bounding box for a `sprites.atlas` region
instead of guessing.

The tool does **not** read `sprites.yaml` or `sprites.atlas` — it only
looks at image pixels. Everything it needs is passed on the command line.

## Usage

```bash
uv run inspect-sprites IMAGE [options]
```

Options:

| Option | Meaning |
| --- | --- |
| `--frame-size WxH` | Split the image into a row-major grid of `WxH` frames (image must divide evenly). |
| `--region X,Y,W,H` | Inspect one sub-rectangle instead of the whole image (mutually exclusive with `--frame-size`). |
| `--alpha-threshold N` | Pixels with alpha `<= N` count as transparent (default `0`). |
| `--nonzero-only` | Text output: omit all-transparent rows/columns. |
| `--json` | Machine-readable output (full data, safest for agents). |

`--frame-size` is the mode for sprite sheets with multiple frames;
`--region` for checking a single area. Without either, the whole image
is one frame.

## What the output means

Every coordinate is **region-relative**: row 0 / column 0 is the top-left
corner of the inspected frame (or region). Per frame the tool prints:

- `region` — the inspected `[x, y, w, h]` in image coordinates;
- `visible_pixels` — how many pixels have alpha above the threshold;
- `tight_box` — `[x, y, w, h]` of the visible area inside the frame
  (`null` when the frame is fully transparent);
- `row_counts` / `col_counts` — visible-pixel counts per row / per column.

Example — a hero sprite sheet with three 64x64 frames:

```text
hero.png: 192x64, alpha threshold 0
frame 0: region [0,0 64x64] visible 1984 px tight_box [16, 1, 32, 62]
  rows: 0 0 ... 1 32 32 ... 32 1 0 ...
  cols: ...
frame 1: region [64,0 64x64] visible 2280 px tight_box [13, 2, 38, 60]
frame 2: region [128,0 64x64] visible 1953 px tight_box [16, 0, 31, 63]
```

A `tight_box [x, y, w, h]` is exactly the `[x, y, w, h]` tuple the atlas
wants, but relative to the frame — add the frame origin (`region[0]`,
`region[1]`) to get image coordinates.

## Recipe: one bounding box that works for all frames of an animation

Frames of one sprite should share size and stay centered, otherwise the
figure "jitters" while animating. Given the per-frame tight boxes:

1. Gather each frame's tight box from the output.
2. Union: take `max(w)`, `max(h)`, and the widest left/right and
   top/bottom extents across all frames.
   In the example: widths `32, 38, 31` → `w = 38`; heights `62, 60, 63`
   → `h = 63`; left margins `16, 13, 16` → `x = 13`; right margins
   `64 - (16+32), 64 - (13+38), 64 - (16+31)` → takes the largest, so
   the box is `[13, ..., 38, ...]` for every frame.
3. Center it: the union box must sit around the same spot in every
   frame. Unions of tight boxes usually already align if the sprite does
   not move much between frames; if not, recenter each frame's box so
   its center matches the union center, then clamp to the frame bounds:
   `x = clamp(cx - w // 2, 0, frame_w - w)`, same for `y`.
4. Write one atlas region per frame at frame origin + box offset, e.g.
   `[13, 0, 38, 63]` for frame 0 of the example, then verify with
   `SpriteConfig.validate` (see `docs/add_new_sprite.md`).

Per-row / per-column counts are there for the harder cases: verifying
symmetry around the intended center, or spotting a stray pixel or
antialiasing fringe that `tight_box` would otherwise include. Use
`--alpha-threshold` to ignore faint pixels (e.g. soft shadow edges).

## Notes

- Partial alpha counts as visible (`alpha > threshold`). Antialiased
  edges therefore extend the box by design.
- When frames sit in a sheet, `--frame-size` must divide the image
  exactly; otherwise the tool errors out — crop the sheet first.
- Prefer `--json` when feeding output into further tooling; the text
  format is for quick eyeballing.
