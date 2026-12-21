# Panel zoom, and the panel sequence

The panel preference and its stock cascade, the detector, and the three views a long-press can open -- cropped panels, a window over the page, and the free view.

Part of the design record; [CLAUDE.md](../CLAUDE.md) is the map.

## Panel zoom, and the panel sequence

### The preference, and the stock cascade

**The stock cascade, left exactly where it is, with one answer of ours put underneath it.**
What a file gets is KOReader's own rule — the answer in the file's sidecar if it has one, and
otherwise the per-extension entry for its format:

```
the file's own answer (sidecar), if it has one
otherwise  the per-extension entry -- which has nothing to say for what this engine claims
```

The switch is ⋮ → **Panel zoom (manga/comic)** → *Allow panel zoom*, and it is the per-file one
that matters: an answer there is the reader looking at the page, and a file that answered keeps
its answer for good. `installPanelZoom`'s `onReadSettings` wrap is what fills the level below it
for a file nobody has answered for, and the answer it writes is **yes** — KOReader has no
per-extension entry for an extension it does not know, and "no entry" is not the same thing as
"no".

**There is no plugin-wide switch above that, and there was one.** A row (`Panel zoom in Meguru
books`) wrote `Settings.panel_zoom` and the wraps put it on every file that had not answered. It
was removed, by decision: it answered a question nobody asked twice, and the reader who wants no
long-press zoom in a book is looking at that book. What the row could do that the stock one
cannot is nothing the stock one does not already do better, so the choice is now only where it
matters. A `meguru_panel_zoom` key left in an old `settings.reader.lua` is read by nothing —
delete it or ignore it, the way `meguru.sqlite3` and `cache/meguru/` are handled.

**This replaced a design that named an extension, and the reason is a bug the naming
caused.** The row used to govern KOReader's per-*extension* entry for `meguru`, but
the plugin also opens `.cbz`, and the menu appears for those too, because the gate is
`doc.provider == "meguru"`. So a reader looking at a `.cbz` was shown the answer for
markers while the book in front of them followed the `cbz` entry: **the row said "off"
while the panels worked.** A preference for everything Meguru opens has no such gap.

Three wraps, and the third is the one that will be forgotten:

| wrap | job |
|---|---|
| `onReadSettings` | remember whether the file answered for itself, and when it did not, put **yes** where stock put the extension entry; the text-selection fallback is forced off |
| `onTogglePanelZoomSetting` | record that the reader just answered for **this** file |
| `onSaveSettings` | delete the per-file copy stock just wrote — unless that file answered for itself |

The ordering is what makes the first one possible at all: plugins load
(`readerui.lua:464`) **before** the `ReadSettings` event (`:484`), so the wrap is in
place before stock computes a value. `installPanelZoom` is called from
`Reader.install` for that reason.

**The line those wraps must not cross: a file that was only *opened* may not come
away with an answer of its own.** Stock writes the live field into the sidecar on
every save, so without that third wrap a book that was merely opened would come away
pinned on for good, and would ignore the reader turning it off for that book afterwards.
That is why "delete unless pinned" is not the same thing as the old unconditional
delete.

**The file's own answer is stashed when it is read, because the live field is not
ours by the time a press arrives.** `onReadSettings` records whether this file has an
answer of its own (`_meguru_panel_zoom_pinned`) and, when it does, keeps that answer in
`_meguru_panel_zoom_answer`. `panel_zoom_enabled` is stock's gate, and a rival plugin
that answers the same gesture (Panels+) writes over it *later in the same `ReadSettings`*,
so `meguruPanelZoomWanted` asks the stash rather than the field; the per-file row
(`onTogglePanelZoomSetting`) refreshes the stash when the reader answers mid-session.
A press that finds no panel still falls back to **stock's** `onPanelZoom`, never a
rival's, so which engine runs for a refused page is this plugin's property rather than
the page's.

**Two costs are accepted here, deliberately, and neither is a defect to tidy:** a
file the reader switches with the stock row keeps a copy that outlives any change to
the preference; and a `.cbz` opened through Meguru can answer differently from the
same `.cbz` opened by KOReader's own reader, whenever nobody has answered for that
file. Both follow from "the preference is the fallback for everything Meguru opens",
which is what was asked for.

The preference's default is **on**, because that is KOReader's own default for
`cbz`/`cbt` and was this plugin's for markers: a long-press that silently does nothing
on a comic is a surprise rather than a neutral state. The fallback to text selection
is forced off with it: nothing on a streamed page is text, and that fallback reaches
`getImageFromPosition`, which no engine-less paging document answers.

**The `panel_zoom_enabled` entry for `meguru` that the old row wrote is now dead.**
Nothing reads it, and nothing sweeps it — delete it by hand or ignore it, the way
`meguru.sqlite3` and `cache/meguru/` are handled.

**Panels+ sits outermost whichever plugin loads first.** With the usual path order
`meguru.koplugin` loads before `panelsplus.koplugin`: `Reader.install` puts this plugin's
`press` on `hl.onPanelZoom`, then Panels+ wraps it and saves `press` as its
`_panels_plus_original_panel_zoom`. If Panels+ has already patched the highlight,
`PanelsPlus.installHighlight` replaces that saved original instead of overwriting
`hl.onPanelZoom`, so the same chain results. Panels+ ends up **outermost**, holding this plugin's wrapper as the handler
it delegates to. That is the whole mechanism, and it is why the cases come out the way they
do:

| what is installed | who answers a long-press in a Meguru book |
|---|---|
| Panels+, **enabled** | **Panels+** — it is outermost and never calls down |
| Panels+, **disabled** | **this plugin** — Panels+ delegates to its saved original, which is ours |
| nothing else | this plugin |

**And this plugin never steps aside, which is what fixed the third row.** The wrapper used to
check whether Panels+ had patched the highlight and return to stock when it had — reading two of
that plugin's private fields to decide. Those fields are set when Panels+ *patches* and cleared
only when it *closes*, so they answer "has Panels+ taken this instance" rather than "will Panels+
answer this press". With Panels+ installed and switched off, the handler it saved is **Meguru's
wrapper**, and Meguru stood down on top of it: the reader got stock's single-region viewer, in
every book, and the two Meguru panel rows were hidden from them at the same time.

So the check is gone rather than corrected, and the wrapper does one thing: it handles the press.
Whether it is reached at all is then decided by the plugin that is above it — enabled, or off and
delegating — which is a fact about *their* state that they are the ones who can report.

**The `press` handler reads nothing from the other plugin** — no name, no field, no
`isEnabled()` — so a rename or a rewrite on that side cannot make its answer wrong.
Installation and ownership read only the fields listed here (`_panels_plus_plugin`,
`_panels_plus_original_panel_zoom`, `isEnabled`, `opensOnHold`), and all of that knowledge
lives in `compat/panelsplus.lua`; the rest of the plugin talks to the provider registry.
What `press` *does* read off
the class is stock's own `onPanelZoom`, as the fallback for a press this detector cannot
serve: a refused page must land in stock's single-region viewer and never in a second
sequence, or which engine ran would depend on the page.

**Third-party knowledge lives behind adapters and a provider registry.**
`meguru/panelproviders.lua` holds every panel-view provider other than Meguru's own views;
`compat/panelsplus.lua` registers Panels+ and is the only module that touches its plugin
table or fields. `compat/zenos.lua` names the touch zone ZenOS registers so the own menu
can override it, and `compat/magnifier.lua` attaches Magnifier's button to the own dialog.
A companion plugin may register another provider through `Meguru:registerPanelProvider`;
the registry expects the same fields the Panels+ adapter supplies. Registering while a
Meguru book is already open applies the provider to that book: its highlight hook runs,
the owner is re-applied, the two-finger zone is re-registered with its overrides, and the
curated options are rebuilt.

**There is no row for who owns the gesture: one gesture cannot have two owners.** The
*Panel view* row changes shape instead. Panels+ is in the row while it sits above this
plugin's wrapper, is switched on, and **answers the gesture this row sets**
(`PanelProviders.answering`): Panels+ opening on the hold while the trigger is the hold, or
on the tap while the trigger is the tap. Then the row is `panels+`, `off` and the same
three views, with `panels+` first. When Panels+ answers the other gesture the choice is
not offered at all and the row is `off` and the three views — a control that cannot be
chosen is kept out rather than greyed. When offered, `panels+` leaves the gesture to
Panels+ and is the owner a book starts with; `off` is the file's own `panel_zoom_enabled`,
which stops stock's hold before either handler; any of the three views takes the gesture
back for this plugin and opens that view. The owner is a third key beside the view and the
switch: `kopt_panel_owner` per book, `panel_owner` in the series store, and
`meguru/settings.lua` as the default for a book with neither. Disabled, Panels+ is not in
the row, and the owner is not a question.

**Reading the rival's answer, and making it yield, is the price of that row.**
The Panels+ adapter's `present` asks the plugin registered as `panelsplus` whether it is
switched on and checks that our `press` is still below it; `answers` adds whether it opens
on the gesture this plugin uses. `PanelProviders` asks each registered provider in turn,
so the row works with any provider that supplies them. `meguru` ownership is enforced on
two fields: Panels+'s wrapper consults `_panels_plus_plugin` on every hold, so clearing
it makes the wrapper delegate to its saved original — this plugin's `press` — and
`panelsplus` ownership puts the plugin back, all in the adapter's `applyOwner`. The tap
zone lists each provider's `tapOverrides` (`panels_plus_two_finger_tap` for Panels+) along
with the four stock corners, so `meguru_two_finger_tap` is ordered before the rival's zone
whichever plugin registered first or re-registered its zone; the handler consults
`_meguru_panel_yield` and either opens here for `meguru` or declines and lets the rival's
zone answer for `panelsplus`. With the two-finger trigger the hold is not this plugin's,
so `applyPanelOwner` leaves `_panels_plus_plugin` set and only the tap follows the owner.
Panels+ also forces `panel_zoom_enabled` back on while reading settings, so an `off`
would not survive a reopen with nothing else done: `onReaderReady` re-asserts the file's
answer and applies the owner after every `ReadSettings` handler has run.

**For the reader with both installed, that means:** on the gesture this plugin is set to
use, Panels+ answers unless the book, its series, or the `panel_owner` default asked for
one of Meguru's views, in which case Meguru answers; `off` gives that gesture to neither.
The gesture Panels+ is not using stays its own — a hold when Meguru is on the tap — and
Panels+'s own settings still decide what its sequence looks like. Meguru's panel feature —
through the ⋮ → Meguru rows and the file-manager surface — still applies to the
*preference* side of the cascade below, which is per file and independent of who handles
the press.

**The trigger is a plugin-wide preference of this plugin's own — long-press or two-finger
tap.** The *Open panels with* row under Tools → Meguru → Settings writes `panel_gesture`
in `meguru/settings.lua`; it is not part of the per-book cascade, because how a view is
opened is a question about the plugin, not about the book. `Reader.applyPanelGesture` runs
at `Reader.install` (plugin init, before `ReadSettings`), at `onReaderReady` and from that
row: with `two_finger_tap` it registers one full-screen `two_finger_tap` touch zone that
overrides the four corner zones and every provider's tap zone, and `press` returns
false for the hold, so the hold and the tap are never both this plugin's. The zone calls the same `meguruPanelZoom` the hold
does — the panel under the tap, the book's view, the same `meguruPanelZoomWanted` — so
`off` in the *Panel view* row stops both. Choosing *Long press* again, and closing the
book, remove the zone. Installing it at init makes the zone independent of the
`ReaderReady` event reaching the plugin; the registration is idempotent either way.

**Two plugins can own two gestures; they cannot own one.** While Panels+ is enabled and
opens on the hold, the hold is Panels+'s and the tap is this plugin's: each row describes
its own plugin, and neither has to agree with the other. When Panels+ is itself set to
the two-finger tap, both own the tap and the book's owner decides:
`PanelProviders.takesTwoFinger` makes this plugin's handler consult `_meguru_panel_yield`
before opening, so
`meguru` opens here and `panelsplus` declines and lets the rival's zone answer. While the
book is `off`, the handler consumes the tap instead: Panels+'s own tap zone does not read
`panel_zoom_enabled`, so declining would hand it a view the row turned off. That check
runs on the tap, not at registration, because the rival's setting can change while the
book is open.

**Panels+ OCR reads these pages through a bitmap seam on the document.** A reader that has
Panels+ loaded gives its Meguru document the shapes that plugin asks for —
`koptinterface.createContext` and `_document.openPage/getPagePix` — and
`_fillOcrContext` crops the decoded page into the KOPT context as 8-bit grey, scaling by
the context's zoom. The page is decoded at native
size first (`_ocrPageBB`), fetching a stream page only when it is not already cached, so
the hold that asks for OCR has usually paid for the render already. `getTextBoxes(pageno,
seed)` adds the dialogue boxes used by the phrase hold; it answers only with a seed,
because stock text selection calls it without one and must keep seeing no text layer.
`doc_language` defaults to `eng` and `tessocr_data` is KOReader's own directory; Panels+
swaps in its bundled model for a lookup. Without `ffi/koptcontext` the seam is not
installed and nothing changes. A full-page context is Panels+'s native panel detector, so
the same seam can answer that fallback too.

**The panel view is also an action, `meguru_panel_view`, offered in the gesture, profile and
other action lists while a Meguru book is open, and it toggles.** A long-press names a panel
with the finger; an action has none, so it opens the page under the screen's centre from its
**first panel in reading order**, in whichever of the three views the book is set to. While a
view is up it is the topmost window and the one that receives the event, so there the same action
closes it. The action is registered where the pair-offset action is, and removed when the book
closes, so a stored choice of it is simply skipped by the Dispatcher in any other book.

### The sequence

**The panel view shows the page's panels in reading order, one at a time**, whichever
gesture opens it.

