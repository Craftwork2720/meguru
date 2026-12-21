# Menus, and plugin lifecycle

The menu rows and the curated config dialog, the plugin lifecycle facts worth not rediscovering, and the two plugins that replace Meguru's wraps.

Part of the design record; [CLAUDE.md](../CLAUDE.md) is the map.

## Reading options and the menus

Meguru books share KOReader's per-book `kopt_*` settings — and, in front of them, one
set of answers per series — so the bottom menu is **Meguru's own `ConfigDialog`
instance, curated rather than stock's**: rows the engine does not implement (page
margins, auto-straighten, the reflow and zoom-matrix family) are dropped, because each
would set a value with no visible effect.

**`showMeguruConfigMenu` builds and shows that instance itself**, with
`plugin._meguru_config_dialog` holding it while it is open and
`meguru_config_panel_index` remembering the last tab in the sidecar. `ui.config.config_dialog`
points at the same instance only while it is open — cleared on close — so companion
plugins and `ReaderConfig`'s close/resize handling can find it, but `ReaderConfig`'s
menu hook and foreign wraps are still not in its opening path. `CloseConfigMenu` closes
it (the plugin has a fallback handler when the field is gone), and `onSetDimensions`
re-initialises it on rotation. Calls that arrive through `ui.config:onShowConfigMenu` —
the keyboard shortcut, zen-os's *KOReader reader menu* action — are wrapped at init to
open the same own menu.

**Magnifier's menu button is attached explicitly after the own dialog is shown.** The
companion plugin wraps `config.onShowConfigMenu` and reads `config.config_dialog`, so
both the own zones bypassing that hook and the wrapper reading the field would otherwise
leave the button off; the field above satisfies the wrapper, and the
`compat/magnifier.lua` adapter calls `ui.magnifier:showButton(dialog)` when the plugin is
present so the zone path gets it too. The dialog's `onCloseWidget` hides the button; a
second call from the wrapper swaps the button on the same dialog harmlessly.

**The bottom gesture belongs to Meguru's own touch zones, ahead of stock's and
zen-os's.** `Reader.installConfigMenuZones` registers `meguru_configmenu_tap/ext_tap`,
`..._swipe/ext_swipe`, and `..._pan/ext_pan` with the same `DTAP_ZONE_CONFIG` and
`DTAP_ZONE_CONFIG_EXT` geometry as stock, overriding `readerconfigmenu_*`,
`paging_*`/`rolling_*`, and the ZenOS page-browser zone named in `compat/zenos.lua`; the
swipe zone starts at
`min(DTAP_ZONE_CONFIG.y, 0.86)` so it covers the strip zen-os claims too. The
dependency edges survive zen-os re-registering its zone on `ReaderReady` and
`onSetDimensions` because `DepGraph:removeNode` keeps non-native deps. The stock
`activation_menu` gate is reproduced (`swipe` turns off tap, `tap` turns off swipe);
if the gate refuses, the handler returns false and the gesture falls through to
whoever was behind it. Zones are re-registered at `ReaderReady` and removed with the
document's other Meguru zones on close.

**`ui.config.options` stays curated for the whole book, not only while the dialog is
open.** Other surfaces read that table directly instead of opening `ReaderConfig` —
zen-os's *Reader controls* panel among them — and stock `KoptOptions` would put its
MuPDF-only rows back in front of a reader there. The table is rebuilt at
`ReaderReady` and on every `curateConfigMenu` pass, because some rows depend on the
device and on plugins loaded after this one.

**The four tabs carry this plugin's icons, and a PDF's carry KOReader's**, which is
worth knowing before anyone "simplifies" it. `meguru/icons` gives the tabs names of
its own (`meguru.rotation`) and wraps `IconWidget` to resolve *only those names* to
the SVGs in `assets/icons/`; a PDF's dialog asks for the stock `appbar.*` names and
never reaches the branch, so one process-wide wrap touches no book but a Meguru
one. The alternative — dropping the files into the icon directory KOReader searches
first, `<data dir>/icons` — is the documented drop-in way and it is wrong twice
over: it replaces those icons for every document, and it makes a plugin write to the
user's storage at startup for something it already ships. The artwork itself is
optional, like the series row's: `Icons.tab` answers the stock name when a file is
missing, so an install without the SVGs draws KOReader's own icons, and `FALLBACK`
in that module is the table that says which of KOReader's each tab wears — our names
and KOReader's are not interchangeable, so a tab of ours has to name its own. The
Info entry below is the case that proves it: `info` is not an `appbar.*` name at all,
because KOReader has no `appbar.info` — the nearest glyph it draws for that meaning is
the bare `info` it gives `InfoMessage` — so a kind whose fallback was left unset would
silently wear `appbar.pageview`, which is the *Reading* tab's.

**Four tabs come back, and they are this plugin's own rather than stock's:**

- **Reading** — what a page turn does, how many pages are on the screen, and what a
  long-press does: the reading direction, the two-page view with its pair offset and
  its gutter beside it, and the panel view. See
  [docs/two-page-view.md](two-page-view.md).
- **Page** — the page's own shape: fit, *View mode* (stock's `page_scroll` row — how
  much of the page is on the screen, and whether the next one is beside it or below it
  — directly under *Fit*, the same question asked of the other axis) and crop.
- **Rotation** — rotation mode and the wide-page rotation.
- **Tone** — contrast, saturation, dithering and Derainbow: what the page *looks like*,
  where the three before it are about its shape. A reader who knows a PDF's contrast tab
  looks for these in one place, and the crop is not one of them. The
  first three are stock's own wiring; Derainbow is this plugin's, and is the one row here
  that can be absent because a library would not load rather than because a reader turned
  it off ([derainbow](derainbow.md)), below.

**One more icon sits beside them and is not a tab.** It opens the Info popup — the page,
how far through the book that is, and what the book says about itself — and it carries no
panel at all. Its own glyph is a progress ring: the info "i" inside a circle whose black
arc is `page / total`, the same ratio the popup's bar shows, over a grey track, so the
progress reads without opening the popup. The menu bar takes only an icon name, so
`showMeguruConfigMenu` hands the ratio to `meguru/icons` (`Icons.setProgress`) before the
dialog builds its items, and the `IconWidget` wrap in `Icons.install` swaps in the drawn
ring in place of `info.svg`; with no total to measure, the shipped SVG glyph is used.
Tapping the button flashes through `IconButton`'s `"fast"` refresh, which on Kindle's
DU waveform is forced monochrome and would drop the light grey track, so
`installInfoPanel` queues a `"ui"` refresh for the icon's region beside the popup.
The dialog offers no other way to put a *button* in that bar: the bar is
built from `config_options`, one `IconButton` per entry, and every one of them dispatches
the same `ShowConfigPanel` event. So the entry is added and the event is answered for it
— `installInfoPanel`, a wrap on the dialog *instance* installed in
`showMeguruConfigMenu` right after `redirectDefaults`, on the fresh dialog. The ordering
is load-bearing: `showMeguruConfigMenu` calls `onShowConfigPanel(panel_index)` itself, to
reopen on the remembered tab, and that call has to reach the stock method — installed
any earlier, a book that remembered its last tab would open its menu on the popup. The
wrapper shows the popup and returns true, and **writes no `panel_index`**: the highlight
stays on the tab the reader was on, dismissing the popup leaves them there, and
`meguru_config_panel_index` can never be saved as an index that names no panel. That is
also why the clamp counts *panels* (`CURATED_PANELS`) rather than entries.

