# FutureEdge AFL — Design & Functionality Uplift

A senior UI/UX evaluation of the dashboard as it stands, and a sequenced plan to get it
to a standard that holds up in an AFL club boardroom.

Written 23 Dec 2026. Every number below was measured in the running app
(`localhost:8502`) or counted in `app.py`, not estimated.

---

## 0. The honest verdict

**The analytics are the product, and they are genuinely strong.** The Premiership
Readiness Continuum, the trait ratings, the finals-adjusted positions, the depth
charts — that is real IP. A club has not seen most of this.

**The interface is currently working against it.** Right now the app reads as a very
capable analyst's internal tool. It does not yet read as a product a club would pay for.
That gap is not about taste; it is four specific, fixable things:

| Symptom | Measured | Why it costs you credibility |
|---|---|---|
| Tables scroll inside themselves | List Ladder frame is **800px**, content is **1368px** — 568px hidden; **120px clipped horizontally** | A reader cannot see 18 teams at once on a page literally titled "Ladder". Feels broken. |
| No design system | **144 distinct hex colours**, **120 gradients**, **104 box-shadows**, **18+ separate `<style>` blocks** | Nothing looks deliberate. Every page looks like a different app. |
| Colour means nothing because everything is coloured | **162 coloured pills on one table** | When all 162 cells shout, the eye has nowhere to land. Emphasis is impossible. |
| Decoration where restraint signals quality | `text-shadow` on headings, `0 8px 32px` shadows, 900-weight uppercase titles, glowing logos | This is the single strongest "amateur" tell. Premium analytics tools are quiet. |

The good news: `wagner-finances` already solves all four, properly. You have a mature
design system sitting in the next directory. **This is a port, not a redesign.**

---

## 1. The table problem — root cause and the fix

### Root cause

