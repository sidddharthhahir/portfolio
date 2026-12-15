# Portfolio code audit: v1 → v1.1

**Scope:** `index.html` and its assets: 1 HTML file with 33 `<style>` blocks and 11 inline scripts (10 after the analytics script was removed), plus self-hosted GSAP, ScrollTrigger and Lenis. Line numbers refer to **v1** (published version `1797259801-2cb0`). The full change set is in `audit/CHANGES.diff`.

**Method:**
- **Static checks:** ESLint on all inline scripts together, `node --check` per block, reference checks (ids, assets, fonts, CSS selectors), and German dictionary checks.
- **Runtime checks:** Playwright stress tests at 1440, 390, 800 and 2560 px, including deep links, the chat, the keyboard, resizing, dialogs and the lightbox.
- **Equivalence checks:** every element's computed style, page text and accessibility labels compared against v1 in English and German.

**Result:** 5 bugs fixed; 0 visual changes; about 36 KB less HTML (295 KB → 260 KB); 2 unused files removed; 16 automated tests added.

---

## 1. Bug detection

### B1: Opening a second case study while the first is closing closes it again
**Location:** `closeCase()`, line 1150. This bug was already in v1.

`closeCase` removes the `open` class on a 600 ms timer that is never cancelled. If you close Madhav and click Pulse within 0.6 s, the URL becomes `#cs-pulse`, but the old timer then closes the new sheet.

```diff
-function openCase(id,push=true){const p=PROJ.find(x=>x.id===id);if(!p||!p.cs)return;const c=p.cs;
+function openCase(id,push=true){const p=PROJ.find(x=>x.id===id);if(!p||!p.cs)return;clearTimeout(closeCase.timer);const c=p.cs;
 ...
-  setTimeout(()=>{cs.classList.remove('open');document.documentElement.style.overflow='';if(lenis)lenis.start()},600)}
+  // finish closing after the slide-out; openCase cancels this if another study opens in the meantime
+  closeCase.timer=setTimeout(()=>{cs.classList.remove('open');document.documentElement.style.overflow='';if(lenis)lenis.start()},600)}
```

**Test:** `reopen_during_close_animation`. It fails on v1 and passes now.

### B2: Keyboard scrolling and the "open at top" reset never reach the smooth scroller
**Location:** lines 2086 and 2108; `let lenis` is declared at line 1271.

`lenis` is declared inside the main script's private scope. The keyboard script and the scroll-reset script check `typeof lenis!=='undefined'`, which is always false. The bug was silent: PageDown, Home and the reset all fell back to native scrolling and bypassed Lenis.

```diff
-lenis=new Lenis({lerp:.13,smoothWheel:true,wheelMultiplier:1.15,touchMultiplier:1.4});
+lenis=new Lenis({lerp:.13,smoothWheel:true,wheelMultiplier:1.15,touchMultiplier:1.4});window.__lenis=lenis;
-const L=(typeof lenis!=='undefined'&&lenis&&lenis.scrollTo)?lenis:null,
+const L=(window.__lenis&&window.__lenis.scrollTo)?window.__lenis:null,
-if(typeof lenis!=='undefined'&&lenis&&lenis.scroll>0)lenis.scrollTo(0,{immediate:true,force:true})
+const L=window.__lenis;if(L&&L.scroll>0)L.scrollTo(0,{immediate:true,force:true})
```

**Test:** `keyboard_scrolling_uses_smooth_scroller`.

### B3: `veil` resolved through the browser's implicit id-to-global lookup
**Location:** line 1248.

The code relied on the browser exposing `id="veil"` as `window.veil`. That breaks silently if any script ever declares a `veil` variable.

```diff
-  const scr=$('#scrOv'),clk=$('#clk');
+  const scr=$('#scrOv'),clk=$('#clk'),veilEl=$('#veil');
-    veil.style.opacity=(clamp...)
+    veilEl.style.opacity=(clamp01((p-.35)/.6)*.65).toFixed(3)}
```

My first fix declared `veilEl` after the function that uses it. That froze the intro loader, and the baseline comparison caught it before anything was published. The version above declares it with the block's other elements.

### B4: Duplicate keys in the chat's synonym maps
**Location:** lines 1457 and 1520.

`kosten:'cost'` appeared twice in the same map, and `weakness:` appeared twice with different targets (`'reference'` and `'how soft'`). The later key silently won. I kept the behaviour that was actually live, `how soft`, and removed the dead duplicates.

```diff
-...,chatbot:'chatbot',zitate:'citations',kosten:'cost'};
+...,chatbot:'chatbot',zitate:'citations'};
-strength:'reference',weakness:'reference',feedback:'reference'
+strength:'reference',feedback:'reference'
```

