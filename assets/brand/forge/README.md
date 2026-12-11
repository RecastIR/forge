# Forge visual identity

Use [the full-color mark](forge-mark.svg) on Graphite and [the dark monochrome mark](forge-mark-monochrome-dark.svg) on light surfaces. For application launchers and favicons, use the [square icon](forge-icon.svg). Scale the three components together and keep both gaps open.

[![Forge reference approximation, reconstruction, applications, construction and icon sizes](contact-sheet.png)](contact-sheet.png)

## Choose an asset

| File | Canvas | Use |
| --- | --- | --- |
| [forge-master.svg](forge-master.svg) | 356 × 414, transparent | Canonical editable source |
| [forge-mark.svg](forge-mark.svg) | 356 × 414, transparent | Full color on a dark host surface |
| [forge-mark-dark.svg](forge-mark-dark.svg) | 438 × 474, Graphite | Full color with a fixed background |
| [forge-mark-light.svg](forge-mark-light.svg) | 438 × 474, white | Graphite with a fixed white background |
| [forge-mark-monochrome-dark.svg](forge-mark-monochrome-dark.svg) | 356 × 414, transparent | Graphite on light surfaces |
| [forge-mark-monochrome-light.svg](forge-mark-monochrome-light.svg) | 356 × 414, transparent | Titanium on dark surfaces |
| [forge-icon.svg](forge-icon.svg) | 480 × 480, Graphite | Square application icon |
| `forge-icon-{size}.png` | Square, Graphite | [16](forge-icon-16.png), [32](forge-icon-32.png), [64](forge-icon-64.png), [128](forge-icon-128.png), [256](forge-icon-256.png), [512](forge-icon-512.png) and [1024](forge-icon-1024.png) px |
| [construction.svg](construction.svg) | 960 × 736 | Dimensions, alignment and cuts |
| [palette.svg](palette.svg) | 960 × 376 | sRGB color reference |
| [contact-sheet.png](contact-sheet.png) | 1600 × 1552 | Comparison and review evidence |

## Color and contrast

| Color | sRGB | Meaning | Component | Contrast on Graphite |
| --- | --- | --- | --- | --- |
| Graphite | `#171A21` | Foundation | Background | — |
| Steel | `#929CA9` | Components | Vertical stem | 6.26:1 |
| Titanium | `#D5DAE0` | Structure | Upper arm | 12.38:1 |
| Ember | `#EF914D` | Transformation | Middle arm | 7.32:1 |

Titanium has only 1.41:1 contrast on white. The light-background asset therefore uses Graphite for all three components, yielding 17.41:1 on white. White is the presentation surface. Keep the four identity colors unchanged.

## Construction

The origin is the upper-left corner of the mark. Coordinates increase rightward and downward on a two-unit grid. The stem shares the upper arm’s left edge. The stem and middle arm start on the same horizontal line.

| Object ID | Origin | Dimensions in units |
| --- | --- | --- |
| `titanium-upper` | (0, 0) | 356 across the top, 284 across the base, 114 high |
| `steel-stem` | (0, 146) | 118 wide, 268 high |
| `ember-middle` | (150, 146) | 140 across the top, 68 across the base, 114 high |

Both arms end in a straight cut running 72 units left over a drop of 114 units, or 57.72° from horizontal. The horizontal and vertical clearances are each 32 units. The shared cut, repeated arm height and open gaps form the reusable vocabulary.

The comparison uses the supplied approximate coordinates on a 438 × 474 canvas. The original raster was unavailable. Relative to those coordinates, the mark width changes from 357 to 356 and the height stays at 414. The cuts change from 70 and 75 to 72 units. Both gaps increase from 31 to 32. The stem changes from 119 × 269 to 118 × 268 and the middle arm’s top width and height change from 141 × 115 to 140 × 114.

Transparent marks fit the artwork bounds. The two background variants center the mark with 41 units on each side and 30 above and below. The icon has 62 units on each side, 36 above and 30 below. The three-unit downward offset balances the broad upper arm and aligns its lower edge with a pixel boundary at 16 px. Each gap spans just over one pixel at that size.

## Editing and export

Open `forge-master.svg` in a vector editor. Its two closed paths and one rectangle are individually selectable by ID. Inkscape 1.4 verified independent selection. Adobe Illustrator was unavailable, so native AI authoring and Illustrator import remain unverified.

Edit the master first. Copy its three elements unchanged into each derivative, replacing only the fills for single-color versions. Set the SVG viewBox to `0 0 356 414` for transparent marks, `-41 -30 438 474` for background variants or `-62 -36 480 480` for the icon. Place any background rectangle behind the components across the full viewBox. Refresh the construction diagram and contact sheet after changes.

Export each PNG directly from the square SVG. From this directory, with Inkscape available, run

```sh
for size in 16 32 64 128 256 512 1024
do
  inkscape forge-icon.svg --export-width="$size" --export-filename="forge-icon-$size.png"
done
```

Inspect the 16 and 32 px exports at actual size. Check for a continuous Graphite gap in both directions and a distinct Ember arm. Compare the transparent variants on their intended surfaces and check that the component outlines coincide.
