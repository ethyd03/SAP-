"""Turn a SolidWorks BOM table (or a CSV of it) into parent assemblies and their lines.

Multi-level BOM  - has a 'Level' (or 'ITEM NO.') column such as 1, 1.1, 1.2, 1.2.1 ...
                   every assembly gets its own SAP BOM made of its direct children.
Flat BOM         - no dotted levels: the FIRST row is the top item (the parent, e.g. SWP-000102,
                   the first row of the Item Master data) and all other rows are its components.
                   The drawing file name is never used as an item code.

If the same part appears twice under one assembly, the quantities are added together.
"""
import csv
import os
from dataclasses import dataclass

LEVEL_KEYS = ("LEVEL", "ITEM NO", "ITEM #")
PART_KEYS = ("PART NUMBER", "PART NO", "PARTNUMBER", "PART #", "ITEM CODE")
DESC_KEYS = ("DESCRIPTION", "DESC")
QTY_KEYS = ("QTY", "QUANTITY")
MATERIAL_KEYS = ("MATERIAL",)


@dataclass
class BomLine:
    item_code: str
    quantity: float = 1.0
    description: str = ""
    material: str = ""


class BomTree:
    def __init__(self, drawing=""):
        self.drawing = drawing
        self.root = ""                  # top assembly
        self.parents = {}               # parent code -> [BomLine]   (in drawing order)
        self.descriptions = {}          # every item code -> description
        self.hierarchical = False

    @property
    def parent_codes(self):
        """Assemblies that actually have components."""
        return [p for p, lines in self.parents.items() if lines]

    def line_count(self):
        return sum(len(lines) for lines in self.parents.values())


# ----------------------------------------------------------------------
def _norm(text):
    return " ".join(str(text).upper().split())


def _find(headers, keys):
    norm = [_norm(h) for h in headers]
    for key in keys:
        for i, h in enumerate(norm):
            if key in h:
                return i
    return None


def to_float(text, default=1.0):
    try:
        return float(str(text).strip().replace(",", "."))
    except ValueError:
        return default


def parse_table(headers, rows, drawing=""):
    """headers: list of column titles, rows: list of lists of cell text."""
    i_level = _find(headers, LEVEL_KEYS)
    i_part = _find(headers, PART_KEYS)
    i_desc = _find(headers, DESC_KEYS)
    i_qty = _find(headers, QTY_KEYS)
    i_mat = _find(headers, MATERIAL_KEYS)
    if i_part is None:                       # fall back to the 2nd column (1st is usually the level)
        i_part = 1 if len(headers) > 1 else 0

    def cell(row, i):
        return str(row[i]).strip() if i is not None and i < len(row) else ""

    tree = BomTree(drawing)
    tree.hierarchical = i_level is not None and any("." in cell(r, i_level) for r in rows)

    def add_line(parent, code, qty, desc, material):
        lines = tree.parents.setdefault(parent, [])
        for line in lines:
            if line.item_code == code:       # same part twice under one assembly -> add up
                line.quantity += qty
                return
        lines.append(BomLine(code, qty, desc, material))

    current_by_depth = {}
    for row in rows:
        code = cell(row, i_part)
        if not code:
            continue
        desc = cell(row, i_desc)
        qty = to_float(cell(row, i_qty)) if cell(row, i_qty) else 1.0
        material = cell(row, i_mat)
        if desc or code not in tree.descriptions:
            tree.descriptions[code] = desc or tree.descriptions.get(code, "")

        if not tree.hierarchical:
            if not tree.root:
                tree.root = code                     # first row = top item
                tree.parents.setdefault(code, [])
            elif code != tree.root:
                add_line(tree.root, code, qty, desc, material)
            continue

        depth = cell(row, i_level).count(".") + 1
        if depth == 1:
            current_by_depth = {1: code}
            tree.parents.setdefault(code, [])
            tree.root = tree.root or code
        else:
            parent = current_by_depth.get(depth - 1)
            current_by_depth[depth] = code
            if parent:
                add_line(parent, code, qty, desc, material)
    return tree


def parse_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        data = list(csv.reader(f))
    if not data:
        raise ValueError("The CSV file is empty.")
    return parse_table(data[0], data[1:], os.path.basename(path))