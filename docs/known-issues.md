# Known open items

Open questions and unverified assumptions, each with what would settle it and what a wrong answer would cost.

Part of the design record; [CLAUDE.md](../CLAUDE.md) is the map.

## Known open items

- **An image whose header has no parser is still decoded at its stated density.**
  `Image.pixelSize` reads JPEG, PNG, GIF, BMP and WebP; for TIFF, JP2 and the lesser
  formats MuPDF's density-derived page size still stands, so a 300 dpi file there can
  render at a quarter of its pixels. The fix is another header reader, not a decode;
  what it costs is trusting one more format's offsets.
- **The panel rotation direction is applied *after* `ImageWidget:new`, not passed to
  it.** `PanelViewer:_new_image_wg` relies on `ImageWidget` not having rendered yet —
  it defines no `init`, and `_render` is entered only from `getSize`/`paintTo`. That is
  how the direction is applied without forking ~30 lines of `_new_image_wg`, and it is
  a dependency on an upstream shape rather than on an upstream promise. The guard and
  its once-per-process `warn` are what make it checkable: if `panel rotation angle
  could not be applied` ever appears in a log, the panel fell back to stock's direction
  and the repair is the forked override — the failure is otherwise silent, which is
  checklist item 21.6.
- **The panel detector has a measurement harness, and it is the only way anything in
  it has ever been decided rather than argued.** `tools/panelprobe.py` is a faithful
  port of `meguru/panel.lua` - the ink predicate, both projections, the recursive cut,
  the sheared search, `emitLeaf`, the containment filter, and the bodies of ink a split
  may not run through - that runs on a page image
  with no Lua interpreter. Feed it a page from a real server and it prints every leaf's
  cells, ink density and position as a percentage of the page, plus what the
  containment filter drops and why, plus each body with its frame evidence and every
  candidate a body refused, and under each leaf the **crop box and its four
  edge slopes** - which is how a panel that is a quadrilateral gets told apart from
  one that is a rectangle without a device; its flags compare variants (`loose` for the
  sheared ratio before `PANEL_SHEAR_INK_RATIO`, `root` and `all` for the shear's depth,
  `noclip` for a projection that is not the plugin's, `noveto` for a body pass that
  refuses nothing). **Reach for it before touching
  anything here** - the
  two bugs above were both resolved by measuring, after several rounds of reasoning
  that were each confident and each wrong. **What it does not model**: Lua's evaluation rules (so
  it can settle arithmetic and never semantics), MuPDF's render, and the
  decode-then-resample two-step. A divergence it cannot see is a divergence it cannot
  rule out.
- **The window view's geometry is measured the same way, by a mirror and drawn
  layouts.** `meguru/viewport.lua` is pure — panels, page size and screen size in, a
  list of rectangles out — so a Python transcription of its `steps` runs the same walk
  over layouts whose truth is known because they were drawn (six equal panels, a tall
  one with a grid of small ones beside it, a panel that fits, one that overflows both
  axes, one starting mid-page, an entry into the third of six). It is what settled that
  the window's left edge is the
  *panel's* (300 in the drawn case) and not the page's (0), that a panel too big in
  both axes is four corners and not a diagonal pair, and that the same wide panel's two
  stops swap sides with the direction. It is not in the
  repository yet — the generator lives in the session's scratch directory with the
  control pages — and what it cannot model is anything about rendering, which is what
  the device item is for. **Unmeasured on a real page:** the 1.30 screen-pixels-per-page-
  pixel that the top level, `1.9`, comes to on a 1600x2400 scan against a 1236x1648 screen,
  and so how soft the window looks on a page whose `fit` is near 1; and the whole thing on a page whose panels are
  quadrilaterals rather than rectangles, where the cropped view's mask has no counterpart
  and the window simply shows the neighbour at its edge — by design, and still unseen.

  **The mirror also settled something a reader has since overturned, and that is the
  useful part of this entry.** It settled that a panel already on screen contributes
  **no** step — and it was right about the walk and wrong about what the walk was for.
  A panel that a neighbour's window happens to cover was being treated as read, and
  *which of these rectangles does a reader want* is not a question geometry can be
  asked. The answer came from a reader instead, and it was **two long panels**: the
  window stopped on the first and, of the second, "viewed it and never stopped on it
  again". The rule is removed — see `docs/panel-zoom.md` and the header of
  `meguru/viewport.lua` — and what replaces it is narrower and needs no judgement: a
  panel is a step unless the step **is** the window already on screen. The mirror is the
  thing to update first if it is ever brought into the repository: its `contains` case is
  the one drawn layout whose expectation this changed.

  **The easing tolerance is measured the same way and settled the same way.** The mirror
  was extended for it: the same layouts, sized relative to the reader's own window, run at
  8%, 18% and beyond it in each axis and in both, plus an entry onto an eased panel, plus
  the page the window is clamped to. It is what established that a panel eight percent too
  wide is 1 stop where it was 2, that the mixed case is 2 where it was 4, that both axes
  past the tolerance are 4 either way, and — the half that matters on a real book — that
  the A/B against `PANEL_WINDOW_TOLERANCE = 0` over ten layouts is identical wherever no
  panel can ease. What it cannot say is how any of it *looks*, so the judgement the
  constant encodes — whether 18% is where a reader stops noticing the shrink — is unmeasured
  anywhere and is the first thing to revisit if a page reads oddly.

