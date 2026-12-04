# BOM Bridge  (SolidWorks -> SAP Business One)

Day-to-day use:  `python main.py`  ->  Login  ->  **Import from SolidWorks**  ->  **Export to SAP**
Export first shows a PREVIEW of every change (items to create, BOMs to create/update, quantity and
description changes, removed lines). Nothing is written to SAP until you press **Apply to SAP**.
Before any BOM is changed its old version is saved to the change log.

## Install
    pip install -r requirements.txt            (pywin32 is only needed for "Import from SolidWorks")
Satoshi font (optional): copy the .ttf/.otf files into `assets/fonts/` (otherwise Segoe UI is used).

## SAP settings  -  `sap_settings.json`
Connection details (server, company DB, user, password, warehouse). It contains the SAP password,
so keep it private. Best practice: copy it to `C:\Users\<you>\BOM_Bridge\sap_settings.json`
(that copy is used first). Single values can also be set with environment variables:
BOM_SAP_URL, BOM_SAP_COMPANY, BOM_SAP_USER, BOM_SAP_PASSWORD.
The change log is stored in `C:\Users\<you>\BOM_Bridge\bom_change_log.json`.

## Folder map
    main.py                  start here
    config.py  theme.py  fonts.py  logo.py  main_ui.py      app settings, look, helpers
    auth.py  login_window.py                                 login
    main_window.py                                           Home (2 buttons) + BOM grid
    sap_sync_window.py                                       Export to SAP: preview -> apply -> results
    solidworks_import.py  receiver.py                        BOM from SolidWorks (COM / add-in button)
    sap_settings.json                                        SAP connection settings
    sap_tools.py                                             menu of command-line admin tools
    sap_backend/                                             ALL SAP code
        settings.py      reads sap_settings.json
        client.py        one login / session / request class (re-login on timeout, clear errors)
        bom_tree.py      SolidWorks BOM table or CSV -> assemblies + component lines
        items.py         Item Master: exists, create, rename
        product_trees.py Bills of Materials: get, create, update, delete
        plan.py          compare drawing BOM with SAP -> preview plan (changes nothing)
        apply.py         apply the plan: items, BOMs, change log, verification
        changelog.py     change log read / write / display
        tools/           the admin tools (see below)
    sample_data/         your sample CSVs, items.xlsx, old change log
    assets/              logos, icon, fonts

## Old script  ->  where it went
    api.py                 -> plan.py + apply.py  ("CREATE ITEM", "CREATE BOM")
    update_row.py          -> plan.py + apply.py  (qty / description / add / remove + change log + verify)
    update_qty.py, preview.py -> replaced by the preview in plan.py (it does everything they did)
    changelog.py           -> changelog.py + tools/show_changelog.py
    check_sap.py           -> tools/check_sap.py
    verify all boms.py     -> tools/verify_boms.py   (parents from a CSV, no hard-coded list)
    fixbom.py              -> tools/refresh_names.py
    duplicate.py           -> tools/recreate_bom.py  (any parent, not only SWP-000102)
    revison_log.py         -> tools/remove_item.py
    test_single_bom.py     -> dropped (one-off experiment with hard-coded items)

## Admin tools
    python sap_tools.py

## Build the exe
    pyinstaller --onefile --noconsole --icon assets/app_icon.ico --add-data "assets;assets" --add-data "sap_settings.json;." main.py

## BOM rules
- Multi-level BOM (Level / ITEM NO. like 1, 1.1, 1.2, 1.2.1): every assembly gets its own SAP BOM.
- Flat BOM (no dotted levels): one BOM whose parent is the drawing name.
- The same part twice under one assembly: quantities are added together.
