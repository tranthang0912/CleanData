from __future__ import annotations
import numpy as np
import pandas as pd

# def tinh_zscore(series: pd.Series) -> pd.Series:
#     s = pd.to_numeric(series, errors="coerce")
#     mu = s.mean(skipna=True)
#     sigma = s.std(skipna=True)
#     if sigma == 0 or pd.isna(sigma):
#         return pd.Series([pd.NA] * len(s), index=s.index, dtype="Float64")
#     return ((s - mu) / sigma).astype("Float64")

# def danh_dau_outlier_iqr(series: pd.Series) -> pd.Series:
#     s = pd.to_numeric(series, errors="coerce")
#     q1 = s.quantile(0.25)
#     q3 = s.quantile(0.75)
#     iqr = q3 - q1
#     if pd.isna(iqr) or iqr == 0:
#         return pd.Series([False] * len(s), index=s.index)
#     lower = q1 - 1.5 * iqr
#     upper = q3 + 1.5 * iqr
#     return ((s < lower) | (s > upper)).fillna(False)

def tao_dac_trung(df: pd.DataFrame) -> pd.DataFrame:
    """
    Giữ nguyên dữ liệu gốc, chỉ thêm:
    - price_per_m2 = Price / Area
    Không tạo z-score, không tạo is_outlier_*.
    """
    df = df.copy()

    if "Price" in df.columns and "Area" in df.columns:
        price = pd.to_numeric(df["Price"], errors="coerce")
        area = pd.to_numeric(df["Area"], errors="coerce")

        # tránh chia cho 0
        df["price_per_m2"] = (price / area).replace([np.inf, -np.inf], np.nan)

    return df

# def tao_dac_trung(df: pd.DataFrame) -> pd.DataFrame:
#     """Tạo đặc trưng: giá/m2, z-score, cờ outlier."""
#     df = df.copy()
#     if "Price" in df.columns and "Area" in df.columns:
#         df["price_per_m2"] = (df["Price"] / df["Area"]).replace([np.inf, -np.inf], np.nan)
#
#     if "Area" in df.columns:
#         df["Area_z"] = tinh_zscore(df["Area"])
#         df["is_outlier_Area"] = danh_dau_outlier_iqr(df["Area"])
#     if "Price" in df.columns:
#         df["Price_z"] = tinh_zscore(df["Price"])
#         df["is_outlier_Price"] = danh_dau_outlier_iqr(df["Price"])
#     if "price_per_m2" in df.columns:
#         df["price_per_m2_z"] = tinh_zscore(df["price_per_m2"])
#         df["is_outlier_price_per_m2"] = danh_dau_outlier_iqr(df["price_per_m2"])
#
#     if "Frontage" in df.columns:
#         df["is_outlier_Frontage"] = danh_dau_outlier_iqr(df["Frontage"])
#     if "Access Road" in df.columns:
#         df["is_outlier_AccessRoad"] = danh_dau_outlier_iqr(df["Access Road"])
#     return df