- **A rule measured on one page is not a measured rule, and this cost a commit.** The
  leaf-containment rule was added, then removed on the evidence of a single page where it
  dropped nothing, then restored when the next page found needed exactly it. The honest
  reading of "it removes nothing here" is *it does not fix this page* — and the
  difference between that and "it does nothing" is the whole of the mistake. It has since
  been made inert by the shear's line cut, on a 23-page sample, and it is **kept** rather
  than deleted for exactly this reason.
- **The veto that refuses a split through a detected panel has two conditions, and only
  one of them is measured.** *Coverage* — the body has to span the region on the
  perpendicular axis — is what ships, and `blocked` names its price: two framed panels
  side by side with a white band across both leave neither body spanning, so no veto
  fires and the cut still runs through them. A plain *overlap* catches that case and
  refuses more legitimate splits with it. On the 15-page sample neither choice changes a
  leaf, because neither fires on a candidate that wins its node — so the sample cannot
  settle it, and the conservative condition ships until a page does. What could regress
  in the other direction: `PANEL_BODY_FRAME_MIN` is **1**, the reference's own rule for
  calling a body framed, so a body spanning several panels with one straight edge vetoes
  the split between them and they arrive merged. Both are worth re-measuring on a page
  that has either shape, and neither shape has been seen yet.
- **The veto is invisible in a device log, by construction.** It can only *merge*, so it
  changes neither `accept`'s verdict nor the `K panels` count that reports it — and
  `meguru/panel.lua` has no logger by design, since it is handed a buffer and returns
  rectangles. So "two panels arrived as one" is a question for `tools/panelprobe.py`,
  which prints the bodies with their frame evidence, every refused candidate and the body
  that refused it, and behind `--noveto` the same page with the body pass emptied for the
  A/B. The device's own line is unchanged, and deliberately so.
- **Both skewed-page rules are samples, not proofs.** `PANEL_SHEAR_INK_RATIO` changes the
  leaf count on exactly the pages that were broken and on none of the others, where the
  shear never fires at all (`shear 0/3` - the straight cut handles them). The line cut is
  measured over 23 pages — two chapters of a manga whose panels are drawn at visibly
  different angles, and eight pages of a western comic with clean rectangular ones — and
  it changes the leaf count on one page of the 23, the reported one, where it is also the
  difference between five right panels and one. **The quadrilateral crop changes no leaf
  count at all on those 23** — it is geometry, not detection — so the same sample can say
  only that it is inert, and what justifies it is the measurement on the reported page:
  four of its six panels had a neighbour's content in the crop (2.6% and 1.8% of two of
  them) or their own art cut off (7.8% of one, 19.2% of the merged pair), and after the
  change the crops follow the borders and what remains outside them is the one-cell
  expansion every crop has always had. What could still regress: a page whose
  separator is a real gutter carrying JPEG noise, since the sheared line must be genuinely
  empty (that page would come back as one panel rather than several); a page with an inset
  panel, which the containment rule would drop if it ever fires again; and a page whose
  tiles are tilted enough that the wedge a line cut gives up at a panel's corner is
  visible — the one case no sample here contains, because it needs a slope past the 16.7
  degrees the ladder reaches. Neither of the first two has been seen. The three constants
  are the first thing to look at if any of those shapes of page misbehaves.