`meguru/panel.lua` is the detector, and it is pure: a decoded page goes in
(`Image.rasterFor`), ordered panels come out in **full native** coordinates. It
knows nothing about documents, pages or fetching — `MeguruDocument:getPanelsFromPage`
is the seam, and it hands over one decoded buffer and takes back a list.

**A panel is a quadrilateral, and its rectangle is only the box around it.** The
cut reasons about rectangles, because every projection and every gutter in it is
axis-aligned — but the panel a reader is shown is bounded by *lines*, and a panel
whose borders are slanted is the case this detector exists for. So a panel carries
both: `x, y, w, h` is the bounding rectangle, and `planes` is the four
half-planes of the quadrilateral inside it, `A*x + B*y + C <= 0` for the inside.
The two are the same rectangle on a page whose panels are square and differ by a
wedge wherever one is not, and that wedge is what a rectangle crop cannot help
showing — the strip of the panel next door that runs along the slant. `planes` is
what the crop is cut to and what a touch is tested against; the box is what MuPDF
is asked for, because a pixmap is a rectangle and a clip path is not available.

**And the box is the cells the ink was found in, with no paper added to it.** A
panel's ink is found in whole cells and the cell it was found in is named by its
*index* — the region's first cell on the left and the top, its last on the right
and the bottom — so the crop runs from the start of the first cell to the *end* of
the last. Reading that index as a line instead is the mistake both earlier versions
made: `- 1`/`+ 1` gave the left and the top a cell of paper and the right and the
bottom none, so the panel sat low and right inside its own crop, which is the
asymmetry a reader reported; `- 1`/`+ 2` evened the two out by giving all four sides
a cell. Measured on drawn panels — a 480x720 control, where one cell is one page
pixel, and 36 pages whose two edges each walk across a cell (10/3 px) — the paper on
the left against the paper on the right goes from **4.72 px against 1.50 px** to
4.72 against 4.83 and to **1.39 against 1.50**, and the control's crop from 19..460
to 19..461 and to **20..460**: the ink's own cells, flush on all four sides. Nothing
is shaved by that, because the ink of the first and of the last cell lies inside
those cells. A *slanted* edge is a line and not an index and keeps its own rule —
there the box is the bound of a line and the mask cuts to it.

**On a dark page the crop keeps a cell of that background as a frame**, which is the
same rule from the other side: flush is right where the artwork sits on paper — the
panel's own black border is its frame there — and wrong on a page whose background is
black, where it hands the reader bare artwork on the viewer's own white field. So a
background darker than `PANEL_DARK_BG_LUMA` (128) keeps `PANEL_DARK_FRAME_CELLS` of
itself, one cell, on each *side* whose neighbouring strip is background — not a
neighbour panel's ink, and not off the page. The background is `backgroundFor`'s
estimate, which the ink map already carries, so the rule costs a walk over the cells
beside one edge and nothing in the scan. Drawn at 480x720: a dark page whose artwork
covers cells 40..440 crops to **39..442**, where the same page on white crops to
40..441.

**The cut's own lines *are* the panel's borders, which is why this costs nothing
to know.** A sheared split puts its separator on the line of constant index in the
sheared projection — `y = split + slope * (x - xmid)` — and `xmid` is the region's
own mid-line, so the value the projection found *is* the separator's position
there. Measured against the reported page's ink map, column by column, that line
reproduces the tier separator to within half a cell, and at the region's two ends
it lands on 285 and 247 where the panel's own border does. So the geometry was
always there and the old code threw it away, keeping the integer `split`; `cut`
now carries the four edges down the recursion and a leaf keeps them. A side the
*trim* moved inward is the panel's own border and becomes that constant; a side
still sitting where the region's was was made by a split and keeps the split's
line. Projections are clipped to the same four planes while a region has a slanted
side: the rectangular child also contains a wedge of its sibling beyond that line,
and counting that wedge fills the empty gutters the next cut looks for (chapter
168931 p041/p065/p066/p090 all split into their visible panels with it).

A leaf whose edges include a slant is trimmed once more against those four planes
before it is emitted (`tightBounds`): the rectangular cell inherited from a slanted
split keeps a wedge of its sibling in a corner, and that sibling ink must not count
as the leaf's own bounds. Without it a panel's right edge can run to the page margin
on a sibling's corner ink and the preview shows the margin (170156 p34, panel 2).

**A panel is a band of a page, and the cut finds it by slicing on the widest empty
band.** The page is scaled to a 480-pixel *width* scan; the background is the
**median luminance of the outer one-percent ring** — the median and not the mean,
because a ring that is three quarters paper and one quarter a bleed has a mean the
page does not contain anywhere — and a cell is ink when it departs from it by more
than `PANEL_INK_DELTA`. The map is then sliced recursively: find the widest empty band
across the region, split there, recurse into both halves, and stop when a region has
no empty band left. Comic and manga pages are laid out as nested bands — a page splits
into tiers, a tier into panels — so the cut reproduces that structure directly. The
one piece of the reference's background estimate that is not redundant is carried
over: a mid-grey median is overridden to white when some row or column of the page is
genuinely near-white, which recovers a paper colour dimmed by a scan. Before either,
a flat dark mode of the ring wins: when the most frequent ring luminance lies in
`[PANEL_BG_MID_LO, PANEL_DARK_BG_LUMA)` and covers at least `PANEL_BG_DARK_MODE_FRAC`
(20%) of the ring, it is the background. Pages with flat dark gutters put the ring
median in the valley between dark grey and paper (chapter 170158 p113/p114: ring mode
32, median 94); the median or a white override maps both panels and gutters as ink.
Pure black is usually artwork touching the page edge, so a mode below
`PANEL_BG_MID_LO` leaves the median path in charge. When that median lands in
`[PANEL_BG_MID_LO, PANEL_BG_MID_HI)` and neither a row nor a column is near-white, a
near-white ring bin covering `PANEL_BG_WHITE_MODE_FRAC` (15%) of the ring also yields
255: black panel borders and a dark scan edge can hold the ring near half black and
half paper, leaving the median in the antialiased valley between them (chapter 212999
p035: ring mode 1 at 41%, white mode 255 at 20%, median 84). This also changes the
estimate on chapter 171468 p080, which lets the thick-bar pass split it into 3 panels
instead of 1.

**The map is 1.3's with that one exception, and "a faithful port of 1.3" was true of
the cut and not of the input to it.** The override comes from the *newer* reference,
which has a colour-aware map; 1.3's `_pagebitmap.lua` is 327 lines over a single
grayscale scalar with no colour path at all. The override is kept — it is earned on
dimmed scans — but it is named here so it is not mistaken for part of the port, and
it cannot have caused the pale-band failure above: its condition needs the ring
median in `[32, 224)`, and a page with a white band has a white border.

The one input that *was* wrong is the luminance, shared with the crop scan; see the
colour section for what the mean did to a tinted page and why the fix is a formula
rather than a threshold. **Anything that reads this map reads a luminance, and every
new reader of it must too** — a consumer that computes its own brightness is how the
divergence that produced a spurious panel got in.

Two things complicate the cut, and both are ported. Panels are rarely drawn square,
and a gutter tilted by two degrees leaves no column empty from top to bottom — enough
to stop the straight cut dead. When no straight gutter exists and an axis already has
a near-empty line, a ladder of slopes from under a degree to sixteen and a half either
way is tried instead and the projection is taken along the slanted line. **The split is then one line
through the middle of the empty run that projection found** — a run of empty *lines*
in the sheared projection is a run of empty *columns* through the region's own
mid-height, because `shift` is measured from the region's mid-line and is zero there —
and the two children are cut apart at it, so their crops do not overlap at all. A
rectangle cannot follow a slanted separator, so each child keeps a wedge of its
neighbour on one side and gives one up on the other; which way round that falls
depends on where on the page the reader is looking, and it is the price of the crop
being axis-aligned.

**And the ladder's slope is not the separator's angle — which is what a reader met.** A slope
shallower than the true one reads empty just as well whenever the trough is thick: the
projection *is* the "is this line empty" test, so a wrong-angle line through a thick trough
passes it. On the reported page (Kavita `chapterId=187445`, page 11 — a dark page whose
tiers are drawn at about −0.115) one separator came out as **−0.090 at one node and −0.060
at the node inside it**, while the drawn border measures **−0.113**. Both panels' crops then
cut across their own border: measured with the real mask, the edge stood **31 px above the
drawn border** at one end of the crop and the box clipped about **50 px** off the panel's
corner. That is what "the masking is not parallel to the cut" means, and it is the ladder's
arithmetic rather than the page's.

So every slope is tried and its candidates are scored before one is cut: the longest empty
run first, then the most balanced pair of children, then distance from the page's last
slope; a candidate whose children fall below the panel floors is refused rather than peeled
as a sliver. A slanted candidate also has to stay inside the region over the whole edge it
crosses — a line that clips a corner leaves the region before its end, and the sheared
projection counts the clipped cells as empty, so it reads as a gutter without being one.
A steep slope (past 0.150) needs an empty run at least two projected lines thick, because
a one-line gap in diagonal artwork at 0.30 splits a real panel (chapter 171468 p030) while
a one-line gutter at −0.06 is real (p055). A split that would strand a child narrower
than 10% of the page at the page edge is the margin, not a panel
(`PANEL_LINE_EDGE_STRIP`), and the same rule refuses such a drawn line. The chosen line
is then re-measured from the pixels as described below.

So the line is now **measured from the pixels** once the ladder has found where the
separator is (`refineShearedSplit`): across the region, the middle of the empty trough that
line sits in, walked unbounded and refused when it reaches the region's own edge — the
straight cut's own rule, the one that keeps a page's outer margin from reading as a
separator. On that page it gives **−0.1119** from 391 of 417 lines (residual 1.78 cells),
and the region inside it −0.1134 (119 lines, 0.94). Both panels of one separator now carry
the *same* line, and the crop's edge lands within a pixel of the border where it stood 31 px
off.

Four guards keep the measurement honest, and each is bracketed against a page rather than
chosen: at least 8 lines and a quarter of the region's length; a residual ceiling of 2.5
cells; a slope ceiling at the ladder's own reach; and a minimum change (0.005 in slope), below which the
ladder's line is left exactly as it was — which is what keeps every page whose separators
are straight out of this arithmetic. **The residual is the one that matters**: a trough
whose centre *steps* — a paper page's tier gutter where a bubble pokes into it — fits a line
with a deceptively small residual if the fit is taken over few points, and the per-line fit
refuses what the sums do not (`k198473` page 34: 10.6 cells against 1.78 on the page this is
for). A fit taken over six slab sums was tried first and rejected on exactly that page: a
six-point fit cannot see a step, and it reported 1.20 there. A fitted line that lands on the
region's own edge is **not a separator** but a residual band left by the parent's cut, and
it ends the search instead of being re-taken — the rule that stops a child from overwriting
the line its parent gave it.

**The ladder runs in 0.0025 rungs from 0.005 to 0.015, then steps by 0.015 — and the
step was 0.035 once.** A reader reported that panels separated by a *slanted* gap
merge more often than square ones, and that is the shear's own arithmetic:
`floor(slope * (x - xmid) + 0.5)` means a ladder half a step off the true angle walks
the gap across the region, and at 0.035 the drift over a 480-cell width is up to 8
cells. A separator two cells thick then spreads over three or four projected lines
and none is empty enough for the shear's allowance. The measurement, on the second
chapter: a 0.005 step — six times the work — gives the *identical* panel count on
every page tried, so 0.015 is not a compromise; the finer ladder moves one page (its
35, 3 panels to 4) and nothing else, including the first chapter's reference page at
6 panels, whose tier separator sits at 0.115 and is therefore nearer the 0.120 rung
than 0.105. The 0.005–0.015 rungs cover sub-degree skew: chapter 185471 p135's bottom
separator is tilted about 0.009 (0.5°) and crossed by speech bubbles, so no straight
row is empty (minimum 3% ink), and the 0.015 rung drifts out of the trough; 0.010
plus one allowed sampled ink cell finds the sixth panel. Chapter 185471 p144 has a
tilted vertical gutter near 0.007 (0.0075 rung) and page 22936-214568 p057 has column
separators near 0.012 (0.0125 rung). The ladder starts at 0.005 rather than 0.0025:
the 0.0025 rung split a back-cover synopsis through its pale artwork.

**A narrow slanted gutter supplies its own slope through `chainSlopes` when the ladder
finds no cut.** Chapter 170340 p030/p031 draws 1–2-cell gutters at about 0.054–0.084
where every ladder rung is far enough off that the projection spreads the gap until no
line is empty (p030's top tier needs -0.054; p031's tier separator 0.084 and verticals
-0.036 and -0.069). `collectChainSlopes` walks each axis for background runs bounded by
ink that are no wider than `PANEL_CHAIN_GAP_FRAC` (3% of the cross-span), links runs on
successive lines into corridors, bridges up to `PANEL_CHAIN_BREAK_LINES` (2) missing
lines, and fits a line to each corridor's centres. A corridor covering at least
`PANEL_CHAIN_MIN_FRAC` (25%) of the span with residual at most
`PANEL_CHAIN_MAX_RESIDUAL` (1.5 cells) contributes its slope; up to
`PANEL_CHAIN_MAX_SLOPES` (6) distinct slopes (dedup 0.001) are tried through the same
`trySlopes`, `refineShearedSplit`, gap and body-veto path as any ladder rung. The
ladder itself stays coarse because the fit resolves the angle from the pixels. On the
364-page live corpus the fallback changes p016 (2→3), p042 (1→2) and p110 (2→3), all
slanted separators, and adds about 7% to probe runtime.

