"""
Immich Cleaner - Windows desktop app.

Opens the cleaner in its own native window (Microsoft Edge WebView2, built into
Windows 11) with the local server running inside the app. Nothing else to start.

    py app.py                 run from source
    build.bat                 make dist\\ImmichCleaner.exe
"""
import os
import sys

import webview

import paths
import server


class Bridge:
    """Functions the page can call through window.pywebview.api.

    Attributes must start with "_" - pywebview exposes (and walks) every public
    attribute, and walking the native window object recurses forever.
    """

    def __init__(self):
        self._window = None

    def pick_folder(self):
        res = self._window.create_file_dialog(webview.FileDialog.FOLDER)
        return res[0] if res else None


def main():
    _, url = server.start(int(os.environ.get("CLEANER_PORT", "8765")))
    bridge = Bridge()
    bridge._window = webview.create_window(
        "Immich Cleaner", url, js_api=bridge,
        width=1500, height=950, min_size=(900, 600), background_color="#111318",
    )
    webview.start(
        gui="edgechromium",
        private_mode=False,                               # keep hotkey slots, skipped items and the photo-fingerprint cache
        storage_path=os.path.join(paths.DATA_DIR, "webview"),
        icon=os.path.join(paths.APP_DIR, "icon.ico"),
        debug=bool(os.environ.get("CLEANER_DEBUG")),
    )


if __name__ == "__main__":
    sys.exit(main())
