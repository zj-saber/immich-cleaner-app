"""
Apply the clean-up you did in Immich to another backup folder - without redoing it.

Every photo you trashed in Immich Cleaner is logged (with its SHA1 checksum) in
cleaned.jsonl. This finds byte-identical copies of those files in a backup folder
and MOVES them into a quarantine folder (nothing is deleted).

The desktop app runs this from its "Backups" tab. From a terminal:

    py sync_backups.py "D:\\Backups\\Phone 2021"                 # dry run: report only
    py sync_backups.py "D:\\Backups\\Phone 2021" --apply         # move matches to quarantine
    py sync_backups.py "D:\\Backups\\Phone 2021" --undo          # put them all back
    py sync_backups.py "E:\\Old drive" --from-immich-trash --apply
"""
import argparse
import base64
import csv
import hashlib
import json
import os
import shutil
import sys
import urllib.request

import paths

MEDIA_EXT = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp", ".gif", ".bmp", ".tif", ".tiff",
             ".dng", ".cr2", ".cr3", ".nef", ".arw", ".raf", ".orf", ".rw2", ".avif", ".jxl",
             ".mp4", ".mov", ".m4v", ".avi", ".mkv", ".3gp", ".webm", ".mts"}


def norm_checksum(c):
    """Immich stores base64(sha1); accept hex too. Return raw 20-byte digest or None."""
    if not c:
        return None
    try:
        if len(c) == 40 and all(ch in "0123456789abcdefABCDEF" for ch in c):
            return bytes.fromhex(c)
        raw = base64.b64decode(c)
        return raw if len(raw) == 20 else None
    except Exception:  # noqa: BLE001
        return None


def load_log(path):
    """Net set of trashed checksums (later 'restore' entries cancel earlier 'trash')."""
    targets = {}
    if not os.path.exists(path):
        return targets
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            e = json.loads(line)
            key = norm_checksum(e.get("checksum"))
            if not key:
                continue
            if e.get("action") == "trash":
                targets[key] = e
            elif e.get("action") == "restore":
                targets.pop(key, None)
    return targets


