"""Preview and apply a BOM CSV to SAP (same logic as the app's Export to SAP button)."""
from ..apply import apply_plan
from ..plan import build_plan
from ._common import ask_tree, ask_yes, connect

TITLE = "Sync a BOM CSV to SAP  (preview first, then apply)"


def run():
    tree = ask_tree()
    client = connect()
    plan = build_plan(client, tree, client.settings.warehouse_code,
                      progress=lambda t: print("  " + t.ljust(70), end="\r"))
    print(" " * 78)
    print("=== PREVIEW - NOTHING HAS BEEN CHANGED IN SAP YET ===\n")
    print(plan.as_text())
    if not plan.has_changes:
        print("\nSAP already matches the CSV. Nothing to do.")
        return
    if not ask_yes("Apply ALL these changes to SAP?"):
        print("Cancelled. No changes made.")
        return
    print("\n--- Applying ---")
    apply_plan(client, plan, on_result=lambda r: print(
        f"  [{r.status}] {r.parent} {r.item}: {r.text}"))
    print("\nDone.")
