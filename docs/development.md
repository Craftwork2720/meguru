# Development and verification

`tools/check.py`'s eleven passes and what each has actually caught, the two modules mirrored in Python to be run without a Lua interpreter, and the step-by-step checklist for verifying a change on a device.

Part of the design record; [CLAUDE.md](../CLAUDE.md) is the map.

## Development

```
python tools/check.py       # structure of the Lua
```

There is no Lua interpreter on the development machine, so `check.py` stands in for
one. It runs eleven passes:

1. **Block balance** — `function`/`if`/`for`/`while`/`do` against `end`/`until`, over
   comment- and string-stripped source.
2. **Cross-module member references** — every `Module.member` where `Module` came from
   a `require("meguru/...")` binding is checked against the members that module
   actually defines. A require naming a module that **does not exist** is an error
   rather than a skip: it used to fall through silently, which meant that once a module
   was deleted every reference to it became *unchecked* instead of reported — the worst
   possible failure for a pass whose whole job is catching references to things that no
   longer exist.
3. **Unbound module tables** — `Geom:new{...}` where `Geom` is never bound in the file.
4. **Lowercase calls not yet bound** — `handToReader(host, file)` where the only binding
   is a `local function` *below* the call. **Position is the whole pass**: a `local`
   enters scope from its own statement onwards, so a call above it resolves the name as
   a global and finds nil, while the binding is sitting right there for any
   position-blind check to find.
5. **A name read as a *value* that is not bound at or above its line** —
   `pcall(renderMuPDFPage, ...)`. Passes 3 and 4 both key on the shape of the *use*,
   so a name handed over as an argument or an operand slips past both. Its own trap is
   the **list of words it lets precede a value-use**: only forms whose next token is a
   binding or a keyword belong there. `return`, `not`, `and` and `or` were in that list
   and are not — what follows each is read — so `if not lead_index then` with the name
   misspelled was a name read as a value, bound nowhere and reported by nothing. The
   typo was injected while self-testing `meguru/local` and it came back clean, which is
   how the hole was found.
   **The pass was position-blind and that cost a shipped feature.** It asked only
   whether a name was bound *somewhere*, on the stated grounds that claiming the
   positional half "would report every forward reference in the codebase" — which
   confused two things. A forward reference to a `local` is not a legitimate pattern in
   Lua; Lua resolves a name at compile time against the locals in scope at that point
   in the source, so a `local function` defined *below* its use is a global read, and
   the pattern that does work — mutual recursion — declares `local b` before its first
   use and is therefore bound above it. `maskToQuad` was added below
   `Image.renderRegion`, which called it through `pcall(maskToQuad, ...)`; the pcall
   handler logged `panel crop mask failed: attempt to call a nil value` and the panel
   crop silently went unmasked on every page. It is now check 4's rule applied to
   value-uses as well, and **adding it reports nothing anywhere in the tree** — which
   is the measurement that settles the old objection rather than an argument about it.
   Six shapes were injected to self-test it: the forward reference (with and without a
   call), a forward declaration, a name bound nowhere, and the two shapes checks 4 and
   6 own.
6. **A lowercase name reached through a `.` or a `:`** — `data:byte(off + 1)`, unbound.
7. **The marker's field list.** `Marker.new` is the contract between the code that
   writes a marker and the code that reads one, and Lua checks neither end. A field read
   off a descriptor that `Marker.new` does not copy is nil on the device — and nil is a
   legitimate answer for several of them, so the failure surfaces as a feature that
   quietly does nothing rather than as an error.
8. **The same contract for a book's series**, against the one definition of that shape
   (`Marker.seriesContext`). Pass 7's failure, in a second place, and it shipped twice
   before the pass existed: `Marker.dirFor` read `series.name` while every caller passed
   a context with `series_name`, so **no series folder was ever created**; and
   `freshResumeTarget` filtered on `series.remote_id`, so the `▶` server-position button
   silently never appeared — and "the server has no opinion" is a legitimate state, so
   nothing reported it either.
9. **A `_()` call inside a `for _` loop.** Every file here opens with
   `local _ = require("gettext")` and every discarded loop index is written `_`, and
   those two conventions collide the moment a message is needed inside the loop: `_`
   is the *counter* for the length of the body, so the call is an attempt to call a
   number. **This one shipped**, in `meguru/updater`'s verification step, and was found
   by a device. Passes 5 and 6 both skip `_` by name — correctly, it is a global they
   must not report — so nothing covered the shape, and nothing could: the loop is
   idiomatic, the message is a message, and neither is wrong on its own.
   The loop's extent has to be found by **matching blocks**. A first attempt scanned
   forward for the next `end`, flagged two `for _` loops in `meguru/ui/menu` whose
   `_()` is *after* the loop, and was believed for a minute — which is the ordinary
   fate of this kind of check, and why it is worth saying that a body full of nested
   `function ... end` is the case that tells a real matcher from a rough one.
10. **An assignment to `_`**, which is pass 9's collision seen from the other side. The
   same two conventions — `_` is gettext, `_` is a discarded value — meet in
   `panels, _, reason = doc:getPanelsFromPage(page, mode)`, and because that binding is
   **not** a `local` it writes straight through to the file's translate function:
   `_` became that call's second return, `accepted`, a boolean. **This one shipped too,
   and it cost a device crash** — `attempt to call upvalue '_' (a boolean value)` — on
   the page-boundary crossing of the window view, whose button row was the first
   `_(...)` this file had ever needed. The offending line was years older than the
   caller that found it out, which is why "nothing has ever gone wrong with it" is not
   evidence of anything here.
   The two shapes are reported differently because they reach differently. A plain
   assignment reaches the *file*, so every `_(...)` that runs after it anywhere is
   broken and it is always reported. A `local` shadows only to the end of its own
   block, so it is reported only when something in that block translates afterwards —
   five files here discard into `_` with no `_(...)` near them, and flagging those would
   be noise that teaches a reader to skim the pass. **The first version of this pass
   looked for the shape `_ =` and passed on the real bug**, because the assignment it
   exists for is `x, _, y =`; it was found by injecting the line back and watching the
   checker stay silent — the same self-test the paragraph below asks for, done late
   rather than first.
   The block extent comes from pass 9's matcher, extracted into `block_spans` so both
   passes ask one implementation the same question. What it cannot see is an assignment
   whose `=` sits on a later line than its targets; nothing here writes one.
11. **A field named after a method the host's widgets already define.** The free view
   declared its state as `free = nil` on a class extending `ImageViewer` — and
   `free` is `WidgetContainer:free(full)`, so `self.free` is a *function*, not the table
   that was put there. The second failure is the one that matters: the field read back
   fine at the point of assignment and only threw where it was *used*, which was inside a
   paint, so the plugin's own `pcall` around the button row caught the first one and the
   reader got a viewer whose gestures crashed. **This one shipped as well**, on the first
   device run of the view that introduced it, and the error names it exactly —
   `attempt to index field 'free' (a function value)`.
   The rule the file already had and this broke: **a field this plugin hangs on a stock
   widget is named so that it cannot collide** — `meguru_rotates`, `_meguru_warm` — and
   the one that collided was named for what it *was* rather than for whose it was. The
   pass reports field names only, so an override written as `function
   PanelViewer:onSwipe(...)` is left alone, which is right: that one *is* the file's own
   method and the two look nothing alike in the source.
   Its list of reserved names is short and deliberately so — the widget lifecycle and the
   viewer's event handlers — because a name on it is a claim that the host owns the name,
   and a wrong claim would be a false positive that teaches a reader to skim the pass.
   What it cannot see is the same collision reached any other way: an assignment
   `self.free = x` outside an `extend{}` or a `:new{}` table is not reported.

None of these is a parser. They are the failure modes that have actually bitten this
codebase, and that a reader cannot reliably catch by eye: a name or member that is fine
at load time and only explodes when a branch runs, on the device, in the reader's hands.
**The checker passes vacuously if its stripping or its patterns are wrong**, so each
pass was self-tested by injecting the real failure and confirming the checker reports it
— including at the right line. Do the same before trusting a green run, and this is not
a formality: of the passes written across this project, four were wrong on the first
attempt and passed on the very bug they existed to catch.

**Two modules are mirrored rather than reasoned about**, because each is pure arithmetic
with rules easy to get wrong: `tools/panelprobe.py` and `tools/spreadcheck.py`.
Run it as `python tools/spreadcheck.py`;
it prints a walk of the page it is checking, which is the only way to read what
the imposition does without a device. It checks the rules, not fixtures: that the
units tile a book exactly once for every set of wide pages and every page the
offset can be anchored at, that asking from either page of a pair answers the same
pair, that turning walks the units without stalling at the last pair, that the
offset reaches exactly the one run it is anchored in — which is both "a wide page
ends an offset" and "setting it again past one re-anchors it there" — the gutter's
four rules over a grid of artwork sizes, margins and screen shapes, the growth's
three over a grid of unevenly cropped pairs, and the two of them composed in
`_pairLayout`'s order, where the row must not decide whether a page is grown.

