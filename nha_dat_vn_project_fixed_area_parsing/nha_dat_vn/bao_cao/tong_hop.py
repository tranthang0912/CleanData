from __future__ import annotations
import pandas as pd

def tao_tong_hop(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Tạo các bảng tổng hợp để xuất Excel."""
    missing = df.isna().mean().sort_values(ascending=False).to_frame("ti_le_thieu")
    missing["so_thieu"] = df.isna().sum()

    outlier_cols = [c for c in df.columns if c.startswith("is_outlier_")]
    outlier_counts = pd.DataFrame({
        "so_outlier": [int(df[c].sum()) for c in outlier_cols]
    }, index=outlier_cols)

    summary_missing_outliers = missing.join(outlier_counts, how="left")

    if "tinh_thanh" in df.columns:
        city_summary = (df.groupby("tinh_thanh", dropna=False)
                        .agg(
                            so_mau=("Price", "count"),
                            gia_trung_vi=("Price", "median"),
                            dien_tich_trung_vi=("Area", "median"),
                            gia_m2_trung_vi=("price_per_m2", "median"),
                        )
                        .sort_values("so_mau", ascending=False)
                        .reset_index())
    else:
        city_summary = pd.DataFrame()

    return {
        "summary_missing_outliers": summary_missing_outliers.reset_index().rename(columns={"index": "cot"}),
        "city_summary": city_summary,
        "head_cleaned": df.head(50),
    }
