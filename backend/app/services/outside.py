import os
import subprocess
import webbrowser

BREAKAWAY = 0x01000000
WINDOWS = os.name == "nt"


def start(cmd, flags: int = 0, **kept) -> subprocess.Popen:
    if not WINDOWS:
        return subprocess.Popen(cmd, **kept)
    try:
        return subprocess.Popen(cmd, creationflags=flags | BREAKAWAY, **kept)
    except OSError:
        return subprocess.Popen(cmd, creationflags=flags, **kept)


def _registered(scheme: str) -> None:
    import winreg

    winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, scheme))


def open_url(url: str) -> bool:
    if not WINDOWS:
        return webbrowser.open(url)
    scheme = url.split(":", 1)[0]
    if scheme not in ("http", "https"):
        _registered(scheme)
    if "?" in url or "&" in url:
        start(["rundll32.exe", "url.dll,FileProtocolHandler", url])
    else:
        start(["explorer.exe", url])
    return True
