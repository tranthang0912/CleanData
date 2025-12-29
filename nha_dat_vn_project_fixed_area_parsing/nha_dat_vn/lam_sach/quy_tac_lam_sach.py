from __future__ import annotations
import numpy as np
import pandas as pd
import re

UNKNOWN_SET = {
    "unknown", "unknow", "n/a", "na", "none", "-", "?", "khong ro", "không rõ"
}

def lam_sach_cot_text(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    """Strip khoảng trắng, thay chuỗi rỗng/nan/None thành NA."""
    for c in cols:
        if c not in df.columns:
            continue
        df[c] = df[c].astype("string").str.strip()
        df[c] = df[c].replace({"": pd.NA, "nan": pd.NA, "None": pd.NA})
    return df

def ep_kieu_so(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    """
    Ép kiểu số an toàn (KHÔNG làm tròn / KHÔNG ép int):
    - Giữ phần thập phân nếu có.
    - Hỗ trợ cả định dạng dùng dấu phẩy làm thập phân (VD: 30,5) và định dạng có phân tách hàng nghìn.
      * 1.234,5  -> 1234.5
      * 1,234.5  -> 1234.5
      * 30,5     -> 30.5
    - Loại bỏ ký tự/đơn vị (m2, tỷ, triệu, ...), chỉ giữ chữ số, dấu âm và dấu thập phân.
    """
    for c in cols:
        if c not in df.columns:
            continue

        s = df[c].astype("string").str.strip()

        # Chuẩn hoá một số ký tự khoảng trắng đặc biệt
        s = s.str.replace("\u00a0", "", regex=False)  # NBSP

        def _normalize_number_token(x: str) -> str:
            if x is None:
                return ""
            x = str(x).strip().lower()
            if x in {"", "nan", "none"}:
                return ""
            # Bỏ mọi ký tự không cần thiết, nhưng tạm giữ . và , để xử lý thập phân/hàng nghìn
            x = re.sub(r"[^0-9\-\.,]", "", x)

            if "," in x and "." in x:
                # VN/EU: 1.234,5  (.) hàng nghìn, (,) thập phân
                if x.rfind(",") > x.rfind("."):
                    x = x.replace(".", "")
                    x = x.replace(",", ".")
                else:
                    # US: 1,234.5  (,) hàng nghìn, (.) thập phân
                    x = x.replace(",", "")
            elif "," in x and "." not in x:
                # Chỉ có dấu phẩy: coi là thập phân
                x = x.replace(",", ".")
            else:
                pass

            # Nếu còn nhiều dấu chấm, giữ dấu chấm cuối làm thập phân
            if x.count(".") > 1:
                parts = x.split(".")
                x = "".join(parts[:-1]) + "." + parts[-1]

            return x

        s_norm = s.apply(_normalize_number_token)
        df[c] = pd.to_numeric(s_norm, errors="coerce").astype("Float64")

    return df

def chuan_hoa_unknown(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    """Chuẩn hoá các biến thể thiếu thông tin về nhãn 'unknown'."""
    for c in cols:
        if c not in df.columns:
            continue
        s = df[c].astype("string").str.strip()
        s_lower = s.str.lower()
        df[c] = np.where(s_lower.isin(UNKNOWN_SET), "unknown", s)
        df[c] = pd.Series(df[c], dtype="string").replace({"": pd.NA, "nan": pd.NA})
    return df

def loc_theo_unknown(
    df: pd.DataFrame,
    cot_phan_loai: list[str],
    toi_da_unknown: int,
    loai_unknown_phap_ly: bool,
) -> tuple[pd.DataFrame, dict]:
    """
    Lọc theo quy tắc unknown (giữ nếu unknown/NA <= toi_da_unknown).
    ✅ KHÔNG tạo cột unknown_count trong DataFrame (chỉ dùng biến tạm để lọc).
    """
    rep: dict[str, int] = {}
    df = chuan_hoa_unknown(df, cot_phan_loai)

    # unknown_mask: True nếu NA hoặc 'unknown'
    unknown_mask = pd.DataFrame(False, index=df.index, columns=cot_phan_loai)
    for c in cot_phan_loai:
        if c in df.columns:
            s = df[c].astype("string")
            unknown_mask[c] = s.isna() | (s.str.lower() == "unknown")

    # ✅ biến tạm, KHÔNG gán vào df["unknown_count"]
    unknown_count = unknown_mask.sum(axis=1)

    before = len(df)
    df = df[unknown_count <= toi_da_unknown].copy()
    rep["loai_theo_quy_tac_unknown"] = before - len(df)

    if loai_unknown_phap_ly and "Legal status" in df.columns:
        before = len(df)
        df = df[~(df["Legal status"].astype("string").str.lower() == "unknown")].copy()
        rep["loai_legal_status_unknown"] = before - len(df)

    return df, rep

def tach_tinh_thanh_quan_huyen(df: pd.DataFrame, cot_dia_chi: str = "Address") -> pd.DataFrame:
    """Tách heuristic tỉnh/thành và quận/huyện từ cột địa chỉ theo dấu phẩy."""
    if cot_dia_chi not in df.columns:
        df["tinh_thanh"] = pd.NA
        df["quan_huyen"] = pd.NA
        return df

    parts = df[cot_dia_chi].astype("string").str.split(",", expand=False)
    df["tinh_thanh"] = parts.apply(lambda x: x[-1].strip() if isinstance(x, list) and len(x) >= 1 else pd.NA)
    df["quan_huyen"] = parts.apply(lambda x: x[-2].strip() if isinstance(x, list) and len(x) >= 2 else pd.NA)

    df["tinh_thanh"] = df["tinh_thanh"].astype("string").str.strip().replace({"": pd.NA})
    df["quan_huyen"] = df["quan_huyen"].astype("string").str.strip().replace({"": pd.NA})
    return df

def lam_sach_va_loc(
    df: pd.DataFrame,
    cot_so: list[str],
    cot_phan_loai: list[str],
    cot_dinh_danh: list[str],
    toi_da_unknown: int,
    loai_unknown_phap_ly: bool
) -> tuple[pd.DataFrame, dict]:
    """Pipeline làm sạch chính."""
    report: dict[str, object] = {"so_dong_truoc": len(df)}

    df = lam_sach_cot_text(df, cot_dinh_danh + cot_phan_loai)
    df = ep_kieu_so(df, cot_so)

    before = len(df)
    df = df.drop_duplicates()
    report["loai_trung_lap"] = before - len(df)

    before = len(df)
    for c in ["Area", "Price"]:
        if c in df.columns:
            df = df[df[c].notna()]
    report["loai_thieu_area_hoac_price"] = before - len(df)

    before = len(df)
    if "Area" in df.columns:
        df = df[df["Area"] > 0]
    if "Price" in df.columns:
        df = df[df["Price"] > 0]
    report["loai_area_price_khong_hop_le"] = before - len(df)

    before = len(df)
    if "Area" in df.columns:
        df = df[(df["Area"] >= 5) & (df["Area"] <= 2000)]
    report["loai_area_ngoai_nguong_hop_ly"] = before - len(df)

    df, rep_unknown = loc_theo_unknown(df, cot_phan_loai, toi_da_unknown, loai_unknown_phap_ly)
    report.update(rep_unknown)

    df = tach_tinh_thanh_quan_huyen(df, "Address")

    report["so_dong_sau"] = len(df)
    return df, report
