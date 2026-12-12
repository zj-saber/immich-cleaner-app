"""Where Immich Cleaner keeps its settings and deletion log.

Installed: %APPDATA%\\ImmichCleaner  (survives updates and uninstall-reinstall).
Portable:  an "ImmichCleaner-data" folder next to the .exe, when the exe's name contains
           "portable" or a file named "portable.txt" sits next to it. Carry it on a USB stick.
Override with the CLEANER_DATA environment variable.
Environment variables IMMICH_URL / IMMICH_API_KEY override the saved settings.
"""
import json
import os
import sys

FROZEN = getattr(sys, "frozen", False)                 # running as the packaged .exe
if FROZEN:
    APP_DIR = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    EXE_DIR = os.path.dirname(os.path.abspath(sys.executable))
else:
    APP_DIR = EXE_DIR = os.path.dirname(os.path.abspath(__file__))

PORTABLE = FROZEN and ("portable" in os.path.basename(sys.executable).lower()
                       or os.path.exists(os.path.join(EXE_DIR, "portable.txt")))

if os.environ.get("CLEANER_DATA"):
    DATA_DIR = os.environ["CLEANER_DATA"]
elif PORTABLE:
    DATA_DIR = os.path.join(EXE_DIR, "ImmichCleaner-data")
else:
    DATA_DIR = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "ImmichCleaner")
os.makedirs(DATA_DIR, exist_ok=True)
CONFIG_PATH = os.path.join(DATA_DIR, "config.json")
LOG_PATH = os.path.join(DATA_DIR, "cleaned.jsonl")


def normalize_url(url):
    url = (url or "").strip().rstrip("/")
    if url.endswith("/api"):
        url = url[:-4]
    if url and "://" not in url:
        url = "http://" + url
    return url


def load_config():
    cfg = {}
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, encoding="utf-8") as f:
                cfg = json.load(f)
        except (OSError, ValueError):
            cfg = {}
    url = os.environ.get("IMMICH_URL") or cfg.get("immich_url", "")
    key = os.environ.get("IMMICH_API_KEY") or cfg.get("api_key", "")
    return {"immich_url": normalize_url(url), "api_key": key}


def save_config(url, key):
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump({"immich_url": normalize_url(url), "api_key": key}, f, indent=2)