- **The crop's box can be smaller than the quadrilateral it holds, and nothing has been
  built to show it.** `segment` takes each line's extreme over the *cell box* — `l`/`r` over
  the cell box's rows, `t`/`bo` over its columns — while the cell box is itself an
  axis-aligned rectangle at the cut's constant indices. The quad's corners are line
  intersections, and one can fall outside that rectangle: with `l: x = 100 + 0.3y`,
  `t: y = 50 - 0.2x`, `r: x = 180`, `bo: y = 200` over a cell box of `95..185 × 45..205`, the
  corner `l∩t` is `(108.5, 28.3)` and the code's `left = min(l(45), l(205)) = 113.5` — the box
  starts 5 px inside the panel, so the render clips a corner the mask would have kept. Every
  page in the sample has at most one slanted axis per panel, which is why it has never been
  seen; it needs a panel whose *two* axes are both tilted. The fix is a fixed-point span
  evaluation (each pass grows the span from the previous one; two or three passes), and it is
  left unwritten deliberately — it is geometry with no measured payoff on any page there is,
  and the reader who reported the slanted-line defect chose to fix the line alone. What would
  settle it: one page whose panels are quadrilaterals in both axes, printed through
  `tools/panelprobe.py`, comparing the box against the four corners.
- **A page the cut cannot decompose at all is still one panel, and that is most of one
  chapter of the reported series.** Eleven of the fifteen pages sampled from the reported
  chapter come back as a single whole-page rectangle — accepted, because a lone rectangle
  over 60% of the page is treated as a splash — because those pages have **no full-width
  or full-height empty line anywhere**. They are action pages: panels at angles, speed
  lines crossing everything, artwork off every edge. That is the XY-cut's own limitation
  and not a defect in it, and the fix for it is a different algorithm, which is the
  question this project has already settled twice (see the connected-component argument
  above). What is worth knowing is that the reported page is *not* one of those — it has
  clean empty gutters and the cut finds five of its six panels — so a reader who sees
  whole-page "panels" on those pages is looking at a different problem.
- **Contents and credits pages are text rows, not panels, and the detector keeps them
  whole.** `collectBodies` sums the cells in ink components smaller than
  `PANEL_TEXT_COMPONENT_FRAC` (0.3% of page cells); when they hold at least
  `PANEL_TEXT_INK_FRAC` (40%) of the page's ink, `segment` emits one full-page leaf
  instead of cutting text rows: chapter 171468 p002 and p147 return 1, and chapter
  170157 p200 returns 1. A contiguous border line spanning 60% of a page dimension
  exempts a page whose small-ink share is below 60%, so chapter 197615 p185 (45.8% small
  ink, full-width panel borders) still splits into its 3 panels; colophon pages with
  long rules (random p210/p214 at 77–78%) stay text.
- **Page numbers in these notes are the *URL's*, not the reader's, and they differ by
  one.** Kavita's `pageNumber=N` returns what the reader's own paging calls page N+1, so
  every `p32`/`p87`/`p100` in this file is the page a reader would call 33/88/101. The
  measurements were taken from one numbering and the complaints from the other, and
  matching them cost a wrong diagnosis — three of five "failing" pages were not the
  pages being complained about. Quote the `pageNumber` when a page has to be identified.