`meguru/ui/info` draws it, and it is the one surface in this plugin handed a plain table:
`Reader.infoFields` does the gathering, so that "the page on screen" keeps its single
answer here (`ui/reader`'s own `currentPage`, which the progress report is built on) and
the popup module requires no `meguru/` module at all. It shows the title, `Page N of M`, a
progress bar with the percentage under it, and the metadata the document can answer —
series, volume, author, language and server — the *kind* of server, `Kavita`, and not
the catalogue's own title, which is the key its credentials live under rather than
anything about the book — plus the ComicInfo summary for a
local `.cbz`. **Absent values are absent rows**: a streamed book has no author to show
and a local one no server, and neither is worth a row saying so.

**The position rows lead to Go to page.** A tap on the page line, progress bar or
percentage closes the popup; `fields.show_goto` then closes the config menu behind it and
fires `ShowGotoDialog`, opening KOReader's own `ReaderGoto` prompt. The callback comes
from `Reader.infoFields` like the OPDS one, keeping `ui/info` free of our modules.

**The description excerpt takes its own tap.** It is capped and the excerpt opens the
whole thing in KOReader's own `TextViewer` — the window the file manager already opens a
book's description in. The popup cannot scroll it: a `ButtonDialog` scrolls only its
button table and never the title group an added widget lives in, so an unbounded
description would push the Close button off the screen. The tap needs a widget of its
own for the same reason the cap exists — a `TextBoxWidget` takes no events, so a tap on
the text would fall through to the dialog's tap-outside and *close* the popup, the
opposite of what tapping the text means. `TapItem` in `ui/info` wraps both the excerpt and
the progress block, and it is laid out by the same rule as everything else here: it knows
its own box and claims the tap inside it.

**A local `.cbz` is not given its folder as a series**, and that is the one place this
popup refuses a value the plugin has to hand. `Local.seriesOf` — the same answer the ⋮
menu's "open next in series" rows are drawn on — names any folder holding two books of the
same extension, because for navigation that is exactly the question. As *metadata* it
answers `Series: Books` for a flat library, and on a folder that happens to be called
`empty` it produced a row that reads as a placeholder rather than as a name. What the
popup reports is what the file carries, so a `.cbz` with no ComicInfo has no series to
show — and the folder name stays where it means something, in the navigation rows.

**Those navigation rows are built once per document.** The reader's item table is
built when the book opens and nothing rebuilds it, so a volume added to a local
`.cbz`'s folder while the book is open appears on the next open and not before. The
rows name no book — a neighbour is fetched when the reader asks, so a title would be a
promise made before the walk that would have to keep it — and the local `.cbz` listing
is what decides whether the rows exist at all: a lone book in a folder gets none,
rather than two that answer "no next chapter".

Nothing is written, and dismissing the popup is `ButtonDialog`'s own tap-outside. The one row
that reaches the network is **Show in OPDS**, which opens the browser on the book's own
series — the other direction of this plugin's row above a feed.

**The split between *Page* and *Tone* is the one thing to keep straight when moving a
row**: the three tabs before *Tone* are about the *shape* of what is shown — how it is
turned, what is fitted, what is cut off — and *Tone* is the only one about the picture,
which is also where stock puts a PDF's. Stock's page-margin and reflow tabs have
nothing here to hold. Stock's tabs are still **where the rows come
from** (`buildCuratedOptions` lifts `rotation_mode` and `page_scroll` out of them by
name) — a tab is a place to find a row, not a shape to reuse — which is why the
lookup still happens even though none of stock's tab objects is handed back. The crop
is no longer lifted at all: its row is this plugin's, name and all (`Crop`, where
stock calls it "Page Crop", the tab already being the page's).

**A stock tab that is not found costs only the rows lifted from it, and there is
no fallback to the whole of `KoptOptions`.** `stockOptionRow` is nil-safe and every
lookup tolerates nil, so the dialog still builds — the crop, fit, tone and two-page
rows are this file's, so it is never empty, and stock's rows are exactly what the
function exists to keep out. An earlier version answered an unrecognised stock layout
with everything, on the grounds that a wrong menu beat an empty one; it can no longer
be wrong in that way, and the cost of a missing tab is paid silently. And none of the
rows here is `advanced = true`, where stock's own Dithering row is: `advanced` rows
stay hidden until the reader turns advanced options on, and this dialog is curated
rather than layered — a row offered here is meant to be seen.

**The two rows under "Two pages" belong to it and are dimmed until it is on, and
that is as close to a group as this menu can come.** *The bottom menu has no
sub-items at all*: `sub_item_table` is the ⋮ menu's, `ui/widget/menu.lua` and
`touchmenu.lua` implement it, and `ConfigDialog` implements none of it. So a parent
and its children can be ordered and gated here, never indented — the ordering and
the two `enabled_func`s are the grouping.

The three stock tone rows leave `name` and `event` alone, so none has a handler in this
plugin at all: `ReaderKoptListener` writes the row's value into the configurable and
`ReaderView` is what acts on the event (see `docs/render-path.md` for what each does).
**The fourth is not stock's and is the exception**, below.

- **Contrast** is stock's contrast row with the presets stopped at 3.0, where stock's run
  to 50 for a badly scanned text page — the one curated row written here for its *values*
  rather than its wiring.
- **Saturation** is stock's `saturation` row unchanged, presets and all: `0.2` to `2.0`
  already describes what a reader would do to a comic page. It is offered only where the
  pages are decoded in colour — the one predicate `Image.colorEnabled()`, which is what
  the decode itself asks — because a saturation on a grayscale tile is a no-op
  (`adjustSaturation` returns early for the gray types).
- **Dithering** is two rows, and only one of them is ever offered. `sw_dithering` is this
  plugin's own row under stock's name and event, gated `Screen.fb_bpp == 8` and an e-ink
  panel, because
  `BB_dither_blit_to` dithers an 8-bit destination and is a plain blit for every other one;
  its default is neither on nor off but "whatever this device decided" (`Settings.dither`
  is deliberately unset), which is why the row reads back the value the page is actually
  drawn with rather than a stored one. `hw_dithering` is the row for a device whose own
  controller dithers — gated by `Defaults.panelDithers()`, which is stock's own two
  halves, `Device:canHWDither()` and `Device:hasEinkScreen()`, because the row's gate and
  this plugin's default there have to be one predicate. It starts at **on**, which stock
  does not, and for the reason the software row starts at the device's answer: these pages
  are dithered for every screen that cannot dither itself, so the screens that can are
  asked to. The row is then the reader's way out, and it is worth knowing what it does
  besides dithering: on a colour Kobo the same flag promotes the refresh to a colour
  waveform (`hasKaleidoWfm` is set for those alone). A device
  that can do both gets the hardware row and not the software one, which is stock's own
  arrangement of the pair. Both are remembered per series, which stock's are not.
- **Derainbow** is this plugin's own row, on its own `MeguruDerainbowUpdate` event, and it
  is the only row in the whole dialog that can be **absent**: the filter's libraries ship
  inside the plugin (`libs/`), and the row is offered only where `Derainbow.available()` can
  actually load them *and* `Image.colorEnabled()` says the pages are decoded in colour. It
  cannot borrow `derainbowify.koplugin`'s own switch — that one is inserted into
  `KoptOptions`, which a Meguru book never reads, and its handler reaches for a `rolling`
  view this reader does not have. See [derainbow](derainbow.md).

**The crop is one row of the *Page* tab, and it is `none` or
`auto`; `auto` is the whole of the feature: the margin box, the printed page number and the
blank-page rule (`document.lua`'s `getPageBBox`). "Page Number Crop" and "No crop on
blank pages" used to be rows of their own — the stock ones `pagenumbercrop.koplugin`
injects when it is installed, this plugin's own copies when it is not — and folding them
in is deliberate: what a reader wants from this tab is "crop the page or not", and the
three rules are what cropping a page means here. The cost is that neither can be had
alone, and that a book carrying `kopt_page_number_crop_auto` or `kopt_no_crop_blank_pages`
from an earlier version keeps the key and gets the rule back — nothing reads either again.

**The *Panel view* row — the last of the *Reading* tab — is the first row in this dialog
that is not one value in one key.** Its three views are the book's `kopt_panel_view` — the switch inside the
panel viewer writes the same one, so the two controls cannot disagree — and its fourth answer,
`off`, is KOReader's own per-book `panel_zoom_enabled`, which is a different question with a
different owner. `current_func` reads the two as one value and `onMeguruPanelViewUpdate` writes
them as one, including putting the book's view back into the view key when `off` is chosen,
because the dialog has already written the chosen value there by the time the row's event fires.
It is seeded from the `panel_view` preference like every other row here, and its long-press sets
that preference as on every other row — with one value it refuses: `off` is not a view, so no
*preference* could hold it, and `redirectDefaults` answers for that case with a notification
instead of writing a word nothing reads. **The series store is a different slot and does hold
it**: the fourth answer travels like the three views, so turning the panel view off in one
chapter turns it off in the next, and the only place "set as default" declines an answer is
the preference, which can only hold a view.

**Panels+ is in the row while Panels+ answers the gesture the row sets.** With both on the
hold, the row puts `panels+` first, then `off` and the same three views; with both on the
two-finger tap it does the same, and the tap is the one the owner decides. When Panels+
answers the other gesture the choice is not offered at all — the row is `off` and the
three views — because a control that cannot be chosen is kept out rather than greyed; see
[panel-zoom](panel-zoom.md). `panels+` leaves the gesture to Panels+ and is the owner a
book starts with; any view takes the gesture back for this plugin; `off` is the same
per-book `panel_zoom_enabled`. The owner is a third key beside the view and the switch —
`kopt_panel_owner` per book, `panel_owner` in the series store and `meguru/settings.lua`
as the default — and `current_func` reads all three. Long-press on `panels+` or a view sets
that answer as the default; on `off` it still declines. Panels+ forces the live field on
while reading settings, so the file's `off` and the owner are applied in `onReaderReady`,
and again when *Open panels with* changes the trigger.

**One row is also offered to KOReader's gesture editor**, where a reader binds a tap, a swipe or a key to it instead: *Meguru: toggle pair offset (two-page view)*, registered as `meguru_pair_offset` and listed under **Fixed layout documents**, beside *Toggle page flipping* and *Toggle panel zoom* — prefixed because that list is shared with stock's own actions, so nothing in it would otherwise say whose it is. **It exists only while one of our books is open**, because that list is per process and not per book: `ui/reader.lua` registers it in `Reader.install` and removes it from `onCloseDocument` and `onClose`, so a Meguru book offers it and no other surface does. Left registered everywhere, it was offered to the file browser and to every fixed-layout document as well — the section is a list rather than a gate, and a gesture bound in the file browser is a gesture a reader watches do nothing. A binding already made is unaffected: it lives in the profile, and the action it names is back the next time a book of ours is open. The action fires `MeguruPairOffsetToggle`, and the handler for it is installed per reader like every other handler in `ui/reader.lua`.

Its behaviour is the row's, exactly: off when the run the reader is in is already offset, anchored *here* when it is not. The two write through one function (`setSpreadOffset`) and announce through one (`spreadOffsetNotice`), so a gesture and a menu row cannot come to describe the same setting differently. Anything else here could be offered the same way — `Dispatcher:registerAction` is one table per action and the handler is one method — but a gesture is worth binding for the row a reader reaches for *while looking at the page*, and that is this one.

The one thing that must not be missed: KOReader's stock "set as default" writes a
**global** `G_reader_settings["kopt_<name>"]`, which would leak a choice made while
reading a stream into every PDF opened afterwards. `ui/reader.lua` redirects it onto
the plugin preference and swallows rows the plugin has no preference for — that
redirection is the reason that file exists. **It teaches the series as well**: the same
confirmation writes the value into the store for the series being read, because a series
answer already standing for that row would otherwise mask the default the reader just
set, in every book of that series.

Invariants when touching these rows:

- **A row's value is resolved in three layers, and the series comes first.** The store
  is `meguru/seriesstate`: **one hidden `.meguru-series.lua` file in the series' own
  folder**, beside the markers or the `.cbz` files, holding `{ [identity] = { rows } }`.
  The identity inside it is `server_name|series_remote_id` for a marker — the same shape
  the store had when it lived in `G_reader_settings`, kept because one folder can hold
  two series whose names sanitize the same way, and because a marker falls back to an
  ancestor folder when its own cannot be made — and the fixed name `series` for a local
  book, whose folder *is* its series and whose file must survive the folder being copied
  to another path. `Defaults.apply`
  asks the file, then the book's own sidecar, then the plugin preference,
  writing whatever won back into the sidecar. **What puts a row there is a change**: at
  open the plugin remembers what the fourteen rows say (`Defaults.beginSeries`), and at
  close it publishes the ones that differ (`Defaults.publishSeries`), so opening and
  closing a book nobody adjusted publishes nothing, and a row the reader moved in
  chapter 1 answers in chapters 2 and 3 and in every volume reopened since. The rows are
  read live (`configurable`, `zooming.zoom_mode`, `view.inverse_reading_order`,
  `highlight.panel_zoom_enabled`), never from the sidecar: that is what catches the panel
  viewer's own switch and the pair-offset gesture, and what keeps `ReaderConfig`'s save
  order out of the answer. **`SaveSettings` is not the seam it looks like**:
  `ReaderKoptListener` consumes that event (`readerkoptlistener.lua:60`) before any
  plugin is reached, so the publish hangs off the four hooks the plugin already has for
  progress — `onCloseDocument`, `onClose`, `onFlushSettings`, `onSuspend`. **The reader
  can take one unit out of the sharing**: *Remember settings for this series* — *for
  this folder* on a local `.cbz`, whose series is the folder — writes `share = false`
  into that entry, which both stops
  the seeding and refuses every later publish for every book of it, and writes nothing
  else — the rows already learned stay, so the switch is reversible and costs the file
  one key. It is the escape from a folder of unrelated comics, which this plugin counts
  as one series; it is offered only where a book has a series at all.
- **Three rows are not one value in one key even here.** `spread_offset` stores the
  *answer*, never the anchor page — a page number means nothing in another book, so `on`
  is anchored at each book's opening page. `rotation_mode` is read only when the screen
  is not rotated by this plugin's own wide-page turn: KOReader etches the live screen
  rotation into that row at every save (`readerview.lua:1222`), and a turn the plugin
  asked for is not the reader's answer. And `panel_view` brings KOReader's per-file
  `panel_zoom_enabled` with it, which is why its `off` is stored rather than resolved,
  plus `panel_owner` while Panels+ is the rival.

- **A row's `values` stay in the row's own domain.** `trim_page` is `{3,1}`
  (none/auto), `rotate_wide_pages` is `0/1/2`, the toggles are `0/1`, `fit` is a
  string. `seedRowValue` copies the stored value through verbatim for exactly this
  reason: `0` is a valid choice *and* is truthy in Lua, so any normalising step
  (`value and 1 or 0`) silently turns "off" into "on" and "crop: none" into "crop:
  auto". **The mirror of that trap is `false`**, which is a real answer on the reading
  direction row: `answers.manga_order or fallback` drops "left to right" and answers
  with the preference, and it did, in the first cut of the series seed. It came back in
  the share switch, where `entry.share = shared and nil or false` wrote `false` for
  *both* answers (`true and nil` is `nil`, so `or false` always wins), and a probe caught
  it: **a value that can be `false` is only ever read by comparison (`~= nil`) and only
  ever written by a branch**, never through `and`/`or`.
- **`sorting_hint` must name an existing menu item, in that surface's own order
  table.** `menusorter` does `findById(...)` and then indexes the result without
  checking, so a hint naming nothing throws out of the entire menu build and takes
  every other plugin's row with it. `ui/menu.lua` picks it in one place
  (`showUnderTools`, which falls back to no hint rather than a crash), and the hint is
  `"tools"`, which resolves unconditionally in both order tables.
- **A hint alone does not place a row at all.** It is appended to the end of that
  page's row list. Naming the id in that page's order list is what decides otherwise,
  and `showUnderTools` does it for both surfaces, putting `meguru` **directly above
  `read_timer`** — entry 1 of the stock list on both surfaces, so that is the head of
  the page (and index 1, where `read_timer` would have been, on a build without it).
  Position is named by neighbour rather than by index on purpose — everything above
  this row is whatever the user has enabled, so an index would land somewhere different
  on the next device. `profiles` was the neighbour before and sits far enough down the
  list to have stopped being a useful landmark. A hinted row lands at the *end* of the
  named page's list — for `tools`, below `more_tools`, i.e. below Developer options —
  which is the position core's own `ui/plugin/insert_menu.lua` targets and this one
  avoids. `showUnderTools` names **both** order tables
  (`ui/elements/filemanager_menu_order` and `reader_menu_order`), because they are the
  objects the menu builders `require`, so one mutation is seen by every later build.
  Two facts make the edits safe: an id in an order list with no matching item is skipped
  by the sorter (what happens on the reader surface while a PDF is open), and a
  duplicate insert is inert, because the first occurrence consumes the item out of
  `item_table`.
- **`separator` and `checked_func` are `TouchMenu`-only; `mandatory` is
  plain-`Menu`-only.** Both menus Meguru registers are `TouchMenu`s on a touch device,
  so both fields are usable in these rows. `text_func` renders on either, which is why
  the destination rows carry their state in the text rather than in a `mandatory` value
  slot.
- **A `for _` loop would shadow gettext's `_` in `ui/menu.lua`.** Its progress rows
  loop is indexed (`for i = 1, #Progress.KINDS`) for exactly this reason;
  `tools/check.py` pass 9 is the same trap seen from the loop's side.
- **A `Settings` submenu on both surfaces, and both open it with an `OPDS` row** — the
  reader's holds the rows that are about a book being read (auto-open next in series,
  remember settings for this series — for this folder on a local `.cbz` —, full refresh
  on every page turn, open panels with, hide status bar, `OPDS`, `Read metadata from
  ComicInfo.xml`, default reader for `.cbz`, check for updates), the FileManager's the
  ones that are not. `OPDS`
  is where the rows whose subject is a server live: the position report (reader only —
  a consent the FileManager has no book to give), the save folder, subfolder per server
  and `Covers for folders`. **No per-book panel row is among
  them**, and that is a decision rather than an omission: the panel choices are per book,
  and a preference row here would be a plugin-wide answer to a per-book question. Two live
  in the viewer's own button row, where the reader can see what they do while looking at
  the page they do it to, and the view is the bottom dialog's *Panel view* row — see
  `docs/panel-zoom.md`. A row here would also be undone by another panel plugin, whose
  long-press takes over the panels while the row still describes Meguru's own.
  **The one panel row that is global is *Open panels with***, and it is not that
  question: it chooses this plugin's trigger, which belongs to the plugin and not to the
  book, so one answer for every book is the right shape. It describes only this plugin's
  own gesture, which is what keeps it truthful while a rival owns the other one; see
  [panel-zoom](panel-zoom.md). The FileManager's depth is a deliberate cost, paid so the
  two menus read the same. No
  `sorting_hint` exists below the top-level `meguru` item — the sorter only ever orders
  a page's own rows.
- **`Full refresh on every page turn` is a switch of the plugin's own, not a second door
  onto KOReader's.** It never writes `full_refresh_count`, so KOReader's *Full refresh
  rate* keeps governing every other book and the menus, and the row covers Meguru books
  alone. The ask is made at the turn rather than stored: the plugin requests a `"full"` of
  the whole screen, and the view has just asked for the same repaint as `"partial"`, so
  `_refresh`'s collision pass merges the two regions and `update_mode` keeps the stronger
  mode (`uimanager.lua:1138`) — **one flashing repaint, not two**, and nothing is painted
  twice. An explicit full also zeroes the promotion counter (`uimanager.lua:1214`), so with
  the row on the stock rate has no partial refreshes left to count inside a Meguru book.
  Read per turn, it applies to the book already open and stores nothing. **Two
  consequences are left as they fall.** In continuous mode `_refresh` forces every mode to
  `"fast"` while `UIManager.currently_scrolling` is set (`uimanager.lua:1208`), which is
  the hole stock's own rate falls into as well. And a redraw that is not a turn flashes
  too: a zoom mode change and the reflow toggle both ask for `RedrawCurrentPage`, i.e. a
  `PageUpdate` carrying the page already on screen (`readerpaging.lua:1212`,
  `readerzooming.lua:732`) — the page is being repainted either way, so a flash on it is
  what the row promises.
- **`Covers for folders` is the one thing below `OPDS`, and it is an exception rather
  than a precedent.** Its rows are switches for one feature, and as flat rows they
  would take the `OPDS` list from four entries to seven, four of them naming servers
  instead of the file they write. The level is bought back by the row above them saying
  what the group *is* — which is the whole job `Settings` does one level up, and of
  `OPDS` one level down. The rule is that a level has to be bought, not that there is
  only ever one. **`OPDS` is the second level under `Settings`, and it was bought by a
  regroup rather than by the conversion this bullet used to predict**: four rows name a
  server, or a file that answers to one — the position report, *Main folder for .meguru
  streams*, *Subfolder per server* and `Covers for folders` — and the row above them says
  what none of them can say alone, that their subject is the server and not the book on
  screen. The prediction was that **a second driver with a write path** would convert the
  position row into a submenu; no second driver arrived, and what moved the row was the
  regroup. One server accepting a write is what keeps that row a single switch; it was
  never what kept it out of the servers' list. The cost is one tap on rows that name the
  server anyway, and it is paid so that `Settings` holds the rows about the book in hand.
- **`Covers for folders` is one switch per server, all on by default**, and the
  file it governs is `meguru/seriescover`'s `.cover.jpg` in the series folder. It is
  written for whatever *outside* KOReader reads it: nothing here reads it back, and the
  plugin never removes it, so turning a server off stops new files and leaves the ones
  already written. KOReader will not display it either — `coverbrowser` draws a directory
  as a name and a count, and never looks for a file beside a document.
- **The separator is *under* the row that carries it** (`touchmenu.lua:714`), and is
  dropped when that row is last on a page (`touchmenu.lua:713`) — so a separator is a
  hint about the list, never a guarantee about the screen. Three lines split the
  reader's `Settings` into its four groups, and each sits on the row that *ends* a
  group: `Hide status bar` (reading behaviour above, the servers' group below), the
  `OPDS` row (the servers above, the book's own rows below) and the default-reader row
  (preferences above, *Check for updates*, the one action, below). The FileManager holds
  the `OPDS` and default-reader lines. A fourth line lives *inside* `OPDS`, on
  *Subfolder per server*, where it has always sat: the location rows above, `Covers for
  folders` below. The reader's *Meguru* list carries one more of its own, under
  *Open previous in series*: the series rows are about the book you are in, and
  `Settings` — and everything under it — is not.
- **`Hide status bar` looks like it closes the menu, and the close is KOReader's.** Hiding
  the footer fires `ReaderFooterVisibilityChange`, `ReaderView` answers it with a
  `SetDimensions`, and `ReaderMenu:onSetDimensions` closes and reopens the whole reader
  menu, because that widget cannot re-lay out in place (`readermenu.lua:448`). Every other
  row here carries a `checked_func`, which is what `TouchMenu:onMenuSelect` keeps open, so
  this is the one row that loses its place. Deliberately left alone: suppressing it means
  monkey-patching a core reader module for a menu nicety, and KOReader's own *Overlap
  status bar* (`reclaim_height`) removes the cause instead.
- **The FileManager's `Meguru` submenu carries nothing but that `Settings` row.** Both
  surfaces use the key `meguru`, which is safe because the two `menu_items` tables are
  per-surface and never shared, and `Meguru:addToMainMenu` dispatches on whether a
  document is open — so only one is ever written. A saved menu order in `settings/`
  then means the same thing on both.
- **`meguru/association.lua` owns Meguru being the reader for `.cbz`, and it is a
  *claim* rather than a preference.** Meguru registers `cbz` at **weight 1**
  (`main.lua`), the lowest, so registration alone leaves MuPDF the default and this
  engine reachable only through "Open with…". The claim is KOReader's own **file-type
  association** — the same `G_reader_settings["provider"]["cbz"] = "meguru"` the stock
  dialog's "Always open with…" checkbox writes, read by `DocumentRegistry:getProvider`
  *before* it falls back to the highest-weighted provider
  (`documentregistry.lua:91-101`), which is the whole of why a weight-1 provider can
  win. Releasing is the same call with no provider, i.e. what "Reset default for …
  files" does.
  **It is claimed once, on first run** (`Association.claimOnce`, called from
  `registerProvider`), and given back from the menu row. The record of that is
  `Settings.cbz_default_claimed`, and the record is load-bearing: releasing leaves
  `provider.cbz` **absent**, which is byte for byte what a device that never chose a
  reader looks like — so "no association" cannot be read as "not yet claimed", and a
  rule of that shape would re-claim the extension on the next start after the reader
  turned the row off. The one case the record cannot tell apart is a device upgrading
  from the build that had the row and no record, where the claim is made once more; a
  one-tap surprise beats a row that turns itself back on forever.
  Two traps in the API itself: it takes a **file**, not an extension (it reads the
  suffix off the name, so the module passes a name with no file behind it), and
  `setProvider(file, nil, true)` means *reset* — so a provider the registry does not
  know yet would silently do the opposite of what was asked, which is why the claim
  looks it up first and refuses loudly. A per-file choice made in "Open with…" still
  wins: `getAssociatedProviderKey` reads the sidecar before the file type.
  `Association.holds` asks the registry rather than `G_reader_settings` because
  `getAssociatedProviderKey` also requires the key to name a provider still
  registered, so a claim left by a since-uninstalled Meguru reads as nil.
  `setProvider` mutates the table it read without saving it, so `Association.save`
  flushes after a claim or a release. `Association.provider` is exported so
  `ui/open.lua` reaches the provider under the one spelling of the key.

## Plugin lifecycle facts worth not rediscovering

- `ReaderUI:showReaderCoroutine` builds a **new** `ReaderUI`, so the plugin loop
  re-runs and instances are fresh for every document. `Reader.install` therefore runs
  once per book automatically.
- Plugin **modules** load once per process (`PluginLoader.enabled_plugins` is cached
  and never reset), so module-level flags persist for the whole session. That is what
  makes `Reader.installStatusBarHook`'s once-per-process guard correct, and what makes
  the `DocumentRegistry:addProvider` guard necessary — `addProvider` only ever appends,
  so a second call would list the provider twice.
- **The plugin's `ReadSettings` runs *after* the reader has derived the page's box, so
  `Defaults.apply` ends by firing `ReZoom`.** `ReaderView`/`ReaderZooming` derive the box
  for the page a book opens on inside their own `ReadSettings` handler — that is where
  `use_bbox` is set and the margin crop applied — and the core modules are dispatched
  before the plugins. `trim_page` is still at its stock value at that moment — the row's
  own default, or the *global* `kopt_trim_page` — because this plugin writes a reader's
  choice into the **book** and never into the global `kopt_*` that would otherwise have
  filled the configurable. So the page a book opened on came back **uncropped** (every
  crop rule rides that one row now), until something derived the box again: the crop
  appeared on the next page turned to, and on the first page only once a turn back had
  re-derived its box. `ReZoom` is the reader's own "the box may have changed" verb (the
  one the crop rows fire), and it lands before the first paint, so nothing is drawn
  twice. **Anything else seeded here that the geometry depends on needs the same
  treatment.** A book opened a *second* time does not show the fault, and that is the same
  mechanism rather than an exception: its own stored `kopt_trim_page` is loaded into the
  configurable before the derivation, so only a book's **first** open has the row's
  default standing where the reader's choice should be. **The fit is also re-asserted
  at `ReaderReady`** (`Defaults.applyFit`, in a post-ReaderReady callback): a plugin may
  set its own zoom mode after `ReadSettings`, so the seeded value is kept and re-applied;
  a fit already in force makes the second pass a no-op.
- **`pagenumbercrop.koplugin` patches a Meguru document in its own init, and this plugin
  takes the crop seam back on `ReaderReady`.** That plugin's init gates on
  `document.koptinterface` — the sentinel this engine exposes for `ReaderConfig` — and then
  assigns `document.getPageBBox` **onto the instance**, seeds its own `_pagenum_cache`
  tables, and wraps `paging.onPageUpdate` and `view.onSetScrollMode`.
  `Reader.install` runs on `ReaderReady`, later than every plugin's init, and calls
  `takeBackPageBBox`: clearing the instance field is the whole restore, because ours is the
  class method. Its memo tables are reset to **empty tables** rather than removed, because
  its own `_pagenum_strip`, `_page_mostly_blank` and Dispatcher action still index them —
  a nil there would be an index error raised inside a gesture, and the empty tables also
  keep that plugin's page-turn wrapper working, warming the next page with *its* analysis
  into *its* tables where nobody reads it (the price of not unwrapping a closure). Two
  consequences worth keeping: its **wide-page rotation stays**, since those two wrappers
  cannot be unwrapped — `ui/reader.lua` installs this plugin's own rotation only for a
  document that plugin has not patched, reading its markers at install time; and its
  **`rotate_wide_pages` row stays**, because that one drives that rotation and is a
  `KoptOptions` entry the curated dialog reads from there in preference to its own. Its
  two crop toggles are not read by anything here any more — they are rules of this
  engine, folded into *Crop* (`document.lua`'s getPageBBox). The take-back fires
  `ReZoom` when it took something back — the box for the page a book opens on is derived
  during `ReadSettings`, with the plugin's wrapper already in place.
- `C_` is **not** a global. Every core file declares `local C_ = _.pgettext`; a plugin
  file that omits it gets a nil call only when a row is built.
- **`hideStatusBar` reclaims the footer's height itself.** `ReaderFooter:applyFooterMode`
  re-lays-out the view to give the bar's strip back only when `footer_visible` actually
  *changes*; an external hid-status-bar patch that ran first has already flipped the flag, so
  the reclaim is skipped and the strip stays reserved until the next page turn. `ui/reader`'s
  `hideStatusBar` calls `updateFooterContainer`/`resetLayout(true)` in that case, which is
  what makes a Meguru book's first page paint full-screen. `showStatusBar` restores the mode
  from the untouched global `reader_footer_mode` and falls back to page progress when that is
  off, because an explicit show must always show. The footer is reached through
  `getStatusBarFooter`, which probes `ReaderView` first and the `ReaderUI` module second so
  either KOReader layout works.

- **A plugin's `on*` methods are not functions.** `pluginloader` replaces every handler whose
  name starts with `on` with a `HandlerSandbox` **callable table** — it exists to get useful
  stack traces out of plugin handlers — and it does that for every plugin load, not only under
  `-d`. So `type(plugin.onSomething) == "function"` is always false, and a feature gated that
  way is silently dead: `Catalog.showIn` refused to open the browser for as long as its guard
  asked for a function, while `mizu`'s navbar gets it right by asking `if opds and
  opds.onShowOPDSCatalog`. Test truthiness and call it with a colon — the sandbox forwards
  `self` — and note the trap does **not** reach a widget's own methods, nor a plugin method
  that merely begins with `op` (`openDownloadedFile`).

Four more, about the browser rather than the lifecycle.

**`OPDSParser:parse` returns the document wrapped under its own root element.**
`createFlatXTable` starts from `{}` and assigns the root's children under the root's
*name*, so an Atom feed comes back as `{ feed = { entry = {...}, author = {...} } }`
with nothing at the top level. Reading `.entry` or `.author` off the raw parse result
therefore finds nothing — and silently, because "a feed with no entries" and "a feed
that was never unwrapped" are the same nil. `Net.feedFrom` is the one unwrap, used by
both `Net.parseFeed` and `ui/open.lua`; the built-in browser compensates with
`local feed = catalog.feed or catalog`.

**A newer parser keeps every `<author>` as an array.** Since KOReader's 2026-10-26
OPDS change (#16303), `createFlatXTable` accumulates `author` like `entry` and `link`,
so the single feed-level `<author>` arrives as `{ { name = ..., uri = ... } }`. Reading
`.name` off the author table then finds nothing and every server looks unknown — no
kind, so no top-of-feed row, and a book opened from a feed stays flat. `Base.kindFromAuthor`
walks one pair and an array of them alike. Maki signs no author at all, so
`Base.kindFromFeed` also asks each driver's `idSignatures` against the feed-level `<id>`
(a `urn:maki:` URN); an id is a string, not an array.

**`OPDSBrowser:parseFeed` parses more than browsable feeds.**
`genItemTableFromCatalog` parses the catalog's OpenSearch descriptor through that same
method, on the same navigation, immediately *after* the real feed. So a feed-retention
rule of "record it if it has entries, clear it otherwise" recorded the series feed and
cleared it again in the same breath. `ui/open.lua`'s `noteFeed` ignores a parse that
is not a feed of entries.

**The row at the top of a series feed is added by wrapping `genItemTableFromURL`, not
`switchItemTable`.** Both were tried; only the first is right. `switchItemTable` is
switched from four places — a navigation, a pagination append, a catalog edit on the
root list, and a search — and only one of them is a series feed, so the row appeared on
the others (a search result list, most visibly). `genItemTableFromURL` is *handed the
URL*, and the URL is what tells the four apart. The decision is made where the evidence
is rather than reconstructed from how the switch was called.

**A pagination append is the one caller the URL does not rule out**, and it is
identified by the same evidence. `OPDSBrowser:appendCatalog` re-calls
`genItemTableFromURL` for every tap on the next-page chevron, on the same series and
with the feed's own `rel=next` href, then folds the result into the table already on
screen (`table.insert`). The row is therefore skipped when `item_url` equals the
`next` that the retained `browser.item_table.hrefs` advertises. Skipping it also keeps
`appendCatalog`'s `#menu_table > 0` success test from being satisfied by our row
alone, which would make `onNextPage` keep asking for more.

The row is offered only when **every** entry of the feed discovers to the same series.
A feed listing *series* has entries with no stream at all, so they fail `discover` and
the row is not offered — which is why it appears on a list of a series' volumes and
nowhere else. It opens the **first unread** volume, ordered by the number
`Naming.deriveSeries` pulls from each title rather than by feed order, because Suwayomi
browses newest-first and feed order there is the reverse of reading order.

That fresh path also carries the "never silently sync the wrong series" guard: an entry
opened from `on-deck` or `recently-added` comes from a feed listing other series too,
so entries are kept only when `driver.discover` places them in the series being opened,
and the parser sees nothing else. **Filter, never reject the whole feed** — that was
the first version and it was wrong. A Kavita series feed also carries entries with no
stream link (a special, a cover-only row) that `discover` cannot place, so one of them
was enough to send every open back to a stale answer, producing exactly the symptom the
fresh read exists to remove.

**The browser has to be closed before the handoff, or it comes back over the reader's
exit.** Browsing a catalog happens in an `OPDSBrowser` widget stacked *above* the file
manager, and opening a book closes only the file manager — `FileManager:onShowingReader`
calls its own `onClose`. The browser is not on that path, so a book opened from it without
closing it first reveals the catalog again the moment the reader closes. Stock's "Read now"
never shows this because `OPDS:openDownloadedFile` closes the browser first.
`openPrepared` therefore closes it before handing the file over, through the plugin's own
`close_callback` — the same close a tap outside the browser performs, so it also drops an
open download list. Both rows land there: the one above a series feed through
`openCatalogItem`, the one in the download dialog through `openAsBook`, which additionally
prefers the built-in `openDownloadedFile` on builds that have it.

**"Show in OPDS" is the same window entered from the other end.** Two surfaces ask for it:
the Info popup, to which `Reader.infoFields` hands a callback (`ui/info` still requires no
module of ours — it is given a function and closes its own dialog), and a row in the
file-manager long-press dialog, added through `FileManager:addFileDialogButtons` to all
four widgets that draw one. The reader draws those same classes for its own History and
Collections, so the host is resolved **from the dialog's owner at tap time** and never
captured at registration; only a dialog `UIManager:isWidgetShown` agrees is open counts,
because `file_dialog` outlives the dialog it was set on.

`Catalog.showIn` then resolves the marker, finds the server by `server_name` in
`settings/opds.lua`, and builds the feed with the same `driver.catalogURL` call the resume
walk uses — `lang` travels, since Suwayomi picks the translation by it. A marker that names
no series (a flat one, or a server with no driver) opens that server's own root instead, and
a server missing from the settings gets a message and no browser at all. The jump is
`OPDS:onShowOPDSCatalog()` followed by four fields set on the browser it just made:
`root_catalog_title`, `root_catalog_username` and `root_catalog_password` (every fetch is
authenticated with those) and `catalog_title` — a fetched OPDS 1 feed sets no title, and the
"+" button concatenates it — and then `updateCatalog(url)`. **Nothing is painted in
between**: `UIManager:show` only queues a repaint and the fetch is synchronous, so the
catalog list the browser was built on never reaches the screen. The back arrow pops the
one-entry `paths` stack and lands on the **full server list**, not on this server.

Seeding `root_catalog_title` is load-bearing beyond the title bar: it is the key the
`parseFeed` wrap files `last_feed` under, so the view this opens is the same one the browser
reaches by hand — the row above the feed works inside it, and so does `ctx.url` for Komga.
The browser opened from the *reader* is the one case stock never has; what that costs is in
`known-issues.md`.

**The catalog list Meguru reads is the browser's own, not the file.** `settings/opds.lua`
is written only when KOReader exits, so a catalog added and browsed in one session is not
there yet. `OPDSBrowser:init` hands the browser's live list to `Sources.rememberServers`,
and `Sources.find` consults it before the file; without that, a book opened from a
just-added catalog names no server, and its marker stays flat — no series folder.

### Another plugin may replace the wraps, so they are installed twice

The mechanics are about load order, and none of it is specific to zen-os.
`pluginloader.lua:289` sorts the enabled plugins **by path** before instantiating them,
so `meguru.koplugin` loads before `zenos.koplugin`. Meguru wraps first; zen-os then
replaces `OPDSBrowser.showDownloads` and `OPDSBrowser.parseFeed` **wholesale, without
calling the original** (its `opds.lua:1529` and `:1198`), once per process behind its own
`_zen_opds_patched` flag. Methods a later plugin replaces are methods our wrap is
silently gone from — and nothing reports it, because the browser still works.

**Losing `parseFeed` costs three features, not one**, and that is the part worth reading
before touching this. It is the only writer of `ui/open.lua`'s `last_feed`, and
`last_feed` is what the row above a series feed is built from (`seriesRow` → `feedSeries`
reads `last_feed[name]`) *and* what `openAsBook` reads for `ctx.url` — the feed the
reader is browsing, which for **Komga** is the only place a series id exists at all.

| what is lost | why |
|---|---|
| the button in the download dialog | the wrap on `showDownloads` is gone |
| the row above a series feed | `noteFeed` never runs, so `last_feed` is empty |
| Komga series attribution | `ctx.url` is nil, so `discover` refuses the entry |

The other two wraps — `genItemTableFromURL` and `onMenuSelect` — survive, because zen-os
does not override them; but with `last_feed` empty there is no row for them to place or
intercept. `ReaderUI:showReader` is on a different class and no OPDS patch touches it, so
a marker opened from the file manager or History was never affected.

**`init` is the seam, and it is order-proof in both directions.** Constructing a browser
is the last moment at which the class is settled: every plugin has loaded, every patch has
been applied, and nothing re-patches afterwards. A class-level re-install also reaches the
class the browser actually inherits from, where one done on the instance would not be the
same fix at all. It chains to the original, so it survives being wrapped by someone else:
`OPDSBrowser.init` is `Menu:init` through `__index` in stock, and a foreign patch captures
our wrap off the class and calls it — which is exactly why ours runs at all in that case.
An event was rejected instead of `init` because the OPDS plugin is not on the `UIManager`
stack and so never receives a broadcast.

One sentinel guards it, and **it is per method rather than for the set** — which is a
distinction that shipped as a bug. Four module-locals hold the wrapper we installed for
each method, and `installBrowserWraps` re-wraps only those that are no longer carrying it.
Asked this of the whole set at once — "is *any* of ours missing" — the second pass
re-wrapped the methods the other plugin had *never taken*, so `genItemTableFromURL`
carried two layers of our wrapper and **the row above a series feed appeared twice**. The
same plugin takes some methods and leaves others, so the question has to be asked per
method. That also makes a repeat a no-op (without it the second pass would call `noteFeed`
twice) and makes the whole thing **self-healing**, since any later replacement is repaired
at the next construction. The first repair logs once, at `info`:
`OPDSBrowser re-patched since load; OPDS hooks re-installed`. It deliberately **does not
name the plugin that did it**: detecting one by its private fields would tie this repair
to a foreign implementation we do not control, and the useful fact is that our hooks were
replaced, not by whom.

**The dialog comes in two shapes, and each has its own seam.** Stock KOReader
builds a `TextViewer` and asks `OPDSBrowser:getDownloadButtons` for its rows before
the window exists; `Open.injectDownloadButtons` puts the row into that table and
closes the window through the same `close_parent_dialog` the builder is given.
zen-os keeps a `ButtonDialog` on `self.download_dialog` (`opds.lua:1738`) with a
`.buttons` array and `ButtonDialog:reinit()`, which is still
`Open.injectBookRow`'s shape. **The row goes in at index 1**, above everything the
dialog offers, with a separator under it.

That position is the point, not a preference: the row used to be inserted just
above the dialog's *last* row, which on a build that leads with a download button
and a description made the action this plugin exists for the last thing a reader
reached — it read as an afterthought to the download rather than the reason the
dialog is open. It is also the position that costs nothing to hold: reaching it
by moving the last row meant the row's place depended on the dialog ending with
the row the code expected, and nothing about the rows already present is assumed
any more. The row above a feed renders too, because
zen-os's item widgets read `entry.title or entry.text` (`opds.lua:456`) and our row
carries `text`. Its own "Page stream" buttons, which stream PSE into KOReader's *native*
reader through `opdspse`, are a different feature and are left alone.

**One thing the row does have to carry, and it took a device to find.** A browser that
draws covers keys on `entry.cover_url` alone (`opds.lua:848`, `:916`) — and fills that
field itself in `genItemTableFromCatalog` (`opds.lua:1204`), which runs *inside* the call
the row is appended after. A row added there is one that pass has already gone by, so it
is the only row in a list of covers with none. `Open.seriesRow` therefore sets
`cover_bb` — a bitmap of the plugin's **own** mark, from `meguru/rowcover`, and
deliberately **not** the series' artwork and **not** `cover_url`:

- **Not the series' artwork**, because this row is not a book. Artwork published for the
  series, drawn beside a column of real volumes, reads as one more volume rather than as
  the thing that opens the series.
- **Not `cover_url`**, which is the field a browser *fetches*: that would put an HTTP
  request on this row, on a page already making one request per book for its cover. A
  `cover_bb` is already decoded, so the row costs the network nothing.

Neither `thumbnail` nor `image` would do either: those are what zen-os *converts* into
`cover_url` in that same pass, so setting them is asking a pass that has already run to
run again. And the insertion point must not be moved earlier to reach it — `genItemTableFromURL`
is the seam `switchItemTable` was replaced by precisely because the URL tells a series feed
apart from a search result and a pagination append, and moving it back re-opens that, for a
cover.

**The artwork itself is optional, and its shape is a choice rather than a requirement.**
`assets/meguru-this-series.png` is portrait, authored at 2:3 — what zen-os fits a cover
into by default — and any size decodes; a larger one costs only bytes on disk. Without the
file `meguru/rowcover` answers nil and the browser draws its ordinary placeholder.

**The reader's bottom menu is the same story in a second place, and it is
`rakuyomi.koplugin` that tells it.** Its `MangaReader:addRakuOptionsToReader`
ends by assigning `ui.config.onShowConfigMenu` on the **instance**, wholesale and
without calling the original — its own comment reads `--patch
frontend/apps/reader/modules/readerconfig.lua` — and it does it from a
`registerPostInitCallback`, i.e. after every plugin has loaded. Plugins load by
sorted path, so `meguru.koplugin` is always *before* `rakuyomi.koplugin`: the wrap
`curateConfigMenu` installs at our init is gone before the reader is up. The own
menu's bottom-gesture zones and `showMeguruConfigMenu` do not go through that field
at all, so they are unaffected by the replacement; the repair keeps routes that call
`ui.config:onShowConfigMenu` — the keyboard shortcut, zen-os's *KOReader reader menu*
action — opening the own menu too.

Three things make the repair what it is, and each differs from the OPDSBrowser one:

- **The guard is the wrapper, not a flag.** `config._meguru_curated` held `true`,
  which stays true after a foreign assignment — so it could not tell "still ours"
  from "replaced". It holds the function we installed now, and a replacement is
  simply a different value in that field.
- **Per instance, never per class.** The replacement is an instance field, which
  shadows the class, so a class-level wrap would be invisible.
- **The seam is `registerPostReaderReadyCallback`.** `ReaderUI:init` fires
  `ReaderReady` and only *then* runs that list (`readerui.lua:517-522`), while a
  post-init callback has already run by the time init returns — so this is later
  than the thing it repairs, provably rather than by appearance. This is the
  `genItemTableFromURL`-not-`switchItemTable` lesson again: the decision is made
  where the evidence is.

**The wrapper does not chain `orig`.** It opens `showMeguruConfigMenu` directly, so a
foreign wrapper around `ReaderConfig` — Rakuyomi's chapter bar among its buttons
included — cannot add its rows to Meguru's menu or replace it. The first repair logs
once per process — `the config menu was replaced since load; curation re-installed` —
and, as with the OPDS repair, it deliberately does not name the plugin that did it.


**The shipped SVGs are outline icons, and their paint attributes sit on each `path`.**
`fill="none"` with a `stroke` is what most of KOReader's own icons use — 61 of the 102
in `resources/icons/mdlight` are drawn with strokes alone — so an outline is a shape
the rasteriser is known to draw. Where the paint is declared is not interchangeable: a
Lucide export puts `stroke` on the root `<svg>`, which is valid SVG and inherits in a
compliant renderer, but inheritance is the part of the format a small rasteriser is
least obliged to implement. Every shipped icon therefore carries `fill`/`stroke` on its
own drawing elements, and an editor that re-exports from the same source will put them
back on the root — something only a device shows.

**`meguru/seriescover` writes `.cover.jpg` whatever the bytes are.** The three
servers disagree on the format — Suwayomi's feed image is WebP 400x600, Kavita's
WebP 639x908, Komga's (fetched from REST) JPEG 211x300 — so the name lies for two of
the three, knowingly: most readers sniff the header and the rest pay for the
extension. Converting is not something this plugin can do — the bundled MuPDF
*reads* WebP but KOReader carries no JPEG encoder. The file is written only when it
is absent (`FS.exists`, not a remembered flag — there is nowhere left to keep one),
and turning a server off stops new files without removing any.

**`meguru/rowcover` decodes the file once per process and shares one buffer with every
build of the row.** The row is rebuilt on every navigation, and a BlitBuffer is malloc'd
outside the Lua heap, so a decode per row would leak one buffer per browse; the buffer is
not disposable (the widget is told `image_disposable = false`) and nothing else frees it.
It is handed over as authored: `ImageWidget` applies night mode itself, gated on
`original_in_nightmode`. Pre-inverting the bitmap here cancels that and produces the
negative it was meant to prevent, and the widget this row is drawn into belongs to
zen-os, so whether that flag's stock default applies is settled only on a device (night
mode on, this row on screen: the artwork should read as authored).

**`main.lua` hands over two things `pluginloader` knows and nothing inside the
plugin can.** `Paths.setPluginDir(self.path)` uses the `path` `pluginloader` assigns
from the directory it found the plugin in — the plugin may sit on removable media under
any name ending in `.koplugin`, so that is the only reliable source — and
`Updater.setInstalledVersion(self.version)` takes the version `pluginloader` copied off
`_meta.lua` onto the instance, which the updater cannot derive for itself. Both calls are
idempotent because `init` runs once for the FileManager and again for every book opened.
The marker's `mimetype` is its own (`application/x-koreader-meguru-stream`) rather than a
comic one, because a marker is not an archive and nothing else should claim it.
`main.lua` registers nothing with the Dispatcher: the one gesture action is
`ui/reader.lua`'s, since it is wanted exactly while one of our books is open, and the
Dispatcher's own registration broadcast reaches every window in the stack — the file
browser's instance among them, which has no document to judge by.

### `bookshelf.koplugin`'s catalog window takes the same row through its own registry

The third surface that gets a Meguru row, and the only one that arrives through another
plugin's own hook rather than by wrapping a class. Bookshelf draws OPDS catalogs in its
own window (`lib/bookshelf_opds_window.lua` and the modules around it), so none of the
`OPDSBrowser` wraps above is ever reached there; instead
`ui.bookshelf:registerRecordActions("meguru", provider)` is called from `Meguru:init`,
gated on `ui.bookshelf.RECORD_ACTIONS_API >= 1` rather than on the plugin's version,
because the hook and the release land apart. **The registry is per process and keyed by
id**, so a second registration replaces rather than appends; what is per *instance* is
the host captured for the handoff, which is why only the file manager's instance
installs. **The one ordering fact meguru cannot see is that plugins are sorted by
path**, not by name: a bookshelf found under a root that sorts after meguru's has no
instance yet when `init` runs, so a refusal arms one retry through
`ui:registerPostInitCallback`, which the plugin loop has finished by the time it fires.

Three things about what the host hands over are worth not rediscovering.
**The record's page stream is not in `acquisitions`** — bookshelf takes the
`rel=opds-pse/stream` link into `book.opds.stream` on its own branch, so
`Open.findStream`, which reads acquisitions, finds nothing on one of these records and
`book.opds.stream` is the only place the template survives. **`ctx.server.username` is
nil whenever a record's links leave the catalog's own origin**, so credentials come from
`Sources` — which is also the only answer that agrees with what every later fetch in the
flow uses. And **the record carries no feed**, only `book.opds.feed_url`; the tap
re-reads that feed, following its `rel=next` chain to the page the entry is actually on
(`Feed.TAP_PAGES`). **The feed is read for the entry, and the entry is the identity**:
`Suwayomi.parseCatalogPage` takes `item_key` from `entry.id` and Suwayomi's `discover`
reads it from the same place, so an entry that is reconstructed rather than read yields
no item at all — and the series is named from the feed's own `<title>` wherever the
entry's title cannot name it, which on a live Suwayomi server is the normal case: the
record arrives titled `⭕  Chapter 48`, bare, and the manga's name exists only in the
feed's title. That is why a feed that cannot be read **refuses with a message and
writes nothing** rather than falling back to the flat marker `openInFeed` writes when a
driver answers "no series": with the feed in hand, "no series" is the driver's answer
about the book; without it, a flat marker would be our guess at one. The entry itself is
matched by its resolved stream exactly as `rawEntryFor` matches it in the retained feed.
The two surfaces therefore agree on one marker path **for the feed the record names**; a
book reached from an aggregate can still derive a second name, which is `registerBook`'s
own pre-existing rule and not something this row introduces.

**The stock OPDS plugin is still required, and not for its browser**: `Net.parseFeed`
requires `opdsparser`, which ships inside `opds.koplugin`, so `Bookshelf.install`
probes for it and registers nothing when it is absent — a row that could only ever
produce a fetch failure. Bookshelf's own `Page stream` rows turn on `opdspse` instead,
so a build can show one and not the other, and the Meguru row is the one that does not
need the stock *reader*.
