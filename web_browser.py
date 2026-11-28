import os
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

import pygame
from cefpython3 import cefpython as cef  # type: ignore


class EmbeddedBrowser:
    """Navigateur CEF rendu dans une surface Pygame."""

    def __init__(self, width, height):
        self.width = width
        self.height = height
        self.parent_window_handle = 0
        self.browser = None
        self._frame_lock = threading.Lock()
        self._frame_data = None
        self._frame_version = 0
        self._surface_version = -1
        self._surface = None
        self._closed = threading.Event()
        self._render_handler = BrowserRenderHandler(self)
        self._initialized = False
        local_app_data = os.environ.get("LOCALAPPDATA", str(Path.home()))
        cache_path = os.path.join(
            local_app_data, "Engineer's Notebook", "cef-cache"
        )
        os.makedirs(cache_path, exist_ok=True)
        settings = {
            "windowless_rendering_enabled": True,
            "root_cache_path": cache_path,
            "context_menu": {"enabled": True},
            "log_file": os.path.join(cache_path, "debug.log"),
            "log_severity": cef.LOGSEVERITY_WARNING,
        }
        switches = {
            "disable-gpu": "",
            "disable-gpu-compositing": "",
        }
        if not cef.Initialize(settings=settings, switches=switches):
            raise RuntimeError(
                "Impossible d'initialiser CEF "
                f"(code {cef.GetExitCode()})."
            )
        self._initialized = True

    @property
    def cef(self):
        return cef

    def show(self, url):
        if self.browser is None:
            window_info = cef.WindowInfo()
            window_info.SetAsOffscreen(self.parent_window_handle)
            self.browser = cef.CreateBrowserSync(
                window_info=window_info,
                settings={"windowless_frame_rate": 30},
                url=self._normalize_url(url),
            )
            if self.browser is None:
                raise RuntimeError("CEF n'a pas pu creer le navigateur.")
            self.browser.SetClientHandler(self._render_handler)
            self.browser.SetFocus(True)
            self.browser.WasResized()
            return

        self.browser.WasHidden(False)
        self.browser.WasResized()
        self.browser.SetFocus(True)

    def set_parent_window(self, window_handle):
        self.parent_window_handle = int(window_handle or 0)

    def hide(self):
        if self.browser is not None:
            self.browser.WasHidden(True)

    def pump_messages(self):
        if self._initialized:
            cef.MessageLoopWork()

    def get_surface(self):
        with self._frame_lock:
            frame_version = self._frame_version
            frame_data = self._frame_data

        if frame_data is None:
            return None
        if frame_version != self._surface_version:
            width, height, pixels = frame_data
            self._surface = pygame.image.frombytes(
                pixels, (width, height), "RGBA"
            )
            self._surface_version = frame_version
        return self._surface

    def navigate(self, url):
        normalized_url = self._normalize_url(url)
        if self.browser is not None:
            self.browser.LoadUrl(normalized_url)
        return normalized_url

    def current_url(self):
        return self.browser.GetUrl() if self.browser is not None else ""

    def go_back(self):
        if self.browser is not None and self.browser.CanGoBack():
            self.browser.GoBack()

    def go_forward(self):
        if self.browser is not None and self.browser.CanGoForward():
            self.browser.GoForward()

    def reload(self):
        if self.browser is not None:
            self.browser.Reload()

    def set_focus(self, focused):
        if self.browser is not None:
            self.browser.SetFocus(focused)

    def send_key_event(self, event):
        if self.browser is not None:
            self.browser.SendKeyEvent(event)

    def send_text_input(self, text):
        if self.browser is None:
            return
        for character in text:
            encoded = character.encode("utf-16-le")
            for index in range(0, len(encoded), 2):
                code_unit = int.from_bytes(encoded[index:index + 2], "little")
                self.browser.SendKeyEvent(
                    {
                        "type": cef.KEYEVENT_CHAR,
                        "windows_key_code": code_unit,
                        "character": code_unit,
                        "unmodified_character": code_unit,
                        "modifiers": cef.EVENTFLAG_NONE,
                    }
                )

    def send_mouse_click(self, position, button, mouse_up):
        if self.browser is None:
            return
        cef_button = {
            1: cef.MOUSEBUTTON_LEFT,
            2: cef.MOUSEBUTTON_MIDDLE,
            3: cef.MOUSEBUTTON_RIGHT,
        }.get(button)
        if cef_button is not None:
            self.browser.SendMouseClickEvent(
                position[0], position[1], cef_button, mouse_up, 1
            )

    def send_mouse_move(self, position):
        if self.browser is not None:
            self.browser.SendMouseMoveEvent(position[0], position[1], False)

    def send_mouse_wheel(self, x, y, delta_x, delta_y):
        if self.browser is not None:
            self.browser.SendMouseWheelEvent(x, y, delta_x, delta_y)

    def shutdown(self):
        if not self._initialized:
            return
        if self.browser is not None:
            self.browser.CloseBrowser(True)
            deadline = time.monotonic() + 10
            while not self._closed.is_set():
                cef.MessageLoopWork()
                if time.monotonic() >= deadline:
                    raise RuntimeError("CEF n'a pas ferme le navigateur a temps.")
                time.sleep(0.01)
            self.browser = None
        cef.Shutdown()
        self._initialized = False

    @staticmethod
    def _normalize_url(url):
        url = url.strip()
        if not url:
            return "https://duckduckgo.com/"
        if not urlparse(url).scheme:
            url = "https://" + url
        if urlparse(url).scheme not in ("http", "https"):
            raise ValueError("Seules les adresses HTTP et HTTPS sont acceptees.")
        return url


class BrowserRenderHandler:
    """Callbacks CEF limites au rendu et a la fermeture du navigateur."""

    def __init__(self, browser_app):
        self.browser_app = browser_app

    def GetViewRect(self, browser, rect_out):
        rect_out.extend(
            [0, 0, self.browser_app.width, self.browser_app.height]
        )
        return True

    def OnPaint(
        self, browser, element_type, dirty_rects, paint_buffer, width, height
    ):
        if element_type != cef.PET_VIEW:
            return

        frame_data = paint_buffer.GetBytes(
            mode="rgba", origin="top-left"
        )
        with self.browser_app._frame_lock:
            self.browser_app._frame_data = (width, height, frame_data)
            self.browser_app._frame_version += 1

    def OnBeforeClose(self, browser):
        self.browser_app._closed.set()