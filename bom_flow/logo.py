"""Company logo (PNG files in the assets folder).

To change the logo, replace the PNG files in assets/:
    logo_login.png   - big logo on the login page (about 460 px wide)
    logo_header.png  - small logo in the main window bar (about 56 px high)
"""
import tkinter as tk

import theme
from config import COMPANY, resource_path


class LogoLabel(tk.Label):
    """Shows an image from assets/. Falls back to the company name if the file is missing."""

    def __init__(self, parent, filename, bg=theme.BG):
        try:
            self._img = tk.PhotoImage(file=resource_path("assets", filename))
            super().__init__(parent, image=self._img, bg=bg, bd=0, highlightthickness=0)
        except tk.TclError:
            super().__init__(parent, text=COMPANY, bg=bg, fg=theme.NAVY,
                             font=(theme.FONT, 20, "bold"))


def set_window_icon(window):
    """ET icon in the title bar / taskbar (assets/app_icon.ico, fallback app_icon.png)."""
    try:
        window.iconbitmap(resource_path("assets", "app_icon.ico"))
    except tk.TclError:
        try:
            img = tk.PhotoImage(file=resource_path("assets", "app_icon.png"))
            window.iconphoto(True, img)
            window._icon_ref = img
        except tk.TclError:
            pass
