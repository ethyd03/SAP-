"""Remove one item from the BOM that contains it and renumber the remaining lines."""
from ..client import SapError
from ..product_trees import bom_lines, get_bom, update_bom
from ._common import ask_parent_codes, ask_yes, connect

TITLE = "Remove one item from a BOM (and renumber)"


def remove_and_renumber(lines, item_to_remove, warehouse):
    """Returns (new_lines, revision_log): which items moved to which position."""
    remaining = [l for l in lines if l["ItemCode"] != item_to_remove]
    revision_log = [
        {"ItemCode": l["ItemCode"], "OldPosition": l.get("ChildNum"), "NewPosition": i}
        for i, l in enumerate(remaining) if l.get("ChildNum") != i]
    new_lines = [{"ChildNum": i, "ItemCode": l["ItemCode"], "Quantity": l["Quantity"],
                  "Warehouse": l.get("Warehouse") or warehouse}
                 for i, l in enumerate(remaining)]
    return new_lines, revision_log


def run():
    parents = ask_parent_codes()
    item = input("Enter the exact ItemCode to remove (e.g. SWP-000155): ").strip()
    client = connect()

    print(f"\nSearching for which BOM contains: {item}")
    found_parent, bom = None, None
    for code in parents:
        candidate = get_bom(client, code)
        if candidate and any(l["ItemCode"] == item for l in bom_lines(candidate)):
            found_parent, bom = code, candidate
            break
    if not found_parent:
        print(f"{item} was not found in any of those BOMs.")
        return

    lines = bom_lines(bom)
    new_lines, moves = remove_and_renumber(lines, item, client.settings.warehouse_code)
    print(f"Found in BOM {found_parent} (currently {len(lines)} line(s)).")
    print(f"\n=== PLAN ===\nRemove: {item}\nLines will go from {len(lines)} to {len(new_lines)}")
    for m in moves:
        print(f"  {m['ItemCode']}: position {m['OldPosition']} -> {m['NewPosition']}")

    if not ask_yes(f"Remove {item} from {found_parent} and renumber the rest?"):
        print("Cancelled. No changes made.")
        return
    try:
        update_bom(client, found_parent, new_lines)
    except SapError as e:
        print(f"\nFAILED: {e}")
        return
    after = bom_lines(get_bom(client, found_parent))
    if any(l["ItemCode"] == item for l in after):
        print(f"WARNING: {item} is still present - removal did not work.")
    else:
        print(f"CONFIRMED: {item} removed. {found_parent} now has {len(after)} line(s):")
        for l in after:
            print(f"  Position {l.get('ChildNum')}: {l['ItemCode']}  qty={l['Quantity']}")
