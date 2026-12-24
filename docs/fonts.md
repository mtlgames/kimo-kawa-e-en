# Fonts

Every font or glyph sheet the build reads ends up inside the released patch, so its licence must allow that. One row
per file; a font with no known licence doesn't go into a release.

| File | Source (URL, version) | Licence | Redistributable in a patch | Used for | Changes made |
|---|---|---|---|---|---|
| `fonts/vwf_11px.png` | Drawn for this project (`tools/font_en.py`) | MIT (same as repo) | yes | Proportional 11×11 px 1bpp ASCII (`0x20..0x7E`) VWF inserted into `LC12.NFTR` | Custom bitmap font (8 px cap height, 6 px x-height, 2 px descender) |
