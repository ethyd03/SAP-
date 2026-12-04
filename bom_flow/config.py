"""Settings shared by all modules."""
import os
import sys

APP_NAME = "BOM Bridge"
APP_SUBTITLE = "SolidWorks to SAP"
COMPANY = "Engineering Technique"

# Users file (login accounts)
USERS_FILE = os.path.join(os.path.expanduser("~"), ".bom_importer_users.json")
MAX_ATTEMPTS = 3
MIN_PASSWORD_LENGTH = 6

# Receiver (SolidWorks add-in posts the BOM here)
RECEIVER_HOST = "127.0.0.1"
RECEIVER_PORT = int(os.environ.get("BOM_BACKEND_PORT", "5000"))
RECEIVER_TOKEN = os.environ.get("BOM_BACKEND_TOKEN", "")   # optional X-API-Key check
MAX_BODY_BYTES = 5 * 1024 * 1024

# SolidWorks constants
SW_DOC_DRAWING = 3
SW_OPEN_SILENT = 1
SW_OPEN_READONLY = 2


def resource_path(*parts):
    """Path to a bundled file (works from source and from the PyInstaller exe)."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, *parts)