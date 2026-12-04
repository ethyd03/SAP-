"""Small helpers shared by the command-line tools."""
from ..bom_tree import parse_csv
from ..client import SapClient


def connect():
    client = SapClient()
    client.login()
    s = client.settings
    print(f"Logged in to SAP  ({s.company_db} @ {s.server})")
    return client


def ask_yes(question):
    return input(f"\n{question}\nType YES to continue, or anything else to cancel: ").strip() == "YES"


def ask_tree():
    path = input("Path of the BOM CSV file: ").strip().strip('"')
    tree = parse_csv(path)
    print(f"Read {tree.line_count()} line(s), {len(tree.parent_codes)} assembly(ies) from {path}")
    return tree


def ask_parent_codes():
    """Parent item codes: taken from a BOM CSV, or typed in."""
    path = input("BOM CSV file (press Enter to type parent codes instead): ").strip().strip('"')
    if path:
        return list(parse_csv(path).parent_codes)
    raw = input("Parent item codes, separated by commas: ")
    return [c.strip() for c in raw.split(",") if c.strip()]