`render_sortable_table()` ([app.py:562](../app.py#L562)) renders every table through
`components.html()`. That creates a **same-origin `srcdoc` iframe with a fixed pixel
height**. An iframe cannot grow to fit its contents, so anything taller gets an inner
scrollbar — exactly the behaviour you want gone.

The height is guessed:

```python
height = min(max(200, row_count * 45 + 80), 800)   # Min 200, max 800
```

Two independent failures:

1. **The 45px row estimate is wrong.** Real rows measure **~71.5px** (two stacked values
   plus a pill, plus 12px padding). So every table is under-sized by about 60% *before*
   the cap applies.
2. **The 800px cap guarantees failure.** Any table over ~11 rows scrolls internally no
   matter what. 18-team tables are the norm in this app.

There is also horizontal clipping: content is **1172px** wide in a **1052px** frame, so
`TOTAL POINTS` — the column that *generates the ranking* — sits 120px off-screen behind a
horizontal scrollbar.

### The fix (verified working in the live app today)

Because the iframe is **same-origin**, code inside it can reach out and resize its own
frame. I tested this against the running List Ladder:

```
sameOriginFrameElementReachable: true
before: { frameH: 800,  innerScroll: 1368 }
after:  { frameH: 1368, innerScrollLeftover: 0 }
```

Inner scrollbar gone, all 18 teams on the page, page scrolls normally. Screenshot
confirmed.

The implementation is a small script appended inside `render_sortable_table`'s document:

```js
(function () {
  const fit = () => {
    const h = document.documentElement.scrollHeight;
    const fe = window.frameElement;
    if (!fe) return;                       // belt and braces
    fe.style.height = h + 'px';
    fe.setAttribute('height', h);
    const wrap = fe.closest('[data-testid="stIFrame"]') || fe.parentElement;
    if (wrap) wrap.style.height = h + 'px';
  };
  fit();
  new ResizeObserver(fit).observe(document.body);   // re-fit after a sort
  window.addEventListener('load', fit);             // re-fit after fonts/images
})();
```

Three properties worth noting:

- **`ResizeObserver` is the important part.** Sorting reflows rows; without it the frame
  would be correct only until the first header click.
- **It is self-correcting.** The Python-side height estimate stops mattering — pass a
  generous initial value to avoid a visible jump on first paint, then let the script
  settle it exactly.
- **It fixes all 20 call sites at once**, including the three that currently hard-code
  `height=1200`/`1100` ([app.py:6470](../app.py#L6470),
  [16465](../app.py#L16465), [17042](../app.py#L17042)) — those can lose the argument.

### Correction: CSS `position: sticky` cannot give you sticky headers here

I recommended sticky `thead` before checking what actually scrolls. It does not work in
this app, and the reason matters for anything built on top of the tables.

`document.scrollingElement` does **not** scroll — `section[data-testid="stMain"]` does.
Once the iframe is auto-sized to its full content it has no scrollport of its own, so a
`position: sticky` header inside it has nothing to stick within. It simply never moves.

The working approach is a scroll-driven transform: the in-frame script listens to the
*parent's* scroll container and translates the `<thead>` down by however far the frame
has passed above the top of the viewport, clamped to the table's height. One extra
wrinkle found in testing — Streamlit's toolbar is 60px tall, opaque and `z-index:
999990`, so the header has to park *below* it, not at `top: 0`, or it is hidden behind
the Deploy button.

Implemented and verified: at `scrollTop: 900` the frame sits 296px above the fold and the
header carries a matching `translateY(296px)`, landing exactly under the toolbar.

### Horizontal clipping needs a separate decision

Auto-height does not solve width. Three options, in order of preference:

1. **Reduce cell weight** (recommended). The 120px overflow is caused by `.ct-pill`
   `min-width: 60px` + `padding: 5px 16px` × 8 columns. Drop to `padding: 3px 10px` and
   let the pill size to content and the table fits with room to spare.
2. **Stop double-encoding.** Every cell currently shows `3.0` *and* `5th` *and* a colour —
   three encodings of one fact. Show the rank, colour it, and put the raw rating in a
   `title` tooltip. This is also the single biggest readability win on the page.
3. **Sticky first column + horizontal scroll** as a fallback for genuinely wide tables
   (`position: sticky; left: 0` on `th:first-child, td:first-child`). `wagner-finances`
   already does exactly this for its history table — copy
   [`style.css:512-521`](/Users/marcuswagner/wagner-finances/static/css/style.css).

### One caveat, stated plainly

Very long tables (a 700-player list) will produce a very long page. That is what you
asked for and it is the right default — but those specific pages should get **filters and
pagination controls above the table**, not an inner scrollbar. Scrolling is not a
substitute for letting someone narrow the data.

---

## 2. Porting the wagner-finances design language

`wagner-finances/static/css/style.css` is a proper design system: tokens, a surface
ladder, one accent, colour reserved for meaning. The AFL app has none of this. Here is
what transfers and what must change in translation.

### 2.1 Adopt the token block verbatim

Lift `:root` from `style.css:13-66` into a single global `<style>` in `app.py`, replacing
the 18 scattered blocks. The surface ladder in particular is what makes
`wagner-finances` look composed:

```
--body-bg:       #0b0d10     body
--header-bg:     #0e1014     header / sidebar
--card-bg:       #13161b     cards, table body
--surface-mid:   #1a1e24     raised
--surface-high:  #232830     highest
```

Depth comes from **tone stepping**, not from `0 8px 32px` drop shadows. Replace all 104
shadows with `--shadow-card: 0 1px 2px rgba(0,0,0,0.35)`.

### 2.2 Change the accent — and this is the one real design decision

`wagner-finances` uses a blue accent `#338ced`. **Do not copy the blue.** Two reasons:

- Blue is a club colour (Carlton, North, Geelong, the Dogs). A neutral chrome must not
  look like it is barracking.
- The current gold `#FFD700` is used **85 times** and has become the default rather than
  an accent.

Recommendation: keep gold as the FutureEdge brand mark, but demote it to an **accent used
sparingly** exactly as `wagner-finances` uses blue — active nav, focus ring, the single
most important number on a page. Everything else goes to the neutral text ramp
(`--white`, `--white-dim`, `--muted`). Gold on 5 elements per page reads as premium;
gold on 85 reads as a slot machine.

### 2.3 Colour reserved for meaning

The comment in `style.css:306` is the principle to import:

> *Colour variants are intentionally neutral now: colour is reserved for the delta
> (good/bad), not decoration.*

Applied here: your five-tier scale (now consolidated into `TIER_ELITE…TIER_POOR`) is
*meaning* and keeps its colour. Page headers, card backgrounds, section dividers and
icons are *decoration* and lose theirs.

Concretely: on List Ladder, colour the **tier pill** and leave the number uncoloured.
Currently both are coloured, which is why 162 pills read as noise.

### 2.4 Tables: hairlines, not zebra

`wagner-finances` uses `border-bottom: 1px solid rgba(255,255,255,0.07)` and no striping.
The AFL app uses `nth-child(even)` striping *plus* borders *plus* a gradient background
*plus* a 32px shadow. Strip to hairlines.

Also from `style.css:447-462`, two things the AFL tables lack entirely:

- Sticky headers so you always know what column you are in. **This is what makes the
  no-inner-scroll decision work.** Note the correction in §1: in this app CSS
  `position: sticky` cannot deliver it, because the table lives in an iframe that no
  longer scrolls. It is done with a scroll-driven transform instead.
- `thead th { text-align: left; font-weight: 500; font-size: 12px }` — quiet headers.
  The AFL app uses `font-weight: 800`, uppercase, `letter-spacing: 0.5px`, which makes
  headers louder than the data they label.

### 2.5 Numbers — the cheapest professionalism win in the whole app

`wagner-finances` sets `font-variant-numeric: tabular-nums` on `body`, globally.

**The AFL app uses it zero times.** Count of `tabular-nums` in `app.py`: **0**.

That means every column of numbers is very slightly ragged, because proportional digits
have different widths. Nobody consciously notices it; everybody unconsciously registers
it as "spreadsheet pasted into a web page".

Pair it with the other half: **numeric columns right-align**. The AFL app centres
everything (`.fe-table tbody td { text-align: center }`). Centred numbers cannot be
compared down a column — the decimal points don't line up. Right-align numbers, left-align
labels. This is table-setting orthodoxy and the app currently breaks it everywhere.

### 2.6 Type scale

One page currently renders **16 distinct type styles**, including computed sizes of
**9.2px**, **11.56px** and **13.6px**. Those odd values come from nesting `em` units
(`0.85em` inside `0.85em`), which compounds. 9.2px is below the threshold at which most
people can read comfortably.

Import the fixed scale from `style.css:48-55` and use `rem`, never nested `em`:

```
--fs-xs 12px · --fs-sm 13px · --fs-base 14px · --fs-md 16px
--fs-lg 20px · --fs-xl 26px · --fs-2xl 40px
```

Also: the app is currently running **two competing font stacks** — Streamlit's
`"Source Sans"` for page chrome and `-apple-system` inside every table iframe. That is
why tables feel visually detached from the pages they sit on. Set one stack in both
places.

### 2.7 Accessibility primitives that are simply absent

| | wagner-finances | AFL dashboard |
|---|---|---|
| `:focus-visible` ring | yes | **0 occurrences** |
| `prefers-reduced-motion` | yes | **0 occurrences** |
| `aria-*` attributes | yes | **0 occurrences** |
| `tabular-nums` | global | **0 occurrences** |

A club with any accessibility procurement requirement will test for the first three. The
fix is about fifteen lines, copied directly from `style.css:82-84`.

---

## 3. Beyond paint: what actually makes a club say yes

Visual polish gets you taken seriously. These get you bought. Ranked by impact per unit
of effort.

### 3.1 Kill the page header — it is costing you the fold

`render_page_header()` ([app.py:848](../app.py#L848)) emits a gradient card with 40px
vertical padding, a 2.8em 900-weight uppercase `<h1>` with a `text-shadow`, and a 30px
bottom margin: **~210px before any content**, on every page.

On a 950px laptop that is **22% of the first screen spent restating the page name that is
already highlighted in the sidebar**. Replace with `wagner-finances`' sticky top bar —
a 20px title, left-aligned, in a 48px bar (`style.css:198-212`). You get ~160px of real
estate back on every page, and the sticky bar gives you somewhere to put the things
section 3.2 needs.

Drop the `text-shadow` while you are there. Blurred text is the clearest low-budget signal
in the whole interface.

### 3.2 Give the app a spine: context bar + command palette

A club analyst navigating 30+ pages by clicking a sidebar list will feel the friction
immediately.

- **Persistent context bar.** Which team, which season, which round — pinned in the top
  bar, not re-selected per page. Right now the selectors are inconsistent page to page.
- **⌘K command palette.** `wagner-finances` already has one (`.cmdk` block,
  `style.css:238-246`). "Type a player, team or page" is a demo moment: it makes 30 pages
  feel like one product instead of a menu.
- **Breadcrumb + "where am I"**. With 30 pages and no URL routing, a club user will get
  lost. The sticky bar solves this if it names the section as well as the page.

### 3.3 The demo needs a story, not a menu

This is the recommendation I would push hardest, and it is not really a design task.

A club does not want to browse 30 pages. They want **one question answered**: *are we
building a premiership list, and where are the holes?* Build a **Club Brief** landing
page that answers it in one screen — readiness position, the three biggest list holes,
contract cliff, age curve verdict — each linking through to the deep page behind it.

Right now the home page is a logo, a team selector and three category tiles. That asks the
visitor to do the work of knowing what to ask. Lead with the answer.

### 3.4 Perceived performance

Pages take ~10s to render. That is survivable if the app *tells* the user it is working,
and fatal if it goes blank. Add skeleton placeholders sized to the incoming table, and
cache aggressively. A 10s wait with a skeleton feels like 4s; a 10s blank screen feels
like a crash — especially in a live demo where you cannot explain it away.

### 3.5 Export

Clubs live in PowerPoint and PDF. "Export this view" on every table and chart is a
half-day of work and it is often the feature that gets a tool renewed, because it embeds
you in their existing reporting. You already have the Traits graphics pipeline — the house
style exists.

---

## 4. Sequenced plan

Ordered so that each stage is independently shippable and visibly better.

### Stage 1 — Table scrolling (your stated priority) — ✅ DONE 23 Dec 2026
1. ✅ Auto-fit script in `render_sortable_table`; 800px cap and all three hard-coded
   heights removed.
2. ✅ Scroll-driven sticky header, parked below Streamlit's 60px toolbar.
3. ✅ Pill and cell padding trimmed; horizontal overflow eliminated on every table tested.
4. ✅ Numeric columns auto-detected and right-aligned; `tabular-nums` globally.
5. ✅ Sticky first column as a fallback, applied only when a table genuinely overflows.

Measured before → after:

| Page | Cols × rows | Hidden vertically | Clipped horizontally |
|---|---|---|---|
| List Ladder | 11 × 18 | 568px → **0** | 120px → **0** |
| Club List | 14 × 37 | ~1960px → **0** | 84px → **0** |
| Contract Status | 10 × 37 | ~1960px → **0** | 0 → **0** |
| Team Age Breakdown | 5 × 18 | ~590px → **0** | 0 → **0** |

Not done in Stage 1: **stopping the double-encoding** (value + rank + colour in one cell).
Padding alone bought enough width, so this was left as a design decision rather than
forced through as a fit fix. It is still the biggest readability win available.

### Stage 2 — Design tokens — ✅ DONE 23 Dec 2026
5. ✅ `:root` token block added to the single global injection (`CARD_CSS`), and
   **mirrored into the table iframe** — an iframe is a separate document and does not
   inherit custom properties, so `var()` would otherwise resolve to nothing.
6. ✅ Shared chrome (page header, footer, info boxes, empty states, cards) and the whole
   table system converted to tokens. Gold demoted to a sparing accent.
7. ✅ Heavy shadows and 135° gradients removed from every shared surface; depth now comes
   from the surface ladder plus `--shadow-card: 0 1px 2px`.
8. ✅ Fixed `rem` scale; one font stack across page and iframes.

**Decision made:** `--accent` is `#e8b931`, deliberately *not* `#FFD700`. Gold was doing
two jobs — `TIER_AVERAGE` (functional: "average rating") and decoration (83 sites). They
cannot both be demoted while they share a hex. Chrome gold is now a distinct, deeper
value; tier gold is untouched. Reversible by editing `--accent` and `primaryColor`
in `.streamlit/config.toml` together.

Measured:

| | Before | After |
|---|---|---|
| Page header band (every page) | ~210px | **161px** |
| Page title | 45px / weight 900 / `text-shadow` | **26px / 600 / none** |
| Table surface | gradient + zebra + `0 8px 32px` | flat `--card-bg` + hairlines + `0 1px 2px` |
| Font stacks in play | 2 (page vs iframe) | **1** |
| Contrast failures, Club List (page + iframe) | 23 | **0** |
| Contrast failures, List Ladder | 6 | **0** |
| Pure `#FF0000` in the codebase | 15 | **0** |

#### Two traps worth recording

**1. `st.markdown` parses CSS as markdown.** `CARD_CSS` goes through a markdown parser
before the HTML is emitted. A markdown HTML block **ends at the first blank line**, and
any line after that indented 4+ spaces becomes a fenced code block — which dumps the rest
of the app on screen as literal text. The original CSS survived only because it happened
to contain no blank lines. Adding blank lines between token groups broke the entire app.
**Keep `CARD_CSS` free of blank lines.** There is a warning comment at the top of it.

**2. The contrast audit cannot see gradient backgrounds.** `getComputedStyle().backgroundColor`
is transparent when `background:` sets a gradient (that is `background-image`), so the
audit walks past it to an ancestor and reports a false failure. The List Ladder
`TOTAL POINTS` header flagged at 1.01:1 is actually dark-on-white and perfectly legible —
verified by eye. Any future audit needs to check `backgroundImage` too.

#### Not done in Stage 2

Roughly 110 of the 144 hex values are still literal, in page-level inline styles. They
were left deliberately: many sit next to the functional tier palette, and a blind sweep
would silently re-colour analytics across 20 pages that cannot be spot-checked quickly.
The foundation is in place, so these can be converted page by page with the result
verifiable each time.

### Stage 3 — Shell — ✅ DONE 23 Dec 2026
9. ✅ `render_page_header` is now a **sticky bar** (46px) showing
   `section / page · subtitle`, pinning under Streamlit's toolbar as you scroll.
10. ⚠️ **Team only.** The bar shows the shared `default_team`. Season and round are
    deliberately absent — see below.
11. ✅ **⌘K / Ctrl+K command palette** over all 22 pages: type-to-filter, arrow keys,
    Enter to open, Esc to close, click-outside to dismiss.
12. ✅ `:focus-visible` and `prefers-reduced-motion` landed in Stage 2; the palette carries
    `role="dialog"`, `role="listbox"`, `role="option"`, `aria-selected` and `aria-label`.
    Sidebar nav is native `<button>` elements, so it was already reachable.

Also folded in: **Game Predictor** and **Individual Development Plan** were building their
own 48px / weight-900 / `text-shadow` gradient banners instead of calling the shared
header — heavier than the one Stage 2 replaced. Both now route through
`render_page_header`, so 21 of 22 pages share one shell (Home is intentionally a landing
page).

Measured on List Ladder, scrolled: bar pinned with its bottom at **110px**, table header
parked at **117px** — a 7px gap, no overlap. Stage 1 guarantees intact
(`vLeftover: 0`, `hOverflow: 0`, all 18 rows).

#### Why season and round are not in the bar

There is no shared season. Every page keeps its own selector with its own key —
`pp_season`, `wl_season`, `idp_season`, `cpc_season` and so on. A single value in the bar
would state something false the moment any page disagreed with it. Unifying season into
genuine shared context means touching all 20 selectors and deciding what happens when a
page has data for a season the global value does not cover. That is its own piece of
work, not a side effect of adding a bar.

#### How the palette works, and the three traps in it

Streamlit strips `<script>` from `st.markdown`, so the only way to run JS is
`components.html` — an iframe. That iframe is same-origin, so it builds the palette in the
**parent** document and navigates by **clicking the real sidebar buttons**. Driving the
existing buttons rather than setting `session_state` keeps a single routing path; a second
navigation mechanism would have to be kept in step with the sidebar forever.

1. **Listener realm.** The listeners live on the parent document but are *defined inside
   the iframe*. Streamlit can replace that iframe on a rerun, tearing down the realm and
   leaving a dead listener behind. Fixed by rebuilding the overlay and re-attaching
   handlers every run, removing the previous ones via references parked on the parent
   window — exactly one live listener, always owned by the realm that is currently alive.
2. **Cross-realm focus.** `input.focus()` on a parent-document element, called from inside
   a child iframe, is silently ignored. The parent window has to take focus first
   (`pwin.focus()` then `input.focus()`).
3. **`querySelector('iframe')` is no longer the table.** The palette mounts its own
   zero-height iframe earlier in the document, so any helper that grabbed "the first
   iframe" now gets the palette. Select by content (`table.fe-table`) instead.

#### Known cost

Fixed chrome is now ~110px (Streamlit's 60px toolbar plus the 46px bar) and never scrolls
away, where the old 210px band scrolled off. Net: **~160px more content on first paint**,
50px less when deep-scrolled — a good trade, and the bar earns its space by carrying the
breadcrumb, team and palette. Hiding Streamlit's toolbar entirely would reclaim the other
60px and is a one-line CSS change, but it also removes the Deploy and settings menus, so
it is left as your call.

### Stage 4 — Product — ✅ 13 and 14 done, 15 partly, 23 Dec 2026
13. ✅ **Club Brief** — a new first page answering one question per club.
14. ✅ **Skeleton loading states** on Club Brief and List Ladder.
15. ✅ **Export: Excel, PDF and PowerPoint**, after installing two packages.

#### The Club Brief, and the refactor it forced

The brief shows, for one club: a readiness stage and score, finishing position, list-depth
rank, contract cliff, strongest and weakest position groups, age profile, and the players
out of contract next — then links into the pages that prove each number.

The important part is not the page, it is that **it does not compute anything itself**.
A one-page summary that quietly disagrees with the page it links to is worse than no
summary, so two models were lifted out of their pages into shared functions first:

| Function | Was | Now used by |
|---|---|---|
| `compute_premiership_readiness()` | ~113 lines inline on Team Age Breakdown | that page + Club Brief |
| `compute_list_ladder()` | ~117 lines inline on List Ladder | that page + Club Brief |

Both were moved **verbatim**, and both were checked by capturing the rendered output
before and after and diffing it:

- Readiness: stage, finish, score and gap for all 18 teams — **identical**.
- List Ladder: 18 teams × 8 position groups, plus totals and ranks — **identical**.

Spot-checking the brief against those baselines: Adelaide reads readiness 65 /
Contending / 6th / depth 9th / 33.0 points, with Mid-Forward 3rd and Key Defender 14th —
every figure matching the deep pages.

One deliberate difference: the **Team Age Breakdown page applies its own position filter
before computing readiness**, so with a filter set there its continuum can legitimately
differ from the brief, which always uses all positions. Arguably the page filtering a
whole-list readiness model is itself odd, but changing that is a judgement call about the
model, not a side effect of this work.

The brief also refuses to overstate. Three weakest positions are headed **Holes** only
when the worst actually ranks 12th or worse; otherwise it reads *Weakest Areas — no
position group ranks outside the top N, a balanced list*. North Melbourne, whose worst
group is 9th, gets the second wording. A club that reads “Ruck is a hole” next to a
9th-place rank stops trusting the page.

#### Skeletons, and where they have to go

`st.empty()` → write placeholder → run the work → `.empty()`. Shimmer bars, `role="status"`,
`aria-label="Loading"`, and no animation under `prefers-reduced-motion`.

The trap is **placement**. The first version wrapped only `compute_list_ladder`, and
nothing ever appeared — on a cold cache the slow half of that page is `load_players`,
which runs earlier, so by the time the skeleton rendered there was nothing left to cover.
Moved ahead of the data load it shows 11 bars for the full load. Worth knowing when
reading a skeleton that never fires: measure which call is actually slow before wrapping
one.

Also note a warm cache hides this entirely — verifying needed a server restart, and the
first two “it does not work” readings were simply warm.

#### Export

Three buttons on the Club Brief: **Excel** (four sheets), **PDF** (one page) and
**PowerPoint** (two slides). All three are built from the same `_cb_brief` dict the page
renders from, so a figure cannot differ between the screen and the handout. The two
document renderers live in [`exporters.py`](../exporters.py) rather than `app.py`, so they
can be exercised without a Streamlit runtime — which is how they were tested.

The formats are deliberately styled differently:

* **PDF: dark branded header, light body.** This is the one that gets printed and
  annotated in a list meeting, and a full-bleed dark A4 page is miserable on paper.
* **Deck: dark throughout.** It gets projected, where the app's own palette is right.

Build cost is 33 ms (PDF) and 37 ms (PPTX), so both are generated inline on each render
rather than cached.

##### The dependency conflict you should know about

`pip install reportlab` pulls **reportlab 5.x, which requires pillow>=13** — but
**streamlit 1.54 requires pillow<13**. The naive install silently left the venv in a
broken state. Resolved by holding reportlab at 4.x, where `pip check` is clean:

| Package | Version | Why pinned |
|---|---|---|
| pillow | 12.3.0 | streamlit 1.54 requires `<13` |
| reportlab | 4.5.1 | 5.x would force pillow 13 |
| python-pptx | 1.0.2 | no conflict |

`requirements.txt` carries these bounds with the reason, so a future `pip install -U`
does not quietly reintroduce it. **Raise the reportlab pin only when streamlit's pillow
pin moves.**

##### What was verified, and what was not

Verified: both files build from live 2026 data (PDF 69 KB, PPTX 95 KB); the deck is 16:9
with two slides, no shape off-slide, and the four content cards form a clean 2×2 grid
with no overlaps; the PDF was read back and every figure matches the page.

One bug this caught: the age profile was ordering bands by **share** rather than by age,
so 30+ sat above Under 22. Fixed by driving the order from `AGE_BANDS`.

**Not verified: the deck has not been seen rendered.** There is no LibreOffice on this
machine, and the PowerPoint export-to-PDF tool reported success without writing a file.
The checks above are structural and geometric, not visual — worth opening the deck once
yourself before it goes in front of a club.

---

## Stage 5 — Navigation and Home — ✅ 23 Dec 2026

### The sidebar

23 flat buttons, no per-item icon, 300px wide — and a **fixed logo block reserving 260px
of vertical space**, which is why only about eight items were reachable without
scrolling. Now:

| | Before | After |
|---|---|---|
| Width | 300px | **248px** |
| Logo block | 260px reserved | **132px** |
| Row height | ~38px | **32px** |
| Per-item icons | none | **23, all distinct** |

Streamlit buttons cannot contain HTML, so each icon is a CSS mask on `::before`, keyed
off the `st-key-nav_<page>` class Streamlit emits (every non-alphanumeric in the page
name becomes a hyphen — `List Breakdown - Traits` → `st-key-nav_List-Breakdown---Traits`,
read out of the DOM rather than guessed). Masking with `currentColor` means the icon
inherits the label's colour, so it dims and lifts with the text and needs no separate
hover or active rules. The rules are generated from `PAGE_ICON_MAP` by
`build_sidebar_nav_css()`.

`PAGE_ICON_MAP` already existed but the sidebar never used it, three pages were missing
from it, and four icons were used twice. Now 23 pages, 23 distinct icons.

### Home

It was a **menu of menus**: three category cards whose only job was revealing more menu
items, so it took two clicks to reach anything and showed no data at all. It also had
three saturated gradients (green / blue / purple) left over from before Stage 2's single
gold accent, "Select ›" buttons that did not line up because the cards never equalised
height, and a `position: fixed` data-freshness box **sitting on top of the page
heading**.

Home now loads with the real thing:

- **Masthead** — season and genuine data freshness, inline rather than floating.
- **Your club** — selector plus readiness, finish, list depth and contract cliff.
- **Premiership readiness** — all 18 clubs placed by readiness score, your club ringed in
  gold. Logos are staggered across three lanes so near-neighbours never overlap.
- **Punching above / Underdelivering / Ladder** — finishing position against list-depth
  rank, and the top eight.
- **Start here** — five direct links, no category step.

Everything comes from `build_club_brief_models()`, so Home, the Club Brief and the deep
pages cannot disagree. Adelaide reads +3 on Home and "3 places higher than their list
depth ranks" on the Club Brief because it is the same subtraction.

**Why finish-vs-depth and not the continuum's over/under.** The Team Age Breakdown
continuum measures results against an amber expectation curve. Reproducing that would
have been a third model to keep in step, so Home uses the simpler finish-vs-list-depth
measure the Club Brief verdict already uses, and labels it as such. It is a different
question, not a competing answer to the same one.

### Two things found on the way

- `AMS_CATEGORIES` and `home_category` were left orphaned by the rewrite and have been
  removed. Note the old Home card grid was hard-wired to `st.columns(3)` indexed by
  position, so adding a fourth category would have thrown `IndexError`.
- The old Home did `from datetime import datetime as _dt` **at module level**, rebinding
  the `_dt` the Club Brief's export block uses for `_dt.date.today()`. The two pages never
  ran in the same script execution so it never fired, but it was one page visit away from
  breaking the exports. Gone with the rewrite.

### Equal-height cards

Cards in a column row ended at different heights. My first reading of this was wrong:
the columns were never the problem — Streamlit already stretches them (all three measured
469px), and it was the **Ladder** card that was short at 396px, not the two beside it.

The real cause is that every wrapper *below* the column is content-height, so a card's
`height: 100%` resolves against an auto-height parent and does nothing. The fix chains
the height down the whole way: column → vertical block → element container → stMarkdown
→ its unnamed flex child (which also sets `align-items: center`, so it needs `stretch`)
→ markdown container → the card.

Scoped with `:has(.fe-card)` so only columns holding a card are touched. Because it keys
off content rather than page, it fixed the Club Brief at the same time. Measured spread
after, in pixels:

| Row | Heights | Spread |
|---|---|---|
| Home — Punching above / Underdelivering / Ladder | 354, 354, 354 | 0 |
| Club Brief — four KPI cards | 110 × 4 | 0 |
| Club Brief — Strengths / Holes | 213, 213 | 0 |
| Club Brief — Age Profile / Contract Cliff | 350, 350 | 0 |

Verified after: 23/23 nav icons rendering, sidebar 248px with 32px rows, zero contrast
failures on Home, and ⌘K still opens, focuses, filters and navigates.

---

## Open questions

These need your call, not mine.

1. **`get_conditional_color` still has four tiers at 85/60/35** and no gold band. It uses
   the shared colours but the thresholds were never reconciled. Changing them would
   silently re-tier every existing Game Model Scorecard.
2. **Double-encoding** — value, rank and colour in one cell. Still the biggest
   readability win available, but it depends on something only you know: *are clubs
   reading the raw weighted rating, or only the rank?*
3. **Season is per-page.** Unifying it is a 20-page refactor; see Stage 3.
4. **Very long pages** (700-row player tables) need filters or pagination rather than an
   inner scrollbar — which the no-scroll rule now rules out.
5. **The sidebar does not collapse below ~900px**, eating a third of a narrow screen.
6. **Streamlit's 60px toolbar** can be hidden in one line to reclaim the space, at the
   cost of the Deploy and settings menus.
7. **~110 of 144 hex values are still literal** in page-level inline styles, left alone
   because many sit next to the functional tier palette.
8. **`MAX_MATCHES_FOR_RATING = 23` is redefined in four places.** Harmless today because
   they agree; a trap the first time one of them changes.
