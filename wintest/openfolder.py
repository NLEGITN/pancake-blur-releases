"""v7.33 📂 Open a folder on top of the screen (James: "when I save the videos it should open up the folder and place it on
top of the screen").

Windows doesn't let a program in the background bring a window to the front: Explorer opens behind the app and only blinks
in the taskbar. So the folder's window is looked up after it opened, put above all other windows once ("topmost" on, then
off again, so it doesn't stay stuck there) and made the active one. A folder that is open already is used again."""
import os
import subprocess
import sys
import threading
import time

WIN = os.name == "nt"


def later(folder, log=print):
    """The same in the background, for a save that just ended: never holds up the next video, never raises."""
    def run():
        try:
            show(folder)
        except Exception as e:  # noqa: BLE001
            log("could not open the folder:", e)
    threading.Thread(target=run, daemon=True, name="openfolder").start()


def show(folder):
    folder = os.path.normpath(folder)
    if not os.path.isdir(folder):
        raise OSError("The folder isn't there any more.")
    if not WIN:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", folder])
        return
    was = {h for h, _t in _explorers()}
    same = [h for h, t in _explorers() if _is(t, folder)]
    if same:
        return _front(same[0])
    os.startfile(folder)  # noqa
    end = time.time() + 8
    while time.time() < end:
        time.sleep(0.15)
        now = _explorers()
        h = next((h for h, t in now if _is(t, folder) and h not in was), None) or next((h for h, t in now if _is(t, folder)), None)
        if h:
            time.sleep(0.15)
            return _front(h)


def _is(title, folder):
    """An Explorer window's title is the folder's name or its whole path, on Windows 11 with " - File Explorer" after it
    (or that in the PC's own language)."""
    t = title.casefold()
    for want in (folder.casefold(), os.path.basename(folder).casefold()):
        if want and (t == want or t.startswith(want + " - ") or t.startswith(want + " and ")):
            return True
    return False


def _user32():
    import ctypes
    from ctypes import wintypes as w
    u = ctypes.WinDLL("user32", use_last_error=True)
    u.GetClassNameW.argtypes = u.GetWindowTextW.argtypes = [w.HWND, w.LPWSTR, ctypes.c_int]
    u.IsWindowVisible.argtypes = u.IsIconic.argtypes = u.SetForegroundWindow.argtypes = u.BringWindowToTop.argtypes = [w.HWND]
    u.ShowWindow.argtypes = [w.HWND, ctypes.c_int]
    u.SetWindowPos.argtypes = [w.HWND, w.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, w.UINT]
    u.GetForegroundWindow.restype = w.HWND
    u.GetWindowThreadProcessId.argtypes, u.GetWindowThreadProcessId.restype = [w.HWND, ctypes.c_void_p], w.DWORD
    u.AttachThreadInput.argtypes = [w.DWORD, w.DWORD, w.BOOL]
    return u


def _explorers():
    """[(window, title)] of the open Explorer folder windows."""
    import ctypes
    from ctypes import wintypes as w
    u, out = _user32(), []
    kind = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)

    def each(h, _l):
        c = ctypes.create_unicode_buffer(64)
        u.GetClassNameW(h, c, 64)
        if c.value == "CabinetWClass" and u.IsWindowVisible(h):
            t = ctypes.create_unicode_buffer(600)
            u.GetWindowTextW(h, t, 600)
            out.append((h, t.value))
        return True
    u.EnumWindows.argtypes = [kind, w.LPARAM]
    u.EnumWindows(kind(each), 0)
    return out


def _front(h):
    import ctypes
    u, k = _user32(), ctypes.WinDLL("kernel32")
    if u.IsIconic(h):
        u.ShowWindow(h, 9)                              # it was minimised: show it again
    flags = 0x0001 | 0x0002 | 0x0040                    # keep its size and place, show it
    u.SetWindowPos(h, -1, 0, 0, 0, 0, flags)            # above everything ...
    u.SetWindowPos(h, -2, 0, 0, 0, 0, flags)            # ... but not for ever
    # the active window's thread may hand the focus on, so join it for a moment
    me, other = k.GetCurrentThreadId(), u.GetWindowThreadProcessId(u.GetForegroundWindow(), None)
    joined = other and other != me and u.AttachThreadInput(me, other, True)
    try:
        u.BringWindowToTop(h)
        u.SetForegroundWindow(h)
    finally:
        if joined:
            u.AttachThreadInput(me, other, False)
