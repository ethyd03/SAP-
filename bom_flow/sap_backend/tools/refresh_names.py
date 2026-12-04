"""Refresh the item names cached inside BOM lines so SAP GUI shows the current descriptions."""
from ..client import SapError
from ..items import item_name
from ..product_trees import bom_lines, get_bom, update_bom
from ._common import ask_parent_codes, ask_yes, connect

TITLE = "Refresh cached item names in BOM lines"


def run():
    parents = ask_parent_codes()
    client = connect()
    warehouse = client.settings.warehouse_code
    plan = {}

    print("\nChecking every BOM line's cached name against the item's real current name...\n")
    for parent in parents:
        bom = get_bom(client, parent)
        if bom is None:
            print(f"{parent}: NOT FOUND - skipping")
            continue
        mismatches, updated = [], []
        for line in bom_lines(bom):
            code, cached = line["ItemCode"], line.get("ItemName", "")
            real = item_name(client, code)
            if real and cached != real:
                mismatches.append((code, cached, real))
            updated.append({"ChildNum": line.get("ChildNum"), "ItemCode": code,
                            "Quantity": line["Quantity"],
                            "Warehouse": line.get("Warehouse") or warehouse,
                            "ItemName": real or cached})
        if mismatches:
            plan[parent] = (mismatches, updated)

    if not plan:
        print("=== NOTHING TO FIX ===\nEvery cached name already matches.")
        return
    print("=== PREVIEW - NOTHING HAS BEEN CHANGED IN SAP YET ===\n")
    for parent, (mismatches, _) in plan.items():
        print(f"Parent: {parent}")
        for code, cached, real in mismatches:
            print(f"   FIX: {code}: cached=\"{cached}\"  ->  real=\"{real}\"")
    if not ask_yes("Refresh these cached BOM line names in SAP?"):
        print("Cancelled. No changes made.")
        return
    for parent, (_, updated) in plan.items():
        try:
            update_bom(client, parent, updated)
            print(f"  {parent}: SUCCESS")
        except SapError as e:
            print(f"  {parent}: FAILED - {e}")
    print("\nDone. Reopen the Bill of Materials screen in SAP GUI to confirm.")
