"""The Windows bits Tk can't do: global shortcut, tray icon, fullscreen detection."""
import ctypes
import ctypes.wintypes as wt
import os
import queue
import threading
import tkinter as tk
import traceback
import zlib

user32 = ctypes.WinDLL("user32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32")
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
dwmapi = ctypes.WinDLL("dwmapi")

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)


class WNDCLASS(ctypes.Structure):
    _fields_ = [("style", wt.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int), ("hInstance", wt.HINSTANCE), ("hIcon", wt.HICON),
                ("hCursor", wt.HANDLE), ("hbrBackground", wt.HBRUSH),
                ("lpszMenuName", wt.LPCWSTR), ("lpszClassName", wt.LPCWSTR)]


class NOTIFYICONDATA(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("hWnd", wt.HWND), ("uID", wt.UINT), ("uFlags", wt.UINT),
                ("uCallbackMessage", wt.UINT), ("hIcon", wt.HICON), ("szTip", wt.WCHAR * 128),
                ("dwState", wt.DWORD), ("dwStateMask", wt.DWORD), ("szInfo", wt.WCHAR * 256),
                ("uVersion", wt.UINT), ("szInfoTitle", wt.WCHAR * 64),
                ("dwInfoFlags", wt.DWORD), ("guidItem", ctypes.c_byte * 16),
                ("hBalloonIcon", wt.HICON)]


user32.DefWindowProcW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
user32.DefWindowProcW.restype = LRESULT
user32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASS)]
user32.CreateWindowExW.argtypes = [wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD] + [ctypes.c_int] * 4 + \
    [wt.HWND, wt.HMENU, wt.HINSTANCE, wt.LPVOID]
user32.CreateWindowExW.restype = wt.HWND
user32.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
user32.RegisterHotKey.argtypes = [wt.HWND, ctypes.c_int, wt.UINT, wt.UINT]
user32.UnregisterHotKey.argtypes = [wt.HWND, ctypes.c_int]
user32.GetMessageW.argtypes = [ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT]
user32.LoadImageW.argtypes = [wt.HINSTANCE, wt.LPCWSTR, wt.UINT, ctypes.c_int, ctypes.c_int, wt.UINT]
user32.LoadImageW.restype = wt.HANDLE
user32.RegisterWindowMessageW.argtypes = [wt.LPCWSTR]
user32.FindWindowW.argtypes = [wt.LPCWSTR, wt.LPCWSTR]
user32.FindWindowW.restype = wt.HWND
user32.FindWindowExW.argtypes = [wt.HWND, wt.HWND, wt.LPCWSTR, wt.LPCWSTR]
user32.FindWindowExW.restype = wt.HWND
dwmapi.DwmGetWindowAttribute.argtypes = [wt.HWND, wt.DWORD, wt.LPVOID, wt.DWORD]
user32.GetForegroundWindow.restype = wt.HWND
user32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
user32.GetClassNameW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
kernel32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
kernel32.OpenProcess.restype = wt.HANDLE
kernel32.QueryFullProcessImageNameW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD)]
kernel32.CloseHandle.argtypes = [wt.HANDLE]
user32.GetWindow.argtypes = [wt.HWND, wt.UINT]
user32.GetWindow.restype = wt.HWND
user32.WindowFromPoint.argtypes = [wt.POINT]
user32.WindowFromPoint.restype = wt.HWND
user32.GetTopWindow.argtypes, user32.GetTopWindow.restype = [wt.HWND], wt.HWND
user32.IsWindowVisible.argtypes = [wt.HWND]
user32.SetWindowPos.argtypes = [wt.HWND, wt.HWND] + [ctypes.c_int] * 4 + [wt.UINT]
user32.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
user32.GetWindowLongW.argtypes = [wt.HWND, ctypes.c_int]
user32.IsZoomed.argtypes = [wt.HWND]
shell32.Shell_NotifyIconW.argtypes = [wt.DWORD, ctypes.POINTER(NOTIFYICONDATA)]

