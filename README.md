# Immich Cleaner

A Windows 11 app for cleaning up a photo library that lives on **Immich**. You use the keyboard to:
sort photos into albums, remove duplicates, file away screenshots and artwork, and then repeat the
same clean-up on your old backups. Every album add, archive and delete happens in Immich itself,
so your phone, the web app and everything synced from Immich see the result.

## Install & first run

Download one of these from this repo's **Releases**:

| | |
|---|---|
| **`ImmichCleaner-Setup-x.y.z.exe`** | Installer. Installs for your user only with no admin prompt, adds Start menu and desktop shortcuts, and uninstalls from Settings → Apps. Settings are stored in `%APPDATA%\ImmichCleaner`. |
| **`ImmichCleaner-Portable-x.y.z.zip`** | Portable. Unzip anywhere (for example a USB stick) and run `ImmichCleaner-Portable.exe`. Settings stay in an `ImmichCleaner-data` folder next to it. |

Windows 11 already has the WebView2 runtime both of them use.

1. On first run it asks for your **Immich server address** and an **API key**. To make a key in
   Immich, open your avatar → Account Settings → API Keys → New API Key, and give it access to
   assets, albums, search, duplicates and trash (or "all").
2. To change those later, use ⚙ in the top bar.

Your settings, the deletion log and the photo-fingerprint cache are never stored in this repo.
Uninstalling asks whether to keep them.

> Windows SmartScreen may warn the first time because the .exe isn't code-signed.
> Choose "More info → Run anyway".

## Tabs

| Tab | What it does |
|---|---|
| **Library** | Your whole timeline, newest first. "Not in any album" shows what's still unsorted. |
| **Duplicates** | Groups of copies. The best-quality copy is marked KEEP and the rest are marked TRASH. |
| **Screenshots** | Finds screenshots from filename, PNG format, no camera info, phone shape, and Immich's AI search. Presets narrow it to chats, memes, receipts, maps, error screens and web pages. |
| **Artwork** | Uses Immich's AI search to sort classical art (paintings, sculpture, drawings) from digital art (illustration, anime, 3D, pixel art). |
| **Backups** | Applies what you deleted to an old backup folder or drive (see below). |

## Hotkeys

Put albums on slots **1–9** in the left panel. A number key adds the focused photo, or your
selection, to that album and jumps to the next photo. Press `?` in the app for the full list.

* Everywhere: `1–9` add to album, `Z` undo, arrows move, `Space` select, `Enter` view large, `Del` move to Immich trash
* Duplicates: `↑ ↓` group, `← →` copy, `Space` keep/trash, `K` apply, `N` not duplicates
* Screenshots: `S` sort into "Screenshots" (and archive, so it leaves the timeline but isn't deleted), `Del` junk, `X` not a screenshot
* Artwork: `C` classical, `D` digital, `X` not art

## Duplicate matching

* **Immich duplicate groups** (default): Immich's AI suggests the groups. The app then compares
  every copy with a 256-bit pixel fingerprint. Only copies at or above **Match ≥** (default 99%)
  are marked TRASH. Anything below that stays KEEP, so an AI false positive never deletes a photo.
  Immich's *Duplicate Detection* job has to have run first (Administration → Jobs).
* **Deep scan**: fingerprints every photo itself and finds resized or re-saved copies Immich missed.
  The first run is slow because it fetches every thumbnail. After that the fingerprints are cached.
* The suggested keeper is ranked by highest resolution, then biggest file, then most metadata,
  then oldest. You can override it.
* When copies are trashed, their album memberships and favourite flag move to the copy you keep.

## Clean once, apply to your backups

Everything deleted goes to Immich's trash (restorable, 30 days by default) and is logged with its
SHA1 checksum. In the **Backups** tab:

1. Pick a backup folder or drive, then click **Find copies**. This changes nothing.
2. Click **Move to quarantine**. The matching files move into `_immich_cleaned` inside that folder.
3. Check that folder, then delete it yourself. **Undo** puts everything back.

It only matches exact file copies, and it never deletes anything itself.

The same thing from a terminal: `py sync_backups.py "D:\Backups\Phone 2021" --apply`

## Build from source

Needs Python 3.10+ on Windows.

```
build.bat
```

This creates `.venv`, installs `pywebview` and PyInstaller, and writes the installer and the
portable zip to `dist\release\`. The version number is set in `version.py`.
To run without building: `py -m pip install pywebview` then `py app.py`.
To use it in a normal browser instead: `py server.py`, then open http://127.0.0.1:8765

### Releases

Releases are built by GitHub Actions on Windows. Set the version in `version.py`, update
`RELEASE_NOTES.md`, then push a matching tag (for example `git tag v1.2.0 && git push origin v1.2.0`).
The workflow runs the tests, builds the installer and the portable zip, and attaches them to a
release for that tag.

### Tests

The tests load `index.html` in [jsdom](https://github.com/jsdom/jsdom) against a fake Immich
server and press keys the way you would. They need Node.js 18 or newer:

```
npm install
npm test
```

## How it's put together

* `app.py`: the native window (Edge WebView2 via pywebview) and the Windows folder picker
* `server.py`: a local server on 127.0.0.1 that holds your API key and forwards requests to Immich.
  The page never sees the key. Every request needs a secret token that changes on each launch, so
  other websites open in your browser can't control it.
* `index.html`: the whole interface
* `sync_backups.py`: the backup matcher (used by the Backups tab and the command line)
* `paths.py`: where settings and logs are stored (installed or portable)
* `installer.py`: the Setup / uninstall program (per-user, no admin rights)

## License

MIT. See [LICENSE](LICENSE).
