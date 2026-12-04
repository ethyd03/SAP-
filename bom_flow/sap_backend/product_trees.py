"""Bill of Materials (ProductTrees) calls."""
from .client import key


def get_bom(client, parent_code):
    """Full BOM dict from SAP, or None if the parent has no BOM."""
    return client.get(f"/ProductTrees({key(parent_code)})")


def bom_lines(bom):
    return (bom or {}).get("ProductTreeLines", [])


def create_bom(client, parent_code, lines, warehouse):
    """lines: [{'ItemCode', 'Quantity', 'Warehouse'}, ...]"""
    client.post("/ProductTrees", {
        "TreeCode": parent_code,
        "TreeType": "iProductionTree",
        "Warehouse": warehouse,
        "ProductTreeLines": lines,
    })


def update_bom(client, parent_code, lines):
    """Replace all lines of an existing BOM (so removed lines really disappear)."""
    client.patch(f"/ProductTrees({key(parent_code)})", {"ProductTreeLines": lines},
                 replace_collections=True)


def delete_bom(client, parent_code):
    client.delete(f"/ProductTrees({key(parent_code)})")