WM_HOTKEY, WM_TRAY, WM_REBIND, WM_STOP, WM_HELLO = 0x0312, 0x8001, 0x8002, 0x8003, 0x8004
SHELL_CLASS = "BettaTankShell"
MODS = {"alt": 1, "ctrl": 2, "shift": 4, "win": 8}
MOD_VKS = {"ctrl": (0x11,), "alt": (0x12,), "shift": (0x10,), "win": (0x5B, 0x5C)}
KEYS = {**{chr(c).lower(): c for c in range(0x30, 0x3A)},
        **{chr(c).lower(): c for c in range(0x41, 0x5B)},
        **{f"f{i}": 0x6F + i for i in range(1, 13)}, "space": 0x20}


def parse_hotkey(text):
    """'ctrl+alt+f' -> (modifier flags, key code), or None if it isn't usable."""
    *mods, key = text.lower().split("+")
    if key not in KEYS or any(m not in MODS for m in mods) or not set(mods) - {"shift"}:
        return None
    flags = 0
    for m in mods:
        flags |= MODS[m]
    return flags, KEYS[key]


def key_down(vk):
    return bool(user32.GetAsyncKeyState(vk) & 0x8000)


def get_wallpaper():
    """The picture on the desktop now, or "" if it is a plain colour."""
    path = ctypes.create_unicode_buffer(520)
    user32.SystemParametersInfoW(0x73, len(path), path, 0)         # SPI_GETDESKWALLPAPER
    return path.value


def set_wallpaper(path):
    """Put a picture on the desktop for good (kept after a restart).  True if Windows took it."""
    return bool(user32.SystemParametersInfoW(0x14, 0, path, 3))    # SPI_SETDESKWALLPAPER, save and tell


def pictures_folder():
    """Your Pictures folder, wherever Windows keeps it (OneDrive often moves it)."""
    path = ctypes.create_unicode_buffer(260)
    if shell32.SHGetFolderPathW(None, 0x27, None, 0, path) == 0 and path.value:      # CSIDL_MYPICTURES
        return path.value
    return os.path.join(os.path.expanduser("~"), "Pictures")


def dpi_aware():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass


def single_instance(name):
    """False if another copy is already running."""
    kernel32.CreateMutexW(None, False, name)
    return ctypes.get_last_error() != 183          # ERROR_ALREADY_EXISTS


def wake_running():
    """Tell the copy that is already running that someone tried to start another."""
    hwnd = user32.FindWindowW(SHELL_CLASS, None)
    if hwnd:
        user32.PostMessageW(hwnd, WM_HELLO, 0, 0)


def work_area():
    r = wt.RECT()
    user32.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0)
    return r.left, r.top, r.right, r.bottom


FULLSCREEN = (2, 3, 4)     # notification states: fullscreen app, game, presentation


def notification_state():
    state = ctypes.c_int()
    shell32.SHQueryUserNotificationState(ctypes.byref(state))
    return state.value


def window_info(hwnd):
    """(process id, program.exe, window class)"""
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    kind = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, kind, len(kind))
    path = ctypes.create_unicode_buffer(1024)
    size = wt.DWORD(len(path))
    process = kernel32.OpenProcess(0x1000, False, pid.value)      # query limited information
    if process:
        kernel32.QueryFullProcessImageNameW(process, 0, path, ctypes.byref(size))
        kernel32.CloseHandle(process)
    return pid.value, path.value.rsplit(chr(92), 1)[-1] or "unknown", kind.value


def foreground_app():
    """'program.exe (window class)' of the window in front, for the log."""
    _, program, kind = window_info(user32.GetForegroundWindow())
    return f"{program} ({kind})"


# Full-screen parts of Windows itself, which must not hide the tank.
DESKTOP = ("Progman", "WorkerW", "XamlExplorerHostIslandWindow")      # the last is Alt+Tab and Task View
SHELL_APPS = ("searchhost.exe", "startmenuexperiencehost.exe", "shellexperiencehost.exe", "snippingtool.exe", "screenclippinghost.exe")


def in_front():
    """The window you are using."""
    return user32.GetForegroundWindow()


SNIPPERS = ("snippingtool.exe", "screenclippinghost.exe")
_whose = {}                                     # window -> does it belong to one of those?


