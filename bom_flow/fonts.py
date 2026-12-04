"""Satoshi font loader.

Put the Satoshi font files (.ttf or .otf, e.g. Satoshi-Regular, Satoshi-Medium,
Satoshi-Bold) in  assets/fonts/ . They are loaded for this app only - nothing is
installed on the PC. If Satoshi is already installed on Windows, that works too.
If it is not found, the app falls back to Segoe UI.
"""
import glob
import os
import sys
import tkinter.font as tkfont

import theme
from config import resource_path

FALLBACK = "Segoe UI"


def setup():
    """Call once at start-up, before any window is created."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        FR_PRIVATE = 0x10
        folder = resource_path("assets", "fonts")
        paths = []
        for ext in ("ttf", "otf"):
            paths += glob.glob(os.path.join(folder, "**", "*." + ext), recursive=True)
        for path in paths:
            ctypes.windll.gdi32.AddFontResourceExW(path, FR_PRIVATE, 0)
    except Exception:
        pass


def apply(root):
    """Call right after creating a Tk window: picks Satoshi (or the fallback) as the app font."""
    try:
        families = set(tkfont.families(root))
    except Exception:
        families = set()
    match = [f for f in sorted(families) if f.lower().startswith("satoshi")]
    if "Satoshi" in families:
        theme.FONT = "Satoshi"
    elif match:
        theme.FONT = match[0]
    else:
        theme.FONT = FALLBACK
    for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont",
                 "TkCaptionFont", "TkSmallCaptionFont", "TkIconFont", "TkTooltipFont",
                 "TkFixedFont"):
        try:
            tkfont.nametofont(name).configure(family=theme.FONT)
        except Exception:
            pass