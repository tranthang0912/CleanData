from __future__ import annotations

import argparse
from pathlib import Path
from datetime import datetime

from nha_dat_vn.cau_hinh import CauHinh
from nha_dat_vn.io.doc_du_lieu import doc_dataset_csv
from nha_dat_vn.io.ghi_du_lieu import luu_csv_excel, luu_excel_nhieu_sheet, luu_van_ban
from nha_dat_vn.tien_ich.ghi_log import lay_logger
from nha_dat_vn.lam_sach.quy_tac_lam_sach import lam_sach_va_loc
from nha_dat_vn.chuan_hoa.dac_trung import tao_dac_trung
from nha_dat_vn.bao_cao.tong_hop import tao_tong_hop

# NEW: profiling định tính kiểu card
from nha_dat_vn.bao_cao.profile_dinh_tinh import profile_categorical_columns, cards_to_long_df

# Optional: biểu đồ (có thể tắt bằng flag)
from nha_dat_vn.truc_quan.bieu_do import ve_bieu_do


def chay_quy_trinh(
    duong_dan_vao: str | Path,
    thu_muc_xuat: str | Path,
    sep: str = ",",
    *,
    tao_bieu_do: bool = True,
    top_k_dinh_tinh: int = 2,
    min_share_pct_dinh_tinh: float | None = None,
) -> dict:
    thu_muc_xuat = Path(thu_muc_xuat)
    thu_muc_xuat.mkdir(parents=True, exist_ok=True)
    logger = lay_logger(thu_muc_xuat / "run.log")

    cau_hinh = CauHinh(duong_dan_vao=Path(duong_dan_vao), thu_muc_xuat=thu_muc_xuat, dau_phan_cach=sep)

    logger.info("Đọc dữ liệu: %s", cau_hinh.duong_dan_vao)
    du_lieu_goc = doc_dataset_csv(str(cau_hinh.duong_dan_vao), sep=cau_hinh.dau_phan_cach)

    logger.info("Làm sạch + lọc dữ liệu...")
    du_lieu_sach, bao_cao_lam_sach = lam_sach_va_loc(
        du_lieu_goc,
        cot_so=list(cau_hinh.cot_so),
        cot_phan_loai=list(cau_hinh.cot_phan_loai),
        cot_dinh_danh=list(cau_hinh.cot_dinh_danh),
        toi_da_unknown=cau_hinh.toi_da_unknown,
        loai_unknown_phap_ly=cau_hinh.loai_unknown_phap_ly,
    )

    logger.info("Tạo đặc trưng...")
    du_lieu_dac_trung = tao_dac_trung(du_lieu_sach)

    # 1) Xuất cleaned.csv
    duong_dan_cleaned = thu_muc_xuat / "cleaned.csv"
    luu_csv_excel(du_lieu_dac_trung, duong_dan_cleaned, sep=cau_hinh.dau_phan_cach)

    # 2) Summary định lượng (nhiều sheet)
    logger.info("Tạo tổng hợp (summary) định lượng...")
    summaries = tao_tong_hop(du_lieu_dac_trung)
    duong_dan_summary = thu_muc_xuat / "summary.xlsx"
    luu_excel_nhieu_sheet(summaries, duong_dan_summary)

    # 3) NEW: Profiling định tính kiểu card -> xuất excel/csv
    logger.info("Tạo thống kê định tính kiểu card ([null] + Top-K + Other)...")
    cards = profile_categorical_columns(
        du_lieu_dac_trung,
        cols=list(cau_hinh.cot_phan_loai) if getattr(cau_hinh, "cot_phan_loai", None) else None,
        top_k=top_k_dinh_tinh,
        min_share_pct=min_share_pct_dinh_tinh,
        show_null_first=True,
    )
    df_dinh_tinh_long = cards_to_long_df(cards)

    duong_dan_dinh_tinh_excel = thu_muc_xuat / "profile_dinh_tinh.xlsx"
    # ghi 1 sheet long cho dễ pivot/BI
    luu_excel_nhieu_sheet({"PROFILE_DINH_TINH_LONG": df_dinh_tinh_long}, duong_dan_dinh_tinh_excel)

    duong_dan_dinh_tinh_csv = thu_muc_xuat / "profile_dinh_tinh_long.csv"
    df_dinh_tinh_long.to_csv(duong_dan_dinh_tinh_csv, index=False, encoding="utf-8-sig")

    # 4) (Optional) Vẽ biểu đồ
    plot_paths: list[str] = []
    if tao_bieu_do:
        logger.info("Vẽ biểu đồ...")
        plots_dir = thu_muc_xuat / "plots"
        plot_paths = ve_bieu_do(du_lieu_dac_trung, plots_dir) or []
    else:
        logger.info("Bỏ qua vẽ biểu đồ theo cấu hình.")

    # 5) report.txt
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lines: list[str] = []
    lines.append("=== BAO CAO XU LY DU LIEU NHA DAT ===")
    lines.append(f"Thoi gian: {now}")
    lines.append(f"Input: {cau_hinh.duong_dan_vao}")
    lines.append(f"Output: {thu_muc_xuat}")
    lines.append("")

    lines.append("=== THONG KE LAM SACH ===")
    for k, v in bao_cao_lam_sach.items():
        lines.append(f"{k}: {v}")
    lines.append("")

    lines.append("=== FILE XUAT RA ===")
    lines.append(str(duong_dan_cleaned))
    lines.append(str(duong_dan_summary))
    lines.append(str(duong_dan_dinh_tinh_excel))
    lines.append(str(duong_dan_dinh_tinh_csv))
    lines.append("")

    lines.append("=== BIEU DO (PNG) ===")
    if tao_bieu_do:
        lines.extend(plot_paths or ["(Khong tao duoc bieu do nao)"])
    else:
        lines.append("(Da tat bieu do)")

    luu_van_ban("\n".join(lines), thu_muc_xuat / "report.txt")

    logger.info("Xong. Output: %s", thu_muc_xuat)
    return {
        "outdir": str(thu_muc_xuat),
        "cleaned": str(duong_dan_cleaned),
        "summary": str(duong_dan_summary),
        "profile_categorical_excel": str(duong_dan_dinh_tinh_excel),
        "profile_categorical_csv": str(duong_dan_dinh_tinh_csv),
        "plots": plot_paths,
    }