### B5: Click tracking could never report which case study a link was in
**Location:** line 2149, inside the GoatCounter script.

`window.csCur` is always `undefined`, because `csCur` is a `let` in another scope. This was fixed by removing GoatCounter (§5).

### Checked and found OK
- Visitor input in the chat is shown as text, never as HTML. A test sends `<img src=x onerror=…>`.
- Unknown deep links (`#cs-nope`, `#doesnotexist`) cause no errors.
- No horizontal overflow at 390, 800, 1440 or 2560 px.
- No page errors after rapid resizing, 60 Tab presses, the lightbox arrows past the ends, and EN↔DE switching four times.

---

## 2. Dead code removal

### Safe to delete: removed

| Item | v1 location | Why it was dead |
|---|---|---|
| ASCII portrait: `build()`, `drawPortrait()`, `DCH`, pointer and resize observers | 1296–1345 | `build()` began with `return;` and was commented "retired: the hero is a real photo now" |
| `hero_mask.webp` download plus the file | 1345 | Fetched only for the retired portrait. It cost a 14 KB request on every visit |
| `<canvas id="por" hidden>` | 325 | Canvas for the retired portrait |
| `pFade` scroll trigger, `introT0` reset, `if(false&&porVis)…` in the frame loop, `lastP` | 1921, 1684, 1682 | Hooks for the retired portrait |
| `scramble()` and `SCR`, plus the `data-scr` attributes | 1349, 312 | Never called |
| `if(false){…}` hero tilt | 1913 | Disabled block |
| `MINI` and `false&&MINI.map(…)` | 1067, 1083 | Always empty and never rendered |
| `SLASH`, `TSUB` constants | 1076, 1084 | Never read |
| Unused locals: `ready`, `cur`, `cs` (×2), `pick`, `G` | 1712, 1789, 1375, 1388, 1880 | Assigned, never read |
| Project fields `badge`, `pts`, `tags`, `hard` (×3 projects) | 1034–1062 | Nothing renders them. `d` and `big` are kept as the fallback for a future project without a case study |
| 80 German dictionary entries | `DE`, line 1448 | Their English text no longer exists on the page. 6 entries that look unused are kept because they are built at runtime (`Open the ${p.t} case study`, `${p.t} screenshot`) |
| 94 CSS rules and 96 selectors | 33 style blocks | Their classes or ids appear nowhere in the markup or scripts. For example: `.mini`, `.badge`, `.slashes`, `.doodle`, `.hscene`, `.cta`, `.soc`, `#traceCv` |
| 59 CSS declarations | — | Always overridden by a later rule with the same selector and property |
| `@font-face` "Hand" plus `fonts/caveat-latin-500-normal.woff2` | style block 1 | The font is never used |

### Experimental code that is still in use: kept

- The `wakejs` script pings the live demos when the projects scroll into view. It's blocked inside claude.ai, but it works on your own domain.
- The `window.claude` / `sampleFn` path in the chat lets the model phrase answers when the page runs inside Claude. It falls back to the knowledge base everywhere else.
- `LITE` mode on low-power phones, the canvas desk figure, the eye and the swarm are all live.

---

## 3. Wiring verification

| Check | Result |
|---|---|
| Every `$('#id')` / `getElementById` target exists in the markup | ✅ 0 missing |
| Every local `src`/`href`/`srcset`/`url()` file exists | ✅ 0 missing |
| Both CV buttons → `Siddharth_Ahir_Resume.pdf`, served as a real PDF | ✅ |
| `[data-cs]` links → `openCase` for all 3 projects, in EN and DE; `#cs-*` deep links | ✅ |
| Mobile menu opens, and closes after choosing a section | ✅ |
| Legal dialogs (`[data-legal=imp|ds]`) open and close | ✅ |
| Language switch re-translates open case studies, the gallery and the lightbox | ✅ (now one `translateAfter` helper; see §4) |
| Keyboard scrolling → Lenis | ❌→✅ (B2) |
| Case-study close → reopen | ❌→✅ (B1) |
| No orphaned modules: GSAP, ScrollTrigger and Lenis are all used | ✅ |

---

## 4. Duplication removal

Shared helpers are now defined once, in the first `<head>` script, next to the existing `NARROW()`:

