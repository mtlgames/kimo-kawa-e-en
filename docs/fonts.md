# Fonts

Every font or glyph sheet the build reads ends up inside the released patch, so its licence must allow that. One row
per file; a font with no known licence doesn't go into a release.

| File | Source (URL, version) | Licence | Redistributable in a patch | Used for | Changes made |
|---|---|---|---|---|---|
| `fonts/vwf_11px.png` | Drawn for this project (`tools/font_en.py`) | MIT (same as repo) | yes | Proportional 11×11 px 1bpp ASCII (`0x20..0x7E`) VWF inserted into `LC12.NFTR` (and tiny <=11 px graphics labels) | Custom bitmap font (8 px cap height, 6 px x-height, 2 px descender) |
| `fonts/PT_Sans-Web-Regular.ttf` | Google Fonts (`github.com/google/fonts/ofl/ptsans`) | SIL OFL 1.1 (`fonts/OFL-PTSans.txt`) | yes | Tutorials, warning/save screens, credits, descriptions | Unmodified |
| `fonts/PT_Sans-Web-Bold.ttf` | Google Fonts (`github.com/google/fonts/ofl/ptsans`) | SIL OFL 1.1 (`fonts/OFL-PTSans.txt`) | yes | UI labels, headings, menus, credits titles, speech bubbles | Unmodified |
| `fonts/PT_Sans-Narrow-Web-Regular.ttf` | Google Fonts (`github.com/google/fonts/ofl/ptsansnarrow`) | SIL OFL 1.1 (`fonts/OFL-PTSansNarrow.txt`) | yes | Compact descriptions and narrow credits rows | Unmodified |
| `fonts/PT_Sans-Narrow-Web-Bold.ttf` | Google Fonts (`github.com/google/fonts/ofl/ptsansnarrow`) | SIL OFL 1.1 (`fonts/OFL-PTSansNarrow.txt`) | yes | Compact menu buttons, tabs, gauge labels, minigame HUDs | Unmodified |
| `fonts/VarelaRound-Regular.ttf` | Google Fonts (`github.com/google/fonts/ofl/varelaround`) | SIL OFL 1.1 (`fonts/OFL-VarelaRound.txt`) | yes | Rounded anime UI buttons, character plates, speech-bubble CGs | Unmodified |
| `fonts/Baloo2[wght].ttf` | Google Fonts (`github.com/google/fonts/ofl/baloo2`) | SIL OFL 1.1 (`fonts/OFL-Baloo2.txt`) | yes | Rounded bold display titles and minigame banners | Unmodified |
| `fonts/Anton-Regular.ttf` | Google Fonts (`github.com/google/fonts/ofl/anton`) | SIL OFL 1.1 (`fonts/OFL-Anton.txt`) | yes | High-impact shout/result banners | Unmodified |
| `fonts/PatrickHand-Regular.ttf` | Google Fonts (`github.com/google/fonts/ofl/patrickhand`) | SIL OFL 1.1 (`fonts/OFL-PatrickHand.txt`) | yes | Handwritten note (`adv_bg_43`) and chalkboard (`adv_cg_60`) | Unmodified |
