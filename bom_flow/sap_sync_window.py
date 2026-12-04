"""Export to SAP window:  1. check SAP  ->  2. preview every change  ->  3. apply  ->  4. results."""
import queue
import threading
import tkinter as tk
from tkinter import ttk

import theme
from main_ui import dp, flat_button
from sap_backend.apply import apply_plan
from sap_backend.client import SapClient
from sap_backend.plan import build_plan
from sap_backend.settings import load_settings

COLUMNS = [("parent", "Parent Item", 150), ("action", "Action", 120),
           ("item", "Item No.", 150), ("detail", "Details", 560)]


class SapSyncWindow(tk.Toplevel):
    def __init__(self, master, bom, on_done=None):
        super().__init__(master)
        self.bom = bom
        self.on_done = on_done
        self.client = None
        self.plan = None
        self.applied = False
        self._busy = True
        self._q = queue.Queue()

        self.title("Export to SAP Business One")
        self.configure(bg=theme.BG)
        self.minsize(900, 520)
        w, h = dp(self, 1060), dp(self, 640)
        x = master.winfo_rootx() + max(0, (master.winfo_width() - w) // 2)
        y = master.winfo_rooty() + max(0, (master.winfo_height() - h) // 2)
        self.geometry(f"{w}x{h}+{x}+{y}")
        self.transient(master)
        self.protocol("WM_DELETE_WINDOW", self._close)

        self._build()
        self.after(80, self._poll)
        self.grab_set()
        threading.Thread(target=self._check_sap, daemon=True).start()

    # ------------------------------------------------------------ layout
    def _build(self):
        top = tk.Frame(self, bg=theme.NAVY)
        top.pack(fill="x")
        tk.Label(top, text="Export to SAP Business One", bg=theme.NAVY, fg=theme.WHITE,
                 font=(theme.FONT, 15, "bold")).pack(side="left", padx=18, pady=12)
        tk.Frame(self, bg=theme.ORANGE, height=3).pack(fill="x")

        card = tk.Frame(self, bg=theme.WHITE, highlightthickness=1,
                        highlightbackground=theme.BORDER)
        card.pack(fill="x", padx=14, pady=(12, 0))
        tk.Frame(card, bg=theme.ORANGE, width=5).pack(side="left", fill="y")
        inner = tk.Frame(card, bg=theme.WHITE, padx=16, pady=10)
        inner.pack(side="left", fill="x", expand=True)
        self.summary = tk.StringVar(value="Connecting to SAP...")
        self.target = tk.StringVar(value="")
        tk.Label(inner, textvariable=self.summary, bg=theme.WHITE, fg=theme.NAVY,
                 font=(theme.FONT, 12, "bold"), anchor="w").pack(fill="x")
        tk.Label(inner, textvariable=self.target, bg=theme.WHITE, fg=theme.MUTED,
                 font=(theme.FONT, 9), anchor="w").pack(fill="x", pady=(2, 0))

        frame = tk.Frame(self, bg=theme.BG, padx=14, pady=10)
        frame.pack(fill="both", expand=True)
        self.grid_view = ttk.Treeview(frame, show="headings", selectmode="browse",
                                      columns=[c[0] for c in COLUMNS])
        for key, title, width in COLUMNS:
            self.grid_view.heading(key, text=title, anchor="w")
            self.grid_view.column(key, width=dp(self, width), anchor="w",
                                  stretch=(key == "detail"))
        vsb = ttk.Scrollbar(frame, orient="vertical", command=self.grid_view.yview)
        self.grid_view.configure(yscrollcommand=vsb.set)
        self.grid_view.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        for tag, color in (("create", "#1E7B4F"), ("change", theme.NAVY), ("remove", theme.ERROR),
                           ("ok", theme.MUTED), ("OK", "#1E7B4F"), ("WARNING", "#B7791F"),
                           ("FAILED", theme.ERROR)):
            self.grid_view.tag_configure(tag, foreground=color)

        bottom = tk.Frame(self, bg=theme.BG, padx=14, pady=10)
        bottom.pack(fill="x")
        self.status = tk.StringVar(value="")
        tk.Label(bottom, textvariable=self.status, bg=theme.BG, fg=theme.MUTED,
                 font=(theme.FONT, 10), anchor="w").pack(side="left")
        self.btn_close = flat_button(bottom, "Cancel", self._close, bg=theme.NAVY,
                                     hover=theme.NAVY_LIGHT)
        self.btn_close.pack(side="right")
        self.btn_apply = flat_button(bottom, "Apply to SAP", self._apply)
        self.btn_apply.pack(side="right", padx=10)
        self.btn_apply.pack_forget()

    # ------------------------------------------------------------ worker threads
    def _check_sap(self):
        try:
            settings = load_settings()
            self._q.put(("target", f"Target: company database {settings.company_db}  "
                                   f"on {settings.server}   |   warehouse {settings.warehouse_code}"))
            self.client = SapClient(settings)
            self.client.login()
            self._q.put(("plan", build_plan(
                self.client, self.bom, settings.warehouse_code,
                progress=lambda t: self._q.put(("status", t)))))
        except Exception as e:                                   # noqa: BLE001
            self._q.put(("error", str(e)))

    def _apply_worker(self):
        try:
            results = apply_plan(self.client, self.plan,
                                 on_result=lambda r: self._q.put(("result", r)))
            self._q.put(("done", results))
        except Exception as e:                                   # noqa: BLE001
            self._q.put(("error", str(e)))

    # ------------------------------------------------------------ UI updates
    def _poll(self):
        try:
            while True:
                kind, data = self._q.get_nowait()
                getattr(self, "_on_" + kind)(data)
        except queue.Empty:
            pass
        if self.winfo_exists():
            self.after(80, self._poll)

    def _on_target(self, text):
        self.target.set(text)

    def _on_status(self, text):
        self.status.set(text)

    def _on_plan(self, plan):
        self.plan = plan
        self._busy = False
        self.status.set("")
        for tag_row in plan.preview_rows():
            parent, action, item, detail, tag = tag_row
            self.grid_view.insert("", "end", values=(parent, action, item, detail), tags=(tag,))
        c = plan.counts()
        if plan.has_changes:
            self.summary.set(
                f"{c['items']} item(s) to create   |   {c['create']} BOM(s) to create   |   "
                f"{c['update']} BOM(s) to update   |   {c['same']} unchanged")
            self.btn_apply.pack(side="right", padx=10)
        else:
            self.summary.set("SAP already matches this BOM - nothing to do.")
        self.btn_close.configure(text="Cancel" if plan.has_changes else "Close")

    def _apply(self):
        self._busy = True
        self.btn_apply.pack_forget()
        self.btn_close.configure(state="disabled")
        self.grid_view.heading("action", text="Result")
        self.grid_view.delete(*self.grid_view.get_children())
        self.summary.set("Applying changes to SAP...")
        self.status.set("Please wait - do not close this window.")
        self._results = []
        threading.Thread(target=self._apply_worker, daemon=True).start()

    def _on_result(self, r):
        self._results.append(r)
        row = self.grid_view.insert("", "end", values=(r.parent, r.status, r.item, r.text),
                                    tags=(r.status,))
        self.grid_view.see(row)

    def _on_done(self, results):
        self._busy = False
        self.applied = True
        n_ok = sum(1 for r in results if r.status == "OK")
        n_warn = sum(1 for r in results if r.status == "WARNING")
        n_fail = sum(1 for r in results if r.status == "FAILED")
        self.summary.set(f"Finished:  {n_ok} OK   |   {n_warn} warning(s)   |   {n_fail} failed")
        self.status.set("Review any WARNING or FAILED lines above." if (n_warn or n_fail)
                        else "All changes were applied and verified.")
        self.btn_close.configure(state="normal", text="Close")
        self._summary_counts = (n_ok, n_warn, n_fail)

    def _on_error(self, text):
        self._busy = False
        self.summary.set("Could not complete the export")
        self.status.set("")
        self.grid_view.insert("", "end", values=("", "ERROR", "", text), tags=("FAILED",))
        self.btn_apply.pack_forget()
        self.btn_close.configure(state="normal", text="Close")

    # ------------------------------------------------------------ closing
    def _close(self):
        if self._busy:
            return
        if self.client is not None:
            threading.Thread(target=self.client.logout, daemon=True).start()
        done = self.on_done
        self.grab_release()
        self.destroy()
        if done:
            done(self.applied, getattr(self, "_summary_counts", None))