```js
/* Shared helpers, used by every script on the page. */
// phone/tablet layout: narrow AND touch (or genuinely tiny). Desktop windows keep the desktop layout at any width.
window.NARROW=function(n){…};
// the visitor's device asks for less motion
window.REDUCED_MOTION=(()=>{try{return matchMedia('(prefers-reduced-motion: reduce)').matches}catch(e){return false}})();
window.clamp01=x=>x<0?0:x>1?1:x;
window.easeInOutCubic=t=>t<.5?4*t*t*t:1-Math.pow(-2*t+2,3)/2;
```

| Duplicate | Copies | Now |
|---|---|---|
| `Math.min(1,Math.max(0,x))` | 6 | `clamp01(x)` |
| easeInOutCubic written inline | 3 | `easeInOutCubic(t)` |
| `matchMedia('(prefers-reduced-motion: reduce)').matches` | 4 scripts | `REDUCED_MOTION` |
| Four near-identical function wrappers adding German translation | 4 | one helper, shown below |

```diff
-{const oc=openCase,gs=galShow,ol=openLb,ls=lbStep;
-  openCase=function(...a){oc(...a);if(LANG==='de')applyLang($('#cs'))};
-  galShow=function(...a){gs(...a);if(LANG==='de')applyLang($('#csCap').parentNode)};openLb=function(...a){ol(...a);if(LANG==='de')applyLang($('#zb'))};
-  lbStep=function(...a){ls(...a);if(LANG==='de')setTimeout(()=>applyLang($('#zb')),20)}}
+// case-study sheet, gallery and lightbox render in English; in German mode translate them right after they render
+{const translateAfter=(fn,root,delay=0)=>function(...a){const r=fn(...a);
+    if(LANG==='de'){const go=()=>applyLang(typeof root==='function'?root():$(root));delay?setTimeout(go,delay):go()}return r};
+  openCase=translateAfter(openCase,'#cs');
+  galShow=translateAfter(galShow,()=>$('#csCap').parentNode);
+  openLb=translateAfter(openLb,'#zb');
+  lbStep=translateAfter(lbStep,'#zb',20)}
```

In CSS, 59 declarations were overridden by a later identical selector; they were removed (§2). The remaining similar-looking rules differ by media query or state, so they are not duplicates.

---

## 5. GoatCounter removal

| Trace | v1 location | Action |
|---|---|---|
| `<script id="stats">` loader (`gc.zgo.at/count.js`, `GC_CODE`, click listener) | 2140–2150 | Removed |
| `data-gc="post-1/2/3"` on the three post cards | 643 | Removed |
| Privacy notice "Visitor statistics" (EN) | 1006 | Removed |
| Privacy notice "Besucherstatistik" (DE) | 982 | Removed |
| Config, environment variables, imports, README mentions | — | There were none |

**Confirmed nothing depends on it:**
- A search for `goatcounter|zgo|GC_CODE|data-gc|Visitor statistics|Besucherstatistik` finds nothing.
- No other script read `data-gc`.
- The privacy notice's remaining sections (hosting, no cookies, live demos) are still accurate.

**Test:** `no_analytics_left`.

**Your action, outside the code:** delete the site on goatcounter.com if you no longer want the account.

---

## 6. Regression testing

**Run:** `python3 tests/run_tests.py`. The result is 16/16 passed on v1.1.

| # | Test | Expected result |
|---|---|---|
| 1 | `inline_js_parses` | Every inline script passes `node --check` |
| 2 | `no_analytics_left` | No GoatCounter strings anywhere |
| 3 | `local_assets_exist` | Every referenced local file exists |
| 4 | `german_dictionary_valid` | `DE` parses, no duplicate German values, exactly 2 CV links |
| 5 | `shared_helpers_defined_once` | Each helper is defined once; the reduced-motion query appears once |
| 6 | `loads_without_errors_at_all_sizes` | 1440, 390 (touch), 2560 and 800 px: no page errors, no horizontal overflow |
| 7 | `language_roundtrip` | EN → DE changes the page; EN → DE → EN returns identical text |
| 8 | `case_studies_open_in_both_languages` | All 3 open, have content, and are translated in DE |
| 9 | `reopen_during_close_animation` | Opening another study 150 ms after closing stays open (B1) |
| 10 | `deep_links` | `#cs-pulse` opens Pulse; `#cs-nope` and `#doesnotexist` give no errors and don't leave the loader blocking the page |
| 11 | `mobile_menu_opens_and_closes` | The menu opens, and closes after tapping a section |
| 12 | `chat_answers_and_escapes_html` | A starter question gets an answer; HTML input is shown as text |
| 13 | `keyboard_scrolling_uses_smooth_scroller` | `window.__lenis` exists; PageDown scrolls; Home returns to 0 (B2) |
| 14 | `legal_dialogs` | Impressum and Privacy open and close |
| 15 | `reduced_motion_mode` | `REDUCED_MOTION` is true and the page runs with no errors |
| 16 | `cv_download_served` | The CV URL returns a real PDF |

