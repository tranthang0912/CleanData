"""
nha_dat_vn.bao_cao.profile_dinh_tinh

Thống kê dữ liệu định tính theo kiểu "card" giống ảnh bạn gửi:
- [null] hiển thị riêng (nếu có)
- Top-K category
- Other (N) gộp phần còn lại (N = số lượng category bị gộp)
- Có thể xuất sang DataFrame "long" để ghi Excel/CSV

Dùng cho:
- UI Tkinter (render card)
- Xuất báo cáo profiling
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional, Tuple

import pandas as pd


# =========================
# Data structures
# =========================

@dataclass(frozen=True)
class CardRow:
    """Một dòng trong card."""
    label: str          # ví dụ: "[null]", "Đông - Nam", "Other (7075)"
    share_pct: float    # 0..100
    count: int          # số lượng bản ghi thuộc nhóm này


@dataclass(frozen=True)
class CategoricalCard:
    """Kết quả profiling 1 cột định tính theo dạng card."""
    column: str
    total: int
    n_unique_non_null: int
    missing_count: int
    missing_pct: float
    rows: Tuple[CardRow, ...]   # các dòng hiển thị (thường 3–6 dòng)


# =========================
# Helpers
# =========================

def _to_series(df: pd.DataFrame, col: str) -> pd.Series:
    if col not in df.columns:
        raise KeyError(f"Column not found: {col}")
    s = df[col]
    # giữ nguyên kiểu, nhưng đảm bảo Series
    return s


def _value_counts_with_null(s: pd.Series) -> Tuple[int, int, pd.Series]:
    """
    Trả:
    - total: tổng số dòng (kể cả NaN)
    - missing: số NaN
    - vc: value_counts của non-null (index=category, value=count)
    """
    total = int(len(s))
    missing = int(s.isna().sum())
    vc = s.dropna().value_counts(dropna=False)
    return total, missing, vc


def _pct(count: int, total: int) -> float:
    if total <= 0:
        return 0.0
    return round(count * 100.0 / total, 2)


# =========================
# Public APIs
# =========================

def build_categorical_card(
    df: pd.DataFrame,
    col: str,
    *,
    top_k: int = 2,
    min_share_pct: Optional[float] = None,
    show_null_first: bool = True,
    null_label: str = "[null]",
    other_label: str = "Other",
) -> CategoricalCard:
    """
    Tạo card thống kê cho 1 cột định tính.

    Quy tắc chọn category để hiển thị:
    - Nếu min_share_pct được set: giữ các category có share >= min_share_pct (tối đa vẫn bị cắt bởi top_k nếu top_k>0)
    - Nếu min_share_pct=None: giữ Top-K theo count (top_k)
    - Phần còn lại gộp thành Other (N)

    top_k:
    - top_k <= 0: không hiển thị top category, chỉ hiển thị null + Other (tức là all non-null gộp)
    """
    s = _to_series(df, col)
    total, missing, vc_non_null = _value_counts_with_null(s)

    # n_unique non-null
    n_unique_non_null = int(s.dropna().nunique())

    rows: List[CardRow] = []

    # 1) null row
    if missing > 0 and show_null_first:
        rows.append(CardRow(label=null_label, share_pct=_pct(missing, total), count=missing))

    # 2) chọn top categories (trên non-null)
    # vc_non_null là counts cho non-null
    vc = vc_non_null  # Series index=category, values=count

    if len(vc) == 0:
        # toàn null
        return CategoricalCard(
            column=col,
            total=total,
            n_unique_non_null=n_unique_non_null,
            missing_count=missing,
            missing_pct=_pct(missing, total),
            rows=tuple(rows),
        )

    if min_share_pct is not None:
        # lọc theo share trước
        tmp = vc[vc.apply(lambda c: (c * 100.0 / total) >= min_share_pct)]
        # nếu top_k > 0 thì vẫn giới hạn số lượng hiển thị
        if top_k > 0:
            tmp = tmp.head(top_k)
        shown = tmp
    else:
        shown = vc.head(top_k) if top_k > 0 else vc.iloc[0:0]

    shown_keys = set(shown.index.tolist())

    # 3) add shown category rows
    for k, c in shown.items():
        rows.append(CardRow(label=str(k), share_pct=_pct(int(c), total), count=int(c)))

    # 4) other = tổng phần còn lại (non-null nhưng không được show)
    other_vc = vc[~vc.index.isin(shown_keys)]
    other_count = int(other_vc.sum())
    other_n = int(other_vc.shape[0])

    if other_count > 0:
        rows.append(CardRow(label=f"{other_label} ({other_n})", share_pct=_pct(other_count, total), count=other_count))

    # 5) nếu không show_null_first thì add null cuối
    if missing > 0 and not show_null_first:
        rows.append(CardRow(label=null_label, share_pct=_pct(missing, total), count=missing))

    return CategoricalCard(
        column=col,
        total=total,
        n_unique_non_null=n_unique_non_null,
        missing_count=missing,
        missing_pct=_pct(missing, total),
        rows=tuple(rows),
    )


def cards_to_long_df(cards: Iterable[CategoricalCard]) -> pd.DataFrame:
    """
    Chuyển danh sách card -> DataFrame dạng long để export:
    columns: column, label, count, share_pct, total, n_unique_non_null, missing_count, missing_pct
    """
    records: List[Dict[str, Any]] = []
    for card in cards:
        for r in card.rows:
            records.append(
                dict(
                    column=card.column,
                    label=r.label,
                    count=r.count,
                    share_pct=r.share_pct,
                    total=card.total,
                    n_unique_non_null=card.n_unique_non_null,
                    missing_count=card.missing_count,
                    missing_pct=card.missing_pct,
                )
            )
    return pd.DataFrame.from_records(records)


def profile_categorical_columns(
    df: pd.DataFrame,
    cols: Optional[List[str]] = None,
    *,
    top_k: int = 2,
    min_share_pct: Optional[float] = None,
    show_null_first: bool = True,
) -> List[CategoricalCard]:
    """
    Tạo card cho nhiều cột định tính.
    Nếu cols=None: tự động lấy các cột dtype object/category/bool.
    """
    if cols is None:
        cols = [
            c for c in df.columns
            if (pd.api.types.is_object_dtype(df[c]) or pd.api.types.is_categorical_dtype(df[c]) or pd.api.types.is_bool_dtype(df[c]))
        ]
    return [
        build_categorical_card(
            df, c,
            top_k=top_k,
            min_share_pct=min_share_pct,
            show_null_first=show_null_first,
        )
        for c in cols
    ]


# =========================
# Small demo (optional)
# =========================

if __name__ == "__main__":
    demo = pd.DataFrame(
        {
            "House direction": [None, None, "Đông - Nam", "Đông - Nam", "Tây", "Bắc", "Tây", None],
            "Balcony direction": [None, "Đông - Nam", None, None, "Tây", None, "Nam", None],
        }
    )
    cards = profile_categorical_columns(demo, top_k=1)
    for c in cards:
        print("\n", c.column)
        for r in c.rows:
            print(f"{r.label:>12}: {r.share_pct:>6.2f}%  ({r.count})")
    print("\nLong DF:\n", cards_to_long_df(cards))
