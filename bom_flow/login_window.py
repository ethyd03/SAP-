"""Full-window login page: logo on the left, navy panel with login card on the right."""
import tkinter as tk
from tkinter import messagebox

import theme
from auth import load_users, create_user, verify_user
from config import APP_NAME, APP_SUBTITLE, COMPANY, MAX_ATTEMPTS, MIN_PASSWORD_LENGTH
import fonts
from logo import LogoLabel, set_window_icon


class LoginWindow(tk.Tk):
    def __init__(self):
        super().__init__()
        fonts.apply(self)
        set_window_icon(self)
        self.title(f"{APP_NAME} - Login")
        self.configure(bg=theme.NAVY)
        self.minsize(1100, 660)
        try:
            self.state("zoomed")                  # Windows: full window
        except tk.TclError:
            try:
                self.attributes("-zoomed", True)  # Linux
            except tk.TclError:
                pass

        self.user = None
        self.attempts = 0
        self.first_run = not load_users()

        self.columnconfigure(0, weight=5, uniform="cols")
        self.columnconfigure(1, weight=4, uniform="cols")
        self.rowconfigure(0, weight=1)

        self._build_brand_panel()
        self._build_login_panel()

        self.bind("<Return>", lambda e: self.submit())
        self.user_entry.focus()

    # ---------------- left: logo panel
    def _build_brand_panel(self):
        left = tk.Frame(self, bg=theme.BG)
        left.grid(row=0, column=0, sticky="nsew")

        center = tk.Frame(left, bg=theme.BG)
        center.place(relx=0.5, rely=0.45, anchor="center")

        LogoLabel(center, "logo_login.png", bg=theme.BG).pack()
        tk.Frame(center, bg=theme.ORANGE, height=3, width=70).pack(pady=(26, 16))
        tk.Label(center, text=APP_NAME, bg=theme.BG, fg=theme.NAVY,
                 font=(theme.FONT, 26, "bold")).pack()
        tk.Label(center, text=APP_SUBTITLE, bg=theme.BG, fg=theme.MUTED,
                 font=(theme.FONT, 14)).pack(pady=(2, 14))
        tk.Label(center, bg=theme.BG, fg=theme.MUTED, justify="center",
                 font=(theme.FONT, 11),
                 text="Import BOMs from SolidWorks drawings,\n"
                      "check them, export to CSV and send to SAP.").pack()

        tk.Label(left, text=f"© {COMPANY}", bg=theme.BG, fg=theme.MUTED,
                 font=(theme.FONT, 9)).pack(side="bottom", pady=16)

    # ---------------- right: navy panel + login card
    def _build_login_panel(self):
        right = tk.Frame(self, bg=theme.NAVY)
        right.grid(row=0, column=1, sticky="nsew")

        outer = tk.Frame(right, bg=theme.WHITE)
        outer.place(relx=0.5, rely=0.5, anchor="center")
        tk.Frame(outer, bg=theme.ORANGE, height=5).pack(fill="x")      # orange top stripe
        card = tk.Frame(outer, bg=theme.WHITE, padx=44, pady=36)
        card.pack()

        heading = "Create admin account" if self.first_run else "Welcome back"
        sub = ("First run - set up your account" if self.first_run
               else "Sign in to continue")
        tk.Label(card, text=heading, bg=theme.WHITE, fg=theme.NAVY,
                 font=(theme.FONT, 22, "bold")).pack(anchor="w")
        tk.Label(card, text=sub, bg=theme.WHITE, fg=theme.MUTED,
                 font=(theme.FONT, 10)).pack(anchor="w", pady=(2, 22))

        self.user_var = tk.StringVar()
        self.pass_var = tk.StringVar()
        self.confirm_var = tk.StringVar()

        self.user_entry = self._field(card, "Username", self.user_var)
        self.pass_entry = self._field(card, "Password", self.pass_var, secret=True)
        if self.first_run:
            self._field(card, "Confirm password", self.confirm_var, secret=True)

        self.show_var = tk.BooleanVar(value=False)
        tk.Checkbutton(card, text="Show password", variable=self.show_var,
                       command=self._toggle_password, bg=theme.WHITE, fg=theme.MUTED,
                       activebackground=theme.WHITE, selectcolor=theme.WHITE,
                       font=(theme.FONT, 9), bd=0, highlightthickness=0
                       ).pack(anchor="w", pady=(0, 10))

        self.msg = tk.StringVar()
        tk.Label(card, textvariable=self.msg, bg=theme.WHITE, fg=theme.ERROR,
                 font=(theme.FONT, 9), wraplength=320, justify="left",
                 anchor="w").pack(fill="x", pady=(0, 8))

        text = "Create & Login" if self.first_run else "Login"
        btn = tk.Button(card, text=text, command=self.submit, bg=theme.ORANGE,
                        fg=theme.WHITE, activebackground=theme.ORANGE_DARK,
                        activeforeground=theme.WHITE, relief="flat", bd=0,
                        cursor="hand2", font=(theme.FONT, 11, "bold"), pady=10)
        btn.pack(fill="x")
        btn.bind("<Enter>", lambda e: btn.configure(bg=theme.ORANGE_DARK))
        btn.bind("<Leave>", lambda e: btn.configure(bg=theme.ORANGE))

    def _field(self, parent, label, var, secret=False):
        tk.Label(parent, text=label, bg=theme.WHITE, fg=theme.NAVY,
                 font=(theme.FONT, 10, "bold")).pack(anchor="w")
        entry = tk.Entry(parent, textvariable=var, width=34, relief="flat",
                         font=(theme.FONT, 11), bg=theme.BG, fg=theme.NAVY,
                         insertbackground=theme.NAVY, highlightthickness=1,
                         highlightbackground=theme.BORDER,
                         highlightcolor=theme.ORANGE, show="*" if secret else "")
        entry.pack(fill="x", ipady=8, pady=(4, 14))
        return entry

    def _toggle_password(self):
        self.pass_entry.configure(show="" if self.show_var.get() else "*")

    # ---------------- logic
    def submit(self):
        username, password = self.user_var.get().strip(), self.pass_var.get()
        if not username or not password:
            self.msg.set("Enter username and password.")
            return

        if self.first_run:
            if len(password) < MIN_PASSWORD_LENGTH:
                self.msg.set(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")
                return
            if password != self.confirm_var.get():
                self.msg.set("Passwords do not match.")
                return
            create_user(username, password)
            self.user = username
            self.destroy()
            return

        if verify_user(username, password):
            self.user = username
            self.destroy()
        else:
            self.attempts += 1
            left = MAX_ATTEMPTS - self.attempts
            if left <= 0:
                messagebox.showerror("Login", "Too many failed attempts.")
                self.destroy()
            else:
                self.msg.set(f"Invalid login. {left} attempt(s) left.")
                self.pass_var.set("")