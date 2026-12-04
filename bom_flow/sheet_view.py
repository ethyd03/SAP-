"""Read-only Excel-style sheet: column letters, row numbers, grid lines, cell selection.

Row 1 holds the column titles of the drawing's BOM table, the next rows hold the BOM rows
exactly as they are in the drawing. Click a cell to see its text in the bar at the top
(like Excel's formula bar); arrow keys move, Ctrl+C copies the cell.
"""
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

import theme
from main_ui import dp

GRID = "#D4D7DE"
HEAD_BG = "#EDEFF3"
HEAD_FG = "#4A5163"
HEAD_SEL_BG = "#F9D9BF"


def col_letters(index):
    """0 -> A, 25 -> Z, 26 -> AA ..."""
    name, n = "", index + 1
    while n:
        n, rem = divmod(n - 1, 26)
        name = chr(65 + rem) + name
    return name


class SheetView(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=theme.BG)
        self.font = tkfont.Font(family=theme.FONT, size=10)
        self.font_bold = tkfont.Font(family=theme.FONT, size=10, weight="bold")
        self.row_h = dp(self, 26)
        self.pad = dp(self, 9)
        self.cells = []                      # row 0 = titles
        self.col_x = [0]
        self.rowhdr_w = dp(self, 46)
        self.sel = None

        # ---- formula bar (name box + cell text)
        bar = tk.Frame(self, bg=theme.WHITE, highlightthickness=1, highlightbackground=GRID)
        bar.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 6))
        self.name_var, self.value_var = tk.StringVar(value=""), tk.StringVar(value="")
        tk.Label(bar, textvariable=self.name_var, width=7, bg=HEAD_BG, fg=HEAD_FG,
                 font=(theme.FONT, 10, "bold")).pack(side="left", ipady=5)
        tk.Frame(bar, bg=GRID, width=1).pack(side="left", fill="y")
        tk.Label(bar, textvariable=self.value_var, anchor="w", bg=theme.WHITE, fg=theme.NAVY,
                 font=(theme.FONT, 10)).pack(side="left", fill="x", expand=True, padx=10)

        # ---- canvases: corner, column letters, row numbers, cells
        self.corner = tk.Canvas(self, bg=HEAD_BG, height=self.row_h, width=self.rowhdr_w,
                                highlightthickness=0)
        self.colhdr = tk.Canvas(self, bg=HEAD_BG, height=self.row_h, highlightthickness=0)
        self.rowhdr = tk.Canvas(self, bg=HEAD_BG, width=self.rowhdr_w, highlightthickness=0)
        self.body = tk.Canvas(self, bg=theme.WHITE, highlightthickness=1,
                              highlightbackground=GRID, highlightcolor=GRID, takefocus=1)
        self.vsb = ttk.Scrollbar(self, orient="vertical", command=self._yview)
        self.hsb = ttk.Scrollbar(self, orient="horizontal", command=self._xview)
        self.body.configure(xscrollcommand=self.hsb.set, yscrollcommand=self.vsb.set)

        self.corner.grid(row=1, column=0, sticky="nsew")
        self.colhdr.grid(row=1, column=1, sticky="ew")
        self.rowhdr.grid(row=2, column=0, sticky="ns")
        self.body.grid(row=2, column=1, sticky="nsew")
        self.vsb.grid(row=2, column=2, sticky="ns")
        self.hsb.grid(row=3, column=1, sticky="ew")
        self.columnconfigure(1, weight=1)
        self.rowconfigure(2, weight=1)

        self.body.bind("<Button-1>", self._click)
        for key, d in (("Up", (-1, 0)), ("Down", (1, 0)), ("Left", (0, -1)), ("Right", (0, 1))):
            self.body.bind(f"<{key}>", lambda e, d=d: self._move(*d))
        self.body.bind("<Control-c>", self._copy)
        for w in (self.body, self.rowhdr, self.colhdr):
            w.bind("<MouseWheel>", self._wheel)
            w.bind("<Button-4>", lambda e: self._yview("scroll", -3, "units"))
            w.bind("<Button-5>", lambda e: self._yview("scroll", 3, "units"))

    # ------------------------------------------------------------ scrolling
    def _xview(self, *args):
        self.body.xview(*args)
        self.colhdr.xview(*args)

    def _yview(self, *args):
        self.body.yview(*args)
        self.rowhdr.yview(*args)

    def _wheel(self, e):
        step = -3 if e.delta > 0 else 3
        if e.state & 0x1:                                    # Shift = sideways
            self._xview("scroll", step, "units")
        else:
            self._yview("scroll", step, "units")

    # ------------------------------------------------------------ data
    def set_data(self, headers, rows):
        ncols = max([len(headers)] + [len(r) for r in rows])
        self.cells = [list(headers) + [""] * (ncols - len(headers))]
        self.cells += [list(r) + [""] * (ncols - len(r)) for r in rows]

        widths = []
        for c in range(ncols):
            w = max(self.font_bold.measure(self.cells[0][c]),
                    max((self.font.measure(r[c]) for r in self.cells[1:]), default=0))
            widths.append(max(dp(self, 70), min(w + 2 * self.pad + dp(self, 4), dp(self, 380))))
        self.col_x = [0]
        for w in widths:
            self.col_x.append(self.col_x[-1] + w)
        self.rowhdr_w = max(dp(self, 46), self.font_bold.measure(str(len(self.cells))) + 2 * self.pad)
        self.corner.configure(width=self.rowhdr_w)
        self.rowhdr.configure(width=self.rowhdr_w)
        self._draw()
        self._xview("moveto", 0)
        self._yview("moveto", 0)
        self.select(1 if len(self.cells) > 1 else 0, 0)

    def _fit(self, text, width):
        if self.font.measure(text) <= width:
            return text
        lo, hi = 0, len(text)
        while lo < hi:                                       # longest prefix that fits with "..."
            mid = (lo + hi + 1) // 2
            if self.font.measure(text[:mid] + "...") <= width:
                lo = mid
            else:
                hi = mid - 1
        return text[:lo] + "..."

    def _draw(self):
        for cv in (self.body, self.colhdr, self.rowhdr, self.corner):
            cv.delete("all")
        nrows, ncols = len(self.cells), len(self.cells[0])
        w_all, h_all, rh = self.col_x[-1], len(self.cells) * self.row_h, self.row_h
        self.body.configure(scrollregion=(0, 0, w_all, h_all))
        self.colhdr.configure(scrollregion=(0, 0, w_all, rh))
        self.rowhdr.configure(scrollregion=(0, 0, self.rowhdr_w, h_all))

        self.body.create_rectangle(0, 0, w_all, rh, fill=theme.ORANGE_TINT, outline="")   # row 1 = titles
        for r in range(1, nrows + 1):
            self.body.create_line(0, r * rh, w_all, r * rh, fill=GRID)
        for x in self.col_x[1:]:
            self.body.create_line(x, 0, x, h_all, fill=GRID)
        for r, row in enumerate(self.cells):
            for c, text in enumerate(row):
                if text:
                    self.body.create_text(
                        self.col_x[c] + self.pad, r * rh + rh / 2, anchor="w",
                        text=self._fit(text, self.col_x[c + 1] - self.col_x[c] - 2 * self.pad),
                        font=self.font_bold if r == 0 else self.font, fill=theme.NAVY)

        for c in range(ncols):
            x0, x1 = self.col_x[c], self.col_x[c + 1]
            self.colhdr.create_rectangle(x0, 0, x1, rh, fill=HEAD_BG, outline=GRID, tags=(f"ch{c}",))
            self.colhdr.create_text((x0 + x1) / 2, rh / 2, text=col_letters(c), fill=HEAD_FG,
                                    font=self.font_bold, tags=(f"cht{c}",))
        for r in range(nrows):
            self.rowhdr.create_rectangle(0, r * rh, self.rowhdr_w, (r + 1) * rh, fill=HEAD_BG,
                                         outline=GRID, tags=(f"rh{r}",))
            self.rowhdr.create_text(self.rowhdr_w / 2, r * rh + rh / 2, text=str(r + 1),
                                    fill=HEAD_FG, font=self.font, tags=(f"rht{r}",))
        self.sel = None

    # ------------------------------------------------------------ selection
    def select(self, r, c):
        if not self.cells:
            return
        r, c = max(0, min(r, len(self.cells) - 1)), max(0, min(c, len(self.cells[0]) - 1))
        if self.sel:
            pr, pc = self.sel
            self.colhdr.itemconfigure(f"ch{pc}", fill=HEAD_BG)
            self.colhdr.itemconfigure(f"cht{pc}", fill=HEAD_FG)
            self.rowhdr.itemconfigure(f"rh{pr}", fill=HEAD_BG)
            self.rowhdr.itemconfigure(f"rht{pr}", fill=HEAD_FG)
        self.sel = (r, c)
        self.body.delete("sel")
        rh = self.row_h
        self.body.create_rectangle(self.col_x[c] + 1, r * rh + 1, self.col_x[c + 1] - 1,
                                   (r + 1) * rh - 1, outline=theme.ORANGE, width=2, tags=("sel",))
        self.colhdr.itemconfigure(f"ch{c}", fill=HEAD_SEL_BG)
        self.colhdr.itemconfigure(f"cht{c}", fill=theme.ORANGE_DARK)
        self.rowhdr.itemconfigure(f"rh{r}", fill=HEAD_SEL_BG)
        self.rowhdr.itemconfigure(f"rht{r}", fill=theme.ORANGE_DARK)
        self.name_var.set(f"{col_letters(c)}{r + 1}")
        self.value_var.set(self.cells[r][c])
        self._see(r, c)

    def _see(self, r, c):
        vw, vh = self.body.winfo_width(), self.body.winfo_height()
        if vw <= 1 or vh <= 1:
            return
        left, top = self.body.canvasx(0), self.body.canvasy(0)
        x0, x1, y0, y1 = self.col_x[c], self.col_x[c + 1], r * self.row_h, (r + 1) * self.row_h
        if x0 < left:
            self._xview("moveto", x0 / self.col_x[-1])
        elif x1 > left + vw:
            self._xview("moveto", (x1 - vw) / self.col_x[-1])
        if y0 < top:
            self._yview("moveto", y0 / (len(self.cells) * self.row_h))
        elif y1 > top + vh:
            self._yview("moveto", (y1 - vh) / (len(self.cells) * self.row_h))

    def _click(self, e):
        self.body.focus_set()
        x, y = self.body.canvasx(e.x), self.body.canvasy(e.y)
        if not self.cells or x >= self.col_x[-1] or y >= len(self.cells) * self.row_h:
            return
        c = max(i for i in range(len(self.col_x) - 1) if self.col_x[i] <= x)
        self.select(int(y // self.row_h), c)

    def _move(self, dr, dc):
        if self.sel:
            self.select(self.sel[0] + dr, self.sel[1] + dc)
        return "break"

    def _copy(self, _e=None):
        if self.sel:
            self.clipboard_clear()
            self.clipboard_append(self.cells[self.sel[0]][self.sel[1]])
        return "break"