"""One SAP Business One Service Layer client, used by the app and by every tool."""
import requests

from .settings import load_settings


class SapError(Exception):
    """Any problem talking to SAP. The message is safe to show to the user."""


def key(value):
    """OData key literal:  SWP-000102  ->  'SWP-000102'  (single quotes doubled)."""
    return "'" + str(value).replace("'", "''") + "'"


def error_text(response):
    try:
        return response.json()["error"]["message"]["value"]
    except Exception:                                   # noqa: BLE001
        return (response.text or "").strip()[:300] or f"HTTP {response.status_code}"


class SapClient:
    def __init__(self, settings=None):
        self.settings = settings or load_settings()
        self.base = self.settings.service_layer_url.rstrip("/")
        self.session = requests.Session()
        if not self.settings.verify_ssl:
            try:
                import urllib3
                urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
            except Exception:                           # noqa: BLE001
                pass
        self.logged_in = False

    # ---- session
    def login(self):
        payload = {"CompanyDB": self.settings.company_db,
                   "UserName": self.settings.username,
                   "Password": self.settings.password}
        response = self._send("POST", "/Login", json=payload)
        if response.status_code != 200:
            raise SapError(f"SAP login failed ({response.status_code}): {error_text(response)}")
        self.logged_in = True
        return self

    def logout(self):
        if self.logged_in:
            try:
                self._send("POST", "/Logout")
            except SapError:
                pass
            self.logged_in = False

    def __enter__(self):
        return self.login()

    def __exit__(self, *exc):
        self.logout()

    # ---- low level
    def _send(self, method, path, **kwargs):
        headers = kwargs.pop("headers", None)
        try:
            return self.session.request(
                method, self.base + path, headers=headers,
                verify=self.settings.verify_ssl, timeout=self.settings.timeout_seconds, **kwargs)
        except requests.exceptions.RequestException as e:
            raise SapError(f"Cannot reach SAP Service Layer at {self.settings.server}: "
                           f"{e.__class__.__name__}")

    def request(self, method, path, **kwargs):
        if not self.logged_in:
            self.login()
        response = self._send(method, path, **kwargs)
        if response.status_code == 401:                 # session timed out - log in once more
            self.login()
            response = self._send(method, path, **kwargs)
        return response

    # ---- helpers used by items.py / product_trees.py
    def get(self, path, params=None):
        """JSON of the object, or None if SAP says it does not exist (404)."""
        response = self.request("GET", path, params=params)
        if response.status_code == 404:
            return None
        if response.status_code != 200:
            raise SapError(f"GET {path} failed ({response.status_code}): {error_text(response)}")
        return response.json()

    def post(self, path, payload):
        response = self.request("POST", path, json=payload)
        if response.status_code not in (200, 201, 204):
            raise SapError(f"{error_text(response)} (HTTP {response.status_code})")
        return response

    def patch(self, path, payload, replace_collections=False):
        headers = {"B1S-ReplaceCollectionsOnPatch": "true"} if replace_collections else None
        response = self.request("PATCH", path, json=payload, headers=headers)
        if response.status_code not in (200, 204):
            raise SapError(f"{error_text(response)} (HTTP {response.status_code})")
        return response

    def delete(self, path):
        response = self.request("DELETE", path)
        if response.status_code not in (200, 204):
            raise SapError(f"{error_text(response)} (HTTP {response.status_code})")
        return response
