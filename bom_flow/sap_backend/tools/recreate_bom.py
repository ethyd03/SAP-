"""Delete one BOM in SAP and create it again fresh from the CSV (repairs duplicate lines)."""
from ..client import SapError
from ..product_trees import bom_lines, create_bom, delete_bom, get_bom
from ._common import ask_tree, ask_yes, connect

TITLE = "Delete and recreate one BOM from a CSV (fixes duplicates)"


def run():
    tree = ask_tree()
    parent = input("Parent item code to recreate (Enter = top assembly "
                   f"{tree.root}): ").strip() or tree.root
    lines = tree.parents.get(parent)
    if not lines:
        print(f"No BOM data found for {parent} in the CSV.")
        return

    client = connect()
    warehouse = client.settings.warehouse_code
    current = get_bom(client, parent)
    count = len(bom_lines(current)) if current else 0
    print(f"\nCurrent BOM for {parent}: {count} line(s) in SAP (may include duplicates).")
    print(f"The CSV has {len(lines)} correct line(s) that should exist afterwards:")
    for l in lines:
        print(f"   {l.item_code}  qty={l.quantity:g}")

    if not ask_yes(f"DELETE the current BOM of {parent} and RECREATE it from the CSV?"):
        print("Cancelled. No changes made.")
        return
    try:
        if current is not None:
            delete_bom(client, parent)
            print(f"Deleted existing BOM for {parent}")
        create_bom(client, parent,
                   [{"ItemCode": l.item_code, "Quantity": l.quantity, "Warehouse": warehouse}
                    for l in lines], warehouse)
        print(f"Recreated BOM for {parent} with {len(lines)} lines")
    except SapError as e:
        print(f"FAILED: {e}")