- **The page-number strip's width bound is argued from two false positives and from drawn
  controls, not from a real printed number.** No book measured here carries one: 84 real pages
  from three series (chapter 197622, Invincible #1, 20th Century Boys vol. 1) produced two crops
  and both were wrong — a sound-effect line at 28% of the page's width, a boxed chapter title at
  19%. The other side of the bound is therefore *drawn*: a corner "24" at 2.6% of the width, a big
  "128" at 7%, a wide footer "Page 128" at 10%, each of which still crops at the cut it took
  before the bound existed (`docs/design-decisions.md` has the rule and the reason). What would
  settle it is one real book with printed numbers: if one of them measures wider than 12% of the
  page the bound is too tight, and the width every refusal logs in its bracket is what it would be
  re-argued from. What a wrong answer costs is a page number left on the page — the crop does not
  run, nothing is cut, and the reader sees the margin they would have seen with the row off.
- **A *second* chapter of that series merges panels, and chasing it is worth keeping
  whole.** Its mergers are mostly *partial* — a tier's two panels left as one — and their
  boundaries are neither an empty gutter nor a drawn line but simply the artwork stopping.
  Four things were measured against them, and only one paid:
  - **The shear's trigger is not the blocker.** Instrumenting every failing node: the
    precondition (`minInRange <= 0.35` of the span) fires at all of them. The sheared
    search is still stricter than the straight one by construction — a straight gutter
    may carry `PANEL_GUTTER_INK_RATIO` of its full span (about two cells), a slanted one
    `PANEL_SHEAR_INK_RATIO` on the half-sampled projection (about one cell) — and that
    asymmetry is why a slanted separation is missed more often than a square one. The
    ladder runs in 0.0025 rungs from 0.005 to 0.015 so sub-degree skew is searched,
    and one sampled ink cell is forgiven so a bubble crossing the gap does not hide it
    (chapter 185471 p135/p144); two cells still fail, and the arithmetic argument is
    in `meguru/panel`. When the ladder finds no cut, `chainSlopes` fits thin background
    corridors directly, so a gutter too narrow for any ladder rung still splits
    (chapter 170340 p030/p031).
  - **Thickness was the blocker, and is fixed** — the `min_gutter` change recorded under
    "The sequence" above. Three of the five failing nodes had a line already under the
    ink threshold, refused for being *one* line where `min_gutter` wanted two.
  - **The reference's own `segment_border_split`**, whose source is on this machine at
    `/c/dev/github/panelplus`. Its plane is not the ink map: a cell is a border candidate
    at luminance ≤ 60, and a separator is a run ≥ **97%** of such cells, thin. On the
    reported pages the densest line reaches 98% on exactly one page, 93–96% on another and
    27–57% on the rest, so **porting it fixes none of them**. Porting it with the ratio
    lowered to 0.90 — which would catch the second — shreds instead: a five-panel page
    came back as twenty-four.
  - **Relaxing `PANEL_GUTTER_INK_RATIO` to 0.15**, shipped behind a preference and then
    withdrawn. It fixed four pages (2→5, 5→6, 3→7, 1→7) and left every illustration alone,
    and it built the failure the threshold is named for: dense pages split further, the
    first chapter's own reference page **6→13** and a dense action page 1→7. **A reader
    reported it as "it splits too much", which is the 0.05 failure one order of magnitude
    out** — and a switch whose good and bad settings are the same pages is not a switch.
    The work is `27a0b4b` in this history, reachable by hash.
  
  What is still merged after all four is genuinely merged: no threshold, plane or
  algorithm available here separates those pages from the full-page illustrations that
  must *not* be split — 10.4% ink and a 5-cell dark stroke against 45% and 6, on pages
  whose right answers are opposite.
- **A bimodal outer ring still has no majority, and its median can land in the valley.**
  `backgroundFor` takes the **median** of the outer 1% ring; on a page whose artwork bleeds
  to every edge that ring is bimodal — black at the page's border, paper just inside — so
  the median lands between them. Measured: the paper can be `255` while the estimate comes
  back `147`, `187`, `196`, `200`, `203` or `210`, and `PANEL_INK_DELTA` is a *symmetric*
  band, so paper 47 above the estimate reads as **ink** and 68–76% of the page maps as ink.
  The near-white override exists for this and its gate is `hasWhiteSeparator`, which these
  pages fail. When the median is in `[PANEL_BG_MID_LO, PANEL_BG_MID_HI)` and no white
  separator exists, a near-white ring bin at `PANEL_BG_WHITE_MODE_FRAC` (15%) now selects
  `255`; that turns chapter 212999 p035's ring mode 1 (41%) / white 255 (20%) / median 84
  into paper and lets its black separator bars split the page, and changes chapter 171468
  p080 from one panel to three. Replacing the median with the dominant mode on the 23-page
  sample gets `253` on 22 pages and `2` on the one where black dominates; that broader
  change remains unmeasured beyond that sample.
- **The panel scan is not the reference's scan, and three measured differences are
  live.** They are named as *measured* rather than suspected, so nobody re-derives
  them, and none of them is known to matter on a normal page:
  - **Geometry rounds differently.** The reference renders at `480/native.w` and takes
    `ceil(x - 0.001)`; this plugin computes `floor(x + 0.5)` from the already-decoded
    buffer. The two are **one row apart whenever the fractional part is under 0.5** —
    about half of all pages — and agree exactly on the 1600x2400 that everything here
    was measured on.
  - **`PANEL_SCAN_MAX_CELLS` coarsens strips.** It first bites past 5.2:1, where this
    plugin's cells become 2.2x the reference's — an 800x20000 page maps at 219x5474
    against the reference's 480x12000. A gutter under ~5 page pixels is then below
    `min_gutter` here and not there. Deliberate (the 35 MB the uncapped scan costs),
    and a strip's answer is "one panel, the whole page" regardless.
  - **The resample happens twice here and once there.** The reference renders small
    through MuPDF, straight from the source; this plugin decodes at the capped native
    size and *then* scales. On a page over the 10 Mpx budget that is two lossy steps
    against one, in the direction of losing thin light features — which is the
    direction that invents gutters, and `legacy_image_scaling` (a KOReader setting,
    off by default) turns the second step into nearest-neighbour and makes it worse.
- **Kavita granularity** is resolved in PROTOCOL.md (entry ↔ stream is 1:1).
  `driver/generic.lua` is not written yet; see Layout. It would be the `kind =
  NULL` driver: it can discover a series only by title heuristic and cannot build
  a canonical `catalogURL`, so it has no feed to walk for a neighbour. Until it
  exists an unrecognised server is handled by the absence of a driver rather than
  by one that returns nothing useful.
- **Maki was read from its source, not observed on a live instance.** PROTOCOL.md's
  Maki section comes from `OrbitMPGH/Maki`'s OPDS and Komga-compatible controllers;
  what would settle it is a device pass (development.md item 32): the series feed,
  next/previous across a paginated feed, and a shelf entry with the Komga-compatible
  API both on and off. A wrong answer costs the same as any mis-read wire format: the
  entry never becomes an item, so no neighbour and a flat marker, while the book
  itself opens and reads. Two shapes are knowingly left imperfect: a shelf book with
  that API off stays flat, and a custom `chaptertitleformat` can make the OPDS title
  and the Komga-compatible API's `name` disagree.

- **The bottom menu in a Meguru book belongs to zen-os, and this plugin does not
  contest it.** Taking the gesture back was tried (`4a0f395`) and deliberately reverted:
  it is a fight for a gesture with another plugin, and code that can break someone
  else's books is not worth a cosmetic gain. What that attempt ran into is the reason
  it is not merely unfinished — wrapping `ReaderConfig.onSwipeShowConfigMenu` and
  `onTapShowConfigMenu` is not enough, because zen-os takes the bottom of the screen
  **three** independent ways: a touch zone (`zen_page_browser_reader`,
  `page_browser.lua:2564`) that calls its page browser without ever reaching the
  method, re-registered on **every** document open; the two method replacements, which
  do not chain; and `zen_mode.lua:240-248`, which swallows `onShowConfigMenu` as well,
  so even a method that *is* reached opens nothing while `features.reader_bottom_menu`
  is false — its default. Any future attempt has to answer all three, and the middle
  one is what makes the failure **silent** rather than wrong: the gesture opens the
  wrong thing, which from the reader's side is indistinguishable from one that was
  never bound. `curateConfigMenu` still curates the rows and is untouched; with zen-os
  installed they are reached by whatever zen-os offers in the gesture's place.
  **It was also verified on a surface that could not show the failure**, and that pair
  of results is the evidence: the repair passed in a development KOReader under WSL and
  failed on the Kindle. Every one of the three mechanisms above needs zen-os present, so
  a session without it exercises only the stock path — where the repair does exactly what
  it says. A repair aimed at a foreign plugin has to be verified where that plugin is
  installed, and this is what it costs when it is not.

- **A book opened from a Komga aggregate before this was fixed has a *flat* marker, and the
  fix relocates it rather than moving it.** `books/latest`, `ondeck` and `keep-reading` name no
  series, so those books were written at `<base>/<title>.meguru` with a `flat:` `item_key`; now
  the same book is written at `<base>/<series>/<title>.meguru`. `Marker.pathFor` derives the
  path from the descriptor, so the plugin never looks for the old one: the previous file stays
  in the marker folder and shows in History as a second entry for the same book, for good —
  nothing in this plugin deletes a marker anywhere. **The reader's place survives it**: a book
  is in `keep-reading` *because* it has progress, Komga publishes `pse:lastRead` on the
  aggregate entry too, and the new marker is written with it, so the reopened book lands on the
  page they were on. The repair is to delete the old flat marker by hand, as with a marker
  mis-filed under a mis-sniffed server (see `docs/driver-notes.md`).
  **What would settle it** is a decision rather than a measurement: whether the plugin should
  sweep for a flat marker whose book now has a series, which means walking the marker folder on
  an open — the one thing the design has refused to do everywhere else. Until then this is a
  documented cost of the fix, not a defect in it.

- **A marker written from a tapped "Continue From" row carries no `last_read`.**
  `driverItemFor` matches one stream and answers with the entry the reader tapped,
  which for Kavita's alias is the copy without the page — so the marker is written
  with `last_read = nil` and `MeguruDocument:init`'s silent seed opens it at page 1
  on a later open from History. What is *not* broken is the dialog on that first
  open: it is asked about the book, and the server's page comes through
  `freshResumeTarget`, which does collapse the duplicate. The repair, if it is
  wanted, is to let `driverItemFor` take the survivor of a collapse whose
  `item_key` matches the stream — the two copies share a template, so the match
  survives the replacement — and it was left out of the change that introduced
  `Feed.dedupe` by decision rather than by oversight. Not measured on a device: no
  marker has been written from an alias row and then reopened from History.

- **A viewer that is built and never painted crashes the next repaint, and the crash is one
  event away from whatever caused it.** `attempt to index field 'dimen' (a nil value)` at
  `imageviewer.lua:384` — and **that line is `ImageViewer:update()`'s queued repaint closure**,
  `self.main_frame.dimen:combine(orig_dimen)` (`orig_dimen` read at `:329`), not the one in
  `onCloseWidget` this entry used to blame. That one (`:889`) writes `self.main_frame.dimen`
  without indexing it, so it can only ever fail on `main_frame` itself — it cannot produce this
  message, and the repair this note used to suggest ("close the viewer without its parent
  `onCloseWidget`, or give it a frame that cannot go away") was aimed at the wrong closure. The
  second half of it is also **actively unsafe**: `WidgetContainer:paintTo` assigns `dimen` only
  `if not self.dimen`, so a frame pre-set by us is the size that viewer keeps for good.

  The chain, all of it read in the stock source rather than inferred:

  - `main_frame.dimen` **is assigned lazily inside `WidgetContainer:paintTo`**. A viewer that
    has never been painted has no `dimen` at all.
  - `UIManager:setDirty(widget, fn)` pushes `fn` onto `_refresh_func_stack` — **a plain list,
    not keyed by widget**. `UIManager:close` clears `_dirty[widget]` and does not touch the
    list; only `_repaint` empties it, and only after running it.
  - `ImageViewer:init` **ends with `self:update()`**, so merely constructing a viewer queues
    that closure — which is why this is not specific to Meguru. Our `installRow` calls
    `update()` a second time, and it does it **before `UIManager:show`**, so every Meguru open
    queues a closure for a viewer that is not yet on the window stack. That is harmless exactly
    as long as `show` follows and the repaint at the end of the event paints it.

  So the precondition is precise: **a viewer whose `update()` ran and which was never painted
  before the repaint that consumed the queue.** Nothing else produces this error.

  **And the producer is found: two input events in one batch.** `UIManager:handleInput` waits
  and then dispatches **the whole batch** before it repaints —
  `for __, ev in ipairs(input_events) do self:handleInputEvent(ev) end` — so two taps that
  arrive together are handled back to back with a *single* repaint after both. A Meguru viewer
  is torn down and rebuilt per press (`meguruReopenAtLevel`), so with `+`/`-` pressed quickly
  the first press builds a viewer, the second closes it before it has ever been painted, and
  the repaint then runs that dead viewer's queued closure against a nil `dimen`. Hence the
  report's shape exactly: **only with a rapid press, and only in the window views** — the free
  view's steps are mutated in place (`meguruFreeWindow`), so it never builds a second viewer
  and never reproduced it.

  No throw is involved, which is the part this note got wrong for two rounds of looking: it
  insisted on a failure above the traceback, and the log above it was clean because there was
  nothing to log. The `pcall`s around the two re-opens are still right for what they were
  written for, but they were never the fix.

  **The guard is in `PanelZoom.open`**: `main_frame.dimen` is filled with `frame:getSize()`
  before `UIManager:show`, which is *exactly* what `FrameContainer:paintTo` would compute — so a
  viewer that never reaches the screen still has a frame the queued closure can read, and
  `paintTo` later only rewrites `x`/`y`. The cost is one wasted refresh of a phantom region.
  What would remove the class rather than the instance is not rebuilding at all: `-`/`+` could
  replace the step list in place the way the free view already does, which is the same change
  that would make a rapid press cheap on e-ink instead of a teardown per tenth.


- **The stock ⋮ → *Allow panel zoom* row is inert for a Meguru book while another plugin
  wants the same gesture.** `ReaderHighlight:onHold` gates on `panel_zoom_enabled` before any
  handler runs, and a plugin answering the same gesture pins that field true after every
  `ReadSettings`. So the field says "on" whatever the reader chose, and the choice is honoured
  one level down instead — by `meguruPanelZoomWanted`, which returns `false` for a press the
  reader turned off. The behaviour is right and the row still reads wrong: turning it off
  changes nothing on screen until a press, and its tick is not the reader's answer. Nothing in
  this plugin can fix that from underneath, because the field is read before it is reached.
  What would settle it is a stock seam that asks the handler instead of the field.

- **A third plugin that patches `onPanelZoom` after `ReaderReady` is undetectable.** The
  re-install in `installPanelZoomTop` runs once per reader, from the post-reader-ready callback,
  because that is the last seam this plugin has. Anything that replaces the field later — a
  second panel plugin, a user patch applied at runtime — takes the gesture from underneath it,
  silently, and the symptom is that the press opens the other plugin's viewer. There is no second
  seam to check at, and no event is emitted for the gesture to listen for. A reader who reports
  it can be diagnosed by comparing `hl.onPanelZoom` against `hl._meguru_panel_zoom_fn` in the
  debugger; there is nothing to log it from inside.

- **Everything this plugin knows about how another plugin takes the gesture was read from that
  plugin's source on 2026-09-17, and nothing verifies it at runtime.** The design was chosen to
  make that cheap: the test is whether *our* wrapper is still the field, the fallback is stock
  read off the class, and no field of theirs is read — so a rename or a rewrite on their side
  cannot make the press go to the wrong engine, it can only make the take-back fail. What is
  *not* covered: a version that patches the class instead of the instance leaves this plugin
  finding its own wrapper in place, so no re-install happens and the press is still ours (the
  quiet direction); and a version that patches earlier in the same event would win the
  `panel_zoom_enabled` gate, which is the case `meguruPanelZoomWanted` exists for. Verifying
  either needs a device with that plugin actually installed — the lesson recorded for zen-os
  applies, and a run without it proves nothing.

- **A page whose dark border is not uniform can be cropped into its artwork, and no page in the
  two measured corpora is one.** The dark side of the crop reads the border's own colour as the
  reference and calls everything that departs from it content — the rule that has always cropped a
  paper margin. On a *uniform* black edge that is provably safe: content lights up every row, the
  box comes back whole, nothing is trimmed, and the blank-page rule keeps a dark page whose only
  light content is small (measured on a synthetic one: mostly blank, whole page kept). The shape
  that is not safe is a dark border that is *not* uniform — artwork bleeding off two or three
  edges with a non-dark region elsewhere — where that region becomes "the content" and the box
  lands on it. What would settle it is a device pass over a book with such pages (a night scene
  drawn to the trim, a cover, a spread with a white gutter), and what a wrong answer costs is a
  silently cut page on exactly those, since nothing in the log tells them from a correct crop. The
  synthetic control is the gate: a dark page with a small light element must come back whole, and
  it does.

- **Two-page view and `pagenumbercrop.koplugin` both on: that plugin's wide-page rotation can
  turn the screen for a pair, and the flip-flop is not caught.** Meguru's own guard stands
  down while two pages are showing (`ui/reader`'s `updatePageRotation`), but when that plugin
  is installed Meguru does not install its rotation at all — so that path is untouched, and a
  pair reads to it as one wide page, which starts a rotation, which stops the pair, which makes
  the next page narrow again. The shim that answers external readers with one page's size
  (`installNativePageDimensionsShim`) covers the shape of the question, not every call site
  that plugin has. What would settle it is a device with both installed and a wide page in a
  pair; what it costs is a screen turning back and forth on those pages, which the reader can
  stop by turning the row off. No book has been read that way here, so how it actually behaves
  is unmeasured rather than known.

- **The vendored libraries are pinned, and nothing will ever move them.** `meguru/derainbow`
  declares four prototypes against `derainbowify.koplugin` **0.0.12**, and `libs/` holds that
  release's binaries — so upstream changing a signature cannot break the row, which is the
  point of vendoring. The cost is the mirror image and it has no mechanism behind it at all:
  a bug fixed, a platform added or an artefact improved in a later release **does not arrive**,
  and nothing in this repository notices. What would settle it is someone reading
  `libs/README.md`, re-copying the files and re-running the desktop check; what it costs is
  a reader living with a defect that upstream has already fixed, for as long as nobody looks.
  There is no version check anywhere on this path, and adding one would only compare our
  files against a number we wrote ourselves.

- **Android loading is staged, and has never been run on an Android device.** Shared
  storage is mounted noexec, so a library under `/sdcard/koreader/plugins` is present,
  readable and still refused by the linker. Meguru copies the pair into the app's private
  files dir before loading it, the way `derainbowify.koplugin` and
  `imageprocessing.koplugin` do for their own libraries (`docs/derainbow.md`); the report
  that it works on a colour Android device comes from the other plugin's users, not from
  this copy. What would settle it is that device opening a Meguru book: the row appears,
  and the first filtered tile logs `Meguru: derainbow filter running`. What it costs is a
  row that stays absent on Android although the files and the panel are right.

- **Whether the rainbow actually goes away has never been seen.** Every link in the chain has
  now been run — the row is offered, the value is written and stamped, `renderPage` calls the
  filter, the filter runs on a real page and returns — but the one thing the feature is *for*
  is the appearance of a Kaleido 3 panel, and no such panel has been in front of this code.
  What has been shown is that the page comes back changed (26.4% of bytes on a synthetic fine
  line pattern) and that colour survives it; what has not is that the shimmer is what changed.
  A filter that runs, costs 40 ms a tile and removes nothing would look exactly like this from
  here. What would settle it is one reader on a colour device, before and after.

- **The `bpp` rules for the *rejected* formats are a reading of the other plugin's C, not a
  measurement here.** `remove_moire` derives its bytes-per-pixel as `stride / width`, and the
  claim behind the `TYPE_BBRGB32`-only gate is that `bpp == 3` falls into the grayscale branch
  (a colour page comes back grey) while `bpp == 2` overruns a two-byte pixel. **The accepted
  path has since been measured and is sound**: the filter was run under KOReader's own LuaJIT
  on an RGB32 buffer — type 5, `stride == w * 4`, no rotation — both synthetic (fine black
  linework over colour blocks: 49.9% of pixels coloured before and after, mean RGB unmoved)
  and real (a page of a local `.cbz`, filtered through `renderPage` with no `skipped` line).
  The rejection side is measured too, so far as it goes: RGB24 and BB8 buffers come back
  **byte-identical** from `apply`. What is *not* measured is what the raw library does when
  handed those shapes directly — the gate is what makes that unobservable from Meguru, and
  deliberately so. What a wrong answer would cost is a page silently the wrong colour, or a
  heap overrun, in a path nothing here has ever produced.

- **The filter's cost is measured on the desktop and unmeasured on the target device.** On
  x86-64 under KOReader's SDL build, an 806×1132 tile takes **35–51 ms** — the first tile of a
  page, then the second, measured while this was still a `dbg` line. That is a real cost on
  the page-turn path, and it is roughly what a low-powered e-ink CPU can be expected to
  multiply rather than match. The other plugin's `init_moire_resources` is reported to
  reallocate at image size on essentially every call — its guard compares a padded length
  against the raw dimensions — which would put a transient in the tens of MB behind each of
  those figures, doubled for a two-page spread. What would settle it is the same line on a
  Kaleido device with a large page, read against the paint line beside it; what it costs is a
  page turn that stutters, or an OOM on a low-memory one. Nothing in Meguru can fix it: it is
  inside the vendored library, and rebuilding that is a cross-compilation pipeline this
  repository does not have. The honest workaround would be bounding the tile size before
  handing it over, which is a worse trade.

- **That plugin's own Dispatcher action will crash on a Meguru book.** A gesture bound to
  `copt_derainbow` runs a handler that reaches for `self.ui.rolling` — a reflowable reader
  this one does not have. Meguru cannot patch another plugin, and does not try: its own row
  answers its own event and never takes that path. What would settle it is that plugin guarding
  the call, which is a one-line fix upstream; what it costs is a crash for a reader who bound
  the gesture, which is also a reason to say so in the README rather than only here.

- **The OPDS browser opened over the reader is a surface stock never shows.** Show in OPDS is
  reachable from the reader's Info popup, and `OPDS:onShowOPDSCatalog` builds a browser around
  whatever `ui` it is handed, expecting a file manager: `close_callback` guards
  `self.ui.file_chooser`, `onReturn` and `init` are host-agnostic, and the plugin's own catalog
  row is gated on `not self.ui.document`, so nothing else on that path minds. One thing does:
  the *Choose folder* button of a book's download dialog reaches
  `self._manager.ui.folder_shortcuts`, which a `ReaderUI` has no field for. That is inside
  KOReader's own dialog, one tap away from a browser opened this way, and Meguru does not wrap
  a foreign dialog's callbacks to paper over it. What would settle it is that button on a
  device (checklist item 29); what it costs is one error in the log and a button that does
  nothing, for a reader who got to that dialog from the reader rather than from the file
  manager.

- **The bookshelf record row reads the record as bookshelf cached it.** A shelf draws its
  catalog mostly from a sqlite cache (`lib/bookshelf_opds_db.lua`) rather than from a fetch
  made in the session, and `registerRecordActions` hands the record over as it is held: the row
  is offered only where that payload still carries `opds.stream` and `opds.feed_url`. A record
  written by a bookshelf older than the release that began keeping page streams has neither,
  and a record fetched before a server started publishing streams has no stream. Read off the
  code rather than measured: what settles it is opening a record window after a restart without
  browsing the catalog again, on a shelf whose feed was fetched in an earlier session
  (checklist item 31). A wrong answer costs a row that is absent until the catalog is
  refreshed, and writes nothing.
