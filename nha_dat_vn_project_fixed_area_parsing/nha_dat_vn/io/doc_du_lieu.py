from __future__ import annotations
import pandas as pd

def doc_dataset_csv(path: str, sep: str = ",") -> pd.DataFrame:
    """Đọc CSV ổn định trên Windows (tránh lỗi BOM và dòng lỗi nhẹ)."""
    df = pd.read_csv(path, sep=sep, encoding="utf-8-sig", engine="python")
    df.columns = [c.strip() for c in df.columns]
    return df
