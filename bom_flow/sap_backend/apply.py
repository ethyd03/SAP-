"""Apply a SyncPlan to SAP.

Order:  1. create missing items   2. for every assembly: create BOM, or
        (save old version to the change log -> rename items -> replace BOM lines -> verify)
"""
from dataclasses import dataclass

from . import changelog
from .client import SapError
from .items import create_item, item_name, update_item_name
from .product_trees import bom_lines, create_bom, get_bom, update_bom

OK, WARN, FAILED = "OK", "WARNING", "FAILED"


@dataclass
class ResultLine:
    status: str          # OK | WARNING | FAILED
    parent: str
    item: str
    text: str


def apply_plan(client, plan, on_result=None):
    """Returns the list of ResultLine. `on_result(line)` is called as each one is produced."""
    settings = client.settings
    results = []

    def add(status, parent, item, text):
        line = ResultLine(status, parent, item, text)
        results.append(line)
        if on_result:
            on_result(line)

    # 1. items -----------------------------------------------------------
    for code, name in plan.items_to_create:
        try:
            create_item(client, code, name, settings.warehouse_code)
            add(OK, "(Item Master)", code, f"Item created: {name}")
        except SapError as e:
            add(FAILED, "(Item Master)", code, f"Could not create item: {e}")

    # 2. BOMs ------------------------------------------------------------
    for p in plan.parents:
        if p.action == "create":
            try:
                create_bom(client, p.parent_code, p.new_lines, settings.warehouse_code)
                add(OK, p.parent_code, "", f"BOM created with {len(p.new_lines)} line(s)")
            except SapError as e:
                add(FAILED, p.parent_code, "", f"Could not create BOM: {e}")
            continue

        if not p.has_changes:
            add(OK, p.parent_code, "", "No change needed")
            continue

        try:                                     # old version first - never change without it
            changelog.append_entry(settings.change_log_file, p, plan.descriptions)
        except OSError as e:
            add(FAILED, p.parent_code, "",
                f"Not changed: could not write the change log ({e})")
            continue

        for d in p.description_changes:          # item master names
            try:
                update_item_name(client, d["ItemCode"], d["NewDescription"])
                add(OK, p.parent_code, d["ItemCode"],
                    f"Description updated to \"{d['NewDescription']}\"")
            except SapError as e:
                add(FAILED, p.parent_code, d["ItemCode"], f"Could not update description: {e}")

        try:                                     # BOM structure (also refreshes cached line names)
            update_bom(client, p.parent_code, p.updated_lines)
        except SapError as e:
            add(FAILED, p.parent_code, "", f"Could not update BOM: {e}")
            continue
        add(OK, p.parent_code, "",
            f"BOM updated ({p.current_count} -> {len(p.updated_lines)} line(s)); "
            f"old version saved to the change log")
        _verify_update(client, p, add)

    return results


def _verify_update(client, p, add):
    try:
        bom = get_bom(client, p.parent_code)
        codes = {l["ItemCode"] for l in bom_lines(bom)}
        still = [c for c in p.removed_items if c in codes]
        missing = [a["ItemCode"] for a in p.added_items if a["ItemCode"] not in codes]
        if still:
            add(WARN, p.parent_code, ", ".join(still), "Still in the BOM - removal did not work")
        if missing:
            add(WARN, p.parent_code, ", ".join(missing), "Missing from the BOM - addition did not work")
        for d in p.description_changes:
            actual = item_name(client, d["ItemCode"])
            if actual != d["NewDescription"]:
                add(WARN, p.parent_code, d["ItemCode"],
                    f"Description is \"{actual}\", expected \"{d['NewDescription']}\"")
    except SapError as e:
        add(WARN, p.parent_code, "", f"Could not verify: {e}")


def summary_text(plan, results):
    """Plain-language result for the popup after an export."""
    failed = [r for r in results if r.status == FAILED]
    warned = [r for r in results if r.status == WARN]
    c = plan.counts()
    done = []
    if c["items"]:
        done.append(f"{c['items']} item(s) created in the Item Master")
    if c["create"]:
        done.append(f"{c['create']} BOM(s) created")
    if c["update"]:
        done.append(f"{c['update']} BOM(s) updated")
    return done, failed, warned