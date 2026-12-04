"""SAP admin tools menu.   Run:  python sap_tools.py

These are the command-line helpers (they use the same SAP code as the app).
Day-to-day work is done in the app: Import from SolidWorks -> Export to SAP.
"""
from sap_backend.client import SapError
from sap_backend.settings import SettingsError
from sap_backend.tools import (check_sap, recreate_bom, refresh_names, remove_item,
                               show_changelog, sync_csv, verify_boms)

TOOLS = [sync_csv, check_sap, verify_boms, show_changelog,
         remove_item, refresh_names, recreate_bom]


def main():
    while True:
        print("\n=== BOM Bridge - SAP tools ===")
        for i, tool in enumerate(TOOLS, 1):
            print(f"  {i}. {tool.TITLE}")
        print("  0. Exit")
        choice = input("\nChoose: ").strip()
        if choice in ("0", ""):
            return
        try:
            tool = TOOLS[int(choice) - 1]
        except (ValueError, IndexError):
            print("Invalid choice.")
            continue
        print(f"\n--- {tool.TITLE} ---")
        try:
            tool.run()
        except (SapError, SettingsError, OSError, ValueError) as e:
            print(f"\nERROR: {e}")
        except KeyboardInterrupt:
            print("\nCancelled.")


if __name__ == "__main__":
    main()
