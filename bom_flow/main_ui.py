"""Small UI helpers shared by the windows."""
import tkinter as tk

import theme


def dp(widget, px):
    """Scale pixels for Windows display scaling (125%, 150% ...)."""
    try:
        return int(round(px * widget.winfo_fpixels("1i") / 96.0))
    except tk.TclError:
        return px


def flat_button(parent, text, command, bg=theme.ORANGE, hover=theme.ORANGE_DARK,
                size=10, padx=18, pady=8):
    b = tk.Button(parent, text=text, command=command, bg=bg, fg=theme.WHITE,
                  activebackground=hover, activeforeground=theme.WHITE,
                  relief="flat", bd=0, cursor="hand2", padx=padx, pady=pady,
                  font=(theme.FONT, size, "bold"), disabledforeground="#B8C2CC")
    b.bind("<Enter>", lambda e: b["state"] == "normal" and b.configure(bg=hover))
    b.bind("<Leave>", lambda e: b.configure(bg=bg))
    return b