def snipping():
    """The screen you mark a screenshot on (Win+Shift+S) while it is up, else None.  It need not be in front."""
    for kind in ("XamlWindow", "Windows.UI.Core.CoreWindow"):         # Windows 11, and 10
        hwnd = user32.FindWindowExW(None, None, kind, None)
        while hwnd:
            pid = wt.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if (hwnd, pid.value) not in _whose:
                _whose[hwnd, pid.value] = window_info(hwnd)[1].lower() in SNIPPERS
            if _whose[hwnd, pid.value] and user32.IsWindowVisible(hwnd) and not cloaked(hwnd):
                r = wt.RECT()
                user32.GetWindowRect(hwnd, ctypes.byref(r))
                if r.right - r.left >= user32.GetSystemMetrics(0) and r.bottom - r.top >= user32.GetSystemMetrics(1):
                    return hwnd
            hwnd = user32.FindWindowExW(None, hwnd, kind, None)
    return None


def cloaked(hwnd):
    """Windows keeps some windows around, "visible" but not shown."""
    value = ctypes.c_int()
    dwmapi.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(value), 4)
    return bool(value.value)


def stay_under(other):
    """Every window of ours that is in front of this one goes behind it, in the order they are in."""
    mine, hwnd, pid = [], user32.GetTopWindow(None), wt.DWORD()
    while hwnd and hwnd != other:
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value == os.getpid() and user32.IsWindowVisible(hwnd):
            mine.append(hwnd)
        hwnd = user32.GetWindow(hwnd, 2)
    if hwnd:
        for window in reversed(mine):
            put_behind(window, other)


def put_behind(hwnd, other):
    """Right behind another window of ours."""
    user32.SetWindowPos(hwnd, other, 0, 0, 0, 0, 0x13)


def lowest(handles):
    """The one furthest back of these windows and any right-click menu of ours that is open, or None."""
    found, hwnd = None, user32.GetTopWindow(None)
    while hwnd and user32.GetWindowLongW(hwnd, -20) & 8:              # the ones that stay on top come first
        if hwnd in handles:
            found = hwnd
        else:
            kind = ctypes.create_unicode_buffer(16)
            user32.GetClassNameW(hwnd, kind, len(kind))
            if kind.value == "#32768" and user32.IsWindowVisible(hwnd):
                pid = wt.DWORD()
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                found = hwnd if pid.value == os.getpid() else found
        hwnd = user32.GetWindow(hwnd, 2)
    return found


def put_on_top(hwnd):
    """In front of everything again, and to stay there."""
    user32.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x13)


def ours_at(x, y):
    """Is what you see at this place on the screen a window of this program?"""
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(user32.WindowFromPoint(wt.POINT(int(x), int(y))), ctypes.byref(pid))
    return pid.value == os.getpid()


def is_desktop(hwnd):
    """Is it the desktop itself?  (Explorer has small and hidden windows of the same kind.)"""
    kind = ctypes.create_unicode_buffer(16)
    user32.GetClassNameW(hwnd, kind, len(kind))
    if kind.value not in DESKTOP[:2] or not user32.IsWindowVisible(hwnd):
        return False
    r = wt.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    return r.right - r.left >= user32.GetSystemMetrics(0) and r.bottom - r.top >= user32.GetSystemMetrics(1)


def desktop():
    """(the desktop, the window right before it), or None for either.  "Show desktop" lifts it above ordinary
    windows, and it can stay there whatever you click next: so look where it is, not what is in front."""
    hwnd = user32.GetTopWindow(None)
    while hwnd and not is_desktop(hwnd):
        hwnd = user32.GetWindow(hwnd, 2)
    return hwnd, user32.GetWindow(hwnd, 3) if hwnd else None


def put_on_desktop(hwnd, desk):
    """Behind every other window, just in front of the desktop, wherever that is."""
    above = user32.GetWindow(desk, 3) if desk else None
    if desk and above == hwnd:
        return
    after = (above or 0) if desk else 1             # nothing above it: the very front; no desktop: the very back
    user32.SetWindowPos(hwnd, after, 0, 0, 0, 0, 0x13)              # no move, no resize, no focus


def fullscreen_busy(state):
    """Is something really fullscreen?  State 2 alone can't be trusted: Windows sometimes reports
    it while only the desktop or the tank itself is in front."""
    if state != 2:
        return state in FULLSCREEN
    hwnd = user32.GetForegroundWindow()
    pid, program, kind = window_info(hwnd)
    if pid == os.getpid() or kind in DESKTOP or program.lower() in SHELL_APPS:
        return False
    if user32.IsZoomed(hwnd) and user32.GetWindowLongW(hwnd, -16) & 0xC00000 == 0xC00000:
        return False                                # an ordinary maximised window
    r = wt.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    return (r.left <= 0 and r.top <= 0 and r.right >= user32.GetSystemMetrics(0)
            and r.bottom >= user32.GetSystemMetrics(1))


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG), ("biPlanes", wt.WORD), ("biBitCount", wt.WORD),
                ("biCompression", wt.DWORD), ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG),
                ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD)]


