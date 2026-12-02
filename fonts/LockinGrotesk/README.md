# Lockin Grotesk

A wide geometric grotesque family: 6 weights with matching italics (12 styles).

| Weight | Upright | Italic |
|---|---|---|
| 300 | Light | Light Italic |
| 400 | Regular | Italic |
| 500 | Medium | Medium Italic |
| 600 | SemiBold | SemiBold Italic |
| 700 | Bold | Bold Italic |
| 900 | Black | Black Italic |

![specimen](specimen.png)

## Install
- **Desktop (Windows/macOS/Figma/Canva):** install every file in `ttf/`.
- **Web:** use the files in `woff2/`:

```css
@font-face { font-family: "Lockin Grotesk"; src: url(woff2/LockinGrotesk-Black.woff2) format("woff2"); font-weight: 900; font-style: normal; }
/* repeat for each style */
```

## Origin and license
Derived from [Archivo](https://github.com/Omnibus-Type/Archivo) (SIL Open Font License 1.1).
The width axis was extrapolated past Archivo's widest setting (about 136% vs 125%), spacing was tightened, and the family was renamed.
Free for personal and commercial use under the OFL (see `OFL.txt`). You can't sell the font files on their own.

Rebuild: `python3 build.py 0.45` (needs `fonttools`; put the Archivo variable fonts in `src/`). The number sets how much extra width is added.