**None of the passes is a parser, and the gap is wider than pass 1 suggests.** A stray
comma where a statement ends — `help_text = _("…"),` under an `if`, copied from the
table-constructor style — is a syntax error that block balance cannot see, and the
plugin then fails to load *whole*, which is the failure the passes exist to prevent.
With a Lua at hand (WSL has KOReader's, `/usr/lib/koreader/luajit`) the check that does
parse is one line per touched file: `luajit -e 'assert(loadfile("meguru.koplugin/meguru/ui/menu.lua"))'`.
Run it over everything a change touched before the tree goes to a device.

A Python mirror of Lua logic models values, not Lua's evaluation rules, and the
difference has shipped a crash. `meguru/credential.lua`'s `restoreTemplate` ended
`return (s:gsub(...))` — parentheses truncate a multi-value expression to one, so the
`count` its caller branches on was nil on exactly the *successful* path. Say which Lua
rules a mirror is modelling, and treat anything it does not model as untested rather
than as passed. The traps of the same shape: `and`/`or` folding (`x and f or nil`),
`nil` in a table constructor ending the array part, `#` on a table with holes, and
integer division or bitwise operators under 5.1.

### Panel harness

`tools/panelharness/` runs `meguru.koplugin/meguru/panel.lua` through LuaJIT outside KOReader
(stubbing `ui/renderimage` and `meguru/doc/image`) and diffs two Lua result
directories. Install Python dependencies (`tools/panelharness/requirements.txt`)
in the interpreter used for the harness; LuaJIT is taken from `--luajit`, `LUAJIT`,
PATH, or WSL `/usr/lib/koreader/luajit`.

```sh
python tools/panelharness/run.py lua --input pages_folder --out out/lua
python tools/panelharness/run.py lua --sets sets.json --out out/lua_before
# edit meguru.koplugin/meguru/panel.lua, then:
python tools/panelharness/run.py lua --sets sets.json --out out/lua
python tools/panelharness/run.py diff --baseline out/lua_before --current out/lua --sets sets.json --out out/diff
```

A sets file maps `golden`, `regression`, `tuning` and `holdout` to folders, image
files or `.txt`/`.json` page lists; `--set name=path[,path]` does the same from the
command line. A reported page goes into `tuning` until fixed, then into `golden`;
`regression` and `holdout` guard against unrelated changes. `diff` compares two Lua
result directories (baseline red `O`, current blue `N`), lists every page whose
boxes, `accepted` or `reason` changed, matches panels by IoU (`--iou-threshold`,
default 0.5) and writes overlay PNGs for changed pages (`--png changed|all|none`,
`--limit` caps the text list while `report.json` keeps all pages).

### Verifying on the device

No automated tests, so verification is a running KOReader. Run with `-d` or read
`crash.log`, filtering on `Meguru:`.

**A marker written by an older build is not a valid test surface.** A v1 marker is
still valid and still opens — that is a requirement, not a hope — but it carries none
of the series identity added since, so it has no neighbour until something reopens it
from a browser. Wipe the markers whenever a change touches the marker's shape.

**Installation must be a directory named `meguru.koplugin`.** `pluginloader.lua`
`_discover()` ignores any directory whose name does not end in `.koplugin` and strips
the suffix to get the plugin name, so `plugins/meguru/` is invisible. On this machine
it is a junction, not a copy, so the repository stays the single source of truth:

```
cmd /c mklink /J "<koreader>\plugins\meguru.koplugin" "C:\dev\projects\meguru\meguru.koplugin"
```

**A plugin's own `require` of `opdsbrowser` or `opdsparser` must be lazy, at the call
site**, because `pluginloader.lua` adds the directory to `package.path` only afterwards.

**Read the whole log, not just the crash.** KOReader catches non-fatal errors inside
`pcall` and logs them as `warning: UNHANDLED EXCEPTION!` plus the message, then carries
on. So a line like that *before* the fatal crash is a **second, independent bug**. When
a message names nothing, the string is worth chasing to its source rather than guessing
— it is often a vendor library's:

```
grep -rn "<message>" <koreader>/            # which file, if it is Lua
grep -a -o -E "[ -~]{6,}" libs/libwrap-mupdf.so | grep -i "<message>"
```

That is how `argument error: missing file type` was traced to
`Mupdf.openDocumentFromText` and its non-optional second argument: the adjacent string
in the wrapper is `cannot find document handler for file type: '%s'`, which says a
*wrong* type fails loudly and differently, and makes supplying a guessed type safe.

Each step must pass before the next:

1. **The plugin with no network and no store.** FileManager → `Tools → Meguru` submenu
   — no crash. Then open a marker from History with the wifi off: it reads, and "Open
   next in series" says the series has no next chapter rather than opening the wrong
   book or hanging.
2. **A marker opens with nothing configured.** Open a book, then rename
   `settings/opds.lua` and reopen the marker from History — the book must open and read,
   and its pages must fail with a 404 whose path says `<redacted>` and a warning naming
   the fields that stayed stuck. Put the file back: pages fetch again.
3. **The marker names the right chapter.** Hand-edit `item_key` in a marker to another
   item's key — the open must land on whatever that key names. Then hand-edit
   `server_kind` to a wrong value: the book still opens and reads (the kind is only what
   builds a feed URL), and "Open next in series" reports that it cannot look rather than
   answering with a wrong chapter.
4. **Page fetching.** One log line per page with a rising `pageNumber` plus prefetch,
   and **no** fetch of a whole archive. `cache/meguru/` does not grow while reading.
   Alongside it, one `page N prepared`, one `MuPDF page render`, and one `page N paint
   via direct|scale` per rendered tile: on a manga page that fits the screen the render
   line shows the page uncapped and the paint line says `direct`; on an oversized scan
   the render line shows the reduced size — that pair is the whole check that the budget
   is doing what `meguru/settings` says. On a page whose file states a density, the
   render line's first size is MuPDF's density-derived page and the second the file's
   own pixels — equal sizes mean the header was not read. Then turn back one page and
   force a repaint (open/close ⋮, toggle a crop setting): **no fetch**, because the
   page's decoded buffer
   is still live. Turn back past the four-entry store and a fetch *is* expected — that is
   the trade this makes, not a regression. Then close the book and reopen it: the page it
   reopens on is fetched, because the store died with the document.
5. **Engine port.** On the same title as the old plugin: crop, page-number crop, panel
   zoom, night-mode invert, wide-page rotation, local `.cbz` via "Open with…" —
   behaviour identical to the old plugin, with one deliberate exception: the
   page-number strip refuses a band wider than 12% of the page's width, which the
   old plugin removes. See `docs/design-decisions.md` for what must and must not move.
   **With `pagenumbercrop.koplugin` installed as well** the same run must give the same
   answers: that plugin patches the crop seam in its own init and this plugin takes it
   back on `ReaderReady`, so a book with both installed gets *this* crop and not the
   uncorrected one — including on the page it opens on, and including the case where
   the plugin was already patched when that page's box was derived.
6. **Concurrency.** Two windows (FileManager + ReaderUI): the provider registers once,
   and a walk started from one does not disturb the other. The UI must stay responsive
   while a walk runs — it is synchronous, so what keeps it bearable is the page cap and
   the short timeout.
7. **Two books, one title.** Open a "Chapter 1" from two different Suwayomi series. Each
   renders its own pages — impossible to confuse by construction, since the store is
   per-document and keyed by page number. What is still worth checking is that neither
   book's marker was adopted by the other.
8. **Nothing on disk but markers.** Read several pages, then confirm `cache/meguru/` is
   empty (or absent) and that no `meguru.sqlite3` reappears in `settings/` — including
   after browsing a folder of `.meguru` files in the mosaic, which *does* fetch each
   cover over HTTP and must still write nothing. In that same browse, the covers must
   actually appear: the book's own where its feed published one (a Kavita volume), else
   the series', else page 1 of its stream — and at most one fetch per book, since
   `BookInfoManager` remembers the thumbnail afterwards. With the wifi off, covers
   already extracted stay on screen and nothing crashes.
9. **The dialog asks once.** Tap a volume in a series feed, answer the dialog: the book
   opens and **no second dialog appears**. Then close it and reopen the same book from
   History — **the dialog comes back**, which is the half of the test that catches a
   guard that suppresses too much. Reopen a *different* book and confirm the earlier
   one's record is not swallowing it.
10. **The jump button does not re-ask.** With the server further along in another volume,
    tap its `▶` button: that volume opens with no dialog, and the page in the label is
    the page it lands on. Tap a jump onto a volume already read here: the label names no
    page, and the book resumes where KOReader left it.
11. **The silent opens stay silent.** ⋮ → Meguru → "Open next in series" on an unsynced
    series: the walk runs, the chapter opens, no dialog. Finish a volume with `Auto-open
    next in series` on: the next volume opens with no dialog.
12. **The menu lands where it should.** FileManager → Tools → `Meguru` directly above
    `Read timer`, holding a single `Settings` row and nothing else; the reader's ⋮ → Tools
    → `Meguru` holds `Open next in series`, `Open previous in series` and the same
    `Settings` row — the two rows on a marker whose series the feed can be walked, on a
    local `.cbz` whose name carries a series and a number, and on neither otherwise (item
    23). Above `Read timer` in both cases: with the AI Assistant plugin
    enabled that means the second row down, under `AI Assistant` and above `Read timer`;
    with it disabled the row is the first thing on the page. Turning the AI plugin on
    must move the row under it rather than leaving a second copy behind. Nothing
    anywhere offers a cover, a cache to clear, a library or a server list. Inside
    `Settings`, first on both surfaces, the `OPDS` row **and a line under it**; then
    `Auto-open next in series` (reader only), `Hide status bar` + a line; then `Read
    metadata from ComicInfo.xml`, `Set Meguru as default reader for .cbz` + a line,
    `Check for updates`. Inside `OPDS`: `Report reading progress to Komga` (reader
    only), `Main folder for .meguru streams: …`, `Subfolder per server` + a line,
    `Covers for folders` — three rows in the FileManager, where there is no book to
    report from. The folder row opens the picker and comes back **on the `OPDS` list**
    with the new path; the toggle's checkbox survives a restart; a new book lands in
    `<base>/<server>/<series>` when the toggle is on. With a PDF open there is no Meguru
    row and nothing logs `menu id not found`.

    Then the `.cbz` row, which starts **on**. On a fresh install — no `provider` key in
    `settings.reader.lua`, no `cbz_default_claimed` — the first start must write
    `provider = { cbz = "meguru" }` and log `Meguru: is now the default reader for
    .cbz`; **every** `.cbz` then opens as a Meguru book. Then the half that matters
    more: turn the row off, restart, and it must **stay off** — `cbz` gone from
    `provider` and `cbz_default_claimed` true. Guard the other direction: with
    `provider.cbz` set to something else, the claim must leave it alone, while the row
    still reads ticked for a per-file choice and unticked for a file-type one that is
    not Meguru.
13. **No destination dialog anywhere.** `▶ Meguru this series` with the wifi off still
    prompts for a connection and then opens, straight into the resume dialog. Neither it
    nor the top-of-feed row ever asks for a folder. **Both rows close the catalog window
    on the way in**: close the book and the file manager is what comes back, with no
    flash of the OPDS browser underneath.
14. **A dismissed dialog leaves nothing at all.** List the marker folder first. Tap a
    volume in a series feed, then tap *past* the resume dialog: no `.meguru` appears,
    **no series folder appears**, and nothing new appears in the library or in History.
    Do this on a series that has no markers yet — an existing series already has its
    folder, which is why the folder leak was easy to miss.
15. **The two entry points agree on the server's position.** On Suwayomi, read into
    chapter 40 of a 50-chapter series, then open an early chapter (say 3) from the OPDS
    browser: the `▶` button must name chapter 40, not chapter 1. Open that same early
    chapter's marker from History and the `▶` button must name the same chapter 40.
16. **The `▶` chapter is the first the server flags unread, and progress is not
    consulted.** Mark chapters 1–9 read, leave chapter 10 *started* (its summary says
    `2 z 22`), and mark 15–17 read. The `▶` button must name **chapter 10, page 3** —
    not 15 or 17. Then finish chapter 40 with 41–42 untouched and 43 started: the button
    must name **41**, with no page. The log must show a fetch carrying
    `filter=unread&sort=number_asc`. The same chapter must come from the row above the
    series list and from the same book opened from History — three entries into one
    answer.
17. **Panel zoom: the file's own answer, and yes for everything that has none.** Start from
    a device with `panel_zoom_enabled` removed from the sidecars of the books in play, so
    nothing has answered for anything. **There is no plugin-wide switch any more** — the row
    that was one is gone — so every question here is per file:

    | situation | expected |
    |---|---|
    | a fresh marker | zoom works on long-press, and the stock ⋮ row reads **on** |
    | stock ⋮ row tapped off | no zoom, and the row reads off |
    | close and reopen that file | **no zoom still**: the file answered |
    | a *different* marker | zoom works — the answer did not travel |
    | that second file's row tapped off, then the first file reopened | no zoom in either, each for its own reason |

    The third row is the one that matters, and it is the whole reason `onSaveSettings` still
    deletes something: a file that was only *opened* must not come away with an answer of its
    own. Confirm it on disk — open and close a file nobody has switched, then check its sidecar
    has **no** `panel_zoom_enabled`. And the last row is the per-file reading of the old
    "preference" column: two books, two answers, neither copied to the other. Finally `.cbz`,
    where the two readings are allowed to differ: one opened through Meguru with no answer of
    its own is told yes, while the same file opened by KOReader's own reader follows the `cbz`
    entry.
18. **Panel zoom is a crop of the page, not of the screen.** On a book whose pages are
    bigger than the screen (a Kavita volume; anything at or under 10 Mpx is not capped),
    long-press a panel that covers a good part of the page. In `-d` the `panel zoom on
    page N, region … rendered WxH` line must show an output larger than the screen, and
    the image must stay sharp when pinched in the viewer. A panel *smaller* than the
    screen still looks right (it comes back small and the viewer upscales it — intended,
    not a regression), and a long-press with the wifi off and the page's bytes aged out
    of the store still shows a panel, softer, through the `Document:drawPagePart`
    fallback.

    Then the same page in the **window view** (*Panel view: pan & zoom*), which is the
    second half of this item because it is the same crop question asked the other way.
    Long-press a point in a large panel: **the panel opens at its own beginning**, not at
    the point under the finger — a panel taller than the window pressed in its lower half
    must show its *top* first, and every stop of it must still be in the walk, in order.
    Which panel you got is the finger's doing; where in it you start is not. Then the
    anchoring: the panel's own edge must sit at the window's edge — **never a strip of the
    page's margin**, which is what anchoring to the page would show. Forward once: the panel's
    far edge arrives and the panel is done — unless it is bigger than the window in
    *both* axes, where it must take **four** passes, one per corner, and the log's step
    count must say four. A panel **taller** than the window takes two passes and the
    next panel is not reached until its bottom edge has been shown, which is the half
    of this that no screenshot will show if it goes missing. Then the level, which lives
    in the viewer's button row rather than the menu (the reader's own bottom-menu strip
    summons it — a tap in the bottom eighth, or a swipe north out of it): tapping the
    `1.7x` button must cycle 1.4 / 1.7 / 1.9, change how much of the page the window
    covers — narrower as the number rises — with the step count following it, and
    **remember the choice**, so the next page, the next book and the next start are at the
    level the reader landed on. Then the `-` and `+` beside it, which move by a **tenth**:
    from 1.7, `+` twice must read `1.9×`, and a third press `2.0×` — a level that is on no
    preset, and the one that catches a stepping path sharing no state with the cycle. The
    label must follow every press, and the window must visibly change with it. From a level
    *between* the presets, the `1.7x` button must walk **up** rather than snapping down —
    at `1.8×` it gives 1.9 — and the range must stop at `1.0×` and `1.9×` rather than
    running away, with `+` at `1.9×` doing nothing at all. **`1.0×` is a page exactly as wide
    as the screen, not the whole page**: on a page taller than the screen the window is the
    page's width and as much of its height as fits, so the whole page is *never* one stop here
    — the free view's `-` is where that lives, and it is the check that the two measures were
    not quietly merged back into one. `-`/`+` write
    the same preference the cycle does, so a level reached by nudging must survive the next
    page and the next book.

    **And the arrow keys, which are the half of this a device without a touchscreen has.**
    `Left`/`Right` must walk the steps exactly as a swipe does — the book's way, so a manga's
    next panel is the one to its *left*. `Up`/`Down` must do **nothing at all**, here and in the
    free view, and so must every arrow in the free view. *Nothing* is the check that matters and
    not the walking: an arrow this viewer does not answer reaches the reader underneath, which
    turns the page or moves the reading position behind a viewer the reader cannot see past.

    Then the **content crop**, which these two views work their zoom out from and the cropped
    view does not touch at all. With *Crop* at `auto` (bottom menu → the *Page* tab → *auto*),
    long-press the same page and compare it against the same page with the crop off:
    **the same level is now closer.** The margin was in the denominator of every level, so
    taking it out shortens the ladder and the same *on-screen* size is reached a notch lower.
    What the crop buys: `1.0×` is now the width of the **artwork**, not artwork plus paper.
    **The margin must still be reachable**: pan the free view towards a page edge and the paper
    must come into view, because only the fit was cropped and the window is still the page's.
    Then set *Crop* to `none` and long-press again: everything must be **exactly** as it
    was before this existed — same steps, same count, the same level buying the same
    magnification — because the mechanism is required to be inert when the reader asked for no
    crop. The free view carries the same pair: with the crop on, its bottom stop is the content;
    with it off nothing moved, and since its remembered zoom is a scale rather than a level,
    1:1 must still be 1:1 either way. **The row must still be there after the tap**: two levels
    are compared by pressing twice, and a viewer that came back with its chrome hidden
    would send the reader to the middle of the screen between every pair. **And it must
    still be *Meguru's* row** — the re-open paints the row it was built with, so a
    `[1.7x]` that turns into `[Original size]` is the `update()`-after-the-swap bug, not a
    preference going missing. The **view switch** sits at the front of the row in both
    views and names the view the reader is **in** — `pan & zoom` while in pan & zoom,
    `panel cut` while cut — the same thing the setting behind it says;
    pressing it changes what the page is cut into, keeps the panel the reader is
    on, and leaves the row open — and it writes the **book's** value, so the *Reading*
    tab's *Panel view* row (bottom menu → the *Reading* tab) must read back the view the switch
    just left the reader in. **The row is the other half of that pair.** With Meguru answering
    the hold, each of the three views must open on the next long-press, `off` must give the
    press back to KOReader, and choosing a view while the press is off must turn it back on —
    both readings of the same question living in two keys is the whole reason that row's
    handler is not an assignment. **With Panels+ answering it instead**, the row must read
    `panels+` first, then `off` and the three views; `panels+` must let Panels+ open, each
    view must open Meguru's corresponding viewer and survive a reopen, `off` must stop the
    press for both plugins and keep it stopped after the book is closed and reopened, and a
    long-press must set `panels+` or a view as the default while `off` still declines.
    **A long-press on `panels+` or one of the views must offer to set it
    as the default** and a book opened afterwards with no view of its own must open in it;
    a long-press on `off` must say that it applies to this book only, and must **not** put
    `off` in the preference. The *cropped* row is the one that carries
    **Rotate**: pressing it there must still work — which is the check that it was forwarded
    rather than dropped — and there must be **no Scale / Original size button** beside it, in
    this row or the other two. That button is the one whose absence is load-bearing rather than
    cosmetic: stock re-letters it by id without checking it exists, and `check.py` cannot see a
    field reached through `self`, so a row that dropped it without seeding the sink would crash
    inside a paint and nothing automated would say so.

    **A dark border is cropped by the same rule, and the pair to walk is a black-margined
    book.** On a page printed with a black frame — the letterboxed manga this crop exists for —
    *Crop* at `auto` must trim that frame on **all four** screen edges, flush with the
    artwork, and an asymmetric frame must come out trimmed asymmetrically rather than centred.
    The white number printed in the black margin must go with the crop, leaving the panel at the
    edge, and *Crop* at `none` must bring both the frame and the number back — that pair is
    the whole of the claim, because the number is *content* against a black margin and the margin
    crop alone stops on it. It is one row now: the number has no toggle of its own
    (`docs/menus-and-lifecycle.md`).

    **A band that is not a number must stay on the page.** The strip takes a printed number and
    nothing else, so a bottom margin holding a line of the page's own text must lose nothing at
    all — the `-d` line says `no page number [text in the bottom margin …]`, and the two pages
    this was measured on are Kavita chapter `197622` (library 39): the sound-effect line under
    `pageNumber=28` and the boxed `Chapter 0: Prologue` under `pageNumber=2` must both come back
    whole, in the reader's page 29 and 3 respectively (`docs/known-issues.md` on the numbering).
    A white number in a black margin is 3% of the page's width and the bound is 12%, so the pair
    above is still the claim — widening the bound is the only way this check can fail, and the
    widths in the log's bracket are what a future one would be argued from.

    **A top `« READ THIS WAY «` marker goes, and nothing under it does.** With *Crop* at `auto`,
    chapter 185471 `pageNumber=55` and chapter 168770 `pageNumber=61` must open without the
    top-left marker while keeping the panel borders and the bubble line below it to the pixel;
    in `-d` the lines `top marker crop y = 167` and `159` are the cuts, and a title or credit
    line in the top margin must log `no top marker` and stay whole.

    **And the page the book *opens* on must be treated like every other.** A book whose printed
    number the row removes must come up with the number already gone, not from the next turn: the
    per-book seeds land after the reader has derived that page's box, which is what the `ReZoom`
    at the end of `Defaults.apply` is for (`docs/menus-and-lifecycle.md` has the ordering). With
    `-d` the open must show a page-number line for that page — a `crop y =` or a refusal — before
    anything is painted; no line at all for it is the fault this checks for.

    **The crop's own checks are about what it may not touch.** Turn six pages of a white-margined
    book and the paper margins must be gone to the pixel, the same as before the rule was narrowed
    to paper; then the four that say what it refuses. **A drawing that reaches the edges must
    survive**: a night scene or a full-bleed illustration comes back whole, with the reader's own
    surround and no letterbox colour — if one is ever cut, a pale flat area of it has passed for
    paper, and with `-d` the `crop skip` line naming no margin on any edge is what a page that was
    *left alone* prints. **A panel running into an edge must keep its edge**: only the paper around
    it may go, never the frame, the tones under it or a speech bubble (a caption in the margin is
    the drawn version of this — the trim has to stop at it). **A bar wider than its bound must stay**: a
    black bar down a side is trimmed up to a quarter of the page and one across the top or bottom up
    to a tenth, and past those the bar is the drawing and must come back untouched. The letterbox takes a
    dark bar's colour **only when the bar is down a side**; a bar across the top or bottom is trimmed
    but never repaints the background, and the paper answers otherwise.

    Then the **easing** (*A panel the window nearly holds is eased, not stepped*, above),
    which is the part of this view a log can confirm and a screenshot cannot. On a page
    with a panel the window very nearly holds — a full-width panel a little wider than the
    window, or a tier whose edge just misses — the forward gesture must reach past it in
    **one** press, showing the whole panel at a slightly smaller zoom, where it used to take
    two and the second showed a strip. The `-d` line `window view, step S of T` is the check,
    and the A/B is the **level**: raising *Panel zoom level* in the row shrinks the window in
    page pixels, so the same panel that is eased at 1.4x must not be at 1.9x. Two more, and
    they are the ones the mixed case is for: a panel nearly fitting across but clearly too
    tall must take **two** passes rather than four, both at the reduced zoom; and a panel
    past the tolerance in **both** axes must be untouched — four corners at the reader's own
    zoom, exactly as before. Then the half that is easy to get wrong: the zoom button must
    still read the reader's chosen level throughout, because the easing is per panel and
    must never write the preference. The boundary itself is not a device question — it is a
    fraction of the window, and it lands between whole page pixels — so the way to see that
    it is the mechanism moving rather than the page is to set `PANEL_WINDOW_TOLERANCE` to
    **0** and re-read the same panel: the step count must go back to what it was.

    **Then the row itself, because it is one gesture in all three views now and not three
    behaviours.** Every long-press must open the viewer with the row **hidden** — the free view
    included. A tap in the **bottom eighth** of the screen must summon it ✓, and so must a swipe
    **north** out of that strip ✓ — while a swipe north *outside* it still walks the panels (and
    still pans the page, in the free view) ✓. The strip must win over the left and right thirds:
    a tap in the bottom-left eighth moves to the **row**, not to the previous panel ✓, which is
    what the reader's own `DTAP_ZONE_CONFIG` already does to `tap_forward`. On a device
    **without** multitouch the bottom-left tenth must still save a screenshot ✓ — it is checked
    first, and only while the row is hidden. Then KOReader's own *Activate menu* rows, under
    taps and gestures: untick **With a swipe** (that is `activate_menu = "tap"`) and the swipe
    must stop summoning; untick **With a tap** (`"swipe"`) and the tap must ✓ — the same two
    gates the reader applies, which is the whole point of reading them instead of hard-coding
    the strip. In the two panel views a **middle tap** must still hide and show the row ✓, and
    the row must stay up across a level change, a view switch and a page boundary ✓. And the
    picture: with the row up the artwork must **re-fit** the smaller area, with nothing painted
    under the buttons ✓, and in the free view a tap and a spread must still land where they
    should ✓ — that mapping reads the picture area, which the row is what changes.

    Then the third view (*Panel view: free view*, or the row's switch twice). Long-press a
    point: the page must open **centred on that point**, sharp at 2× and 3× — it is a render
    from the file, not a magnified tile — and then: pinch changes the scale ✓, drag moves the
    window ✓ **in every direction — down, and on the diagonal**, which is the one a drag is
    most often made at and the one the four-direction swipe names cannot express (which must *not* close the viewer ✓),
    and the page must move **with the finger** — dragging right carries the artwork right, the
    way a map does, not against it ✓ —
    a **tap closes the view** ✓ — the way out that needs no aim — except in the bottom strip,
    which summons the row here as it does in the other two views; a tap *on* the row must
    **not** close the view ✓, and a tap elsewhere closes it **whether the row is up or not** ✓
    (the row is put away by leaving, which is the arrangement this view asked for),
    the row is **hidden from the first paint** like the other two views' ✓ and PgFwd/PgBack
    and a swipe in any direction do **not** turn the page ✓ — here there is nothing to turn to
    and nothing to walk, so **no arrow may do anything either** ✓, and none may reach the page
    behind ✓ — and the zoom is three buttons:
    `-` and `+` move by a **quarter** of a level, stop at 1x and 4x, and step from wherever the reader is
    (pinch to 2.4x, press `+`, get 2.65x ✓), while the value between them cycles
    1.5 → 2 → 2.5 → 1.5 ✓, and a **pinch** down to the file's own pixels must make that button
    read `1×` ✓ (on a page smaller than the screen: at its true size in the middle, not filled
    out to the edges ✓).
    A pinch to something off the list — say 2.4× — must make the button **read 2.4×** ✓, the
    **picture must change with it** ✓ (a number that moves while the page stands still is the
    callback that forgot to re-resolve `self.image`, and it is the bug this view shipped
    first), and closing and re-opening must come back **at 2.4×** ✓ — this zoom is remembered,
    written once at close. Then the switch out: from the free view it must land in
    *both* other views ✓, keeping the reader's place, and land back ✓.
    Then the stops: on a page
    with small panels beside a full-height one, press forward through it — **every panel
    must get its own stop and be centred**, including one the window already covers, so the
    `-d` line's step count is **at least** the panel count and no panel is missing from the
    walk. A panel wholly inside the window used to contribute no step at all, and the report
    that removed that is a reader with **two long panels**: the window stopped on the first
    and never on the second, because both are eased to a single stop, so the first one's
    window is the larger of the two and the second fell inside it. The one press that must
    *not* be a step is a press that would change nothing — two panels whose centred windows
    are the same rectangle, which is what small panels clamped to a page edge do. Back from a
    panel must reach the panels *before* the
    one touched, not only the ones after it. **And the boundary in both directions**:
    swiping forward off the last panel opens the next page's **first** panel at its
    start, and swiping back off the first opens the previous page's **last** panel at
    its **end** — the bottom of it, the corner nearest where the reader came from. In manga
    order a panel too wide for the window is walked right-to-left; in Comic mode, left-to-right. And a splash page the detector refuses
    must open whole, cropped, whatever this preference says.
19. **A book that cannot get its pages says why, once, and stops asking.** With the wifi
    off, open a marker: the page area holds *Can't load this page / You're offline right
    now. Connect to Wi-Fi and try again.* Check the two cases that must not be confused:
    with the wifi *on* and the server stopped it must read *Kavita isn't responding…*,
    and with a marker whose catalog was deleted (a 404) *Kavita returned an error
    (404)…*. In `-d` the same two cases are `(no response)` and `(HTTP 404)`. Then the
    rest, which is about not asking twice: one `Meguru: no connection, cannot fetch page
    N` in the log rather than one per repaint; open the ⋮ menu and close it, zoom, toggle
    a crop setting — the page repaints but nothing is fetched and nothing more is
    logged; turn the page and back — one fresh attempt; turn the wifi on — the page fills
    in **without a page turn**, from `onNetworkConnected`. In the FileManager with the
    wifi off, open a folder of markers: no cover is fetched at all, and the mosaic fills
    in on the next browse once the wifi is back.
20. **The panel detector.** Five pages, and the first two are the failures this detector
    was chosen for — the two whose outcome once decided which detector lived here, so
    they are worth re-running before anything in this area is touched again.

    | page | expected |
    |---|---|
    | a panel carrying a full-width **white band inside its own drawing** | **ONE panel.** The band must not cut it in two. The page needs a *hairline* frame for this to bite at all: a row of the band is empty only while the frame's two strokes fit inside the gutter's allowance, `PANEL_GUTTER_INK_RATIO * span` — 2.21 cells of the 443 a 1600-px page maps to. A 5-px stroke is 2 cells a side, so the band never reads as empty and there is nothing for the veto to refuse; the panel chapter has the drawn page that does reproduce it |
    | a page of **tilted panels** — a skewed scan, or gutters that are not axis-aligned | **the panels, split** — `K panels` in the log with K what the eye counts. The reference page for this is Kavita `chapterId=197664`, `pageNumber=115`: `python tools/panelprobe.py <that page>` must print **6** kept leaves, and the one it gets wrong is `249,276 195x206` — two panels whose shared border is crossed by a speech bubble, which is a known limit and not a regression |
    | the same page, **long-pressed** | every panel opens showing **only itself**. Nothing of a neighbour is visible along a slanted edge, and no part of the panel is missing at one — the crop follows the border. In `-d` the `panel zoom on page N … tilt T` line names a non-zero `T` for the five panels whose borders are tilted and `0.000` for the bottom row, whose are square |
    | **the two panels facing each other across one tilted separator** — Kavita `chapterId=187445`, `pageNumber=11`, a *dark* page whose tiers are drawn at about −0.115 | the crop's edge must run **parallel to the drawn border**, with no step into the artwork at either end and no corner cut off, and the two panels must name the **same** `tilt` — `≈0.112` for both, where one used to say `0.060` and the other `0.090`. `python tools/panelprobe.py <that page>` prints the check per slanted edge: `line bo cut -0.1118 map -0.1117 … ends +0.1 px ok`, against `−0.0600 … ends +27.9 px OFF` on the parent commit (`nofit`) |
    | a normal manga page, 4–6 panels with hairline gutters | the same sequence, in the same reading order, as before |
    | a splash page with no panels at all | the viewer opens on **the whole page** (1 of 1), no progress bar, and a swipe forward **turns the page** |
    | a page the detector refuses | **no panel appears twice**, in either direction, and the count matches the eye |

    Then the mechanics. In `-d`, one `page N panel zoom: K panels … in X ms` per
    long-press; a refused page says `K panels, whole page (<reason>)` and the reason
    must name one of the four tests — `no panels`, `single partial panel`, `panels cover
    too little of the page`, `only N% of the covered area kept`. Compare the milliseconds
    against the `page N prepared in X ms` line on the same page: the scan sits on top of
    that decode and should be a fraction of it. Then the two chrome checks: **no progress
    bar**, and the panel centred in the full height rather than above a strip of nothing;
    and **a forward gesture from a middle panel stays on the page** and shows the next
    panel — if it turns the page instead, the navigation bound was taken from
    `_images_list_nb`, which is now the bar's switch and not a count, and nothing
    automated can catch that. Then **toggle the reading direction with a page open
    and long-press it twice** — the second press must give the mirrored order, which is
    the whole job of the cache key; and **long-press, close, long-press the same page** —
    the second must be instant and log the same count (the LRU hit), with nothing new on
    disk. Then cross a page boundary from the last panel: `getPageDims` for the next page
    must appear **once** (the warm) and not again during the crossing, and there must be
    no second `MuPDF page render` line for it — two mean the warm's call order is wrong.
    Cross back and forth three times: no fetch and no decode after the first. Finally a
    page that cannot be decoded (wifi off, bytes aged out) shows the page and **no
    viewer**, logging `no page (…)`.
    **And with the two-page view on, that crossing is a spread question too**: browse one
    page of a pair, step across the boundary *inside* the panel view, and come out — the
    spread on screen must be the one containing the page just browsed, not the next one.
    (Browsing page 4 of the spread 4+5 and stepping to 5's panels used to come out on 6+7:
    the viewer's `GotoPage` was read as a turn and stepped a whole unit. It is a landing,
    and `tools/spreadcheck.py` checks the rule — but only a device shows the reader's own
    gesture and the viewer's crossing in the same session, which is what the pair of them
    needs.)

21. **A turned panel turns the book's way.** One book with a wide spread *and* a page
    carrying a panel wider than the screen. The check is a **comparison**, so it cannot
    be fooled by how anyone reads the row's arrows:

    | setting | wide page | wide panel on a portrait screen | expected |
    |---|---|---|---|
    | `left 90°` | turned one way | **the same screen edge gets the top of the artwork** | they agree |
    | `right 90°` | the other way | the top on the other edge | they agree |
    | `off` | not turned | **exactly as before this existed** — the portrait default, and `Invert default rotation in portrait mode` still flips it | nothing moved |

    Then, in order:

    1. **`off` first.** It is the only row that can prove nothing else moved: the
       automatic turn, the button's toggle and its `Rotate` / `No rotation` label must be
       indistinguishable from the previous build.
    2. **The button with the setting on.** Middle-third tap to reveal the buttons; Rotate
       turns (and unturns) the panel in the setting's direction, and the label flips
       truthfully.
    3. **The press lasts one panel.** After it, move to the next panel — the automatic
       decision must be back. Then return to the one you pressed on: it re-decides, which
       is this design's reading of "one panel" (the press is scoped to the visit). If it
       should instead remember the choice while the viewer lives, that is three lines in
       `switchToImageNum`.
    4. **The handoff.** From the *last* panel, swipe forward: the viewer closes, the page
       turns, a new viewer opens on the next page's first panel, turned the book's way.
       This is the half that is easy to miss, and it fails **only** at a page boundary.
    5. **The turned screen.** On the wide page itself — screen already rotated by the
       setting — long-press a **portrait** panel under both `left` and `right`. It is
       turned, and the top of the artwork must land on the edge **opposite** the one the
       same setting gives a wide panel on a portrait screen. The unswapped quarter is
       what a reader saw as upside down here, on a wide page and in the two-page view.
    6. **The button, regression.** Pinch in, press Rotate, toggle *Scale*, press Rotate
       again: every `update()` rebuilds the `ImageWidget`, so the angle must survive all
       of them — and `-d` must show **no** `panel rotation angle could not be applied`
       warning.

22. **Another plugin that patches the OPDS browser.** `zenos.koplugin` is the one known
    to replace `showDownloads` and `parseFeed` wholesale; it is not in this repository,
    so this is a device check. First the half that proves nothing moved: **without it**,
    everything below behaves as before and `-d` shows **no** `OPDSBrowser re-patched`
    line. Then with it enabled and a restart:

    - a series feed carries **exactly one** **“▶ Meguru this series”** row at the top —
      two is the per-method guard having failed, and it will not announce itself any
      other way;
    - tapping a volume opens *its* dialog with our row at the top, and its own
      “Page stream” / “Stream from page” buttons **still there**;
    - our row opens the resume dialog and the book;
    - `-d` shows `OPDSBrowser re-patched since load; OPDS hooks re-installed`
      **exactly once per process** — not once per browser, and not at all on a second
      open — and one `added "Meguru this series" button for …` per dialog.

    Then the two that a missing `parseFeed` breaks and that no picture of the dialog
    would show: open a book from a **Komga** series feed and confirm `-d` does **not**
    report `not catalogued: no retained entry matches this stream`; and cancel the
    resume dialog after tapping our row, confirming no `.meguru` and **no series folder**
    appear (item 14 still holds). Finally, with the network off, open a marker from
    History — the `ReaderUI:showReader` wrap is on another class and must be unaffected,
    asking once and opening.

23. **A folder of `.cbz` is a series, and the folder is the only rule.** Nothing in
    this one can be checked off the device: the ordering is a byte sort over real
    file names, and the sort key's encoding has never run anywhere but a device.

    1. **The rows appear only when there is somewhere to go.** A folder holding one
       `.cbz` — a one-shot, or an unnumbered book like `Berserk.cbz` — gets **no**
       Meguru navigation rows at all. Add a second `.cbz` of any name and both rows
       appear on both books.
    2. **The order is natural.** `1.cbz`, `2.cbz`, `10.cbz`, `20.cbz`: next walks
       them in that order and previous reverses it, with the message naming the
       folder at either end. The same for `Berserk v2.cbz` beside `Berserk v10.cbz`,
       and for `02.cbz` beside `2.cbz` (adjacent, either order — the leading-zero
       case is a tie-break, not a rule).
    3. **Offline.** Wi-Fi **off**: next and previous walk the run both ways and stop
       at the ends with the message. No Wi-Fi prompt anywhere on this path — if one
       appears, the local branch has slipped below the `NetworkMgr` gate.
    4. **The reader stays Meguru.** Give `.cbz` back to KOReader (*Set Meguru as
       default reader for .cbz* off, restart), open one volume through *Open with… →
       Meguru*, then take "next": `-d` must show `Meguru: local CBZ ready` for the
       **new** path. Then, on disk: the association is still off, the sibling's
       sidecar gained **no** `provider` key, and the folder gained no file.
    5. **Auto-open.** With the toggle on, finishing a local volume opens the next with
       no dialog; at the end of the run, stock's dialog. With it off, stock's
       throughout.
    6. **What is not a book.** One folder holding two `.cbz` plus a `.cbr`, a `.meguru`
       marker, a `.jpg` and an AppleDouble `._one.cbz`: only the two `.cbz` are ever
       opened, and the dotfile is never offered.
    7. **Two titles in one folder navigate into each other, and that is the accepted
       cost.** In a folder called `Comics`, put two different series' books: `next` on
       the last of one opens the first of the other. Confirm it reads as the price of
       the model and decide whether it is tolerable on a real card — that judgement is
       the one thing here a device can settle and this document cannot.
    8. **A folder that cannot be listed.** Unreadable media, or a folder deleted from
       under an open book: one `warn` naming the file, and no rows.
    9. **Non-ASCII.** `Zaginiony rozdział 01.cbz`/`02.cbz` and a CJK run both order and
       navigate. This is the only real test of the byte-exact sort.
    10. **The feed path is untouched.** In the same session, a marker book still walks
        its feed for both rows, and killing the Wi-Fi there still prompts as it always
        did.

24. **Kavita with *Include Continue From Entry* on.** The setting is per user, in
    User Settings → OPDS, and it puts a page-less copy of the chapter being read at
    the top of the series feed — see `Feed.dedupe` and PROTOCOL.md. Wipe the series'
    markers first: one written before this parse fix carries the alias's title and
    no `last_read`, so it is not a valid test surface.

    **Off first**, because it is the only row that can prove nothing else moved: ▶
    names the chapter with its page, next/previous are unchanged, and `-d` shows
    **no** `dropped duplicate feed entry` line. Then **on**, on a series read into
    the middle of a volume:

    | where | expected |
    |---|---|
    | `▶ Meguru this series` over the series feed | the chapter being read **and its page** |
    | the same book's marker, opened from History | the same chapter and the same page |
    | the marker on disk | `last_read` is the server's page, `series_name` is the series |
    | ⋮ → Meguru → **Open next in series**, on that chapter | **the next volume** — not the first one | 
    | ⋮ → Meguru → **Open previous in series**, on it | the previous volume — not "no previous" |

    The two neighbour rows are the half a lost `last_read` does not show, and they
    are the reason the survivor keeps its own index rather than the one it
    displaced: the alias sits at the head of the feed, so a survivor holding that
    slot puts the chapter being read *first in the series*, and next/previous then
    answer from there. Reading one page and turning one page are not enough to see
    it — **walk a neighbour in each direction.**

    Then the switches, which are per user and must change nothing. Turn
    `Embed Progress Indicator` and `... in Title` off (titles lose their glyph),
    then repeat the table: ▶, both neighbours and the row above the series list must
    answer exactly the same. That is the test that nothing rests on a title.

    Then the two halves that are about *frequency* and *scope*: the `-d` line appears
    **once per feed**, naming the alias title, and never once per page or per
    repaint; and the browser's own list **still shows the "Continue Reading from:"**
    row, which is Kavita's entry drawn by KOReader's OPDS plugin and not ours to
    remove — what changed is only which of the two Meguru treats as the book.


25. **Another plugin wants the same long-press.** Which plugin answers is settled by load order,
    not by anything either plugin decides: `meguru.koplugin` sorts before `panelsplus.koplugin`, so
    the other plugin patches `hl.onPanelZoom` **after** this one and ends up outermost, holding
    this plugin's wrapper as the handler it delegates to. **This has to be run with the other
    plugin actually installed** — every row below is about code that is absent otherwise, so a run
    without it exercises only the stock path and proves nothing.

    | # | configuration | expected |
    |---|---|---|
    | a | the other plugin **enabled** | **its** sequence, not Meguru's |
    | b | the other plugin **disabled** | **Meguru's** viewer — *not* stock's single-region one, which is what a reader got before the stand-down was deleted |
    | c | b, with the book's own stock ⋮ row switched **off** | **no** panel zoom at all: the file refused it, and this plugin's cascade is what refuses |
    | d | c, the row switched back on | zoom works again |
    | e | the other plugin **uninstalled** | Meguru's viewer, and byte for byte what this plugin has always done |
    | f | `.cbz` opened through Meguru | the same answers — the scope is the provider, not the extension |
    | g | a splash page the detector refuses, with the other plugin **disabled** | **stock's** viewer, never the other plugin's sequence, and never two viewers |
    | h | reading the log | none per press, and one per process when this plugin stands aside for a rival |
    | i | a, then the *Reading* tab's *Panel view* row | reads `panels+` first, then `off` / `panel cut` / `pan & zoom` / `free view`; `panels+` opens Panels+, each view opens Meguru's, `off` gives the press to neither plugin, and each answer survives closing and reopening the book and carries to the next volume |
    | j | a, then hold a lettered panel in Panels+'s viewer | with a bundled OCR model or KOReader's tessdata, one word is selected, a longer hold expands it to the dialogue line, and release opens the dictionary; with no model the hold does nothing and the viewer must not flash |

    Then the one that reasoning cannot close: **force the other load order**, by renaming the other
    plugin's directory so it sorts *before* `meguru.koplugin`, and repeat (a) and (b). This plugin is
    then outermost, so **it** answers even with the other plugin enabled, and the *Panel view* row
    is the three views again — the one arrangement where the order is reversed, and the only row
    here that cannot be argued from the source. Nothing may hang and two viewers must never open.

26. **The position goes back to Komga, and the loop closes.** This needs a live Komga whose
    OPDS catalogue is configured with **the account that does the reading** — the write lands on
    whichever user the catalogue authenticates as, so on any other account the whole feature is
    silent and looks broken for a reason that is not in the client at all. It is also the only
    step here that needs the *server's* side read back, so keep Komga's own web UI open beside it.

    | # | do | expected |
    |---|---|---|
    | a | read to a page, wait ~2s | one `reported page N of M to …` line in `crash.log`, and the book's page in Komga's web UI moves to N |
    | b | re-read the series feed | `pse:lastRead` is the page that was sent — **one-based**, so page 12 reads back as `12`, not `11` |
    | c | flick through ten pages quickly | **one** line, for the newest page. A line per page means the debounce is not collapsing the burst |
    | d | turn *backwards*, then stop | **no** line. The floor refuses a page the server is already past, and a finished book is never un-finished |
    | e | back out of the reader, then open the same book from History | no second report for a page already sent, and the reader's own place is untouched |
    | f | close the lid mid-book | a report goes out on suspend — the last page of a session is the one most worth having |
    | g | untick ⋮ → Meguru → Settings → `OPDS` → *Report reading progress to Komga*, turn a page | no line, and it stops **at the next page** rather than at the next book |
    | h | turn Wi-Fi off and read on | no line, no dialog, nothing on screen; turning Wi-Fi back on resumes reporting without reopening the book |
    | i | point the catalogue at a Komga behind a path prefix | the logged URL keeps the prefix (`…/komga/api/v1/books/…/read-progress`) |
    | j | read a **Suwayomi** book | no line at all — its own page fetches already tell its server, and it is deliberately not on the list |

    Then the one that is easy to get wrong: **a book Komga has already marked read.** Open it, turn
    to page 2, and check the server still says finished. If it does not, the floor was not seeded —
    which happens when the marker was written without a `last_read`, and is the same hole
    `docs/known-issues.md` records for `driverItemFor`.

27. **A book opened from an aggregate gets its series.** Komga's `keep-reading`, `ondeck` and
    `books/latest` name no series anywhere, so before this the book landed in a **flat** marker:
    no series folder, no neighbours, no resume. The fix asks the server once, for the one book
    being opened.

    | # | do | expected |
    |---|---|---|
    | a | tap a book in `keep-reading`, then open it | it lands in its **series folder**, and `crash.log` has one `Kavita: resolved …`-style line — one, not one per entry in the feed |
    | b | look at the folder | `.cover.jpg` is the **series** thumbnail (Komga's is 211x300), not a volume's 844x1200 — the volume cover is what the generic fallback writes when the driver declines |
    | c | the resume dialog for that open | the `▶` server position is offered, walked from the series' own feed. The aggregate could not have answered it |
    | d | open the same book from History afterwards | no request at all — the marker now carries the series, so this is the ordinary path |
    | e | tap the same book from the aggregate a second time | one more request, and **one** line for that open. Nothing caches this; a per-open request is the price of not having a series index |
    | f | open a book from `/series/{id}` | byte for byte what it did before, and **no** resolve line — `discover` answered and the hook was never reached |
    | g | read a **Kavita** or **Suwayomi** book from any feed | unchanged: both recover their series from the stream, and neither has the hook |
    | h | point the catalogue at a Komga behind a path prefix | the logged URL keeps the prefix (`…/komga/api/v1/books/…`) |
    | i | stop Komga, then tap from an aggregate | **no** folder and **no** dialog — the book still opens, as a flat one. A failed request must never cost a book |
    | j | open the same volume from `/series/{id}` afterwards | the **same** file, in the same folder, with the same name. An aggregate titles a book `"<seriesTitle> <n>: <book title>"` where the series feed writes only the book's own title, so this is the row that catches a marker named by the feed instead of by the server — two names would be two markers and two History entries for one book |

    Then the two that need the *server* rather than the client: that `/api/v1/books/{id}` accepts
    the same HTTP Basic credentials as the OPDS surface, and that `BookDto` carries `seriesId` and
    `seriesTitle` at the top level. If a deployment closes `/api`, every row above degrades to
    `i`, which is the status quo ante rather than a fault.

28. **Derainbow filters what the reader sees and nothing else.** Needs a **colour** device —
    nothing else installed, the libraries ship with the plugin — and a book whose pages are
    largely black-and-white artwork, which is where the artefacts and the filter both live.
    [derainbow](derainbow.md) is the design; what follows is what only a device can answer.

    **The wiring half is checkable without one.** `tools/derainbowprobe.lua` is a user patch
    that opens a local `.cbz` headlessly and drives one page, a spread and panel zoom: a byte
    diff per seam, a line per tile, and timings. Rows `d`, `e` and `f` below are what it
    stands in for — it cannot answer `a`, `g`, `i`–`l`, which are the menu and the cover, nor
    the one question a colour panel exists for: whether the shimmer goes away.

    | # | do | expected |
    |---|---|---|
    | a | open a Meguru book, bottom menu, **Tone** tab | a **Derainbow** row, last, after Dithering |
    | b | turn it on | one `Meguru: derainbow filter running (WxH, N ms)` line **at info**, then a `Meguru: derainbow WxH = N ms` line per tile at dbg. The page repaints, and a **colour** page keeps its colour — if it comes back grey, the `bpp` gate was for nothing and the page was RGB24 |
    | c | time it against the `page … paint` line beside it | the filter's milliseconds are a fraction of the paint, not a multiple of it. This is the one number `known-issues.md` says has never been measured |
    | d | pan and zoom | no exception in `crash.log`, and no `derainbow skipped` line — a tile is RGB32 at every zoom, and a skip here means the region render came back as something else |
    | e | long-press a panel, and step through the cropped sequence | filtered, and no stall on the first tile of each panel |
    | f | turn **Two pages** on and open a spread | both halves filtered, one `derainbow` line **per half** |
    | g | the mosaic's cover for this book | **not** filtered, and no `derainbow` line for it. A cover is a decode and never a tile — this is the row that catches a filter put at the decode instead of the seam |
    | h | change Contrast, then Saturation | the page re-renders and is **still** filtered — the switch joins the tile stamp and survives a tone change, which drops the decodes |
    | i | turn Derainbow on, then turn **colour rendering** off in KOReader's own settings | the row is **gone** from the Tone tab on the next menu open, and pages decode without a filter or an error |
    | j | delete `<plugin dir>/libs/`, restart, open a book whose `kopt_derainbow` is `1` | it opens **unfiltered**, with no error and no `derainbow` line, and the row is absent. The probe is silent when the files are simply missing — only a *failed load of files that were there* warns |
    | k | put the files back and open the book again | the row returns and the filter runs; nothing about the book had to change, because the value lives in the book and the availability lives in the install |
    | l | turn the row off again on a page already shown | it repaints unfiltered immediately. A tile keeps its old pixels until the stamp is compared, and `ReZoom` is what asks for new ones |

29. **Show in OPDS, from both ends.** Wipe the series' markers first: a v1 marker carries no
    `series_remote_id`, so it tests the fallback below rather than the feature.

    | # | do | expected |
    |---|---|---|
    | a | in the reader, bottom menu → info icon → **Show in OPDS**, wifi **off** | one wifi prompt, then the browser opens **already on the series' volume list**. The catalog list it was built on must never appear, not even for a frame |
    | b | same, wifi on | no prompt, same landing. One `Meguru: showed …` at info naming the series, the server and "the series feed" — and **no URL**, since a Kavita key is a path segment of one |
    | c | the back arrow | the **full server list**, not this server. Tapping a book there still offers ▶ over the feed — the retention key is the title this jump sets |
    | d | close the browser | back in the reader, bottom menu still open, no repaint of the catalog |
    | e | a flat marker — no `series_remote_id` | opens the server's own root; the log line says "the server root" |
    | f | edit a marker's `server_name` to one absent from `settings/opds.lua` | the "no catalog entry" message, nothing opens, no exception |
    | g | rename `settings/opds.lua` away and reopen the book | same message; the book still reads and pages still turn |
    | h | in the file manager, long-press a `.meguru` | a **Show in OPDS** row at the bottom of the dialog; tapping closes the dialog and opens the browser on the series |
    | i | the same from History, a Collection, FileSearcher, and the **reader's own** History | the same, each time — the reader's copy is the one that proves the host is taken from the dialog's owner rather than captured at registration |
    | j | long-press a folder, and a non-`.meguru` file | **no row at all** |
    | k | an empty file renamed `x.meguru` | the "could not read the book file" message, no row missing and no exception |
    | l | each of Kavita, Komga, Suwayomi and Maki | the series feed, in the book's own language for Suwayomi, and Komga and Maki behind a path-prefixed catalog root |
    | m | open the browser from `a`, tap a book, tap **Choose folder** | the finding in `known-issues.md`: stock's own button reaches for `folder_shortcuts` on a reader and does nothing. Record what it actually does |
    | n | regression: from a reader-opened browser, open a book with ▶ and close it | no flash of the catalog underneath — item 13 still holds |

30. **A change in one chapter is the series', and only a change is.** Two volumes of one
    series (markers from the same feed, or two `.cbz` in one folder), and one book of a
    different series.

    | # | do | expected |
    |---|---|---|
    | a | in volume 1, bottom menu → **Two pages: on** and **Crop: none**, close, open volume 2 | volume 2 opens with both. The log carries one `Meguru: series s|…|… answers …` per learning |
    | b | in volume 2, set **Crop: auto**, then reopen volume 1 | volume 1 shows **auto** — the series' answer beats what that book had stored for itself |
    | c | open volume 3 of that series (never opened here) | it opens with the series' answers, not with the plugin preferences |
    | d | turn **Rotation** on wide pages on, close the book while a **wide page** is on screen, open volume 2 | volume 2 opens in the reader's own orientation: the plugin's own wide-page turn is not the reader's answer for the series |
    | e | **Panel view: off** in one volume, then the next | the next volume's long-press does nothing either — the fourth answer travels like the views |
    | f | the book of another series | its rows do not move |
    | g | open and close a volume changing **nothing** | no `answers` log line, and no `.meguru-series.lua` is written |
    | h | long-press a row → **Set as default** | the confirmation also writes that row into the series: the next volume shows it, not the series' older answer |
    | i | a lone `.cbz` in a folder of one, and a marker with no `series_name` | no series at all: no file, rows behave as before this feature |
    | j | after `a`–`f`, list the series folder and `settings.reader.lua` | one `.meguru-series.lua` **in the series folder**, invisible in the file browser, holding one entry named by the series; `meguru_trim_page`, `meguru_spread` and every other `meguru_*` preference untouched. Copy the folder elsewhere and open a volume from the copy: the answers come with it |
    | k | make the series folder read-only and change a row | one `could not write` warning naming the file, and the row still applies to the book being read — the answers are simply not kept |
    | l | ⋮ → Meguru → **Remember settings for this series** off, change a row, close, open volume 2 | volume 2 does **not** get the change, and the log says the series keeps its books apart. The file still holds the old rows. Turn the row back on, change another row: it publishes again |
    | m | the same row in a folder of unrelated `.cbz` | it reads **Remember settings for this folder** there — a local book's series is its folder, and the row says so. Turned off, it stops the leak: each comic keeps its own settings from then on |
    | n | the same rows on a lone `.cbz`, and in a PDF | no row at all |

31. **The bookshelf record window's row, and the marker at the end of it.** Both plugins
    installed, the series' markers wiped first, and the catalog refreshed so its records
    carry a page stream.

    | # | do | expected |
    |---|---|---|
    | a | shelf → an OPDS catalog → a series → tap a book | a `▶ Meguru this series` row, **below** bookshelf's own download and `Page stream` rows |
    | b | tap it with the wifi off | the record window closes at once, then the wifi prompt, then the resume dialog, then the book |
    | c | `crash.log` | one `Meguru: identified …` and **no** `Meguru: not catalogued:` |
    | d | the marker path it wrote, then the same book from the **stock browser's** row | the same path both times — the feed the record names is what names the series |
    | e | stop the server, tap the row | one message, and **no** marker and **no** new series folder |
    | f | rename `settings/opds.lua` away, reopen the window | **no row** on any catalog; put it back and the row returns |
    | g | a catalog entry with no page stream, and a Gutenberg-style catalog | no row |
    | h | close the book opened this way | the shelf comes back, with no record window left on top |
    | i | `opds.koplugin` disabled | no row at all, and one `Meguru: no OPDS feed parser …` at startup |
    | j | regression: items 13, 22 and 29 | unchanged — the browser's own row, the row above a feed, and Show in OPDS |

32. **Maki through OPDS.** A live Maki with its OPDS catalogue on, the token-bearing feed
    URL as the catalog.

    | # | do | expected |
    |---|---|---|
    | a | browse root → Series → a series | a `▶ Meguru this series` row at the top; `-d` shows `looks like maki`; opening a chapter logs `identified … kind maki`, not `not catalogued` |
    | b | read the marker on disk | `server_kind = "maki"`, `series_remote_id` the series id, `item_key` the chapter id, `series_name` the series title; the token in `template`, `cover_url` and `series_cover_url` is `<redacted>` |
    | c | read a page, then open Maki's own UI | its reader is on that page — the page fetch is the progress signal; `-d` shows no `reported page` line |
    | d | ⋮ → Meguru → Open next/previous in series, across a 50-chapter feed page | the neighbouring chapter opens silently both ways, in the same series folder |
    | e | remove `server_kind` from a marker and open it | the same walk runs: the stream template's `/opds/…/chapter/…/page/` names Maki |
    | f | browse On deck or Recent and open a chapter | with Maki's Komga-compatible API off: a flat marker with `server_kind = "maki"` and one `no JSON answer … (401)`; with it on: the marker lands in the series folder and matches the one opened from Series |
    | g | Covers for folders → Maki | a series folder gets `.cover.jpg` from Maki's `/cover/{id}` |

33. **Meguru's own bottom menu, ahead of stock and zen-os.** Try with zen-os installed and
    its page browser on the bottom swipe, then with zen-os disabled.

    | # | do | expected |
    |---|---|---|
    | a | open a Meguru book, swipe up from the bottom | Meguru's own menu with its four tabs and info icon; not zen-os's page browser or Reader controls |
    | b | tap the bottom strip just above the footer | the same menu |
    | c | reach the config dialog another way (keyboard shortcut, zen-os's *KOReader reader menu* action) | the same Meguru menu, never stock MuPDF rows |
    | d | change tab, close, reopen the book | the same tab comes back (`meguru_config_panel_index`); `ui.config.config_dialog` is cleared on close |
    | e | rotate while the menu is open | it re-lays out rather than leaving old geometry |
    | f | close the book, open a PDF/EPUB | the bottom gesture is stock's or zen-os's again, not Meguru's menu |
    | g | with Magnifier installed, open the bottom menu | Magnifier's round button is on the menu, in both the swipe and the keyboard/zen-os routes; closing the menu removes it |
    | h | with Panels+ enabled and both plugins set to two-finger tap: pick one of Meguru's views, tap two fingers, then pick `panels+` and repeat | Meguru's view opens first, Panels+ opens second; the same order whether Meguru or Panels+ loaded first |
