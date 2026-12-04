"""Compare the drawing's BOM with SAP and build a plan (nothing is changed in SAP here).

For every assembly in the drawing:
    no BOM in SAP yet   -> CREATE BOM
    BOM exists          -> compare lines: CHANGE QTY / CHANGE DESC / REMOVE / ADD
    identical           -> NO CHANGE
Items that do not exist in the Item Master yet are listed as CREATE ITEM.
"""
from dataclasses import dataclass, field

from .items import fit_name, get_item
from .product_trees import bom_lines, get_bom


@dataclass
class ParentPlan:
    parent_code: str
    parent_name: str
    action: str = "unchanged"                  # create | update | unchanged
    new_lines: list = field(default_factory=list)          # lines for a new BOM
    updated_lines: list = field(default_factory=list)      # full line list to send back on update
    quantity_changes: list = field(default_factory=list)
    description_changes: list = field(default_factory=list)
    removed_items: list = field(default_factory=list)
    added_items: list = field(default_factory=list)
    affected_old_lines: list = field(default_factory=list)  # SAP lines before the change
    current_count: int = 0

    @property
    def has_changes(self):
        return self.action == "create" or bool(
            self.quantity_changes or self.description_changes
            or self.removed_items or self.added_items)


@dataclass
class SyncPlan:
    root: str
    descriptions: dict
    items_to_create: list = field(default_factory=list)    # [(code, name)]
    parents: list = field(default_factory=list)            # [ParentPlan]

    @property
    def has_changes(self):
        return bool(self.items_to_create) or any(p.has_changes for p in self.parents)

    def counts(self):
        return {
            "items": len(self.items_to_create),
            "create": sum(1 for p in self.parents if p.action == "create"),
            "update": sum(1 for p in self.parents if p.action == "update" and p.has_changes),
            "same": sum(1 for p in self.parents if not p.has_changes),
        }

    def update_lines(self):
        """One line per EXISTING SAP BOM that will be changed (used in the confirmation popup)."""
        out = []
        for p in self.parents:
            if p.action != "update" or not p.has_changes:
                continue
            bits = []
            if p.quantity_changes:
                bits.append(f"{len(p.quantity_changes)} quantity change(s)")
            if p.description_changes:
                bits.append(f"{len(p.description_changes)} description change(s)")
            if p.added_items:
                bits.append(f"{len(p.added_items)} line(s) added")
            if p.removed_items:
                bits.append(f"{len(p.removed_items)} line(s) REMOVED")
            out.append(f"{p.parent_code}: {', '.join(bits)}")
        return out

    def label(self, code):
        desc = self.descriptions.get(code, "")
        return f"{code} ({desc})" if desc else code

    def preview_rows(self):
        """(parent, action, item, details, tag) rows for the preview grid / printout."""
        rows = []
        for code, name in self.items_to_create:
            rows.append(("(Item Master)", "CREATE ITEM", code, name, "create"))
        for p in self.parents:
            if p.action == "create":
                rows.append((p.parent_code, "CREATE BOM", "", f"{len(p.new_lines)} line(s)", "create"))
                for line in p.new_lines:
                    rows.append((p.parent_code, "ADD LINE", line["ItemCode"],
                                 f"qty {_q(line['Quantity'])}", "create"))
            elif p.has_changes:
                for c in p.quantity_changes:
                    rows.append((p.parent_code, "CHANGE QTY", c["ItemCode"],
                                 f"{_q(c['OldQuantity'])}  ->  {_q(c['NewQuantity'])}", "change"))
                for d in p.description_changes:
                    rows.append((p.parent_code, "CHANGE DESC", d["ItemCode"],
                                 f"\"{d['OldDescription']}\"  ->  \"{d['NewDescription']}\"", "change"))
                for code in p.removed_items:
                    rows.append((p.parent_code, "REMOVE", code,
                                 "no longer in the drawing BOM", "remove"))
                for a in p.added_items:
                    rows.append((p.parent_code, "ADD", a["ItemCode"],
                                 f"qty {_q(a['Quantity'])}  (new in drawing BOM)", "create"))
            else:
                rows.append((p.parent_code, "NO CHANGE", "", "matches SAP", "ok"))
        return rows

    def as_text(self):
        out = []
        for parent, action, item, detail, _ in self.preview_rows():
            out.append(f"  {parent:<14} {action:<12} {item:<14} {detail}")
        return "\n".join(out)


