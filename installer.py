"""
Immich Cleaner Setup - a small per-user installer (no admin rights needed).

Installs to %LOCALAPPDATA%\\Programs\\ImmichCleaner, adds Start menu (and optional
desktop) shortcuts, and registers in Settings -> Apps so it can be uninstalled
normally. The same exe, copied into the install folder as uninstall.exe, removes it.

    ImmichCleaner-Setup.exe                      normal install window
    ImmichCleaner-Setup.exe --silent             install with defaults, no window
    uninstall.exe --uninstall [--silent] [--purge]   remove (purge also deletes settings)
Testing options: --dir <folder>  --no-shortcuts  --no-registry
"""
import os
import shutil
import subprocess
import sys
import tkinter as tk
from tkinter import messagebox, ttk

from version import VERSION

APP_NAME = "Immich Cleaner"
EXE_NAME = "ImmichCleaner.exe"
REG_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\ImmichCleaner"
BUNDLE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "Programs", "ImmichCleaner")
DATA_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "ImmichCleaner")
START_MENU = os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs")
NO_WINDOW = 0x08000000


def arg(name):
    return name in sys.argv


def arg_value(name, default):
    if name in sys.argv:
        i = sys.argv.index(name)
        if i + 1 < len(sys.argv):
            return sys.argv[i + 1]
    return default


def desktop_dir():
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command", "[Environment]::GetFolderPath('Desktop')"],
                             capture_output=True, text=True, creationflags=NO_WINDOW, timeout=20)
        p = out.stdout.strip()
        if p and os.path.isdir(p):
            return p
    except Exception:  # noqa: BLE001
        pass
    return os.path.join(os.path.expanduser("~"), "Desktop")


def make_shortcut(lnk, target, workdir):
    ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:LNK);"
          "$s.TargetPath=$env:TGT;$s.WorkingDirectory=$env:WD;$s.IconLocation=$env:TGT+',0';"
          "$s.Description='Clean up your Immich photo library';$s.Save()")
    env = dict(os.environ, LNK=lnk, TGT=target, WD=workdir)
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], env=env, check=True,
                   creationflags=NO_WINDOW, timeout=30)


def shortcut_paths():
    return [os.path.join(START_MENU, APP_NAME + ".lnk"), os.path.join(desktop_dir(), APP_NAME + ".lnk")]


def app_running():
    out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {EXE_NAME}", "/NH"], capture_output=True,
                         text=True, creationflags=NO_WINDOW)
    return EXE_NAME.lower() in out.stdout.lower()


def install(target_dir, desktop=True, shortcuts=True, registry=True):
    if app_running():
        raise RuntimeError(f"{APP_NAME} is running. Close it and try again.")
    os.makedirs(target_dir, exist_ok=True)
    exe = os.path.join(target_dir, EXE_NAME)
    shutil.copy2(os.path.join(BUNDLE, EXE_NAME), exe)
    uninst = os.path.join(target_dir, "uninstall.exe")
    if os.path.abspath(sys.executable).lower() != uninst.lower() and getattr(sys, "frozen", False):
        shutil.copy2(sys.executable, uninst)
    if shortcuts:
        make_shortcut(shortcut_paths()[0], exe, target_dir)
        if desktop:
            make_shortcut(shortcut_paths()[1], exe, target_dir)
    if registry:
        import winreg
        size_kb = sum(os.path.getsize(os.path.join(target_dir, f)) for f in os.listdir(target_dir)) // 1024
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, REG_KEY) as k:
            for name, val in {"DisplayName": APP_NAME, "DisplayVersion": VERSION, "Publisher": "Immich Cleaner",
                              "DisplayIcon": exe, "InstallLocation": target_dir,
                              "UninstallString": f'"{uninst}" --uninstall',
                              "QuietUninstallString": f'"{uninst}" --uninstall --silent'}.items():
                winreg.SetValueEx(k, name, 0, winreg.REG_SZ, val)
            for name, val in {"NoModify": 1, "NoRepair": 1, "EstimatedSize": size_kb}.items():
                winreg.SetValueEx(k, name, 0, winreg.REG_DWORD, val)
    return exe


def uninstall(target_dir, purge=False):
    if app_running():
        raise RuntimeError(f"{APP_NAME} is running. Close it and try again.")
    for lnk in shortcut_paths():
        if os.path.exists(lnk):
            os.remove(lnk)
    try:
        import winreg
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, REG_KEY)
    except OSError:
        pass
    exe = os.path.join(target_dir, EXE_NAME)
    if os.path.exists(exe):
        os.remove(exe)
    if purge and os.path.isdir(DATA_DIR):
        shutil.rmtree(DATA_DIR, ignore_errors=True)
    # uninstall.exe is running, so the folder is removed a moment after this process exits
    subprocess.Popen(f'cmd /c ping 127.0.0.1 -n 3 > nul & rmdir /s /q "{target_dir}"',
                     creationflags=NO_WINDOW | 0x00000008, close_fds=True)


