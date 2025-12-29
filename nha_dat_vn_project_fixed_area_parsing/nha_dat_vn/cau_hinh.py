from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path

@dataclass(frozen=True)
class CauHinh:
    """Cấu hình chạy chương trình."""
    duong_dan_vao : Path

    thu_muc_xuat: Path
    dau_phan_cach: str = ","

    # Cột theo dataset
    cot_so: tuple[str, ...] = ("Area","Frontage","Access Road","Floors","Bedrooms","Bathrooms","Price")
    cot_phan_loai: tuple[str, ...] = ("House direction","Balcony direction","Legal status","Furniture state")
    cot_dinh_danh: tuple[str, ...] = ("Address",)

    # Quy tắc lọc Unknown
    toi_da_unknown: int = 1
    loai_unknown_phap_ly: bool = False
