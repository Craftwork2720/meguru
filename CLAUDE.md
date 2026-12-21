# meguru

KOReader plugin that turns OPDS-PSE page streams (Kavita, Suwayomi, Komga, Maki) into
ordinary KOReader books. A book is a small on-disk marker file; pages come off
the network as they are read. Successor to `meguru.koplugin`, which is the
behaviour reference and fallback.

## Environment

- Lua 5.1 / LuaJIT only: no `//`, no bitwise operators, no `goto`.
- No test framework, no linter. Run `python tools/check.py` after every change.
  Behaviour is verified manually on the device.
- The predecessor plugin `meguru.koplugin` and KOReader's `plugins/opds.koplugin`
  are read only.
- Reuse KOReader machinery (`LuaSettings`, `DocSettings`, `DocumentRegistry`,
  opds.koplugin) instead of rebuilding it.
- Always `require("meguru/x")`, never `require("meguru.x")` (two `package.loaded` keys).
- `require` of `opdsbrowser` / `opdsparser` must be lazy, at the call site.

## Layout

```
meguru.koplugin/            plugin source, installed as one folder
meguru.koplugin/main.lua    plugin class: provider registration, menu dispatch, reader install
meguru.koplugin/meguru/     core modules (paths, fs, settings, net, feed, marker, pse, panel, ...)
meguru.koplugin/meguru/compat/  third-party adapters: panelsplus, zenos, magnifier
meguru.koplugin/meguru/driver/  per-server drivers: base, suwayomi, kavita, komga, maki
meguru.koplugin/meguru/doc/     Document subclass, image decoding, per-book defaults
meguru.koplugin/meguru/ui/      open, reader, panelzoom, info, menu, catalog
meguru.koplugin/assets/     optional artwork and tab icons
meguru.koplugin/libs/       vendored moire filter (not ours; see libs/README.md)
tools/check.py              automated guard, not part of the plugin
```

Not yet written: `driver/generic.lua`. An unrecognised server has no driver.

## Invariants

- Module graph is a DAG. The only lazy edge is `feed.lua` -> `meguru/naming`.
- `ui/panelzoom` and `ui/info` require no `meguru/` module; they are handed plain data.
- `meguru/spread` and `meguru/derainbow` are leaves.
- Only markers are written to disk, plus `.cover.jpg` from `meguru/seriescover` and
  the series' own `.meguru-series.lua` from `meguru/seriesstate`.
- Reading position is sent to the server for Komga only, and is opt-out per server.
- Never modify `meguru.koplugin/libs/` by hand.

## Docs

Read the one you need, not all of them.

- `PROTOCOL.md`: wire-format findings from live servers. Observation beats assumption.
- `docs/design-decisions.md`: why the design is what it is.
- `docs/series-state-and-markers.md`: marker fields and `item_key` identity rules.
- `docs/render-path.md`: decode, paint, cache, tone rows, log lines.
- `docs/driver-notes.md`: feed walking, ordering, per-server differences.
- `docs/opening-a-book.md`: resume dialog, silent opens, marker planning.
- `docs/reading-position.md`: what is sent back to the server and when.
- `docs/local-cbz.md`: local folder of `.cbz` as a series.
- `docs/panel-zoom.md`: panel detection and the three long-press views.
- `docs/two-page-view.md`: landscape imposition, gutter, wide-page rotation.
- `docs/menus-and-lifecycle.md`: menu rows, config dialog, plugin lifecycle.
- `docs/updating.md`: GitHub release updater.
- `docs/derainbow.md`: borrowed moire filter and its pinning.
- `docs/development.md`: `tools/check.py` passes and the on-device checklist.
- `docs/known-issues.md`: open questions and unverified assumptions.
- `docs/security-notes.md`: credential redaction in markers and logs.

## Docs rules

- Never write journals, changelogs, status notes or "what I did" files. Git history is the log.
- Do not create new .md files. Edit an existing one only when a lasting fact changes.
- Docs hold only what the code cannot show: server behaviour, quirks, open questions,
  security rules. No history ("previously", "was removed"), no restating code.

## Tasks

Tasks and ideas are tracked in GitHub Issues, not in files. Don't add TODO lists or
task files to the repo.

### Reading

- Use `gh issue list` and `gh issue view <n>` freely to check existing issues.

### Writing

- Never create, edit, comment on, label or close issues unless explicitly asked.
- If something deserves an issue, suggest it in one line and wait for an answer.
- Check `gh issue list` for duplicates before creating one.

### Style

- Always write issues, comments, commit messages and PR descriptions in English.
- Titles: short, imperative (e.g. `Add "Show in OPDS" to hold file menu`).
- Body: only what is needed (problem or goal, expected behaviour, logs if relevant).
  Use a `- [ ]` checklist for multi-step work.
- Labels: `bug`, `enhancement`, `idea`. Don't invent new ones.

## Versions

The version lives in two files, and both are load-bearing:

- `meguru.koplugin/_meta.lua`'s `version` must equal the tag (minus the `v`); the release workflow
  fails otherwise, and the updater compares releases against it. A hyphen makes
  the tag a prerelease that `/releases/latest` skips, which is what dev builds use.
- `manifest.json`'s `packages[].version` is what ZenPM compares against the
  installed `_meta.lua`. Its asset URL is `/releases/latest`, so it must name the
  newest **stable** release. During dev work it stays at the last stable version;
  a dev version there makes ZenPM download the stable zip and record it as the
  dev version.

Bump `meguru.koplugin/_meta.lua` before tagging. Bump `manifest.json` after the stable release is
published, to the same version. A stable release must end with the two equal.

## Commits

- Conventional Commits, subject line only: `feat:`, `fix:`, `refactor:`, `docs:`, `chore:`, `test:`.
- One line, max 60 characters, imperative mood, lowercase after the prefix, no trailing period.
- No body, no bullet lists, no trailer lines (no `Co-Authored-By`, no "Generated with"), no emoji.
- Describe the effect, not the process. Good: `fix: skip /proc in empty-folder scan`.
  Bad: `fix: updated browser.lua to try to handle some edge cases`.
- One logical change per commit. Never bundle unrelated edits.
- Reference existing issues in commits and PRs (`Fixes #12`, `Refs #12`), but only
  when the issue was mentioned or clearly matches the work.
- Never commit unless asked.

## Comments

- English only.
- Explain WHY, never WHAT. If the code says it, do not repeat it.
- One line per comment, max ~80 characters. No multi-line blocks, banners or section dividers.
- Never write notes to yourself: no TODO/FIXME/NOTE of your own, no reasoning traces,
  no alternatives you considered, no references to the task or conversation.
- Never describe changes: no "added", "changed", "now uses", "fixed", "previously", "refactored".
- No comment on obvious code (`-- increment counter`, `-- return result`).
- Do not delete or rewrite existing comments unless the code they describe is removed or changed.
- If in doubt, write no comment.