def load_immich_trash(cfg):
    base = cfg["immich_url"]
    out, page = {}, 1
    while page:
        body = json.dumps({"withDeleted": True, "trashedAfter": "1970-01-01T00:00:00.000Z",
                           "size": 1000, "page": page, "withExif": True}).encode()
        req = urllib.request.Request(base + "/api/search/metadata", data=body, method="POST",
                                     headers={"x-api-key": cfg["api_key"], "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=120) as r:
            res = json.load(r)
        for a in res["assets"]["items"]:
            if not a.get("isTrashed"):
                continue
            key = norm_checksum(a.get("checksum"))
            if key:
                out[key] = {"id": a["id"], "originalFileName": a.get("originalFileName"),
                            "fileSize": (a.get("exifInfo") or {}).get("fileSizeInByte")}
        nxt = res["assets"].get("nextPage")
        page = int(nxt) if nxt else None
    return out


def sha1_file(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.digest()


def undo(backup, quarantine=None):
    quarantine = os.path.abspath(quarantine or os.path.join(backup, "_immich_cleaned"))
    manifest = os.path.join(quarantine, "moves.jsonl")
    if not os.path.exists(manifest):
        return {"restored": 0, "message": "Nothing to undo in this folder."}
    n = 0
    with open(manifest, encoding="utf-8") as f:
        for line in f:
            m = json.loads(line)
            if os.path.exists(m["to"]) and not os.path.exists(m["from"]):
                os.makedirs(os.path.dirname(m["from"]), exist_ok=True)
                shutil.move(m["to"], m["from"])
                n += 1
    os.replace(manifest, manifest + ".undone")
    return {"restored": n, "message": f"Put back {n} files."}


def sync(backup, apply=False, log_path=None, quarantine=None, from_immich_trash=False,
         all_files=False, cfg=None, progress=print):
    """Find copies of trashed items in `backup`. Returns a result dict; moves files only if apply=True."""
    backup = os.path.abspath(backup)
    if not os.path.isdir(backup):
        raise FileNotFoundError(f"Folder not found: {backup}")
    quarantine = os.path.abspath(quarantine or os.path.join(backup, "_immich_cleaned"))
    manifest = os.path.join(quarantine, "moves.jsonl")

    targets = load_log(log_path or paths.LOG_PATH)
    progress(f"{len(targets)} items deleted with Immich Cleaner")
    if from_immich_trash:
        t = load_immich_trash(cfg or paths.load_config())
        progress(f"{len(t)} items in Immich trash")
        for k, v in t.items():
            targets.setdefault(k, v)
    if not targets:
        return {"targets": 0, "scanned": 0, "matches": [], "applied": apply,
                "message": "Nothing to look for yet - delete something in Immich Cleaner first."}

    sizes = {e.get("fileSize") for e in targets.values()}
    use_sizes = None not in sizes            # size pre-filter: only hash files whose size could match

    matches, scanned = [], 0
    for root, dirs, files in os.walk(backup):
        if os.path.abspath(root).startswith(quarantine):
            dirs[:] = []
            continue
        for name in files:
            p = os.path.join(root, name)
            if not all_files and os.path.splitext(name)[1].lower() not in MEDIA_EXT:
                continue
            scanned += 1
            try:
                if use_sizes and os.path.getsize(p) not in sizes:
                    continue
                d = sha1_file(p)
            except OSError as ex:
                progress(f"cannot read {p}: {ex}")
                continue
            if d in targets:
                matches.append((p, targets[d]))
            if scanned % 2000 == 0:
                progress(f"{scanned} files scanned, {len(matches)} matches")

    rows = []
    if apply and matches:
        os.makedirs(quarantine, exist_ok=True)
    mf = open(manifest, "a", encoding="utf-8") if apply and matches else None
    try:
        for p, e in matches:
            dest = os.path.join(quarantine, os.path.relpath(p, backup))
            if apply:
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                shutil.move(p, dest)
                mf.write(json.dumps({"from": p, "to": dest}) + "\n")
            rows.append({"file": p, "immich": e.get("originalFileName", ""), "to": dest if apply else None})
    finally:
        if mf:
            mf.close()
    report = None
    if apply and rows:
        report = os.path.join(quarantine, "sync_report.csv")
        with open(report, "w", newline="", encoding="utf-8") as rf:
            w = csv.writer(rf)
            w.writerow(["backup_file", "immich_file", "moved_to"])
            for r in rows:
                w.writerow([r["file"], r["immich"], r["to"]])
    return {"targets": len(targets), "scanned": scanned, "matches": rows, "applied": apply,
            "quarantine": quarantine, "report": report}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("backup", help="backup folder to clean")
    ap.add_argument("--apply", action="store_true", help="actually move files (default is a dry run)")
    ap.add_argument("--undo", action="store_true", help="move everything in the quarantine back")
    ap.add_argument("--log", default=None, help="cleaned.jsonl to use (default: the app's)")
    ap.add_argument("--quarantine", help="where to move matches (default <backup>/_immich_cleaned)")
    ap.add_argument("--from-immich-trash", action="store_true", help="also match items currently in Immich's trash")
    ap.add_argument("--all-files", action="store_true", help="hash every file, not only known media extensions")
    a = ap.parse_args()
    if a.undo:
        print(undo(a.backup, a.quarantine)["message"])
        return
    try:
        res = sync(a.backup, a.apply, a.log, a.quarantine, a.from_immich_trash, a.all_files)
    except Exception as ex:  # noqa: BLE001
        sys.exit(str(ex))
    if "message" in res:
        print(res["message"])
    for r in res["matches"]:
        print(("  moved " if a.apply else "  would move ") + r["file"])
    print(f"Scanned {res['scanned']} media files, found {len(res['matches'])} copies of deleted items.")
    if res["matches"] and not a.apply:
        print("Dry run only. Re-run with --apply to move them into the quarantine folder.")
    elif res["matches"]:
        print(f"Moved into {res['quarantine']}. Check it, then delete that folder yourself. (--undo puts them back.)")


if __name__ == "__main__":
    main()