**Handing both children the whole projected band is what this replaced, and it is the
worst defect this detector has had.** Widening the run by `drift` at each end gives the
axis range the separator sweeps over the *whole* region; both children were given all of
it, so each crop overlapped the other by twice the drift and the cut itself landed up to
`drift` cells away from the separator. `drift` is `|slope| * extent / 2`, which on a page
whose tiers are tilted is not a wedge but most of a panel: on the reported Kavita page —
480-wide scan, 6.5 degrees, a 482-cell region — `drift` is 28 cells, a 5-cell run became
a 61-cell band, and a two-panel split cut 30 cells above the boundary left one child
holding the bottom of both tiers. That child then had the tier's black border line
running through it, which is ink where the *next* split needs emptiness, so it never
split again and came out as one panel where the page has two; and the child on the other
side of the band was carved into thin full-width strips by the recursion re-finding the
same band. The page went from `7 panels` to `6` and from one of them being right to five,
measured with `tools/panelprobe.py`.

The two ratios are separate constants (`PANEL_GUTTER_INK_RATIO` and
`PANEL_SHEAR_INK_RATIO`) and the reason is arithmetic rather than taste: the sheared
projection samples every `PANEL_SHEAR_STEP`-th column, so a line's count comes from half
as many cells and carries twice the variance, while its `span` is `width / step`.
`PANEL_SHEAR_INK_RATIO` is 0.005, which on that half-sampled span buys about one ink
cell (the straight cut's 0.005 of full width buys about two). Giving the shear the
straight allowance in cells lets a near-empty line *through white artwork* read as a
gutter and split a two-panel page into three, the middle child carrying the bottom of
the upper panel and a strip of the lower; one sampled cell stays under that failure and
still lets a slightly skewed gutter crossed by a bubble outline separate (p135).

A sheared cut must also leave ink on both sides: after the line is chosen,
`projectRowsSheared`/`projectColumnsSheared` are run at its slope and each child's mean
ink must reach `PANEL_SHEAR_CHILD_INK` (6%). A full-page illustration with radial speed
lines can otherwise show an empty diagonal line through its white background and split
off a nearly blank strip (chapter 170157 p199 stays one panel). A sheared cut is also
refused when either child is narrow and text-dominated (`rectChildIsText`: area under
`PANEL_TEXT_CHILD_AREA_FRAC` 35% of the region and at least `PANEL_TEXT_CHILD_FRAC`
55% small-component ink): a white gap inside a panel can read as a slanted gutter, and
the split would isolate a speech bubble from its panel (chapter 185471 p120's
bottom-left panel stays one leaf instead of cutting off and rejecting the bubble).

A line can also be *empty* because it runs through the white inside a speech balloon or
a blank panel margin rather than a gutter: chapter 170158 p35 cut the bottom panel's
thought balloons into extra leaves, and chapter 171468 p055/p088 split a full-page
illustration into three. The line is refused when more than half its lines sit in an
empty run wider than `PANEL_SHEAR_GAP_FRAC` (10% of the region's cross-span). Measured
separators have a median trough of 1–6% of that span, the false lines 11–74%. On the
218-page corpus only p055/p088 (3 panels to 1) and the cover 16388 p001 (6 to 5)
change.

**A second rule guarded the band's other symptom, and it is now inert.**
`segment` drops **a leaf contained entirely in another leaf**, on the map's cells before
the conversion to native, where the comparison is exact. It was written for what the band
did next: a child split again on the band it had been handed left a strip behind whose
top reached back over the other child's box, so the reader saw the same artwork twice and
the lower panel lost its top. It was measured over two dozen pages of two chapters then,
and fired on two of them. With the split taken as a line the children are disjoint along
the axis they were split on and a trim only shrinks one, so no leaf can contain another —
across the 23-page sample it now drops nothing. It stays because that is a property of the
shape of the cut rather than of this code: it costs a few hundred integer comparisons on a
list capped at `PANEL_MAX_PANELS`, and the change that would make it live again is a change
to the cut. Removing it on the evidence of a sample where it does nothing is the exact
mistake its own history records.

The two rules cost different things and neither is free. The strict ratio could
regress a page whose separator is a real gutter carrying JPEG noise, since the sheared
line must now be genuinely empty. The containment rule drops an **inset panel** — a
small panel drawn inside a larger one — which is believed rare (the surround would
have to be a rectangle for the cut to produce one) and has not been measured on a page
that has one; if a small panel ever goes missing, that is the first thing to look at.
The other is page furniture: a scanlation
credit line clears both size floors comfortably, so `emitLeaf` rejects it on the
*conjunction* of elongated and nearly inkless. Neither test works alone, and the
measurement below, under *page furniture*, says so.

The scan targets the page's **width**, not its long side, and that is not cosmetic: a
1600x2400 page maps to 480x720 — one cell per 3.3 page pixels, so a 10-pixel printed
gutter is 3 cells wide. A ceiling on the long side would give 320x480, one cell per 5
pixels, and the same gutter 2 cells wide. `PANEL_SCAN_MAX_CELLS` then caps the cell
count, and it first bites past 5.2:1 — a webtoon strip, and only a webtoon strip.

**A separator one line thick is a separator, and the floor was refusing it.**
`min_gutter` was `max(2, floor(min_dimension * PANEL_GUTTER_RATIO))`, and on this scan
geometry the shorter side is the *width* — 480 for every page that fills the screen — so
`floor(480 * 0.005)` is 2 and the floor never bound. The second reported chapter has
nodes that merge with a line already *under* `PANEL_GUTTER_INK_RATIO`: a row with 2 ink
cells out of 450 against an allowance of 2.25, a column with 2 out of 198. They were
refused for being alone. **`PANEL_GUTTER_RATIO` is 0.004 and the floor is 1** — two
numbers because the floor alone cannot do it: 0.005 of 480 floors to 2 whatever the
floor says. Measured over 21 pages the change moves exactly two of them — `p33` 2→3 and
`p100` 1→2 — and leaves every other page identical, including all three full-page
illustrations, every dense action page, and both control sets. The other merged nodes on
those chapters have no such line at all (82 ink cells out of 480) and stay merged; see
Known open items for the three ways that was measured against. On a dark-background
page (`bg < PANEL_DARK_BG_LUMA`) straight gutters use `PANEL_DARK_GUTTER_INK_RATIO`
(0.05) and a body needs `PANEL_DARK_VETO_SIDES` (3) straight sides to veto the cut:
dark gutters are crossed by bright speech bubbles and sound effects whose ink exceeds
the ordinary 0.5% allowance and can connect both panels into one one- or two-sided
body (chapter 170158 p113/p114). Non-straight passes keep the ordinary veto.

**The thresholds are 1.3's, and this is the part to read before "improving" anything
here.** `panels_plus` ships this same cut; its later version loosened
`segment_gutter_ink_ratio` from 0.005 to 0.05, doubled the minimum panel area and
switched `segment_shear` off. Porting that later version's code *with its own numbers*
produced exactly what a reader would report: a panel cut in half on a white band
inside its own drawing, because at 0.05 anything faintly bright counted as empty; and
no cut at all on a skewed page, because the only answer to tilt had been turned off.

| | 1.3 — used here | later version |
|---|---|---|
| gutter ink ratio | **0.005** | 0.05 |
| shear | **on** | off |
| min panel area | **0.005** | 0.01 |
| live detector | this cut | connected components |
| what the components give | **a veto on a split** | the panels |

**The connected-component detector is deliberately not ported as a detector.** It
groups ink into connected bodies and keeps each one as a box, merging only boxes that
entirely contain one another. So a component and the panel it sits inside stay two
boxes, and the reader sees the same panel twice with slightly different crops. The cut
cannot produce that: its leaves are disjoint by construction. That is the whole
argument, and it is why "the reference's live detector" is not by itself a reason to
port something — the reference's live detector is whatever its authors last switched
on, not a verdict.

**Its bodies of ink *are* ported, as a veto on the cut — and that is what closes the
`05790d1` question rather than re-opening it.** `05790d1` replaced the cut with the
component detector on the grounds that a genuinely white band *inside* a panel was
being cut in two; `9c9f042` put the cut back, on the grounds that the component
detector showed the same panel twice — and neither commit had a device reading behind
it. Both were right about their own symptom and neither had to lose: the cut keeps the
detection and the crop, and the bodies say only where a panel's box *is*, so a split
can be refused when its band would run through one. So the thresholds are the part to
keep *and* the algorithm is not the part to swap — what came across is the evidence,
not the pipeline.

`meguru/panel`'s `collectBodies` is the reference's `collectComponents` and the frame
evidence it carries, and nothing else. Left behind, each for its own reason: the
containment rule (a box inside another is a *subset* of the veto it is already under,
so it would be dead weight), the sampled small-box frame test, the joining of floating
bodies to the framed neighbour or tier they belong to, and the tier grouping — none of
which the veto needs, because it wants a panel's box and not the final list of panels.
`lineSupport` and `frameSides` are 1:1, values included, and the five `PANEL_BODY_*`
constants are the reference's own; the prefix is this file's so that what they feed is
not mistaken for a detector. The one structural departure is that the scratch arrays
are allocated per call rather than held for the process with a `clearScratch` to release
them: a detection is a long-press, the peak is the same either way, and a second
lifecycle is one more thing to keep in step.

**The rule, and the drawn page that decides it.** A candidate split is refused when the
band it would cut on lies strictly inside a framed body's box on the cut axis *and* the
body spans the region on the other — a band at the body's own edge is that body's frame,
and cutting along a frame is what the cut is for. Refusing one candidate leaves the
other axis to be tried; when both axes fail, the slanted search and the drawn-border
pass still run, and a sheared band is checked against the same bodies with the line it
sweeps over the region, so a slanted cut through a framed panel is refused as well.
The drawn-border pass requires `PANEL_LINE_VETO_SIDES` (2) straight sides before a
body may veto it: a one-sided body is artwork touching a border, whose box can span the
border line itself and block a real panel separator (p141's two stacked panels were
merged by one), while two-sided bodies still veto an interior art line.
When none finds a separator the region is emitted as **one leaf**.

The page that proves the rule is drawn rather than found, and the arithmetic is why the
control that already existed could not do it: **a row of the band carries the panel
frame's two vertical strokes**, and a row counts as empty only while it holds at most
`PANEL_GUTTER_INK_RATIO * span` cells — 2.21 of the 443-cell span a 1600-px page maps
to, one cell being `native_w / 480` page pixels. A 5-px stroke is 2 cells a side, so
4 > 2.21 and `controls/02_white_band_inside` does **not** reproduce the failure: the cut
returns one leaf there, and always did. A one-cell frame does. On a 480x720 page, where
the scan *is* the page, a framed panel with a dense stipple and a full-width hole
through its own drawing gives **2 leaves without the veto and 1 with it** — the panel cut
in half at the hole, and then whole — while the same page with the hole stopped short of
one side gives 1 either way, which is the guard's other half: it must not fire where the
band was never a gutter. In the probe the whole thing is visible in three lines: the body
`19,19 443x683 sides=4`, `veto rows 345..374 runs through body 19,19 443x683`, and the
leaf count. `--noveto` is that same run with the body pass emptied, and it is byte for
byte the parent commit on every page tried.

**On the 15-page sample the veto changes nothing at all, and that is the honest result
rather than a reason to drop it.** All 15 come back with identical leaves — counts and
boxes both — before and after; two of them (p113, p115) refuse a candidate that the
other axis would have won anyway. The reason is that the cut on this chapter mostly
*merges*: p112 returns the whole page where the component detector returns four panels,
and merging is the one failure a veto cannot make worse. The rule is kept for the same
reason the containment filter is kept — it guards an invariant this sample does not
happen to exercise — and the drawn page above is the evidence that it lives.

**An empty row between side frames is panel interior, not a gutter.** A drawn-line cut
removes the border line it cuts on, so a child may no longer contain the panel's vertical
borders; a white gap inside a tall panel then reads as a full-width empty row.
`insideSideFrames` refuses the horizontal cut when an ink column just outside each side of
the region (within 8 cells) crosses the whole empty band and ink covers at least 75% of
the region height; a real stacked gutter has the side frame interrupted at the band
(chapter 197615 p138's tall right panel stays whole, and chapter 171468 and random counts
are unchanged).

**A page made mostly of small ink components is text, not panels.** `collectBodies`
already walks every ink component; it also sums the cells of components under
`PANEL_TEXT_COMPONENT_FRAC` (0.3% of page cells). When that sum reaches
`PANEL_TEXT_INK_FRAC` (40%) of the page's ink, `segment` skips the cut and emits one
full-page leaf, so credits and contents pages stay whole instead of being split at letter
and line gaps (chapter 170157 p200 and chapter 171468 p002/p147 return 1). A page with a
contiguous ink line spanning `PANEL_TEXT_BORDER_FRAC` (60%) of a dimension is panel
structure rather than a text mark and is excluded from the gate while its small-ink share
is below 60%: chapter 197615 p185 had 45.8% small ink from screentone and dialogue but
full-width panel borders, and now splits into 3 panels. Above that 60% share the page is
still text even with long rules, so colophon pages (random p210/p214 at 77–78%) stay
whole. The same walk marks those small components in `small_mask`; `emitLeaf` drops a
sub-page leaf whose ink is at least `PANEL_TEXT_LEAF_FRAC` (90%) small-component cells,
so a text block or caption footer that survives the page gate is not a panel. Measured
on the combined corpus, chapter 16452 p141 loses its `Ch. 18 End` footer (2→1), chapter
14907 p183 loses five rain-margin slivers (7→2), promo/credits pages 16415 and 21529 fall
back to one whole page, and the text blocks of back-cover pages split fewer boxes. A
page under `PANEL_SPARSE_INK_FRAC` (15%) with no long ink line is likewise a sparse
cover or promo illustration, not a panel grid, and also skips the cut: the two
16388-171390/171394 p001 covers and promo page 16737 p164 return one whole page where
they split into 3–4 title or text boxes. On a pure-black background (`bg` below
`PANEL_BG_MID_LO`) one unframed body covering `PANEL_DARK_SPLASH_COVER` (90%) of both
dimensions marks a dark splash or title page and likewise emits one whole-page leaf
instead of cutting its bright artwork, title and white scan margin apart (chapter
212999 p178). The drawn-border and sheared passes also
refuse a cut that would strand a narrow text-dominated child (`lineChildIsText` and
`rectChildIsText`, same 35% area and 55% small-ink limits): inset narration boxes have
border lines that look like separators, and chapter 170158 p166 stays 3 panels instead
of cutting its two caption boxes into separate leaves. Straight column cuts use a
stricter text veto (`straightChildIsText`, 85% small ink) so a speech bubble or margin
sliver is not cut off a borderless panel; it is skipped when either child contains a
framed body, and `emitLeaf` keeps a framed caption leaf (`childHasCaptionBody`) unless
the box is a thin footer. Chapter 214374 p091/p011/p100 keep their speech bubbles with
their borderless panels and p013 keeps its four framed caption boxes.

**An occluded gutter is still a cut.** When no straight, sheared, thick or drawn-line
cut fires, a 2–28-line band whose lines stay within `PANEL_OCCLUDED_GUTTER_INK` (10% of
the span) while a thicker drawn border sits within `PANEL_OCCLUDED_LINE_NEAR` (4 cells)
can split panels separated by a white gutter crossed by bubbles. At least
`PANEL_OCCLUDED_COVER` (75%) of the perpendicular span must stay clear, no occlusion run
may exceed `PANEL_OCCLUDED_GAP_FRAC` (15%), the clear part must reach both ends within
`PANEL_OCCLUDED_ANCHOR_FRAC` (12%), the band's mean ink must stay below
`PANEL_OCCLUDED_MEAN_INK` (3%) and both children above `PANEL_OCCLUDED_CHILD_INK` (6%);
the pass recurses up to `PANEL_OCCLUDED_MAX_DEPTH` (3). Chapter 214374 p155 splits into
its six panels, and nine corpus pages gain panels (p003, p060, p093, p111, p127,
22936-214568 p156, 16388-171390 p085, 16900-175616 p076, 20510-198525 p080).

**A drawn border is a separator when it is a sharp thin ink band across the region.**
`lineBands` takes projection peaks at `PANEL_LINE_SUPPORT` (0.85 of the region span) whose
neighbours fall below 85% of the peak (`PANEL_LINE_SHARP`) and whose thickness is at most
`PANEL_LINE_MAX_THICK` (6); the pass accepts only bands up to `PANEL_LINE_THIN_MAX` (2)
cells thick, since a thicker stroke is lettering or a solid bar, not a drawn line. A cut
is refused through a framed body or when the line
crosses a framed body's interior (three or more straight sides, more than 10% of its size
from the edges — a narration box, a wall line or a stroke that happens to line up with
another panel's border, not a panel border; `PANEL_LINE_FRAME_SIDES`,
`PANEL_LINE_FRAME_MARGIN`), needs both children above `PANEL_LINE_CHILD_INK` (6%) and
the panel floors, needs at least one side to be paper (`PANEL_LINE_LIGHT`, 40%), and
refuses a band that would strand a narrow strip at the page edge (`PANEL_LINE_EDGE_STRIP`,
12%). An anti-aliased one-cell peak may widen by one shoulder cell at `PANEL_LINE_SOFT`
(0.78) if the combined band keeps `PANEL_LINE_SUPPORT` and sharpness (chapter 214374
p100's shared panel border). Inside a low-sided body that runs past the trimmed region
only a stroke with `PANEL_LINE_DARK_CONTRAST` (0.45 of the background) counts, so grey
art strokes leave chapter 170342 p010's middle panel whole. A body that covers the
region still lets a border split when a `PANEL_LINE_GUTTER_CLEAR` (85%) empty two-cell
strip borders it and a second stroke at least `PANEL_LINE_GUTTER_PAIR` (0.70 of the
span) lies just beyond, which is the pair of touching panel borders in chapter 214374
p011.
Parallel bands within `PANEL_HATCH_GAP` (18) are dropped when two or more repeat around
one, and a page carrying `PANEL_HATCH_BANDS` (6) sharp full-span strokes at 0.80 support
disables this whole pass; so does a typographic cover's mix of many partial thin strokes
and two or more thick letter strokes at 0.60 support (`PANEL_HATCH_WIDE_THIN` 10,
`PANEL_HATCH_WIDE_THICK` 2). Without that second test the covers of 16324-170619-p001,
16900-175616-p001 and 16900-175618-p001 split into speed-line and title-rule boxes
instead of one whole page, while p053 and p145 keep their line splits. This pass runs
only when no straight or sheared cut was found, so a page the cut already decomposes
keeps its exact leaves. On
chapter 171468 no page's count falls: p007 1→4, p008 2→3, p009 2→4, p027 1→2, p037 1→3, p039 2→4,
p048 1→3, p049 1→2, p053 1→3, p056 2→4, p058 1→3, p061 1→3, p070 1→2, p075 1→2,
p111 2→3, p125 1→2 and p145 1→3 (p081, p082, p086, p089, p091, p094 and p103 repeat
the same pages later in the chapter). The reference pages of `docs/development.md` keep
their six leaves.

**Solid dark bars at a page edge and between panels.** Before the cut, a full-height
column bar or full-width row bar touching a page edge (two or more cells deep, every
cell ink, at least 85% of cells at luma ≤ 96) is cleared from the map: it is the scan's
black margin, and left in it keeps every row non-empty and connects every panel into
one body. The same test runs per cut node against its own region (`PANEL_EDGE_BAR_MIN`,
4 cells): a black bar exposed at an edge by a split is trimmed from the leaf's box
without touching the map, while a dark halftone at an edge stays because its luma is
too high. A full-span dark bar inside the page is a thick border (`thickRuns`): 4 to 20
rows or columns at `PANEL_THICK_LINE_SUPPORT` (0.97) of the region span, with at least
one neighbour below `PANEL_THICK_LINE_SHARP` (0.80) of the bar's peak so a black column
of artwork is not one; both neighbours must also hold ink, so a bar beside an empty
gutter is left to the thin-line pass. Dense art beside a black column drops only to
95%/83% of the peak and is refused (chapter 171468 p021's top panel), while separator
bars drop to 56–75% on one side. A low-sided body (fewer than
`PANEL_LINE_FRAME_SIDES`, 3) whose box covers the whole cut region is the grid of
borders itself rather than one panel, so the thick-bar pass lets its bars split instead
of vetoing on it: chapter 212999 p035/p037, with 15–16-cell black separator bars and a
near-black scan strip at right, give 5 panels each instead of one. A framed body
covering the region still vetoes thick bars, so chapter 170342 p118's top panel is not
split by a dense halftone column and its lower panels split on the drawn gutter. Once a
thick bar has cut a node, its descendants keep only the thick-bar pass: straight gutters
(a white column inside an illustration), shear and thin lines are not tried there; the
flag is restored when that subtree returns, so sibling regions keep their cuts. On
chapter 170156 p134 this gives 4 panels (top, middle, bottom-left, bottom-right, the last
ending at its black right margin), chapter 171468 p048/p081 1→3, and the edge bar is
trimmed off p049/p082.

Also not ported: the comic border-stroke plane (`segment_border_split`), off in 1.3's
own defaults and for a good reason — at map resolution a shared border between two
bled panels and a black line drawn *through* one panel produce byte-identical maps, so
the pass splits real panels in half on any page carrying such a line.

**There is one detector, and it replaced two.** `getPanelFromPage` used to carry its
own conservative gutter scan as the fallback; two detectors meant two different crops
for one page depending on which path asked. It is now a thin wrapper returning the
panel `Panel.indexAt` finds under the touch, and it passes a **constant** direction:
in the detector the mode orders the list and nothing else, and this function returns a
rectangle rather than an index, so the order cannot reach the answer.

**Order is a reading direction, and the direction is the book's.** The list is split
recursively by the widest gap between two groups ordered by panel centre: a horizontal
cut clean to `PANEL_ORDER_CLEAN_FRAC` (1% of the span) first, then a clean vertical
one, then a vertical cut within `PANEL_ORDER_TOL_FRAC` (12%) because leaning panel
boxes overlap, then a horizontal cut within that tolerance. Horizontal splits run
top-to-bottom; vertical ones run left-to-right for a comic and right-to-left for a
manga. This reads leaning columns top-to-bottom before their neighbour instead of
letting a wide bounding box merge rows (chapter 214662 p8/p56/p57: p56 reads its right
column `1,4` then the left block, p57 reads the right leaning column `1,3` first).
A region with no valid split falls back to top edge then x in the book's direction.
The direction comes from
`Reader.panelZoomMode(ui)`, which reads `ui.view.inverse_reading_order` first — the
resolved value, which is what turning a page already obeys — and falls back to the
document's `opdsbook_manga`, and then to the plugin-wide
`Settings.get("manga_order")`, only when the view cannot answer. The document is told
the mode rather than reading it, because a document has no view.

**The viewer subclasses `ImageViewer`, and stock does the rest.**
`ui/panelzoom.lua` passes a list of **lazy functions** — `ImageViewer:init` and
`switchToImageNum` both call an entry that is a function — so panels the reader never
reaches are never rendered, and each render goes through `drawPagePart`, whose LRU
decides whether it is fresh work. `image_disposable = false` everywhere: those buffers
belong to the document's tile LRU, and `cacheTile` is what frees them.
`images_keep_pan_and_zoom = false` is what makes the navigation *classic*: a crop
panel opens at best fit instead of inheriting the previous panel's pinch. The window
view overrides the pinch itself — it is a level change, not a stock bitmap zoom — so
its zoom is the one the row and the store keep; see below.

**The class is built with `Widget:new(PanelViewer, …)`, never `PanelViewer:new`.**
`PanelViewer.new` resolves through `ImageViewer` in the metatable chain, and ZenOS
swaps `ImageViewer.new` for the duration of `ReaderHighlight.onHold` to intercept stock
image viewers with its region/pin menu. A viewer built during that hold came back as
the menu instead of `PanelViewer` — the "button table was not found" warning on older
builds, and `switchToImageNum` nil once the opening panel index was past the first.
`Widget:new` builds the class it is given directly, so the swap cannot reach it.

**A vertical swipe on a screen edge is inert, not a zoom, unless the reader opts in.**
Stock `ImageViewer` uses that zone to zoom, for devices without multitouch. The panel views
consume a vertical swipe that starts in the outer eighth of the screen and do nothing with it,
because the swipe down that closes a view is easy to start near an edge and would otherwise
change the light by accident. The free view is left alone for one-finger swipes: there the same
vertical path pans the page.

**The opt-in, `panel_edge_swipe` (off by default), hands that swipe to the reader's own gesture.**
A fullscreen viewer is the topmost window and `UIManager:sendEvent` stops there, so the
Gestures plugin's zones on `ReaderUI` (`one_finger_swipe_left_edge_*`,
`one_finger_swipe_right_edge_*`) cannot run on their own, and neither can the Dispatcher events
they emit. With the setting on, the viewer runs those zones itself, and while their handlers run
`PanelViewer:handleEvent` passes whatever the viewer does not consume to `ReaderUI`, except the
lifecycle events (`onClose`, `onCloseWidget`, `onFlushSettings`, `onShow`). The flag is set only
for that synchronous call, so nothing else is forwarded. A rebinding in the Gestures plugin is
honoured; with that plugin off there are no such zones and the swipe stays inert. The free view
takes the edge strips too when this is on, so a quick vertical swipe there no longer pans the
page; a drag still does.

**A panel is toned like the page it came from, and this file has nothing to do with
it.** Contrast and saturation are applied by MuPDF while rendering
(`docs/render-path.md`). A panel takes one of two routes, and both carry that tone:
`drawPagePart` → `decodeRegion` crops and scales the retained decode (toned when it
was decoded), while `drawPagePart` → `renderRegionDirect` → `Image.renderRegion`
renders the source with the same settings. The first is used for local CBZ pages and
for any page whose region render is refused; the second for ordinary streamed pages
and for a magnified JPEG panel. That is also why the tone is read off the *document's*
`configurable` rather than off `ReaderView.state.gamma`/`state.saturation`: this viewer
never passes
through the reader view, so values only the reader knew would leave every panel at
the tone the book was opened at. The corollary is that a tone change also drops the
detected panel lists — they were detected on a differently-toned picture — which is
what `syncTone` is; see `docs/render-path.md`.

**Dithering is the one tone-ish setting this does *not* follow, and the reason is
stock's.** A panel tile is blitted to the screen by `ImageWidget`, which dithers from
`Screen.sw_dithering` — the device's own answer, the same one every other image in
KOReader gets — while the page is dithered from `document.sw_dithering`, which is what
the bottom menu's row writes. So a reader who turns the page's dithering off is looking
at undithered pages and device-answer panels; that split is KOReader's (one setting is
per-document and one is per-device), and it is recorded here so it is not read as this
plugin contradicting itself.

**The viewer draws no chrome, and the last piece to go was stock's progress bar.** It
is turned off with `images_list_nb = 1` in `PanelZoom.open`, which is *not* a count:
stock builds, draws and frees the bar behind one `_images_list_nb > 1` test, so the
field is the switch and nothing else. That the reader shows no bar either is the reason
it went — Meguru hides the footer, and the progress bar lives in the footer.

**`images_list_nb` must not be read back as the panel count, and this is the edit that
would break panel navigation silently.** `onShowNextImage`, `onShowPrevImage` and
`meguruWarm` all bound themselves by `#self.panels`, which is the truth; with the field
at 1, a bound taken from it makes every forward gesture fall through to the page
boundary, so the second panel becomes unreachable and the symptom looks like broken
navigation rather than a hidden bar. **`tools/check.py` cannot see this**: it keys on
names, and a field reached through `self` is not one. The gesture is the test.

The overrides that carry a reason of their own are `switchToImageNum` (recompute
`rotated` per panel, then release the one left behind, then re-arm the warm),
`onShowNextImage` / `onShowPrevImage`
(boundary past either end), and `onTap` / `onSwipe`. **Those last two exist for one
reason:** stock picks the sides from `BD.mirroredUILayout()` — the UI language — and a
manga read in a Polish UI gets stock's answer backwards. Everything else is delegated
to stock, including the tap outside the frame that closes the viewer and the
bottom-left screenshot corner, which are deliberate gestures this must not quietly
take over. The hardware keys come free: `ImageViewer:init` binds `PgFwd`/`PgBack` to
next/previous image and `Back` to close whenever `image` is a list.

**And the left and right arrows are ours, because stock leaves the arrows unbound in a
list.** Its single-image branch gives all four to panning the picture; with a list it binds
the page keys alone, so a D-pad or a keyboard had no way through a panel page at all. They
walk the two panel views exactly as the thirds do, and the direction is the *book's* rather
than the UI's — the same `nextIsRight` rule `onTap` takes, so a manga's next panel is the
one to its left.

**Up and down do nothing anywhere, and no arrow does anything in the free view.** A cropped
panel is the whole of what is shown, with no page under it to move over; the free view has
no steps to walk, and the two window-shaped views pan by gesture. A key that moved a window
here would be a second kind of navigation neither view has.

**All four are bound even so, and each answers `true` — the ones that do nothing included.**
An unconsumed key falls through to the reader underneath, where `Left`/`Right` turn a *page*
under the viewer and `Up`/`Down` move the reading position behind it. A viewer the reader
cannot see past must not be transparent to the keys it ignores.

**A Bluetooth remote's page-turn buttons arrive as `GotoViewRel`, not as keys.** The Kobo
plugin binds a button to the Dispatcher's next/previous page and sends the event with
`UIManager:sendEvent`, which delivers to the topmost window only; the viewer is that window and
stock `ImageViewer` has no handler for it, so the press was dropped. `onGotoViewRel` maps a
positive step to the next panel and a negative one to the previous, in reading order, so the
book's direction is already in it and the arrow rule above does not apply. The free view has no
steps and ignores it, like the other step methods.

**A panel is turned the book's way.** With `Rotate wide pages: left` the *page* goes
left, and a panel wider than the screen used to be able to go right: the page is
turned by `Screen:setRotationMode` in the setting's direction, while a panel is turned
through stock's `rotated` — a **boolean**, whose 90-vs-270 direction stock computes
*inside* `ImageViewer:_new_image_wg` from screen parity and two KOReader globals, with
no caller-facing input. So the direction has to come from somewhere, and it comes from
the same row.

**The two words map onto opposite quarters, and that is the part to get right.**
`Rotate wide pages: left 90°` names a turn of the **device** — the screen is rotated and
the reader turns along with it, so the row's word describes what happens to the hand,
not to the glass. A panel has no device to turn: it is rotated *inside* the screen the
reader is already holding, so the same reading position is reached by the opposite
quarter. Left in the row is a counter-clockwise device, so a **clockwise** panel.

That crossing was first derived the *other* way, from stock's own comment
(`rotate_clockwise and 270 or 90`, "unintuitive, but this does it"), and the device then
turned panels the wrong way — which is the cheapest possible lesson in why a mapping
read off upstream's prose is not an observation. The fix was the two constants in
`panelRotationAngle` and nothing else, which is the shape this was designed to fail in.

**And a landscape screen swaps the two quarters, which the device said before the
rationale did.** The crossing above was measured with the screen standing up. On a
screen that is itself lying down — a pair, or a wide page whose screen the plugin
already turned — it is a *portrait* panel that gets turned, and the standing mapping
sent it the wrong way round: a reader saw those panels upside down, where the same book
on a portrait screen was right. So `panelRotationAngle` swaps the quarters whenever
`CanvasContext:getSize()` is wider than tall. The row names the turn the reader makes,
and a screen that is already turned has already spent that quarter.

The two rotation questions are **split, and that split is the design**:

| question | answered by | source |
|---|---|---|
| *whether* this panel is turned | the row's Rotate button: `off` / `on` / `auto` | the mode, and only `auto` reads the shapes |
| *which way* | `panelRotationAngle(self.rotated, self.rotate)` | the book's `Rotate wide pages`, swapped on a landscape screen |

`rotate` is `"left"`/`"right"`/nil, resolved once per press by `Reader.panelZoomDirection(ui)`
in `ui/reader.lua` — reading `configurable.rotate_wide_pages`, **never**
`Settings.get("rotate_wide")`, because that preference is only the floor and every book
already opened has written its own answer into its sidecar — and handed to `PanelZoom.open`
beside `mode`, including through the handoff, which is the half that is easy to forget and
fails only at a page boundary. nil is the row off, and then every rotation decision is
stock's, byte for byte.

**The Rotate button is the plugin's own, and it is a three-state cycle.** Stock's
two-state toggle is what it replaces, and the reason is the second half of the old
sentence: `switchToImageNum` reassigns `rotated` on every change, so a press was scoped
to one panel and a reader who wanted the next panel turned had to press again. The row
walks `off`, `on`, `auto` — `No rotate`, `Rotate`, `Autorotate` — and its label names the
state the reader is in, the rule the view switch beside it keeps, so the two controls
cannot describe one state in two vocabularies. The mode it walks is what every later
`switchToImageNum` reads, so one tap governs the whole view. `auto` is the proportions
rule: a panel is turned when its shape and the screen's disagree, which is exactly what
stock's `imageviewer_rotate_auto_for_best_fit` does, and that global is now only the
**seed** — a view opened before any tap starts from the reader's own answer there, so a
reader who set it sees no change in what opens.

**The mode is stored plugin-wide, so every view opens in the mode the last tap left.**
`meguru/panel_rotate`, beside `panel_view` and `panel_zoom_level`, and read by every
`PanelZoom.open` — the rebuilt ones included, which is what leaves the three rebuilds
needing nothing of their own: the page crossing's handoff, the window view's level re-open
and the view cycle all go through that one call. Until the first tap the store is empty and
the seed stands — the reader's own `imageviewer_rotate_auto_for_best_fit` answer, or `off` —
so a reader who came here with stock's auto already on sees no change in what opens.

**Where the direction is applied is a correction after the fact, and it is worth knowing
why that is safe.** Passing an angle would mean copying `_new_image_wg`. It does not have
to be copied: `ImageWidget` defines no `init` (`Widget:new` calls one only when it exists),
and `_render` — the only reader of `rotation_angle` — is entered from `getSize`/`paintTo`
and returns at once when `_bb` is already set, which nothing does before the first layout.
So `PanelViewer:_new_image_wg` calls stock and then writes the angle, and between the
widget's construction and `update`'s first `resetLayout` that is equivalent to having
passed it. A guard plus a once-per-process `logger.warn` makes the assumption checkable;
if it ever fires, the repair is the forked override, and the device check that shows it is
item 21.6.

Rejected, each for a reason worth keeping: **pre-rotating the tile** (`BlitBuffer:rotatedCopy`)
— a buffer outside the document's tile LRU that the viewer would have to own and free,
and it would leave the automatic path on the boolean while the manual path used the tile,
two mechanisms for one outcome; **forking `_new_image_wg`** — ~30 lines of upstream that
then silently diverge as upstream gains parameters; **turning the screen**
(`Screen:setRotationMode`) — a rotation `rotate wide pages` already owns for pages, with
`session_wide_rotate` to keep in step, and it turns the whole UI rather than the panel;
and **writing `imageviewer_rotation_portrait_invert` / `..._landscape_invert`** around the
parent call so stock computes our direction — it mutates a reader's global settings, and
any save in that window persists it.

**Pre-warming is two machines, and neither is new.** The *panel* half reuses the tile
LRU: `drawPagePart` already stores what it renders under `page|panel|region`, so
rendering the next panel a moment after showing this one makes the swipe a
cache hit.
The *page* half warms the next page's decode, its **crop**, its **panel detection** and
the **first panel's tile** — in that order, and the order is load-bearing. `getPageBBox`
is the decoder (through `autoContentBox`) and the thing that fills both `self.dims` and
`self.crops`; `getPanelsFromPage` prepares a page through `panelNativeFor`, which
fetches and decodes but never touches `self.dims`, so calling it first would leave the
dims cache empty and the page turn the reader is about to make would fetch the same page
again. Decode first means one fetch, one decode, a native-LRU hit for the scan, and three
memos filled. The last two are the half a crossing pays *in front of the reader*: the page
turn under the new viewer lays the new page out, which asks for its crop, and the new
viewer's first tile is a render from the source rather than a slice. Only the crop view
gets the tile — a window step's rectangle comes from `Viewport`, so the key would not
match and the render would be wasted. One scheduled action re-arms on every panel
change, and the delay is the point — a reader swiping quickly re-arms and unschedules
faster than it, so the warm never does work they did not ask for. The warm and the
release ask `meguruTileSize` for the size the view will request, so the tile they file
is the tile the view looks up. The guard is
`UIManager:isWidgetShown(self)`: a viewer that has been closed or handed off is off the
stack, so an armed warm is a no-op. Both branches are gated on `dead_pages` and the page
branch on `hasConnection()`; under memory pressure neither runs, and the document drops
the old pages' caches instead. The native cache holds three (`max_cached_native`), so
warming N+1 while N is live and N-1 may still be can evict N-1's decode — the existing
trade, not a new one. **Do not add panel detection to `analyseAhead`**: that runs inside
every page turn, and a scan per turn is exactly the cost this warm keeps out of the
gesture.

**The panel cache is four entries, in RAM, keyed on the page *and the direction*.**
Detection walks a few hundred thousand cells, so the answer is worth keeping — but only
for the window a reader moves in from the panel viewer, which is "this page, the next
one, and back again". It caches the **refused** answer too: a refusal costs exactly
what an acceptance costs, and a refusal is a real answer now, so a splash-heavy book
would otherwise be rescanned at every press. The key carries the reading direction
because the direction reorders the list, and a Manga-mode flip mid-session must not be
answered from the other direction's order. It is a **self-ordering array, not
`evictOldest`** — that one stamps through `self.stamps`, which `native` shares and keys
by a bare page number — which is the same reason `page_bytes` is shaped that way. A
page that could not be *decoded* is deliberately not cached: `fetch_failed` and
`dead_pages` already remember the two ways a page goes missing, and a third answer
would be a third thing to keep in step.

**A page the detector cannot read opens the whole page, not nothing.** `Panel.detect`
returns `panels, accepted, reason`, and `panels` is never empty once the page was
readable: a refused page comes back as one rectangle covering the whole page with
`accepted` false and the failing test in `reason`. So a long-press always has something
to open, and the log can always say which of the two it is looking at — `K panels`
versus `K panels, whole page (<reason>)`. This is why the reader's gate is
`if not panels` rather than a count: `nil` means exactly one thing now, that the page
would not decode, and that is the single case that still falls through to stock. The
cost is that a page the detector *misjudges* shows the whole page where stock would
have cropped one region; the acceptance tests are what hold that back, and the reason
string is what makes it diagnosable when they don't.

**`releasePanelTile` is memory, not correctness — and the difference matters, because
the wrong reason has been written down once already.** `evictOldest` frees a tile's
buffer, so the fear was that it could free the bitmap the viewer is displaying. It
cannot: `drawPagePart` bumps on every hit and `cacheTile` bumps on insert, so the panel
on screen is always the most recent entry and eviction takes an older one. The real
cost is the other direction — one dead panel tile per step, up to seven of them at 8
entries, each bounded only by `max_native_pixels`, **and** the page tiles ReaderView
needs evicted alongside. Handing each panel back keeps the LRU at two: the one on
screen and the one warmed. The key is built by one function (`panelTileKey`) read by
both the write and the release, because a key that drifts frees nothing and says
nothing. The price is the one this design was asked for: **going back to a panel
re-renders it** — from bytes still in the page LRU, so still offline, but re-rendered.

**The page boundary is four statements in a fixed order.** At the last panel, forward
means the next page; at the first, back means the previous one, opened at its last
panel. Inside one `tickAfterNext`: resolve the next page's panels **first**, so a page
that will not decode leaves the reader where they were rather than dismissing their
viewer and handing them nothing; close the viewer **second**, before the turn, because
a page turn can reach `installEndOfBookHook` and swap the whole reader out — a viewer
still on the stack would float above a different book; then `GotoPage` (exact, unlike
`PageForward`, which is a "next view" that is a page only because this plugin forces
`page_scroll` off); then open the new viewer against the layout that resulted. The
panel lookup is gated on `hasConnection()`. The viewer opened by that crossing is
marked as a handoff: its init `update()` already queued the same `"ui"` refresh a panel
step uses, so its `onShow` skips stock's full flash. The old viewer's close and the
covered reader's `GotoPage` run with `UIManager.setDirty` muted for that crossing, so
the close's `flashui` and the reader's `partial` do not combine into the first panel's
refresh. With `Full refresh on every page turn` on, those refreshes are left alone.

**A step is not replayed before the panel it landed on is shown.** Taps, swipes and
arrows all pass through `meguruStepBlocked`. A new viewer drops steps until its first
paint, and thereafter a swipe is dropped when its own input time predates the paint that
put the current panel on screen — so a gesture queued behind the render is not replayed,
with no fixed window involved. The comparison uses the gesture clock
(`meguru/gesturetime`), as the page-turn guard does; a deliberate swipe after the screen
has updated is later than that paint and passes. Arrow keys carry no gesture time and
are never blocked, and the free view has no steps to guard.

**Logging follows the frequency rule.** `Meguru: page N panel zoom: K panels, whole
page (<reason>) (mode) in X ms` — the milliseconds are the measurement of the scan, the
cut and the acceptance tests, and the only place their cost can be seen; the bracketed
form is what separates a refused page from a page that genuinely has one panel, and
those need opposite fixes. `... no page (<reason>)` is the one case with nothing to
open. The stand-down is `info` — a decision, once per process. A detection or handoff
that *throws* is `warn`, which is what `crash.log` is read for. There is deliberately
**no** separate "panel warmed" line: the existing `panel zoom on page N, region ...
rendered WxH` already fires once per panel render, including once per warm. The one
line that names the *view* is the viewer's own open line — `... (mode) window view,
step S of T`, `... (mode) cropped panels`, or `free zoom opened on page N (mode, level)`
— and the step count is deliberately not
`K panels`: the two are the same detection and different walks, which is the whole
point of the second view. **The free view has its own line rather than a branch of that
one**, because a line written for the other two reads `#panels` — a value that became
optional the moment a view without panels existed, and which shipped as `attempt to get
length of local 'panels' (a nil value)` on the first device run. It is also logged
**before** `UIManager:show`, and every path out of `open` should be: nothing after that
call may throw, or a viewer is left on the stack while the caller is told the open failed
— and the caller falls back to stock with a Meguru viewer still up.

**The reference's ink-map fallback is not ported, and does not need to be.** It reaches for
Leptonica/K2PDFOpt when an ink map cannot be built at all; a Meguru page is always a
fixed-layout raster of a known format, so a map that cannot be built is a page that could not
be decoded.

**The detector's arrays are `ffi`, and this module is the only place in the plugin that uses
one.** The map is dense — every cell is read many times — and must be 0-based to keep the
reference's index arithmetic faithful; at 480x720 a Lua table would be megabytes of heap on a
device already holding three decoded pages.

**`PANEL_SCAN_MAX_CELLS` bounds the map's memory.** Cells are `230400 * (h/w)`, so the cap
first bites past 5.2:1: an 800x20000 strip would otherwise scan at 480x12000, some 35 MB of
arrays against a whole native budget of 12 MB. Capped, it scans at 219x5477, about 3.7 page
pixels per cell — and a strip is the one shape whose answer is "one panel, the whole page"
either way. Capping the scan's **long** side instead is the alternative that was rejected: it
maps a 1600x2400 page to 320x480, one cell per 5 page pixels, leaving a 10-pixel printed
gutter only 2 cells wide against a `min_gutter` floor of 1.

**`PANEL_GUTTER_RATIO` is a fraction of the map**, so it stays a fixed fraction of the page at
any scan resolution: raising the resolution alone does not make narrower gutters detectable,
and the ratio has to come down with it.

**The acceptance tests are sized to what the cut can actually do.** A lone panel is believed
when it covers at least `PANEL_SINGLE_PANEL_RATIO` (0.6) of the page — that is what a splash
page is, and on a layout with no straight gutters it is the best the cut can do, so refusing
it would cost a full-resolution render to reach the same rectangle. A *small* lone rectangle
is refused instead: the cut latched onto one blob and missed the rest. Several panels must
cover at least `PANEL_PAGE_COVERAGE_MIN` (0.4) of the page and retain at least
`PANEL_COVERAGE_MIN` (0.70) of the area they cover. The retained share is what separates
a panel grid from a title/cover page's scattered text and artwork blocks: three covers
in the sample kept 52–67% of their covered box, while the lowest real multi-panel page
kept 73%.

**Page furniture is rejected by a conjunction, and one test cannot do it.** A scanlation credit
line, a footer rule or a row of furniture clears both size floors comfortably, and would be
shown as a panel holding no artwork:

| leaf | ink share | aspect | |
|---|---|---|---|
| credit strip 182x20 | 0.96% | 9.1:1 | furniture |
| inset panel 60x60 | 1.51% | 1:1 | panel |
| letterbox panel 458x60 | 7.95% | 7.6:1 | panel |
| strip panel 40x600 | 6.94% | 15:1 | panel |

An ink floor alone would take the inset panel before the credit strip; an aspect limit alone
would take both legitimately elongated panels. The ink floor is a share of the *page's* ink
rather than an absolute count, so a mostly-blank page with one small drawing still gives that
drawing ~100% of the page's ink and keeps it.

**The component walk's queue is sized to the ink count** — a bound, not an estimate: a cell
enters the queue once, when first marked seen, so one body can never put more in it than the
page has ink, and `buildInkMap` has already measured that. On the widest map the scan allows
that is 1.4 MB against 4.8 MB, on a device whose whole native budget is 12 MB. Where the count
is missing the size falls back to the cell count, not to something small.

**A leaf's box comes from the edges' extremes, not from intersections.** Each edge is
evaluated over the span the region covers rather than intersected with its neighbours: every
edge is monotonic, so its extremes are at the ends of that span, and a parallel pair — which a
page's near-vertical sides are — has no intersection to find at all. The box can only come out
bigger than the quad, and the quad is what the mask cuts to.

**`Panel.indexAt` answers with the smallest containing panel**, not the first in reading order:
the cut's leaves are disjoint, so this can only matter for a caller that handed over its own
list, and the smaller rectangle is the more specific answer to "which panel is under the
finger". A press that lands in a gutter falls back to the nearest panel by centre — the reader
is aiming at a panel, and refusing would turn the gesture into a no-op for having missed.

### The other view: a window over the page

**The panel view opens one of two ways, and the book's own answer picks which.** Cropped — the
panels cut out of the page, each its own image, quad-masked. Or *window*: the page
stays whole and a rectangle moves over it at one fixed zoom, anchored to the panel's
edges. The value is the book's `kopt_panel_view`, and there are **two controls for it: the
switch at the front of the viewer's own button row, and the *Reading* tab's *Panel view*
row** (bottom menu → the *Reading* tab), which is the one a reader can reach without opening the
viewer. A reader whose long-press Panels+ answers gets `panels+` first, then `off` and the
same three views; any view takes the press back for this plugin — that form is described
above.
`meguru/settings.lua`'s `panel_view` is now only the **seed**: what a book with
no value of its own is opened with. The switch names the three views `panel cut`,
`pan & zoom` and `free view`, and the row uses the same three words plus `off` whenever
it offers them; this document calls them the cropped view, the window view and the free
view, and they are the same three — the label is what a reader reads and the prose is
what the code is called, so neither is a rename of the other.

**The row is also where "no panel view at all" is chosen**, which is a different question with a
different answer: KOReader's own per-book `panel_zoom_enabled`, the ⋮ row *Allow panel zoom*. One
row answers both because that is the question a reader has — what happens when I open the panel
view (on a hold by default, or on the two-finger tap) — and the row's `current_func` is what reads
the two keys as one value
(`meguru/ui/reader.lua`'s `onMeguruPanelViewUpdate` is where they are written as one).

**A long-press on the row sets the default view for new books** — one of the three, because the
preference holds a view and nothing else. On `off` it says so rather than writing one: whether
there is a panel view is the per-file answer and deliberately has no plugin-wide switch
(`meguruPanelZoomWanted`), so `redirectDefaults` answers for that case and `Settings` never holds
the word.
**Window is the default** — a choice rather than a measurement: it shows the page as it
is, so a panel the detector merged, or a border it read wrongly, still shows the artwork
that is there, at the price of a strip of the neighbour at the window's edge, where the
cropped view would have cut it away. A *refused* page ignores the preference, because a
page the detector would not decompose is one whole-page rectangle and a window would cut
it into a top and a bottom nobody asked to step through. Everything else — the detector, the reading order, `Panel.indexAt`,
navigation, the pre-warm, the page boundary — is one implementation for both, which is
what makes this a second view rather than a second feature.

**Both window views work their zoom out from the page's *content*, not from its raw scan.** A
scan usually carries a white border, and a fit that counted it gives magnification away to
paper: a tenth of the page in margins is a tenth of the zoom lost, and a panel that only just
fails to fit the window costs a whole extra stop for the strip of blank it is missing. So the
**fit** is measured against the content box — the `1` that a level is a multiple of, and the
floor of the free view's range. The crop decides how close a level is, and nothing else.

**The window is still the whole page, and that is the half that matters.** Nothing is rewritten
into another coordinate space: the panels, the windows and the reader's finger all stay in the
page's own coordinates, so a stop is anchored to the panel it names with nothing in between to
get an origin wrong. The margin is not taken from the reader either — the window stays clamped
to the *page*, so it can be moved onto a margin, and a panel whose border sits in one still
anchors to it. This replaced a version that measured **in** the box, moving the panels and the
touch point into it and the steps back out; that one made the margins unreachable and put every
stop one origin mistake away from naming the wrong rectangle, for no gain the fit alone does not
give.

**The box comes from `getPageBBox`, and that is the reader's own answer rather than ours.**
That seam is `autoContentBox`'s margin scan when *Crop* is auto, a detected page-number
strip when that row is on, and **the whole page when the reader has cropping off** — so the
two views follow the setting instead of second-guessing it, and switch themselves off exactly
when the reader asked for no crop. `contentDims` is the whole of it, and its three refusals are
what keep the change inert where it has nothing to do: no crop, a page the scan refused, and a
box that is simply the whole page. A box it cannot *read* is refused too, `pcall`ed, because that
seam is a method the document shares with the reader and with plugins — `pagenumbercrop` patches
it, and a Meguru book takes that patch back rather than trusting it — and a throw out of any of
them must cost the crop and never
the long-press. Since only the box's **ratio** to the page is used, the units it arrives in stop
mattering — native pixels, a foreign plugin's, anything proportional measures the same.

**The same level is therefore closer than it was before the crop, and that is accepted rather
than overlooked.** A tenth of the page in margins was a tenth of the magnification the fit was
giving away, so taking it out of the fit shortens the whole ladder: at the level a reader was
on, the window covers *less* page than it did, and a panel that fitted in one pass can now need
two or four. Measured on a 1600x2400 page with a 1500x2200 content box, a 1000x1400 panel at
1.7 goes from **1 pass to 4**. The trade is the bottom of the range — at 1.0 the window covers
the artwork rather than the artwork plus its paper, so a fat-margined scan is no longer
permanently under-magnified — and the reader who wants the framing they had presses `-` once.
**Nothing here is to be "fixed" back**: the level a reader lands on is remembered by
`meguru/settings`, so the adjustment is once per reader and not once per page, and the default
level is left where it was rather than bent to hide the shift.

One consequence of the same kind, in the free view: its remembered zoom is a *scale*, screen
pixels per page pixel, so a crop that moves the fit does not move what the reader asked for —
1:1 stays 1:1 and a remembered magnification stays what it was, while the same scale is now a
smaller multiple of the fit.

**A step is a rectangle of the page, and nothing is cut.** Where the cropped view asks
`drawPagePart` for a panel at the region's own size, the window asks for a viewport at
*screen* size: `tw`/`th` are two optional arguments the cropped path passes as `nil`, so
its call is unchanged to the byte and `Panels+` — which calls `drawPagePart` directly —
never sees them. The tile is filed under `panelTileKey` **plus its size**, because the
same rectangle at another size is another picture and the size cannot be recovered from
the rectangle. That is also why `meguru/viewport` rounds its windows to whole page
pixels: the key formats the rectangle with `%d`, so a fractional window would be filed
under a key naming a rectangle it was not rendered from, and two windows a fraction
apart would share a tile. Rounding is what makes the render-path log line truthful too.

**The zoom is a scale, and it is the one number that had to change shape.** `Viewport`
used to hold a constant of its own; it now takes *screen pixels per page pixel* from its
caller, because that is what a level is once it stops being hardcoded:
`fitScale(dims, screen) * level`, with the level the reader's. The geometry does not store
it — but it is no longer true that it never *chooses* one, and the exception is the next
paragraph.

**And `fitScale` is the page's width on the screen's width, not "the whole page fits".** A
level is therefore always "how much wider than the screen the page is": 1.0 is a page exactly
as wide as the screen, 1.4 one forty percent wider, and the definition reads the same on a
portrait screen, a landscape one, and a page of any shape. `dims` is the page's **content**
where the reader's crop gives one, so a margin is not part of what a level is a multiple *of*.

| | the measure this replaced | now |
|---|---|---|
| what 1.0 means | the whole page fits | a page as wide as the screen |
| the same level on a page of another shape | a different magnification | the same |
| same level after rotating the device | **22% closer standing up than lying down** | 29% closer in landscape, because a wider screen is more room |

That 22% was the bug that produced the change, and it is worth keeping the shape of: a
*minimum* over two ratios is the page's height on a portrait screen and its width on a
landscape one, so a wider screen lowered the fit instead of raising it. Neither property was
chosen; both fell out of taking a minimum. The cost is named and accepted: **the whole page is
now below 1.0**, so these two views can never show it at once — a page taller than the screen is
never one level wide. The free view is where that lives, and its floor is the whole-page
measure, not a level: see `pageFitScale` and `Viewport.scaleBounds`.

What the scale decides is how many stops a panel takes — one for a panel the window
covers, two for one too big in one axis, four for one too big in both — so the level is
not cosmetic. Measured on a 1600x2400 page against a 1236x1648 screen, where the width-fit is
1236/1600 = 0.7725: 1.4x covers 1143x1524 page pixels, 1.7x 941x1255, 1.9x 842x1123, and the
render is the screen's pixels at every one of them, to within a pixel or two — the window is
rounded to whole page pixels (the tile key names it), and that rounding times the scale is the
residual. It is under a pixel until the scale passes 1, which is a page narrower than the
screen. The default is **1.7**, the middle of the three: a typical page then renders at about
1.31 screen pixels per page pixel — a mild magnification of the file, where 1.9 asks 1.47.

**Panels arrive from `meguru/panel` in the full-native space with fractional coordinates**,
and `viewport.whole` rounds each one once, before any anchoring or clamping: clamping a
fractional edge would put a fraction straight back into the rectangle the tile key is built
from.

**The window is clamped to the page because `Image.renderRegion` has no defined content past
the page's edge**, so a fitted window on a page smaller than itself would otherwise name a
rectangle outside the page.

**`frameFor` is the single place a step's `out_w`/`out_h` is derived from the scale**, so the
output size can never drift from the rectangle beside it; the tile LRU keys on both, and two
that disagreed would be two entries for one picture.

**`Viewport.stepNearest` carries the reader's place across a re-open at a new level.** It
matches a step by its **start corner**, not by index, because a level change rebuilds the walk
and a different scale gives a panel a different number of stops — and the start corner is what
`positions` anchors a stop to, so the match is exact.

**Two `positions` entries can round to the same coordinate**, when a panel overflows an axis by
less than one page pixel; `positions` drops the duplicate, so every view a caller is handed is
distinct and the walk can push all of them without re-checking.

**`PANEL_WINDOW_TOLERANCE` is a ratio of the window, not a length**, so the same number reads
identically on any screen.

### A panel the window *nearly* holds is eased, not stepped

**A panel the window misses by a few percent is shown whole at a slightly smaller zoom,
rather than costing a whole extra stop to show a sliver of itself.** `PANEL_WINDOW_TOLERANCE`
(0.18) is the whole of the setting and `frameForPanel` the whole of the mechanism: an axis
the panel overflows by no more than that fraction of the window is fitted by shrinking the
scale **for that panel alone**, so the panel arrives complete in one centred stop where it
used to cost two.

Measured on the 1600x2400 page against the 1236x1648 screen at 1.7x, where the reader's
window is 941x1255 page pixels: a panel eight percent too wide goes from **2 stops to 1**,
its window growing to 1016x1355 — which renders at 1236x1648, the whole screen, at 92.6% of
the reader's zoom. The output size does not change: the same screenful of pixels simply
covers more page, and the panel reads smaller inside it.

Four things about it are the design rather than the arithmetic:

- **The easing is decided per axis and the scale is one number.** The window keeps the
  screen's shape, so one scale has to serve both axes, and the strictest *eased* axis sets
  it. A panel five percent too wide and fifty percent too tall is therefore eased on x only:
  one centred stop across, and its two y stops at that reduced scale — **2 stops where there
  were 4**. That mixed case is the one the two rules in the request disagreed about, and it
  was settled by asking: the failing axis keeps its full stops beside an eased one rather
  than dragging the whole panel back to four corners.
- **An axis past the tolerance contributes nothing**, because no scale within it could have
  fitted that axis. A panel past it in *both* axes gets the reader's frame exactly, which is
  the behaviour this had before any of it — measured, four corners either way.
- **It can only ever remove stops.** Per panel that is arithmetic, since a larger window
  gives `positions` no more views than a smaller one; across a page it is the A/B over ten
  drawn layouts against `PANEL_WINDOW_TOLERANCE = 0`, which also holds that a layout where
  *no* panel can ease comes out identical — every window, every output size, the same order.
  That second half is the one that matters on a real book: most pages have nothing near the
  edge, and on those the mechanism has to be inert.
- **The price is that the scale is no longer one number for the page.** A panel eased to fit
  is shown up to 15% smaller than the one beside it, and a panel eased in one axis only is
  shown at that smaller scale for all of its stops. That is what was bought, and the
  tolerance is what bounds it.

**Nothing downstream has to know, and that is not an accident of this change.** Every step
already carried its own `w`/`h`, `out_w`/`out_h` and `panel` — that is why a step carries
them at all — so the viewer, the tile key, the pre-warm and the render-path log line read
the step and cannot tell an eased panel from a page whose steps simply differ. `steps`
is the one caller that has to be told: it is handed *which panel the reader
long-pressed* (`entry`), so the walk opens on that panel's own frame — a tap on an
eased panel would otherwise open at the reader's zoom and jump to another one a press
later.

The constant is a guess at where a reader stops noticing the shrink and starts wanting the
zoom, and it is the one number to move if that judgement is wrong. **Zero switches the whole
mechanism off**, which is what to reach for first if a page ever looks wrong here.

**The row has two shapes, one per view, and both carry the view switch.** *pan & zoom*
holds `[pan & zoom] [-] [1.7x] [+] [Close]`; *cut* keeps stock's three and gains the
switch in front — `[cut] [Rotate] [Close]`. **The switch's
label names the view the reader is in**, not the one the press leads to: it is the shape
the zoom button beside it already has (that one shows the level it is on) and the shape
the *Reading* tab's *Panel view* row has, so the button and the setting name the same
thing. The first version named the destination, which is defensible for a button and was
not what a reader wanted — three controls saying different things about one state is the
thing to avoid. The zoom button is
the level right where a reader can see what it does: tapping it cycles 1.4, 1.7, 1.9 and
writes the preference, so the next page, the next book and the next start keep it. That is
why there is no menu row for the level — the choice moved into the viewer, the store did
not, and `ui/reader` still reads it and hands the number in.

**The two buttons beside that one are the same pair *free* has, with this view's own step and
its own range.** `-` and `+` move the level by a **tenth**, so a reader can reach 1.5 or 2.1 rather
than only the three presets; the value button still *cycles*, and because a tenth leaves
numbers that are on no list it walks **up** from wherever the reader is — 1.8 answers 1.9,
and past the top the cycle starts again, which is what a cycle does. The range is 1 to 1.9 —
the floor being the fit, where the page's content is as wide as the screen, and **the ceiling the top of the
cycle**, so `+` stops exactly where the value button stops and a reader can never sit at a
level that button would answer by jumping back to the bottom. Four things about it are worth
naming rather than discovering:

- **The step is a level and not a scale**, like the value button's, because a level is what
  the button between them reads off and what the preference stores.
- **The new level is rounded to one decimal before anything reads it.** 1.7 + 0.1 is
  1.7999999999999998 in binary, which the cycle's comparison would miss — that rounding is
  what keeps the two buttons agreeing, and it is why the label is `%.1f` rather than
  `tostring`, which would print the seventeen digits of a raw double.
- **`-` and `+` do not have the free view's range or its reason for it.** That pair is bounded
  by `Viewport.scaleBounds` so a pinch cannot outrun it; this view has no pinch, so 1..4 here
  is a choice. The two share `levelAfter` and nothing else.
- **Both buttons re-open through one function** (`meguruReopenAtLevel`), so a step and a cycle
  cannot come to re-open differently — which is the kind of drift that shows as one of them
  losing the reader's place and the other not.

**The cropped view's row keeps Rotate and has dropped Scale / Original size.** Rotate means what
it says there — a panel wider than the screen is turned — and it is **forwarded, not
re-implemented**: `Button` calls `self.callback`, so the existing object is read out of the table
before it is replaced and its callback passed straight back in, which is no upstream logic copied
and upstream's own `update` re-letters it by id so its label stays true. Scale went for the reason
the row above gives at length — what it sets is the *viewer's* `scale_factor`, and a panel is
already rendered at the panel's own size — and it applies here most directly, since a panel *is*
the size that button was claiming to change. The removal was first asked for in *pan & zoom*; this
is the same argument reaching the view it fits best.

Dropping it has one requirement that is not optional. `ImageViewer:update` re-letters the buttons
it expects **by id and without checking that they are there**, so a row without one is a nil call
inside a paint: `installRow` seeds the map those lookups read with a sink for every button its row
does not carry — `scale` here, and both of them in the two views that have neither. The switch writes
the same per-book `kopt_panel_view` the *Reading* tab's *Panel view* row does, from a
close-and-reopen that keeps the reader's
panel, which is `steps[cur].panel` in the window view and the bare step index in the crop
one — read from *that* view's shape rather than from the step, whose `panel` field is nil
in the crop view and would make `and/or` pick the right answer by accident.

**And the row must be re-installed *after* `init`, because `init` has already built the
frame around stock's.** `ImageViewer:init` builds `main_frame` and calls `update()` as its
last statement, and `update()` is what puts `button_container` into the frame;
`ImageViewer:onShow` does *not* rebuild it. So swapping the table and the container after
`new{}` leaves the frame holding stock's, and a viewer that opens with the row already
**visible** — which is every re-open the reader asked for, since those carry the row's state —
paints stock's row. What hid that until a reader reported it is the middle tap: it calls
`update()` itself, so a row summoned by hand was always the right one, and only the re-opens
showed the wrong one. The bottom-menu gesture summons the row through the same `update()`, so
it lands on the same repair. The
repair is one `viewer:update()` after the swap. The general shape is worth keeping: **a
widget that replaces parts of itself after its constructor has to re-run whatever puts
those parts into its layout**, and the failure is invisible in every path where something
else happens to call it later.

**The row is hidden until the reader asks for it, and they ask with the reader's own bottom-menu
gesture.** A tap in the strip the bottom menu answers to, or a swipe north out of it, and the row
appears. Both rectangles and the gate are read where `ReaderConfig` reads them — `DTAP_ZONE_CONFIG`
and its taller, narrower `_EXT` from `G_defaults`, and `activate_menu`, which decides whether the
tap or the swipe is the one that opens the menu — so a reader who has moved the zone, or turned one
of the two gestures off in the reader, gets the same answer in here. See `bottomMenuTap` and
`bottomMenuSwipe` in `meguru/ui/panelzoom.lua`.

**Showing and not toggling**, because that is the shape of the gesture being copied: the bottom
menu *opens*. It is also the only predictable answer here, since the row then occupies the very
strip the gesture came from — a second press lands on a button, not on the zone.

In the two panel views the strip is checked **before the thirds**, for the reason the reader's own
zone overrides `tap_forward` and `tap_backward`: a tap down there means the menu, not the next
panel. Stock's screenshot corner is checked before the strip, since that corner sits inside it —
a deliberate gesture this file has kept out of everything else's way since the panel views existed.

Two things this replaced, and the second is why it was worth doing:

- **The free view's permanent row.** That view's reader could not summon buttons back — its tap
  closes the view — so the row was simply always up. One gesture now works in all three views, and
  the strip is taken only when it is wanted. The way out is untouched: a tap *outside* the strip
  still closes the view. A tap *on* the row does nothing, rather than closing the view out from
  under a reader aiming at `+`, which is the one guard the new arrangement needed.
- **The middle tap as the only way in.** It is still stock's toggle, and still how the row is
  hidden in the two panel views; it is no longer the only way to reach a control that the reader's
  own reader puts in that strip.

**The row stays open across the re-opens, and that is what makes the button usable.**
Changing the level is a close-and-reopen, and the new viewer would start with its chrome
hidden — so a reader comparing two levels had to summon the row again between every pair,
and the button can only be pressed while the row is up. Its state travels with the re-open,
on the call rather than on the carried view, exactly as `at_end` does; the page boundary
carries it too, and so does the view switch, since none of them is a reason to take the
buttons out from under a finger that was using them. All are read *before* the close
that precedes the reopen, which is the rule the handoff already follows for `mode` and
`rotate` — and one of them was first written reading `self.buttons_visible` inside the
tick, which is after the close, and would have worked by luck rather than by design.

Two details of the rebuild are load-bearing. Stock builds the table inside `init` and has
no way to take a button out of one, so the table and its container are replaced whole —
both stock's own widgets, with stock's own shape. And **`update` re-letters the two
buttons it expects by id, and does not check that they are there**, so a row without them
is a nil call inside a paint: they are answered by seeding `button_by_id` — the map those
lookups read — with buttons that are not in the row at all. None of stock's code is
patched, and if the table is not where it was the row stays stock's and a `warn` says so
once, the way the rotation angle does. **The whole rebuild is `pcall`ed**, because the
row is cosmetic: a failure there must cost the reader the zoom button and not the view.
That is the rule the crop mask already follows on the render path ("costs the crop and
not the panel"), and it is also what bounds the blast radius of exactly the crash this
was found by — a viewer built, then left unshown by a throw inside the row, with a
repaint still queued on it naming a frame the close then took away.

**Every panel is a step, and the walk is a list per panel.** `Viewport.steps` walks the
page's panels once, in reading order, and emits the rectangles the reader will visit:

- a panel gets the views `positions` gives it, and is *centred* on an axis it fits. The one
  thing that is not a step is a panel whose whole walk is **the window as it already
  stands** — a single view identical to the one before it, which is a press that would
  change nothing on screen. Nothing else is dropped: a panel the window merely *covers*
  gets its own stop however small it is;
- a panel that does not fit gets a step, anchored to **its own edge**: the panel's start
  edge at the window's edge, then — if it still does not fit — the panel's end edge
  there. A panel that fits in an axis is *centred* on that axis, since a window larger
  than the panel cannot be flushed to anything;
- the entry is a panel **named**, and nothing more: a long-press decides *which* panel the
  reader wants and the walk then shows it from its own first stop, exactly as if they had
  pressed forward into it. The panel is never skipped — the caller named it — and which of
  its stops the viewer opens at is `entry.at_end`: the **first** going forward, and the
  **last** coming back, because a reader crossing back into a page arrives at it from below
  and the corner nearest where they came from is the end of its last panel. Two bugs lived
  here. Before the flag, crossing back asked for the last panel and opened at
  step 1 — the whole page, read from the top. Before the fix that introduced the flag,
  the first version of this opened at the first stop of the named panel and made the
  reader press forward to reach the bottom of a page they had just come *down* from.

**A rule that dropped every panel wholly inside the window as it stood is gone, and the
report that removed it is worth keeping.** It was written to save taps on a page with a
grid of small panels beside a full-height one: one press could pass several of them,
because a panel already on screen was taken to be a panel already read. A reader
disagreed with the word *read*, about **two long panels** — the window stopped on the
first and "viewed the second and never stopped on it again". Both were long enough for
the easing to fit each in **one** stop, so the first one's window was *larger* than the
reader's own scale would have made it, and the second panel fell entirely inside it: no
stop, no centring, and no gesture that could ask for one. That is the failure the rule
was blind to — the window is a screenful, panels are often smaller than one, and *visible
inside a neighbour's window* is not *shown to the reader*. What it cost was a smaller
step count; what it cost the reader was a panel they could not look at, so the count
lost. `docs/known-issues.md` asked whether the skip ever passed a panel a reader wanted;
this is that question answered.

**There is no stage to keep and no "read" flag to set.** The reader's place is the step
index, and which panels are read *is* the walk — every panel is one, in order, less the
press that would have changed nothing. State that nothing reads is state that drifts;
this has none.

**The stops inside a panel are its corners, and a panel too big in both axes gets
four of them.** One rule per axis — centred on an axis the panel fits, anchored to
both of its edges on an axis it overflows — crossed in reading order. That gives one
view for a panel the window covers, two for a panel overflowing one axis, and **four,
corner to corner, for a panel overflowing both**. The four is the one worth defending:
the first version anchored such a panel to its start corner and then its end corner,
which covers the middle twice and leaves the other two corners **never shown at all**.
A reader reported it, and the fix is the cross product rather than the pair.

**Which axis it is changes nothing, and that is worth saying because it is the one
asymmetry a reader would notice.** A panel **taller** than the window is walked from
its top edge to its bottom edge, exactly as a **wider** one is walked from its left to
its right, and the forward gesture takes both stops before the panel after it is
reached: a panel is not left half read because it was tall rather than wide. The two
differ in one place only — the horizontal pair swaps with the book's direction, and
the vertical pair does not, since both kinds of book are read down the page.

**The horizontal direction is a parameter, and it is the book's.** Which side of a
panel the window stops on first, and so the order of a row's two corners, follows
`mode` — left to right for a comic, right to left for a manga. The detector already
hands the panels over in reading order, so this is the only place in the plugin where
direction is not decided upstream of the view; it travels into `meguru/viewport` as a
boolean beside the panel list, resolved from the same `mode` `ui/reader` hands to
everything else. The vertical order needs no flag: both kinds of book are read down
the page.

**Where the reader tapped decides which panel they meant, and nothing else.** The panel is
then walked from its own beginning, so a long-press anywhere on it starts at its top-left
stop — `Viewport.entryView` and the "which of the panel's views the reader's own view stands
for" rule beside it are gone, and `steps` has one walk for every panel.

That replaced a rule that let the finger replace one of the panel's own stops: on a corner,
that corner, and between corners the first. It read as respectful of where the reader put
their finger and it was wrong in the case that matters, which is a panel taller than the
window — measured on a 1000x2200 panel in a 1059x1412 window, a press three quarters of the
way down **opened at the panel's bottom stop**, y=828, and showed the panel's top *second*.
The reader asked for a panel, not for a corner of it, and the two window views now also
agree with the cropped one, which has always shown a panel from its start. What the rule was
protecting — that a tap near a panel's edge, clamped to the page, does not leave the panel
half seen — is kept by the walk itself: every stop of the panel is pushed, in order.

**What it reuses, unchanged.** The inherited `ImageViewer` behaviour: with the image
screen-sized and best fit still `scale_factor == 0`, `onSwipe`'s gate, `onTap`'s thirds,
the hardware keys and the close contract all behave exactly as they do for a panel. The
buffers are the document's tiles (`image_disposable = false`, released on the step just
left), so the pre-warm is the same one call the viewer is about to make.
`images_keep_pan_and_zoom = false` still resets a *crop* panel's own pinch on every
step; the window view does not leave its pinch to stock. The rotation
machinery is not used at all — a window is the screen's shape, so there is no wide-versus-
tall decision to make, and a panel too wide for it is walked in x instead.

**A window pinch is a level change, not a bitmap zoom.** `meguruWindowZoom` turns the
gesture's distance into the same level the row's +/− walk — rounded to a tenth and
clamped to 1.0–1.9 — and reopens at it through `meguruReopenAtLevel`, so the label
moves, `panel_zoom_level` is written immediately, and the next long-press opens where
the reader left it. The free view keeps its own scale instead (`free_zoom_scale`,
written once at close), and the crop view keeps stock's bitmap zoom, which lasts one
step.

### The third view: the page, with nothing in the way

**The free view walks no steps and asks no detector.** A long-press opens the whole page with
pinch and drag, centred on the finger; there are no panels, no stops and no page turning, and
the button row starts hidden like the other two views' — under it the reader is simply *looking
at the page*, which is what the other two views are alternatives to. The gesture asks
`getPageDims` and not `getPanelsFromPage` for exactly that reason, and it costs nothing:
`getPageDims` **is** the fetch and the decode, so the bytes the render wants are in hand either
way, and a page the detector would have refused opens in this view like any other.

**Every gesture ends in one of three stock seams, each read in the source rather than
assumed:**

| gesture | seam | what this view does |
|---|---|---|
| pinch / spread | `ImageViewer:onPinch` / `onSpread` | the scale changes, about `ges.pos` for a spread |
| drag | `ImageViewer:panBy(x, y)` — `onSwipe`, `onCursorPan`, `onHoldRelease` and `onPanRelease` all end here | the window moves by `(-x/scale, -y/scale)` page pixels |
| horizontal swipe | `PanelViewer:onSwipe` | the other views walk the chain; here every direction is a drag, the signs stock's own |

**Stock's scale arithmetic cannot be borrowed, and that is the one real constraint.**
`onZoomIn`/`onZoomOut` multiply `self.scale_factor`, and that same field is what `ImageWidget`
scales the tile by — so a view that wants a render *of the page* at every zoom has to keep its
own number and leave the field at best fit. What it does borrow is the shape of the gesture,
`ges.distance / min(screen, image)`, whose denominator collapses to the screen here because
every tile in this view already is the screen's size. A spread zooms about the point under the
fingers and a pinch keeps the centre, which is what stock does and says why.

**The step is mutated in place rather than replaced, and the image has to be resolved again
by hand.** A step's image is a lazy closure over the step table, and `switchToImageNum`
returns early when the number has not changed, so writing the new rectangle into the same
table and calling `update()` is what makes the closure see it. The tile LRU follows for free
— a window is keyed by its rectangle *and* its size — so coming back to a scale the reader
was already at is a cache hit rather than a second render.

**But `update()` never re-resolves that closure.** `ImageViewer:_new_image_wg` rebuilds the
widget around **`self.image`**, the buffer it already holds, and only refreshes it through
`_scaled_image_func`, which this plugin does not set. The other two views move because
`switchToImageNum` resolves the *new entry* into `self.image`; this view changes the
rectangle under one entry, so it has to resolve that entry again itself and put the result
where the paint will look. That is what shipped first: **the label moved and the picture did
not**, a reader reported exactly that, and the line above this one had said the closure
"sees" the new rectangle — which it did, and nobody asked it again.

**The zoom is remembered, in a scale, and written once.** Each open starts at the scale the
last one closed on; with nothing stored it starts at the *Panel zoom level* × fit, the number
the other views use. The button cycles 1.5, 2 and 2.5 — levels, all three, because that
is what a reader asked for and because a list mixing levels with Original would hold two units
— and because a pinch leaves numbers on no list, the button walks *up* from wherever the reader
is rather than
looking the value up.

**It is written at close, not where it changes**, and that is about the card rather than
tidiness: `Settings.set` flushes, and this number changes on every pinch event and every drag,
so remembering it where it moves would be a disk write per gesture. `onCloseWidget` is where
the reader's answer is final and it happens once per viewer — whether they close it, switch
views, or a page boundary takes it. The label carries the live value until then.

**The floor is a whole page and the ceiling is four *levels*, and that they are two different
measures is the point.** The floor is `pageFitScale` **of the page**, the smaller of the two
ratios, so the whole page is reachable whatever its shape, which is the one thing a level
cannot name. The ceiling is four levels **of the content**, because a level is a multiple of
the content's width — so `scaleBounds` takes both dims, and a caller that hands it just one is
asking for a floor and a ceiling measured in different things. A single measure could not do
both: on any page taller than the screen the whole page sits *below* 1.0, so a floor taken from
`fitScale` would put it out of reach. Both are floored at 1 for **original size** — one page
pixel to one screen pixel — because a page *smaller* than the screen has both measures above 1
and Original would otherwise be below the minimum.

**That two-dims requirement is not hypothetical, and the bug it prevents was measured.** The
free view used to pass `content or dims` for both, so its floor was the whole *content* rather
than the whole page, and — the half a reader sees — `free.dims` is the page while the scale it
opened at was measured against the content: the level ladder was read against the page's fit.
Opening at `1.7×` on a page with margins **labelled itself `2.0×`**, off by exactly the ratio
between the page's width and the content's. Every reader of the free view's fit now goes through
one `freeFit(free)`, so the six of them cannot drift apart again — the same rule this file
applies to the level buttons, where one `meguruReopenAtLevel` serves both.

Measured for a 1600x2400 page against a 1236x1648 screen: **0.687 .. 3.090**. The floor is the
whole page, and at it the window is the whole page letterboxed — the only scale whose request is
*not* the screen's pixels, because the window had to shrink to the page. The ceiling is
`4 * 1236/1600`, four page-widths on the screen.

**Four ways to set the zoom, and they answer four different questions.** The value button
*cycles*: 1.5, 2 and 2.5, wrapping back to 1.5 — levels, and the reason this view works in
*scales* underneath while the other two work in levels is Original, which is one page pixel to
one screen pixel and is not a level at all. `-` and `+` beside it nudge by **a quarter of a level inside 1x to 4x** — the
bottom of that range is the whole page, so `-` reaches the fit without pinching —
and they step from wherever the reader *is* rather than snapping to that list, so a pinch to
2.4x answers `+` with 2.65x. A pinch changes the scale about the fingers. And a drag or a tap
moves the window. The two lists are separate on purpose: Original has no level, and a stepper
that could reach it would have to have an opinion about what half a step below it means.

**And the scale a pinch reaches says `1x`.** The levels are multiples of the fit, so `1.5x`
beside them means one and a half times the fitted page — while the file's own pixels are
one page pixel to one screen pixel and cannot be written as a level at all. That is the
scale every other image viewer calls 100%, and `1x` is the word for it; the first version
spelled out `Original 1:1` instead, and a reader asked for the shorter one. So the row does
hold two units, deliberately, and the reason the levels are not labelled as percentages is
that a percentage of *what* would then need saying.

**The screen is not where the page is drawn, and the picture area is smaller than it.** The
button row takes a strip of the screen, and a tile shaped like the screen does not fit beside it
— nor is it clipped politely: **a viewer given a *function* as its image keeps that function as
`_scaled_image_func` (`imageviewer.lua:160`) and builds the widget around it with
`scale_factor = 1` (`:451`), so the tile is drawn 1:1 and what overflows is painted *under* the
button row.** `stepImage` therefore clamps its output to the size stock hands the image to fit
into, which is the picture area. In the free view the row was permanently up when a reader
reported this, and a screen-sized tile is then a tile whose top and bottom they never see — which
is what "the zoom not working at all" was.

`meguruFreeMapping` is the other half: one page pixel is `scale x shrink` screen pixels, where
that clamp is `shrink`, and the origin is where the fitted tile sits inside the area. It was
written from a reader's report — **dragging felt right and a tap landed somewhere else** — which
are both true at once, because a *distance* between two screen points is unaffected by where the
picture sits while an *origin* is not. The two conversions that need an origin are a tap and a
spread's about-point; the pan needs the factor as well, which it takes from the same place. The
tap no longer needs any of it — see below — but the spread does.

**A tap outside the bottom strip closes this view.** There are no steps for the thirds to walk,
so the gesture a reader reaches for first was doing nothing; closing is what stock's own viewer
does with a tap outside its frame, and it is the way out that needs no aim. The strip is the one
exception, and it is the reader's own: a tap down there summons the row, the way it opens the
bottom menu everywhere else. **And the row then stays until the view goes** — a tap anywhere else
closes the view rather than putting the row away, so a reader who wants the strip back leaves and
opens again. That is the arrangement the report asked for: the aim-free exit was worth more than a
second way to hide chrome. Moving the centre to the point tapped was tried first and was the wrong
shape: it reads as a jump, and it needs the mapping above to be right before it can be trusted at
all.

**Panning carries the page with the finger, and that is a decision about stock's convention
rather than about signs.** `ImageViewer:panBy(x, y)` moves the *image* by `(x, y)`, and every
caller of it passes the finger's travel negated: a swipe **west** is `x_diff < 0` in
`gesturedetector.lua:331` — so the finger went *left* — and stock arrives with
`panBy(+distance)`, while a drag right arrives as `panBy(-travel)`. The picture in stock's
viewer therefore always moves *against* the finger, which is a swipe's feel and is not a drag's.
Following the argument into the window — picture and window move opposite ways — lands the page
against the finger as well, and that is what shipped: a reader reported "panning works
backwards". The window now takes the argument **as it stands**, so the page moves with the
finger, and both of stock's calling conventions reach the same place without either being
second-guessed.

**Three things are off here, each for a reason rather than by omission.** Page turning,
because the reader asked for a page and not a book — the step methods are inert, and the
hardware keys bound to them with it. The middle-tap toggle, because **a tap closes the view
instead** — the way out that needs no aim, which is worth more in this view than a toggle
nobody asked for; the row is summoned by the bottom-menu strip like every other view's, and it
is put away by leaving. And the pre-warm, because
there is no next step and its page branch would fetch the next page's dims *and panels* to
prepare a turn that cannot happen.

**Leaving it is the one place that costs a detector scan.** The free view has no panels to
hand over, so cycling out of it into either panel view asks for them — *before* anything is
closed, the order `meguruHandoff` already follows, so a page whose panels cannot be had
leaves the reader where they were instead of closing their viewer onto nothing.