gdi32 = ctypes.WinDLL("gdi32")
gdi32.CreateCompatibleDC.argtypes, gdi32.CreateCompatibleDC.restype = [wt.HDC], wt.HDC
gdi32.CreateDIBSection.argtypes = [wt.HDC, ctypes.POINTER(BITMAPINFOHEADER), wt.UINT, ctypes.POINTER(ctypes.c_void_p), wt.HANDLE, wt.DWORD]
gdi32.CreateDIBSection.restype = wt.HBITMAP
gdi32.SelectObject.argtypes, gdi32.SelectObject.restype = [wt.HDC, wt.HGDIOBJ], wt.HGDIOBJ
gdi32.DeleteObject.argtypes, gdi32.DeleteDC.argtypes = [wt.HGDIOBJ], [wt.HDC]
user32.SetWindowLongW.argtypes = [wt.HWND, ctypes.c_int, wt.LONG]
user32.UpdateLayeredWindow.argtypes = [wt.HWND, wt.HDC, wt.LPVOID, ctypes.POINTER(wt.SIZE), wt.HDC, ctypes.POINTER(wt.POINT), wt.DWORD,
                                       ctypes.c_char_p, wt.DWORD]


def shade(hwnd, size, dark):
    """Make a window nothing but a shadow: one byte for how dark each pixel is.  Clicks go through it."""
    w, h = size
    pixels = bytearray(4 * w * h)
    pixels[3::4] = dark
    user32.SetWindowLongW(hwnd, -20, user32.GetWindowLongW(hwnd, -20) | 0x80000 | 0x20 | 0x80 | 0x8000000)    # layered, no clicks, no focus
    head = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), w, -h, 1, 32)
    bits, dc = ctypes.c_void_p(), gdi32.CreateCompatibleDC(None)
    bitmap = gdi32.CreateDIBSection(dc, ctypes.byref(head), 0, ctypes.byref(bits), None, 0)
    if not bitmap:
        gdi32.DeleteDC(dc)
        return False
    ctypes.memmove(bits, bytes(pixels), len(pixels))
    old = gdi32.SelectObject(dc, bitmap)
    done = user32.UpdateLayeredWindow(hwnd, None, None, ctypes.byref(wt.SIZE(w, h)), dc, ctypes.byref(wt.POINT(0, 0)), 0, b"\0\0\xff\1", 2)
    gdi32.SelectObject(dc, old)
    gdi32.DeleteObject(bitmap)
    gdi32.DeleteDC(dc)
    return bool(done)


class Shadow:
    """The soft shadow round a window of ours: a window of its own right behind it, that goes where it goes."""

    def __init__(self, owner, file, size, margin):
        self.owner, self.margin, self.shown = owner, margin, False
        self.win = tk.Toplevel(owner.master)
        self.win.withdraw()
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        w, h = size[0] + 2 * margin, size[1] + 2 * margin
        self.win.geometry(f"{w}x{h}")
        self.win.update_idletasks()
        with open(file, "rb") as f:
            self.works = shade(self.hwnd(self.win), (w, h), zlib.decompress(f.read()))
        for event in ("<Configure>", "<Map>", "<Unmap>"):
            owner.bind(event, self.follow, add="+")
        owner.bind("<Destroy>", self.gone, add="+")
        self.follow()

    @staticmethod
    def hwnd(window):
        return int(window.wm_frame(), 16)

    def follow(self, event=None):
        if event and event.widget is not self.owner or not self.works or not self.win.winfo_exists():
            return
        if not self.owner.winfo_viewable():
            self.win.withdraw()
            self.shown = False
            return
        self.win.geometry("+%d+%d" % (self.owner.winfo_x() - self.margin, self.owner.winfo_y() - self.margin))
        if not self.shown:
            self.win.deiconify()
            self.shown = True
        self.stay_behind()

    def stay_behind(self):
        """Whatever was lifted in between."""
        if self.shown:
            put_behind(self.hwnd(self.win), self.hwnd(self.owner))

    def gone(self, event):
        if event.widget is self.owner and self.win.winfo_exists():
            self.win.destroy()


