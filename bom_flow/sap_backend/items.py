"""Item Master Data calls."""
from .client import key

MAX_NAME = 100                      # SAP B1 ItemName length


def fit_name(name):
    return (name or "").strip()[:MAX_NAME]


def get_item(client, item_code):
    """{'ItemCode':..., 'ItemName':...} or None if the item does not exist."""
    return client.get(f"/Items({key(item_code)})", params={"$select": "ItemCode,ItemName"})


def item_name(client, item_code):
    item = get_item(client, item_code)
    return (item or {}).get("ItemName", "") or ""


def create_item(client, item_code, name, warehouse):
    client.post("/Items", {
        "ItemCode": item_code,
        "ItemName": fit_name(name),
        "InventoryItem": "tYES",
        "ItemWarehouseInfoCollection": [{"WarehouseCode": warehouse}],
    })


def update_item_name(client, item_code, new_name):
    client.patch(f"/Items({key(item_code)})", {"ItemName": fit_name(new_name)})
