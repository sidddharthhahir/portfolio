# Siddharth Ahir: portfolio

A single-page portfolio for an AI engineer in Berlin. It's hand-written HTML, CSS and JavaScript, with no framework and no build step. Open `index.html` through any static server and it works.

## Run it

```bash
python3 -m http.server 8000      # then open http://localhost:8000
```

## Test it

```bash
pip install playwright && playwright install chromium
python3 tests/run_tests.py            # 16 tests: file checks + real-browser checks
python3 tests/run_tests.py --static   # file checks only (no browser)
```

Node.js is used only to syntax-check the inline scripts. See `tests/run_tests.py` for what each test covers.

## Files

| Path | What it is |
|---|---|
| `index.html` | The whole site: markup, styles, scripts, English/German text and the chat assistant's knowledge |
| `js/` | GSAP, ScrollTrigger and Lenis, self-hosted and unmodified |
| `fonts/` | Self-hosted web fonts (no Google Fonts requests) |
| `shots/` | Project screenshots used in the case studies |
| `hero_room*` | The hero room photo (lamp on/off, three sizes) and its depth map for the parallax |
| `hero_screen.webp`, `desk_scene.webp`, `chair_front.webp`, `person.webp` | Layers for the hero monitor and the desk scene |
| `og.jpg` | Link-preview image |
| `Siddharth_Ahir_Resume.pdf` | The CV behind both "CV" buttons |
| `tests/run_tests.py` | Regression tests |

## How `index.html` is organised

The page reads top to bottom in the same order as the sections:

`#top` hero → `#about` → `#eye` → `#experience` (Firmway) → `#work` (projects) → `#how` (four habits) → `#skills` → `#education` → `#desk` (chat assistant) → `#contact`

Content you are most likely to edit lives in a few JavaScript constants:

| Constant | Holds |
|---|---|
| `PROJ` | The three projects: card text, case study, screenshots, stats, live-demo and repo links |
| `SKILLS` | The skills grid, and which project each skill links to |
| `KB` | The chat assistant's knowledge: one entry per fact, each tagged with its source (CV, reference letter, project) |
| `DE` | German translations: exact English text → German. Values must be unique |
| `A_DE`, `T_DE` | German versions of the assistant's answers and topic titles |

Shared helpers are defined once in the first `<script>` in `<head>`:
- `NARROW(n)`: phone/tablet layout test
- `REDUCED_MOTION`
- `clamp01(x)`
- `easeInOutCubic(t)`

## Behaviour worth knowing

- **Same look on every computer screen.** All sizes are written as `calc(N*var(--u))`. On desktops `--u` scales with the window width, so the layout never switches to the phone version just because a window is narrow. Only touch devices, or windows under 600 px, get the phone layout.
- **Languages.** English is the source text. German is applied by swapping text nodes through `DE`, and the choice is remembered in `localStorage`.
- **Reduced motion.** With the system setting on, the intro, the smooth scroll, the eye blink and zoom, and card gliding are all switched off.
- **No tracking.** The site loads no analytics and sets no cookies. The only outside requests are light "wake-up" pings to the live demos (Vercel/Render) when the projects section comes into view, as described in the privacy notice.
- **Chat assistant.** It answers from `KB`. When the page runs inside Claude, it can also phrase answers with the model. Anything a visitor types is shown as text, never as HTML.

## Deploy

It's a static site: upload the folder as-is (for example to Vercel with no framework preset). Before going public, fill in the Impressum address in both languages (search for `Impressum`).
