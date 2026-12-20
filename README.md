
<p align="center">
  <picture>
    <img src="docs/meguru-logo.png" alt="Meguru" width="320">
  </picture>
</p>

<br>

<p align="center">
  <a href="https://github.com/Craftwork2720/meguru/releases/latest/download/meguru.koplugin.zip"><img src="https://img.shields.io/badge/Download-meguru.koplugin.zip-735DA8?style=for-the-badge&logo=github&logoColor=white&labelColor=1f2328" alt="Download meguru.koplugin.zip"></a>
  <a href="https://ko-fi.com/Y8Y01JS8SV"><img src="https://img.shields.io/badge/Support-Ko--fi-FF5E5B?style=for-the-badge&logo=kofi&logoColor=white&labelColor=1f2328" alt="Support on Ko-fi"></a>
</p>

<br>

Meguru is a manga reader for KOReader. It's faster than the stock mupdf reader on large files and built for manga: auto-crop, manga mode, two-page view, night mode and panel zoom.

It opens `.cbz` files on your device, and can also stream manga straight from your server (Kavita, Suwayomi, Komga, Maki) through OPDS, with no downloading. Streams open in the same reader, so everything works the same.

**Contents:** [Installation](#installation) · [The reader](#the-reader) · [OPDS streaming](#opds-streaming)

## Installation

1. Download `meguru.koplugin.zip` and extract it.
2. Copy the `meguru.koplugin` folder into `koreader/plugins/`.
3. Restart KOReader.

## The reader

Works the same for local `.cbz` files and `.meguru` streams.


| Feature | What it does |
|---|---|
| Auto-crop | Trims empty margins and removes printed page numbers |
| Fit | Full page, fit to width or fit to height |
| Two pages | Two pages side by side |
| Manga mode | Pages turn right-to-left |
| Auto-rotate | Rotates the screen for wide double-page spreads |
| Night mode | Natural colours instead of a harsh negative |
| Derainbow[^1] | Removes the rainbow shimmer on colour e-ink screens |
| Hidden status bar | Less clutter while reading |
| Panel reading | Long-press (or two-finger tap) for panel-by-panel reading (see below) |

> [!TIP]
> Tap a setting to apply it to the current book. Long-press it to make it the default for every new book.

**Panel reading** opens on a long-press by default — **Settings → Open panels with** moves it to a two-finger tap — and has three views:

- **Panel Cut**: each panel is shown by itself
- **Pan & Zoom**: the whole page stays, and a window moves over it panel by panel
- **Free View**: pinch and drag the page freely

The panel view can also be started from a gesture, a profile or a remote button: pick **Meguru: toggle panel view** in KOReader's action list while a Meguru book is open. It starts at the page's first panel, and the same action closes the view again.

Tap the middle of the screen to switch views or change the zoom. With **Auto-rotate** on, the screen also rotates to fit each panel's proportions, in the direction set by **Rotate wide pages**.

**Panels+:** Meguru works with [Panels+](https://github.com/KristanLaimon/PanelsPlus), which adds OCR and text selection (needs an OCR model installed). OCR is available only through Panels+.

**Magnifier:** Meguru works with [Magnifier](https://github.com/Craftwork2720/magnifier.koplugin), a separately installed companion plugin that lets you hold to enlarge speech bubbles and small details, including on two-page spreads.

### Opening .cbz files

Use **Open with… → Meguru** in the file browser.

If a file has a `ComicInfo.xml` (what Rakuyomi writes), its title, author and summary are used. You can turn this off in Settings to use file names instead.

> [!IMPORTANT]
> On first run Meguru becomes the default reader for `.cbz` (once, and it leaves any reader you already chose alone). To undo it or turn it back on: ⋮ → Tools → Meguru → Settings → *Set Meguru as default reader for .cbz*. You can also tick *Always use this engine for file type* in the "Open with…" dialog; that choice wins over the automatic one.

### Moving through a series

⋮ → Tools → Meguru opens the next or previous chapter, fetching it if needed. Turn on **Auto-open next in series** (same Settings submenu) to do it automatically when you finish a chapter.

This also works for local `.cbz` folders, in natural order (`2.cbz` before `10.cbz`). The rows only appear when there is another book to move to.

<br>

## OPDS streaming

An optional extra: read straight from your server in the same reader, with all the features above.

Requires the built-in OPDS plugin (enabled by default), pointed at a Kavita, Suwayomi, Komga or Maki server.

Unlike KOReader's built-in page streamer, a Meguru stream is a real book: it appears in History, keeps your progress and can sync with the server. The `.meguru` file is only a pointer, so it takes up almost no space.

### Usage

1. Open the OPDS catalog in the file browser and browse to a manga or chapter.
2. Tap the entry, then **▶ Meguru this series**.
3. Choose where to start. Meguru saves the stream and opens it.

The same **▶ Meguru this series** row at the top of a series listing opens the first chapter you haven't read.

### Where streams are saved

File browser → Tools → Meguru → Settings → **OPDS**:

- **Main folder for .meguru streams: …** set once, used for all new streams. Existing streams are not moved.
- **Subfolder per server**: saves to `<folder>/<server>/<series>/`

### Where to start reading

When the server is further ahead than your local progress, Meguru asks where to continue. Every button names its own stream, and the ▶ marks the server's position:

```
Meguru: Now That We Draw
  Start reading — Volume 1
  Continue — Volume 1, page 30
  ▶ Continue — Volume 2, page 2 (Server)
```

The first button always opens the stream you tapped. Tapping outside the dialog cancels.

### Good to know

- A stream needs a reachable server. If a page can't load, the reason is shown on the page and it fills in when you're back online.
- Creating a stream also saves a `.cover.jpg` in its folder (can be turned off in Settings → OPDS → Covers for folders).
- **Check for updates** in ⋮ → Tools → Meguru → Settings. It never installs without asking.

<br>

<p align="center">
  Enjoying Meguru? A coffee helps me keep it going ☕
  <br><br>
  <a href="https://ko-fi.com/Y8Y01JS8SV" target="_blank"><img height="36" src="https://storage.ko-fi.com/cdn/kofi6.png?v=6" alt="Buy Me a Coffee at ko-fi.com"></a>
</p>

## License

AGPL-3.0-or-later, same as KOReader. See [LICENSE](LICENSE).

#### My [User Patches](https://github.com/Craftwork2720/koreader-patches) for KOReader. ❤️

[^1]: All credit for Derainbow goes to [Euphoriyy](https://github.com/Euphoriyy) and his [derainbowify.koplugin](https://github.com/Euphoriyy/derainbowify.koplugin).
