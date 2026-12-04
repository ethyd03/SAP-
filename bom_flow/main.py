"""Start here:  python main.py"""
import ctypes

try:                                    # Windows: stop blurry/stretched window
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

import fonts
from login_window import LoginWindow
from main_window import BomApp
from receiver import start_receiver


def run():
    fonts.setup()
    receiver_ok = start_receiver()
    while True:
        login = LoginWindow()
        login.mainloop()
        if not login.user:
            break                           # window closed or too many attempts
        app = BomApp(login.user, receiver_ok)
        app.mainloop()
        if not app.logout_requested:
            break                           # window closed -> exit


if __name__ == "__main__":
    run()
