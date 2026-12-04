"""Change log: before a BOM is changed, its old lines are saved here.

File: ~/BOM_Bridge/bom_change_log.json  (or change_log_file in sap_settings.json).
Old-format entries (older versions of the scripts) are still shown correctly.
"""
import json
import os
from datetime import datetime


def load(path):
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save(path, entries):
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(entries, f, indent=2, ensure_ascii=False)


def append_entry(path, parent_plan, descriptions):
    """Record ONLY what changes in this BOM (not the whole BOM). Raises OSError if it cannot write."""
    def desc(code):
        return descriptions.get(code, "")

    now = datetime.now()
    entry = {
        "timestamp": now.strftime("%Y-%m-%d %H:%M:%S"),
        "date": now.strftime("%d/%m/%Y"),
        "time": now.strftime("%H:%M:%S"),
        "parent_code": parent_plan.parent_code,
        "parent_name": parent_plan.parent_name,
        "affected_items_old_state": [
            {"ChildNum": l.get("ChildNum"), "ItemCode": l["ItemCode"],
             "Description": desc(l["ItemCode"]), "Quantity": l["Quantity"],
             "Warehouse": l.get("Warehouse")}
            for l in parent_plan.affected_old_lines],
        "quantity_changes": [
            {"ItemCode": c["ItemCode"], "Description": desc(c["ItemCode"]),
             "OldQuantity": c["OldQuantity"], "NewQuantity": c["NewQuantity"]}
            for c in parent_plan.quantity_changes],
        "description_changes": [
            {"ItemCode": d["ItemCode"], "OldDescription": d["OldDescription"],
             "NewDescription": d["NewDescription"]}
            for d in parent_plan.description_changes],
        "removed_items": [{"ItemCode": c, "Description": desc(c)}
                          for c in parent_plan.removed_items],
        "added_items": [{"ItemCode": a["ItemCode"], "Description": desc(a["ItemCode"]),
                         "Quantity": a["Quantity"]} for a in parent_plan.added_items],
    }
    entries = load(path)
    entries.append(entry)
    save(path, entries)


# ---------------------------------------------------------------- text for tools
def _name_of(item):
    if isinstance(item, dict):
        code, desc = item.get("ItemCode", ""), item.get("Description", "")
        return f"{code} ({desc})" if desc else code
    return str(item)


def _when(entry):
    return entry.get("timestamp") or f"{entry.get('date', '?')} {entry.get('time', '?')}"


def format_entry_list(entries):
    if not entries:
        return ["No change log entries found yet. Nothing has been logged."]
    out = [f"{len(entries)} logged change(s):", ""]
    for i, e in enumerate(entries):
        bits = []
        if e.get("quantity_changes"):
            bits.append(f"{len(e['quantity_changes'])} qty change(s)")
        if e.get("description_changes"):
            bits.append(f"{len(e['description_changes'])} desc change(s)")
        if e.get("removed_items"):
            bits.append(f"{len(e['removed_items'])} removed")
        if e.get("added_items"):
            bits.append(f"{len(e['added_items'])} added")
        label = e.get("parent_name") or e.get("parent_code", "?")
        out.append(f"  [{i}] {_when(e)}  Parent: {label} ({e.get('parent_code', '?')})  "
                   f"({', '.join(bits) or 'no summary'})")
    return out


def format_entry_detail(e):
    out = ["", "=== Change Log Entry ===", f"Date/Time: {_when(e)}",
           f"Parent BOM: {e.get('parent_name') or e.get('parent_code', '?')} "
           f"({e.get('parent_code', '?')})"]
    if e.get("quantity_changes"):
        out += ["", "Quantity changes made:"]
        out += [f"  {_name_of(c)}: {c['OldQuantity']} -> {c['NewQuantity']}"
                for c in e["quantity_changes"]]
    if e.get("description_changes"):
        out += ["", "Description changes made:"]
        out += [f"  {d['ItemCode']}: \"{d['OldDescription']}\" -> \"{d['NewDescription']}\""
                for d in e["description_changes"]]
    if e.get("removed_items"):
        out += ["", "Items removed:"] + [f"  {_name_of(r)}" for r in e["removed_items"]]
    if e.get("added_items"):
        out += ["", "Items added:"] + [f"  {_name_of(a)}  qty={a['Quantity']}"
                                       for a in e["added_items"]]
    old = e.get("affected_items_old_state", e.get("old_lines_snapshot", []))
    out += ["", f"Old state of the {len(old)} item(s) that changed in this update:"]
    for line in old:
        desc = f" ({line['Description']})" if line.get("Description") else ""
        out.append(f"  Position {line.get('ChildNum')}: {line['ItemCode']}{desc}  "
                   f"qty={line['Quantity']}  warehouse={line.get('Warehouse')}")
    return out
