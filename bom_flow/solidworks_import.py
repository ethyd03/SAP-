"""Read a BOM table from a SolidWorks drawing through COM (needs pywin32)."""
from config import SW_DOC_DRAWING, SW_OPEN_SILENT, SW_OPEN_READONLY

try:
    import pythoncom
    import win32com.client
    from win32com.client import VARIANT
    HAVE_SW = True
except ImportError:          # app still runs (receiver / CSV only) without pywin32
    HAVE_SW = False


def get_solidworks_app():
    try:
        return win32com.client.GetActiveObject("SldWorks.Application")
    except Exception:
        app = win32com.client.Dispatch("SldWorks.Application")
        app.Visible = True
        return app


def open_drawing(app, path):
    errors = VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
    warnings = VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
    model = app.OpenDoc6(path, SW_DOC_DRAWING, SW_OPEN_SILENT | SW_OPEN_READONLY,
                         "", errors, warnings)
    if model is None:
        raise RuntimeError(f"Could not open drawing. Error code: {errors.value}")
    return model


def read_bom_from_drawing(model):
    """Return (headers, rows) of the first BOM table in the drawing."""
    if model.GetType != SW_DOC_DRAWING:
        raise RuntimeError("The active document is not a drawing (.slddrw).")

    feat = model.FirstFeature
    while feat is not None:
        if feat.GetTypeName2 == "BomFeat":
            tables = feat.GetSpecificFeature2.GetTableAnnotations
            table = tables[0]
            cols = table.ColumnCount
            headers = [table.Text(0, c).strip() for c in range(cols)]
            rows = []
            for r in range(1, table.RowCount):
                row = [table.Text(r, c).strip() for c in range(cols)]
                if any(row):
                    rows.append(row)
            return headers, rows
        feat = feat.GetNextFeature
    raise RuntimeError("No BOM table found in this drawing.")


def import_from_solidworks(path=""):
    """Import from the drawing currently open in SolidWorks (or from a file path).
    Runs in a background thread, so COM is initialised here.
    Returns (headers, rows, drawing_name)."""
    import os
    pythoncom.CoInitialize()
    try:
        app = get_solidworks_app()
        if path:
            model = open_drawing(app, path)
        else:
            model = app.ActiveDoc
            if model is None:
                raise RuntimeError("No document open in SolidWorks. Open a drawing first.")
        headers, rows = read_bom_from_drawing(model)
        return headers, rows, os.path.basename(model.GetPathName)
    finally:
        pythoncom.CoUninitialize()
