"""Look up one item and one BOM in SAP."""
from ..client import key
from ._common import connect

TITLE = "Check an item and a BOM in SAP"


def run():
    client = connect()

    code = input("Enter an Item Code to check (e.g. SWP-000166): ").strip()
    item = client.get(f"/Items({key(code)})")
    print("\n--- ITEM CHECK ---")
    if item is None:
        print("Not found.")
    else:
        print("ItemCode:", item.get("ItemCode"))
        print("ItemName:", item.get("ItemName"))
        print("InventoryItem:", item.get("InventoryItem"))
        warehouses = item.get("ItemWarehouseInfoCollection", [])
        print("Warehouse entries:", len(warehouses))
        for w in warehouses:
            print("  Warehouse:", w.get("WarehouseCode"))

    parent = input("\nEnter a Parent Item Code to check its BOM (e.g. SWP-000102): ").strip()
    bom = client.get(f"/ProductTrees({key(parent)})")
    print("\n--- BOM CHECK ---")
    if bom is None:
        print("Not found.")
    else:
        lines = bom.get("ProductTreeLines", [])
        print(f"BOM found with {len(lines)} component lines:")
        for line in lines:
            print(f"  {line.get('ItemCode')} x{line.get('Quantity')}")
