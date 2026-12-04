"""SAP connection settings.

Looked up in this order (first file found wins):
    1. the file named in the environment variable BOM_SAP_SETTINGS
    2. ~/BOM_Bridge/sap_settings.json      (your own copy - best place for the password)
    3. sap_settings.json next to the program

These environment variables override single values:
    BOM_SAP_URL, BOM_SAP_COMPANY, BOM_SAP_USER, BOM_SAP_PASSWORD
"""
import json
import os
from dataclasses import dataclass

from config import resource_path

DATA_DIR = os.path.join(os.path.expanduser("~"), "BOM_Bridge")
SETTINGS_NAME = "sap_settings.json"


class SettingsError(Exception):
    pass


@dataclass
class SapSettings:
    service_layer_url: str
    company_db: str
    username: str
    password: str
    warehouse_code: str = "RA-STORE"
    verify_ssl: bool = False
    timeout_seconds: int = 30
    change_log_file: str = ""

    @property
    def server(self):
        """Host part of the URL, for display only (never contains the password)."""
        url = self.service_layer_url.split("://", 1)[-1]
        return url.split("/", 1)[0]


def _find_settings_file():
    candidates = [os.environ.get("BOM_SAP_SETTINGS", ""),
                  os.path.join(DATA_DIR, SETTINGS_NAME),
                  resource_path(SETTINGS_NAME)]
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    return None


def load_settings():
    path = _find_settings_file()
    if not path:
        raise SettingsError(f"{SETTINGS_NAME} not found. Put it next to the program "
                            f"or in {DATA_DIR}")
    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, ValueError) as e:
        raise SettingsError(f"Cannot read {path}: {e}")

    raw["service_layer_url"] = os.environ.get("BOM_SAP_URL", raw.get("service_layer_url", ""))
    raw["company_db"] = os.environ.get("BOM_SAP_COMPANY", raw.get("company_db", ""))
    raw["username"] = os.environ.get("BOM_SAP_USER", raw.get("username", ""))
    raw["password"] = os.environ.get("BOM_SAP_PASSWORD", raw.get("password", ""))

    missing = [k for k in ("service_layer_url", "company_db", "username", "password")
               if not str(raw.get(k, "")).strip()]
    if missing:
        raise SettingsError(f"Missing in {path}: {', '.join(missing)}")

    log_file = str(raw.get("change_log_file", "")).strip() or os.path.join(
        DATA_DIR, "bom_change_log.json")
    return SapSettings(
        service_layer_url=str(raw["service_layer_url"]).strip(),
        company_db=str(raw["company_db"]).strip(),
        username=str(raw["username"]).strip(),
        password=str(raw["password"]),
        warehouse_code=str(raw.get("warehouse_code", "RA-STORE")).strip() or "RA-STORE",
        verify_ssl=bool(raw.get("verify_ssl", False)),
        timeout_seconds=int(raw.get("timeout_seconds", 30)),
        change_log_file=log_file,
    )
