A Windows 11 app for cleaning up an Immich photo library from the keyboard: album hotkeys, duplicates, screenshots, artwork, and clean-up of old backups.

## Downloads
- **ImmichCleaner-Setup-1.1.1.exe**: installer. Per user, no admin prompt, Start menu and desktop shortcuts, uninstall from Settings → Apps. Run it over an older version to update; your settings are kept.
- **ImmichCleaner-Portable-1.1.1.zip**: unzip anywhere and run. Settings stay in an `ImmichCleaner-data` folder next to the exe.

Windows may warn the first time because the app isn't code-signed. Choose *More info → Run anyway*.

On first run, enter your Immich server address and an API key. Make the key in Immich under **Account Settings → API Keys → New API Key** and give it **All** permissions. A key without permission to read your account shows "The API key was rejected."

## What it does
- **Album hotkeys:** keys 1–9 add the current photo to an album and jump to the next one.
- **Delete** moves the photo to Immich's trash and goes straight to the next one, in the grid and in the large viewer. `Z` undoes.
- **Duplicates:** starts from Immich's groups, then checks pixel-level similarity (99% by default). The best copy is kept, and albums and favourites move to it.
- **Screenshots** and **Artwork:** find them and sort them into albums.
- **Backups:** finds copies of what you deleted in old backup folders and moves them to a quarantine folder. Nothing is deleted.

## Changes in 1.1.1
- Deleting a selection keeps the focus on the photo you were on.
- Deleting the last loaded photo in the Library moves on to the next page instead of going back.
- Deleting the only photo left with the large viewer open closes the viewer.
