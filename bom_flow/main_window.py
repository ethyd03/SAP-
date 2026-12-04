"""Main window: Home (2 big buttons)  ->  BOM view in SAP Business One layout."""
import queue
import threading
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk, messagebox

import fonts
import theme
from config import APP_NAME, APP_SUBTITLE, RECEIVER_HOST, RECEIVER_PORT
from logo import LogoLabel, set_window_icon
from main_ui import dp, flat_button
from receiver import incoming
from sap_backend.bom_tree import parse_table
from sap_backend.settings import load_settings
from sap_backend.apply import apply_plan, summary_text
from sap_backend.client import SapClient
from sap_backend.plan import build_plan
from solidworks_import import HAVE_SW, import_from_solidworks


def _clean(value):
    """Cell text exactly as in the drawing, only line breaks / extra spaces tidied."""
    return " ".join(str(value).split())


class BomApp(tk.Tk):
    def __init__(self, username, receiver_ok):
        super().__init__()
        fonts.apply(self)
        set_window_icon(self)
        self.username = username
        self.logout_requested = False
        self.bom = None                       # BomTree of the imported drawing
        self._progress = ""                   # status text from background SAP work
        self._busy = False
        self._bg_result = queue.Queue()

        self.title(f"{APP_NAME} - {APP_SUBTITLE}")
        self.geometry("1200x700")
        self.minsize(900, 560)
        self.configure(bg=theme.BG)
        try:
            self.state("zoomed")
        except tk.TclError:
            pass

        self._style()
        self._build_header()
        self._build_status(receiver_ok)
        self.body = tk.Frame(self, bg=theme.BG)
        self.body.pack(fill="both", expand=True)
        self._build_home()
        self._build_bom_view()
        self._build_busy_overlay()

        self._timers = [self.after(100, self._poll_background),
                        self.after(500, self._poll_incoming)]

    def destroy(self):
        for t in getattr(self, "_timers", []):
            try:
                self.after_cancel(t)
            except tk.TclError:
                pass
        super().destroy()

    # ================================================================ layout
    def _style(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure("Treeview", background=theme.WHITE, fieldbackground=theme.WHITE,
                    foreground=theme.NAVY, rowheight=dp(self, 28), font=(theme.FONT, 10),
                    bordercolor=theme.BORDER, borderwidth=0)
        s.configure("Treeview.Heading", background=theme.NAVY, foreground=theme.WHITE,
                    font=(theme.FONT, 10, "bold"), relief="flat", padding=7)
        s.map("Treeview.Heading", background=[("active", theme.NAVY_LIGHT)])
        s.map("Treeview", background=[("selected", theme.ORANGE)],
              foreground=[("selected", theme.WHITE)])

    def _build_header(self):
        bar = tk.Frame(self, bg=theme.BG)
        bar.pack(fill="x")
        LogoLabel(bar, "logo_header.png", bg=theme.BG).pack(side="left", padx=(14, 12), pady=6)
        tk.Frame(bar, bg=theme.BORDER, width=1).pack(side="left", fill="y", pady=12)
        tk.Label(bar, text=APP_NAME, bg=theme.BG, fg=theme.NAVY,
                 font=(theme.FONT, 15, "bold")).pack(side="left", padx=(12, 0))
        tk.Label(bar, text=f"  {APP_SUBTITLE}", bg=theme.BG, fg=theme.MUTED,
                 font=(theme.FONT, 11)).pack(side="left")
        flat_button(bar, "Logout", self.logout, bg=theme.NAVY, hover=theme.NAVY_LIGHT
                    ).pack(side="right", padx=14)
        tk.Label(bar, text=f"User: {self.username}", bg=theme.ORANGE, fg=theme.WHITE, padx=14, pady=5,
                 font=(theme.FONT, 10)).pack(side="right", padx=6)
        tk.Frame(self, bg=theme.ORANGE, height=3).pack(fill="x")

    def _build_status(self, receiver_ok):
        rx = (f"listening on {RECEIVER_HOST}:{RECEIVER_PORT}" if receiver_ok
              else f"port {RECEIVER_PORT} busy - SolidWorks button disabled")
        self.status = tk.StringVar(value=f"Ready  |  receiver {rx}")
        tk.Label(self, textvariable=self.status, bg=theme.NAVY_DARK, fg="#C9CFE6",
                 anchor="w", padx=12, pady=5, font=(theme.FONT, 9)
                 ).pack(fill="x", side="bottom")

    # ---------------------------------------------------------------- home
    def _build_home(self):
        self.home = tk.Frame(self.body, bg=theme.BG)
        self.home.place(relx=0, rely=0, relwidth=1, relheight=1)

        center = tk.Frame(self.home, bg=theme.BG)
        center.place(relx=0.5, rely=0.46, anchor="center")

        tk.Label(center, text="What would you like to do?", bg=theme.BG, fg=theme.NAVY,
                 font=(theme.FONT, 24, "bold")).pack()
        tk.Label(center, bg=theme.BG, fg=theme.MUTED, font=(theme.FONT, 12),
                 text="Open a drawing in SolidWorks, import its BOM, "
                      "then export it to SAP Business One."
                 ).pack(pady=(6, 36))

        row = tk.Frame(center, bg=theme.BG)
        row.pack()
        self._big_button(row, "Import from SolidWorks", "Read the BOM of the open drawing",
                         theme.ORANGE, theme.ORANGE_DARK, self.import_bom
                         ).pack(side="left", padx=18)
        self._big_button(row, "Export to SAP", "Send the BOM to SAP Business One",
                         theme.NAVY, theme.NAVY_LIGHT, self.export_sap
                         ).pack(side="left", padx=18)

        self.home_hint = tk.Label(center, text="", bg=theme.BG, fg=theme.ERROR,
                                  font=(theme.FONT, 11, "bold"))
        self.home_hint.pack(pady=(26, 0))

    def _big_button(self, parent, title, subtitle, bg, hover, command):
        """Large card-style button: title + one line of text."""
        f = tk.Frame(parent, bg=bg, cursor="hand2", width=dp(self, 380), height=dp(self, 200))
        f.pack_propagate(False)
        t = tk.Label(f, text=title, bg=bg, fg=theme.WHITE, cursor="hand2",
                     font=(theme.FONT, 18, "bold"))
        t.pack(expand=True, anchor="s", pady=(0, 4))
        s = tk.Label(f, text=subtitle, bg=bg, fg="#F3E2D3" if bg == theme.ORANGE else "#C5CAE0",
                     cursor="hand2", font=(theme.FONT, 11))
        s.pack(expand=True, anchor="n", pady=(4, 0))
        parts = (f, t, s)

        def paint(color):
            for w in parts:
                w.configure(bg=color)
        for w in parts:
            w.bind("<Enter>", lambda e: paint(hover))
            w.bind("<Leave>", lambda e: paint(bg))
            w.bind("<Button-1>", lambda e: command())
        return f

    # ---------------------------------------------------------------- BOM view
    def _build_bom_view(self):
        self.view = tk.Frame(self.body, bg=theme.BG)          # shown after import

        # SAP-style header card
        card = tk.Frame(self.view, bg=theme.WHITE, highlightthickness=1,
                        highlightbackground=theme.BORDER)
        card.pack(fill="x", padx=14, pady=(14, 0))
        tk.Frame(card, bg=theme.ORANGE, width=5).pack(side="left", fill="y")
        inner = tk.Frame(card, bg=theme.WHITE, padx=16, pady=10)
        inner.pack(side="left", fill="x", expand=True)
        tk.Label(inner, text="Bill of Materials", bg=theme.WHITE, fg=theme.NAVY,
                 font=(theme.FONT, 13, "bold")).grid(row=0, column=0, sticky="w", columnspan=4)
        self._hdr_vars = {}
        for col, (label, key) in enumerate([("Top Item", "root"), ("Assemblies", "asm"),
                                            ("Rows in BOM", "rows")]):
            tk.Label(inner, text=label, bg=theme.WHITE, fg=theme.MUTED,
                     font=(theme.FONT, 9)).grid(row=1, column=col, sticky="w", pady=(6, 0), padx=(0, 56))
            v = tk.StringVar(value="-")
            self._hdr_vars[key] = v
            tk.Label(inner, textvariable=v, bg=theme.WHITE, fg=theme.NAVY,
                     font=(theme.FONT, 11, "bold")).grid(row=2, column=col, sticky="w",
                                                         padx=(0, 56))

        bottom = tk.Frame(self.view, bg=theme.BG, padx=14, pady=12)
        bottom.pack(side="bottom", fill="x")                     # packed first so it never scrolls away
        tk.Label(bottom, text="Check the BOM, then press OK to go back and export it to SAP.",
                 bg=theme.BG, fg=theme.MUTED, font=(theme.FONT, 10)).pack(side="left")
        flat_button(bottom, "OK", self._back_home, padx=46, pady=9, size=11).pack(side="right")

        frame = tk.Frame(self.view, bg=theme.BG, padx=14, pady=12)
        frame.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(frame, show="headings", selectmode="browse")
        vsb = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        self.tree.tag_configure("alt", background=theme.ORANGE_TINT)

    # ---------------------------------------------------------------- busy message
    def _build_busy_overlay(self):
        self.busy = tk.Frame(self.body, bg=theme.BG)
        box = tk.Frame(self.busy, bg=theme.WHITE, padx=60, pady=34, highlightthickness=1,
                       highlightbackground=theme.BORDER)
        box.place(relx=0.5, rely=0.5, anchor="center")
        tk.Frame(box, bg=theme.ORANGE, height=4).pack(fill="x", pady=(0, 22))
        self.busy_text = tk.StringVar()
        tk.Label(box, textvariable=self.busy_text, bg=theme.WHITE, fg=theme.NAVY,
                 font=(theme.FONT, 13, "bold")).pack()
        tk.Label(box, text="Please wait...", bg=theme.WHITE, fg=theme.MUTED,
                 font=(theme.FONT, 10)).pack(pady=(6, 0))

    def _show_busy(self, text):
        self._busy = True
        self.busy_text.set(text)
        self.busy.place(relx=0, rely=0, relwidth=1, relheight=1)
        self.busy.lift()
        self.update_idletasks()

    def _hide_busy(self):
        self._busy = False
        self.busy.place_forget()

    # ================================================================ data
    def set_bom(self, headers, rows, drawing=""):
        """Show the drawing's BOM table exactly as it is (same columns, same values, CSV style).
        Behind the scenes it is also analysed (assemblies + components) for the SAP export."""
        headers = [_clean(h) for h in headers]
        rows = [[_clean(c) for c in r] for r in rows if any(_clean(c) for c in r)]
        bom = parse_table(headers, rows, drawing)
        if bom.line_count() == 0:
            raise ValueError("No component lines were found in this BOM.")
        self.bom = bom

        self._hdr_vars["root"].set(bom.root or "-")
        self._hdr_vars["asm"].set(str(len(bom.parent_codes)))
        self._hdr_vars["rows"].set(str(len(rows)))

        # columns are the drawing's own columns (ids c0, c1, ... so repeated titles are fine)
        ids = [f"c{i}" for i in range(len(headers))]
        self.tree.delete(*self.tree.get_children())
        self.tree["columns"] = ids
        measure = tkfont.Font(family=theme.FONT, size=10).measure
        for i, (cid, title) in enumerate(zip(ids, headers)):
            longest = max([measure(title) + 16] + [measure(r[i]) for r in rows if i < len(r)])
            self.tree.heading(cid, text=title, anchor="w")
            self.tree.column(cid, width=max(dp(self, 60), min(longest + 28, dp(self, 460))),
                             minwidth=dp(self, 40), anchor="w", stretch=(i == len(ids) - 1))
        for n, r in enumerate(rows):
            r = r + [""] * (len(ids) - len(r))
            self.tree.insert("", "end", values=r[:len(ids)], tags=("alt",) if n % 2 else ())

        self.view.place(relx=0, rely=0, relwidth=1, relheight=1)
        self.view.lift()

    # ================================================================ actions
    def logout(self):
        if self._busy:
            return
        self.logout_requested = True
        self.destroy()

    def _run_bg(self, func, on_ok, on_err):
        """Run func in a background thread so the window never freezes."""
        def worker():
            try:
                self._bg_result.put((on_ok, func(), None))
            except Exception as e:                      # noqa: BLE001
                self._bg_result.put((on_err, None, e))
        threading.Thread(target=worker, daemon=True).start()

    def _poll_background(self):
        try:
            while True:
                cb, result, err = self._bg_result.get_nowait()
                cb(err if err is not None else result)
        except queue.Empty:
            pass
        if self._busy and self._progress:
            self.busy_text.set(self._progress)
        self._timers[0] = self.after(100, self._poll_background)

    # ---- import
    def import_bom(self):
        if self._busy:
            return
        if not HAVE_SW:
            messagebox.showerror("SolidWorks", "pywin32 is not installed.\n"
                                 "Run:  pip install pywin32")
            return
        self.status.set("Connecting to SolidWorks...")
        self._show_busy("Reading BOM from SolidWorks...")
        self._run_bg(lambda: import_from_solidworks(""), self._import_ok, self._import_err)

    def _import_ok(self, result):
        headers, rows, name = result
        self._hide_busy()
        try:
            self.set_bom(headers, rows, name)
        except ValueError as e:
            self.status.set("Import failed")
            messagebox.showerror("Import error", str(e))
            return
        self.status.set(f"Imported {self.bom.line_count()} BOM lines "
                        f"({len(self.bom.parent_codes)} assemblies) from {name}. Press OK to continue.")

    def _import_err(self, err):
        self._hide_busy()
        self.status.set("Import failed")
        messagebox.showerror("Import error", str(err))

    # ---- OK button on the BOM screen -> back to Home
    def _back_home(self):
        self.view.place_forget()
        if self.bom:
            self.status.set(f"BOM of {self.bom.root} is ready - click Export to SAP.")

    # ---- export:  check SAP -> (confirm if existing BOMs change) -> apply -> "Exported" popup
    def export_sap(self):
        if self._busy:
            return
        if not self.bom:
            self.home_hint.configure(text="Import a BOM from SolidWorks first.")
            self.after(3000, lambda: self.home_hint.configure(text=""))
            self.status.set("Nothing to export yet - import a BOM first.")
            return
        self._progress = ""
        self.status.set("Checking SAP...")
        self._show_busy("Checking SAP...")
        self._run_bg(self._export_check, self._export_checked, self._export_error)

    def _export_check(self):                                     # background thread
        settings = load_settings()
        client = SapClient(settings)
        try:
            client.login()
            plan = build_plan(client, self.bom, settings.warehouse_code,
                              progress=lambda text: setattr(self, "_progress", text))
        except Exception:
            client.logout()
            raise
        return client, plan

    def _export_checked(self, result):
        client, plan = result
        self._hide_busy()
        if not plan.has_changes:
            self._logout_later(client)
            self.status.set("SAP is already up to date.")
            messagebox.showinfo("Export to SAP", "SAP already has this BOM.\n"
                                "Nothing needed to be exported.")
            return
        updates = plan.update_lines()
        if updates:                                              # existing BOMs would be changed
            shown = "\n".join("   " + line for line in updates[:12])
            more = f"\n   ... and {len(updates) - 12} more" if len(updates) > 12 else ""
            if not messagebox.askyesno(
                    "Export to SAP",
                    "These BOMs already exist in SAP and will be changed:\n\n"
                    f"{shown}{more}\n\n"
                    "The old version of each is saved in the change log.\n"
                    "Continue with the export?"):
                self._logout_later(client)
                self.status.set("Export cancelled - nothing was changed.")
                return
        self._progress = ""
        self.status.set("Sending to SAP...")
        self._show_busy("Sending BOM to SAP Business One...")
        self._run_bg(lambda: apply_plan(client, plan),
                     lambda results: self._export_finished(client, plan, results),
                     self._export_error)

    def _export_finished(self, client, plan, results):
        self._hide_busy()
        self._logout_later(client)
        done, failed, warned = summary_text(plan, results)
        if not failed and not warned:
            self.status.set("Exported to SAP.")
            messagebox.showinfo("Export to SAP",
                                "Exported to SAP successfully.\n\n" + "\n".join(done))
            return
        details = "\n".join(f"   {r.parent} {r.item}: {r.text}"
                            for r in (failed + warned)[:10])
        self.status.set(f"Export finished with {len(failed)} failed, {len(warned)} warning(s).")
        if failed:
            messagebox.showerror("Export to SAP",
                                 f"Export finished, but {len(failed)} step(s) FAILED:\n\n"
                                 f"{details}\n\nEverything else was exported.")
        else:
            messagebox.showwarning("Export to SAP",
                                   "Exported to SAP, with warnings:\n\n" + details)

    def _export_error(self, err):
        self._hide_busy()
        self.status.set("Export to SAP failed.")
        messagebox.showerror("Export to SAP", str(err))

    @staticmethod
    def _logout_later(client):
        threading.Thread(target=client.logout, daemon=True).start()

    # ---- BOM sent by the SolidWorks add-in button
    def _poll_incoming(self):
        try:
            while True:
                item = incoming.get_nowait()
                try:
                    self.set_bom(item["headers"], item["rows"], item["drawing"])
                except ValueError as e:
                    self.status.set(f"Received BOM could not be used: {e}")
                    continue
                self.status.set(f"Received from SolidWorks: {item['drawing']} "
                                f"({self.bom.line_count()} lines)")
                self.deiconify()
                self.lift()
        except queue.Empty:
            pass
        self._timers[1] = self.after(500, self._poll_incoming)