# ------------------------------------------------------------------ UI
def run_ui(target_dir):
    root = tk.Tk()
    root.title(f"{APP_NAME} Setup")
    root.resizable(False, False)
    try:
        root.iconbitmap(os.path.join(BUNDLE, "icon.ico"))
    except tk.TclError:
        pass
    pad = {"padx": 22}
    frm = ttk.Frame(root, padding=(0, 18, 0, 16))
    frm.pack(fill="both")
    ttk.Label(frm, text=f"{APP_NAME} {VERSION}", font=("Segoe UI Semibold", 15)).pack(anchor="w", **pad)
    ttk.Label(frm, text="Clean up your Immich photo library with the keyboard.", foreground="#555").pack(anchor="w", **pad)
    ttk.Label(frm, text="Install to:").pack(anchor="w", pady=(16, 2), **pad)
    ttk.Label(frm, text=target_dir, font=("Consolas", 9)).pack(anchor="w", **pad)
    ttk.Label(frm, text="Installs for your user only and doesn't need administrator rights.",
              foreground="#555").pack(anchor="w", pady=(2, 12), **pad)
    v_desk, v_launch = tk.BooleanVar(value=True), tk.BooleanVar(value=True)
    ttk.Checkbutton(frm, text="Create a desktop shortcut", variable=v_desk).pack(anchor="w", **pad)
    ttk.Checkbutton(frm, text=f"Open {APP_NAME} when done", variable=v_launch).pack(anchor="w", **pad)
    status = ttk.Label(frm, text="", foreground="#b00")
    status.pack(anchor="w", pady=(10, 0), **pad)
    btns = ttk.Frame(frm)
    btns.pack(fill="x", pady=(8, 0), **pad)

    def do_install():
        b_inst.state(["disabled"]); status.config(text="Installing…", foreground="#555"); root.update()
        try:
            exe = install(target_dir, desktop=v_desk.get())
        except Exception as ex:  # noqa: BLE001
            status.config(text=str(ex), foreground="#b00"); b_inst.state(["!disabled"]); return
        if v_launch.get():
            subprocess.Popen([exe], cwd=target_dir, close_fds=True)
        messagebox.showinfo(f"{APP_NAME} Setup", f"{APP_NAME} is installed.\n\nYou'll find it in the Start menu."
                            "\nUninstall any time from Settings → Apps.")
        root.destroy()

    b_inst = ttk.Button(btns, text="Install", command=do_install)
    b_inst.pack(side="right")
    ttk.Button(btns, text="Cancel", command=root.destroy).pack(side="right", padx=8)
    root.update_idletasks()
    w, h = max(root.winfo_reqwidth(), 460), root.winfo_reqheight()
    root.geometry(f"{w}x{h}+{(root.winfo_screenwidth() - w) // 2}+{(root.winfo_screenheight() - h) // 3}")
    root.mainloop()


def run_uninstall_ui(target_dir):
    root = tk.Tk(); root.withdraw()
    if not messagebox.askyesno(f"Uninstall {APP_NAME}", f"Remove {APP_NAME} from this PC?"):
        return
    purge = messagebox.askyesno(
        f"Uninstall {APP_NAME}",
        "Also delete your settings, album hotkeys and the deletion log?\n\n"
        "Choose No to keep them (recommended if you'll reinstall, or still want to clean old backups).",
        default="no")
    try:
        uninstall(target_dir, purge)
        messagebox.showinfo(f"Uninstall {APP_NAME}", f"{APP_NAME} was removed.")
    except Exception as ex:  # noqa: BLE001
        messagebox.showerror(f"Uninstall {APP_NAME}", str(ex))


def main():
    silent = arg("--silent") or arg("/S")
    if arg("--uninstall"):
        here = os.path.dirname(os.path.abspath(sys.executable)) if getattr(sys, "frozen", False) else DEFAULT_DIR
        target = arg_value("--dir", here)
        if silent:
            uninstall(target, purge=arg("--purge"))
        else:
            run_uninstall_ui(target)
        return
    target = arg_value("--dir", DEFAULT_DIR)
    if silent:
        install(target, desktop=not arg("--no-desktop"), shortcuts=not arg("--no-shortcuts"),
                registry=not arg("--no-registry"))
    else:
        run_ui(target)


if __name__ == "__main__":
    main()
