"""SAP Business One side of BOM Bridge (Service Layer).

settings.py        connection settings (sap_settings.json)
client.py          one login/session/request class used by everything
bom_tree.py        SolidWorks BOM table / CSV  ->  parent assemblies + component lines
items.py           Item Master calls (exists, create, rename)
product_trees.py   Bill of Materials calls (get, create, update, delete)
plan.py            compare drawing BOM with SAP and build a preview plan
apply.py           apply a plan to SAP (items, BOMs, change log, verification)
changelog.py       change log (old version of every BOM that was changed)
tools/             command-line admin tools (run them with sap_tools.py)
"""
