from __future__ import annotations
import csv
from pathlib import Path
import pandas as pd

def luu_csv_excel(df: pd.DataFrame, out_path: str | Path, sep: str = ",") -> None:
    """Xuất CSV mở bằng Excel: UTF-8-SIG + quoting để không lệch cột."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_path, index=False, encoding="utf-8-sig", sep=sep, quoting=csv.QUOTE_MINIMAL)

def luu_excel_nhieu_sheet(sheets: dict[str, pd.DataFrame], out_path: str | Path) -> None:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(out_path, engine="openpyxl") as w:
        for ten, sdf in sheets.items():
            sdf.to_excel(w, sheet_name=ten[:31], index=False)

def luu_van_ban(noi_dung: str, out_path: str | Path) -> None:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(noi_dung, encoding="utf-8")