def _project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _resolve_input_path(p: str | Path) -> Path:
    p = Path(p)
    if p.is_absolute():
        return p
    return (_project_root() / p).resolve()


def build_argparser() -> argparse.ArgumentParser:
    root = _project_root()
    default_input = root / "data" / "vietnam_housing_dataset.csv"

    p = argparse.ArgumentParser(description="Làm sạch + chuẩn hoá + báo cáo dữ liệu nhà đất (CSV).")
    p.add_argument("--input", default=str(default_input), help=f"Đường dẫn file CSV nguồn. Mặc định: {default_input}")
    p.add_argument("--outdir", default=str(root / "output"), help="Thư mục xuất kết quả. Mặc định: output")
    p.add_argument("--sep", default=",", help="Dấu phân cách CSV: ',' hoặc ';'")

    # NEW flags
    p.add_argument("--no-plots", action="store_true", help="Tắt bước vẽ biểu đồ.")
    p.add_argument("--topk-cat", type=int, default=2, help="Top-K category hiển thị cho mỗi cột định tính.")
    p.add_argument(
        "--min-share-cat",
        type=float,
        default=None,
        help="Ngưỡng % tối thiểu để hiển thị category (nếu set, sẽ ưu tiên lọc theo % trước).",
    )
    return p


def main() -> None:
    args = build_argparser().parse_args()

    input_path = _resolve_input_path(args.input)
    outdir_path = _resolve_input_path(args.outdir)

    if not input_path.exists():
        raise FileNotFoundError(
            f"Không tìm thấy file input: {input_path}\n"
            f"Gợi ý: đặt CSV vào {(_project_root()/'data').resolve()} hoặc truyền --input <đường dẫn tuyệt đối>."
        )

    chay_quy_trinh(
        input_path,
        outdir_path,
        sep=args.sep,
        tao_bieu_do=not args.no_plots,
        top_k_dinh_tinh=args.topk_cat,
        min_share_pct_dinh_tinh=args.min_share_cat,
    )


if __name__ == "__main__":
    main()
