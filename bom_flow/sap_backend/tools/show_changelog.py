"""Browse the change log (old versions of BOMs that were changed)."""
from .. import changelog
from ..settings import load_settings

TITLE = "View the change log"


def run():
    path = load_settings().change_log_file
    print(f"Change log file: {path}\n")
    entries = changelog.load(path)
    print("\n".join(changelog.format_entry_list(entries)))
    if not entries:
        return
    choice = input("\nEnter the [number] of an entry to view its full old version, "
                   "or press Enter to exit: ").strip()
    if not choice:
        return
    try:
        entry = entries[int(choice)]
    except (ValueError, IndexError):
        print("Invalid selection.")
        return
    print("\n".join(changelog.format_entry_detail(entry)))