class Shell(threading.Thread):
    """Hidden window on its own thread; reports to the app through `events`."""

    def __init__(self, icon_path, hotkeys, log):
        super().__init__(daemon=True)
        self.icon_path, self.hotkeys, self.log = icon_path, dict(hotkeys), log       # {name: "ctrl+alt+f"}
        self.names, self._wanted = list(hotkeys), {}
        self.events = queue.Queue()
        self.hwnd = None
        self.ready = threading.Event()

    def run(self):
        try:
            self._run()
        except Exception:
            self.log("shell thread: " + traceback.format_exc())
            self.ready.set()

    def _run(self):
        self._proc = WNDPROC(self._on_message)
        cls = WNDCLASS(lpfnWndProc=self._proc, lpszClassName=SHELL_CLASS)
        cls.hInstance = kernel32.GetModuleHandleW(None)
        user32.RegisterClassW(ctypes.byref(cls))
        self.hwnd = user32.CreateWindowExW(0, cls.lpszClassName, "Betta Tank", 0, 0, 0, 0, 0,
                                           None, None, cls.hInstance, None)
        self._taskbar_created = user32.RegisterWindowMessageW("TaskbarCreated")
        self._add_icon()
        for name in self.names:
            self._bind(name, self.hotkeys[name])
        self.ready.set()
        msg = wt.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

    def _data(self, flags):
        d = NOTIFYICONDATA(cbSize=ctypes.sizeof(NOTIFYICONDATA), hWnd=self.hwnd, uID=1, uFlags=flags)
        d.uCallbackMessage = WM_TRAY
        return d

    def _add_icon(self):
        d = self._data(1 | 2 | 4)                  # message, icon, tip
        d.hIcon = user32.LoadImageW(None, self.icon_path, 1, 0, 0, 0x10 | 0x40)
        d.szTip = "Betta Tank"
        shell32.Shell_NotifyIconW(0, ctypes.byref(d))

    def _bind(self, name, text):
        number = self.names.index(name) + 1
        user32.UnregisterHotKey(self.hwnd, number)
        parsed = parse_hotkey(text)
        ok = bool(parsed and user32.RegisterHotKey(self.hwnd, number, parsed[0] | 0x4000, parsed[1]))
        if ok:
            self.hotkeys[name] = text
        self.log(f"shortcut {text}: {'registered' if ok else 'NOT available'}")
        self.events.put(("bound", ok, text, name))

    def _on_message(self, hwnd, msg, wparam, lparam):
        if msg == WM_HOTKEY:
            if 0 < wparam <= len(self.names):
                self.events.put(("hotkey", self.names[wparam - 1]))
        elif msg == WM_TRAY and lparam in (0x202, 0x205):      # left / right button up
            self.events.put(("menu",))
        elif msg == WM_HELLO:
            self.events.put(("hello",))
        elif msg == WM_REBIND:
            name = self.names[wparam]
            old, new = self.hotkeys[name], self._wanted[name]
            self._bind(name, new)
            if self.hotkeys[name] != new:
                self._bind(name, old)
        elif msg == WM_STOP:
            shell32.Shell_NotifyIconW(2, ctypes.byref(self._data(0)))
            for number in range(1, len(self.names) + 1):
                user32.UnregisterHotKey(hwnd, number)
            user32.PostQuitMessage(0)
        elif msg == getattr(self, "_taskbar_created", None):
            self._add_icon()                        # Explorer restarted
        else:
            return user32.DefWindowProcW(hwnd, msg, wparam, lparam)
        return 0

    # -- called from the Tk thread
    def rebind(self, name, text):
        self._wanted[name] = text
        user32.PostMessageW(self.hwnd, WM_REBIND, self.names.index(name), 0)

    def notify(self, title, text):
        d = self._data(0x10)                       # balloon / toast
        d.szInfoTitle, d.szInfo = title, text
        shell32.Shell_NotifyIconW(1, ctypes.byref(d))

    def stop(self):
        user32.PostMessageW(self.hwnd, WM_STOP, 0, 0)
        self.join(timeout=2)