def _q(value):
    try:
        return str(int(value)) if float(value).is_integer() else "%g" % value
    except (TypeError, ValueError):
        return str(value)


# ----------------------------------------------------------------------
def diff_bom(current_lines, tree_lines, descriptions, sap_names, warehouse):
    """Same rules as the old update_row.py, but data-driven (no hard-coded codes).

    Returns a ParentPlan-like tuple:
        updated_lines, quantity_changes, description_changes,
        removed_items, added_items, affected_old_lines
    """
    want_qty = {l.item_code: l.quantity for l in tree_lines}

    seen = set()
    updated, qty_changes, desc_changes, removed, affected = [], [], [], [], []

    for line in current_lines:
        code = line["ItemCode"]
        if code in seen:                         # leftover duplicate line in SAP -> drop it
            continue
        seen.add(code)

        if code not in want_qty:
            removed.append(code)
            affected.append(line)
            continue

        changed = False
        cur_qty, new_qty = line["Quantity"], want_qty[code]
        if abs(float(new_qty) - float(cur_qty)) > 1e-9:
            qty_changes.append({"ItemCode": code, "OldQuantity": cur_qty, "NewQuantity": new_qty})
            changed = True

        old_desc = sap_names.get(code, "")
        new_desc = fit_name(descriptions.get(code, ""))
        if old_desc and new_desc and old_desc != new_desc:
            desc_changes.append({"ItemCode": code, "OldDescription": old_desc,
                                 "NewDescription": new_desc})
            changed = True
        if changed:
            affected.append(line)

        updated.append({
            "ChildNum": line.get("ChildNum"),
            "ItemCode": code,
            "Quantity": new_qty,
            "Warehouse": line.get("Warehouse") or warehouse,
            "ItemName": new_desc or old_desc,
        })

    added = []
    next_child = len(updated)
    for l in tree_lines:
        if l.item_code in seen:
            continue
        added.append({"ItemCode": l.item_code, "Quantity": l.quantity})
        updated.append({"ChildNum": next_child, "ItemCode": l.item_code,
                        "Quantity": l.quantity, "Warehouse": warehouse})
        next_child += 1

    if removed:                                  # close the gaps left by removed lines
        updated = [dict(line, ChildNum=i) for i, line in enumerate(updated)]

    return updated, qty_changes, desc_changes, removed, added, affected


def build_plan(client, tree, warehouse, progress=None):
    """Read from SAP and compare. `progress(text)` is called with status messages."""
    say = progress or (lambda text: None)
    plan = SyncPlan(root=tree.root, descriptions=dict(tree.descriptions))

    codes = list(tree.descriptions)
    sap_names = {}
    for n, code in enumerate(codes, 1):
        say(f"Checking items in SAP  ({n}/{len(codes)})")
        item = get_item(client, code)
        if item is not None:
            sap_names[code] = item.get("ItemName") or ""
    plan.items_to_create = [(c, fit_name(tree.descriptions[c])) for c in codes if c not in sap_names]

    parents = tree.parent_codes
    for n, parent in enumerate(parents, 1):
        say(f"Comparing BOMs  ({n}/{len(parents)})  {parent}")
        lines = tree.parents[parent]
        pp = ParentPlan(parent_code=parent, parent_name=tree.descriptions.get(parent, ""))
        bom = get_bom(client, parent)
        if bom is None:
            pp.action = "create"
            pp.new_lines = [{"ItemCode": l.item_code, "Quantity": l.quantity,
                             "Warehouse": warehouse} for l in lines]
        else:
            current = bom_lines(bom)
            pp.current_count = len(current)
            (pp.updated_lines, pp.quantity_changes, pp.description_changes, pp.removed_items,
             pp.added_items, pp.affected_old_lines) = diff_bom(
                current, lines, tree.descriptions, sap_names, warehouse)
            pp.action = "update" if pp.has_changes else "unchanged"
        plan.parents.append(pp)
    return plan