"""Check that a list of BOMs exist in SAP and how many components each has."""
from ..product_trees import bom_lines, get_bom
from ._common import ask_parent_codes, connect

TITLE = "Verify BOMs (exist? how many components?)"


def run():
    codes = ask_parent_codes()
    client = connect()
    print("\n--- VERIFYING BOMs ---\n")
    for code in codes:
        bom = get_bom(client, code)
        if bom is None:
            print(f"{code}: NOT FOUND")
        else:
            print(f"{code}: FOUND - {len(bom_lines(bom))} components")
    print("\nDone.")