**Equivalence checks run once for this release** (not in the suite, because they compare against v1):
- **Text:** in English and German, the page text, every case study and every `aria-label`/`alt`/`title`/`placeholder` are identical to v1. The only differences are the removed GoatCounter paragraphs and the live clock.
- **Styles:** the computed style of every element is identical to v1 at 390, 1440 and 2560 px, apart from intentionally removed elements. One GSAP pin spacer's height varies with animation timing between runs of either version.
- **Accessibility:** the axe check shows 0 violations.

**Cannot be tested automatically:**
- How smooth the animations feel on real devices, especially older phones.
- Safari/iOS-specific rendering. The tests use Chromium.
- The live demos waking up, because this sandbox blocks outside hosts.
- The chat's model-phrased answers inside Claude.
- How the page looks once it's hosted on siddharthahir.dev.

---

## 7. Portfolio polish

- **README** rewritten with sections for run, test, files, where content lives (`PROJ`, `SKILLS`, `KB`, `DE`), behaviour notes (scaling, languages, reduced motion, no tracking, chat) and deployment.
- **Comments** added where the logic is not obvious: the shared helpers, the case-study close timer, the translation helper, and why Lenis is shared on `window`.
- **Weight:** about 36 KB less HTML and two fewer files. Visitors also no longer download `hero_mask.webp` on every visit.
- **Visual layer: deliberately unchanged.** You locked v1's design after four rounds of review. This pass proves the cleanup is visually identical (see the equivalence checks above) instead of redesigning it.
  - Spacing and type already come from one scale (`calc(N*var(--u))`) and one font set.
  - Transitions are already subtle and respect reduced motion.
  - The axe accessibility check reports 0 violations, including colour contrast.
  - No new dependencies were added.

---

## Summary

| Issue | Location (v1) | Action taken | Status |
|---|---|---|---|
| Case study closes itself when reopened quickly | `closeCase`, l.1150 | Cancel pending close in `openCase` | ✅ Fixed + test |
| Keyboard/scroll-reset can't see Lenis | l.2086, 2108 | Shared via `window.__lenis` | ✅ Fixed + test |
| Implicit `veil` global | l.1248 | Explicit `veilEl` | ✅ Fixed |
| Duplicate keys `kosten`, `weakness` | l.1457, 1520 | Dead duplicates removed | ✅ Fixed |
| `window.csCur` always undefined in tracking | l.2149 | Removed with GoatCounter | ✅ Removed |
| GoatCounter script, attributes, privacy text | l.2140, 643, 982, 1006 | Removed | ✅ Done + test |
| Retired ASCII portrait + `hero_mask.webp` | l.1296–1345 | Removed | ✅ Done |
| Unused `scramble`, tilt, `MINI`, `SLASH`, `TSUB`, locals | various | Removed | ✅ Done |
| Unread project fields | l.1034–1062 | Removed | ✅ Done |
| 80 stale German entries | `DE` | Removed; DE output verified identical | ✅ Done |
| 94 dead CSS rules, 59 overridden declarations | style blocks | Removed; styles verified identical | ✅ Done |
| Unused "Hand" font + file | style block 1 | Removed | ✅ Done |
| Duplicated clamp/ease/reduced-motion logic | 6 + 3 + 4 sites | Shared helpers | ✅ Done |
| Four translation wrappers | l.1864 | One `translateAfter` helper | ✅ Done |
| No automated tests | — | `tests/run_tests.py`, 16 tests | ✅ Added |
| README | — | Rewritten | ✅ Done |
| Leftover unused files on the hosted artifact | artifact only | Removed at publish | ✅ Done |
| Impressum street address | legal notice | Needs your address | ⏳ Waiting on you |

## Assumptions and open items

1. **"The codebase I'm sharing" means this portfolio,** the same files as `portfolio-source.zip`. Your other repos (Madhav, Pulse, MovieWise) were not part of this audit.
2. **The `weakness` duplicate:** I kept the mapping that was actually live in v1 (`how soft`), so the chat answers exactly as before.
3. **Project fields `d` and `big`** are kept, because the card template falls back to them for a project without a case study.
4. **Visual design is unchanged on purpose,** because v1 was approved and locked. Tell me if you want design changes in a separate pass.
5. **Still needed from you:** the Impressum address and the domain. Hosting will also need the "Back to portfolio" links in the three demos updated.
