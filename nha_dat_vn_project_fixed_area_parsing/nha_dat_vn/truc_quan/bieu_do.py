from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


# =========================
# Helper functions
# =========================

def _hist_price_kde(df: pd.DataFrame, out_path: Path) -> bool:
    if "Price" not in df.columns:
        return False

    s = pd.to_numeric(df["Price"], errors="coerce").dropna()
    if s.empty:
        return False

    fig, ax = plt.subplots(figsize=(10, 5))
    ax.hist(s, bins=50, alpha=0.7)

    # KDE nếu có scipy
    try:
        from scipy.stats import gaussian_kde  # type: ignore
        xs = np.linspace(float(s.min()), float(s.max()), 300)
        kde = gaussian_kde(s.to_numpy())
        ys = kde(xs)
        # scale KDE cho cùng "đơn vị" với histogram
        ax.plot(xs, ys * len(s) * (xs[1] - xs[0]))
    except Exception:
        pass

    ax.set_title("Distribution of Price")
    ax.set_xlabel("Price")
    ax.set_ylabel("Count")
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return True


def _scatter(df: pd.DataFrame, x: str, out_path: Path, title: str) -> bool:
    if x not in df.columns or "Price" not in df.columns:
        return False

    tmp = df[[x, "Price"]].copy()
    tmp[x] = pd.to_numeric(tmp[x], errors="coerce")
    tmp["Price"] = pd.to_numeric(tmp["Price"], errors="coerce")
    tmp = tmp.dropna()
    if tmp.empty:
        return False

    if len(tmp) > 12000:
        tmp = tmp.sample(12000, random_state=42)

    plt.figure(figsize=(10, 5))
    plt.scatter(tmp[x], tmp["Price"], s=30, alpha=0.6)
    plt.title(title)
    plt.xlabel(x)
    plt.ylabel("Price")
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(out_path, dpi=150)
    plt.close()
    return True


def _corr_heatmap_full(df: pd.DataFrame, out_path: Path) -> bool:
    num_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    if len(num_cols) < 2:
        return False

    corr = df[num_cols].corr()
    n = len(corr.columns)

    plt.figure(figsize=(min(28, 0.75 * n), min(22, 0.55 * n)))
    im = plt.imshow(corr, aspect="auto")
    plt.title("Correlation Heatmap (Numeric only)")
    plt.xticks(range(n), corr.columns, rotation=90, fontsize=9)
    plt.yticks(range(n), corr.index, fontsize=9)
    plt.colorbar(im)

    for i in range(n):
        for j in range(n):
            v = corr.iloc[i, j]
            if not pd.isna(v):
                plt.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=8)

    plt.tight_layout()
    plt.savefig(out_path, dpi=150)
    plt.close()
    return True


def _plot_each_numeric_column_distribution(df: pd.DataFrame, out_dir: Path) -> list[str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths: list[str] = []

    for col in df.columns:
        s = pd.to_numeric(df[col], errors="coerce").dropna()
        if s.shape[0] < 10:
            continue

        safe_name = (
            col.strip().lower()
            .replace(" ", "_")
            .replace("/", "_")
            .replace("\\", "_")
            .replace(":", "_")
        )
        out_path = out_dir / f"dist_{safe_name}.png"

        fig, ax = plt.subplots(figsize=(10, 5))
        ax.hist(s, bins=40, alpha=0.75)

        try:
            from scipy.stats import gaussian_kde  # type: ignore
            xs = np.linspace(float(s.min()), float(s.max()), 300)
            kde = gaussian_kde(s.to_numpy())
            ys = kde(xs)
            ax.plot(xs, ys * len(s) * (xs[1] - xs[0]))
        except Exception:
            pass

        ax.set_title(f"Distribution of {col}")
        ax.set_xlabel(col)
        ax.set_ylabel("Count")
        ax.grid(True, alpha=0.3)
        fig.tight_layout()
        fig.savefig(out_path, dpi=150)
        plt.close(fig)
        paths.append(str(out_path))

    return paths


def _pie_categorical(
    df: pd.DataFrame,
    col: str,
    out_path: Path,
    title: str,
    top_n: int = 6,
    min_pct_other: float = 0.03,
    keep_unknown: bool = True,
) -> bool:
    """
    Pie chart cho cột định tính:
    - Chuẩn hoá NA/""/"nan"/"None" -> unknown
    - Gộp nhóm nhỏ -> others
    - Legend bên phải: CHỈ HIỆN TÊN (không %/count)
    - Không hiện % trên miếng bánh
    """
    if col not in df.columns:
        return False

    s = df[col].astype("string").str.strip()
    s = s.replace({"": pd.NA, "nan": pd.NA, "None": pd.NA})
    s = s.fillna("unknown").str.lower()

    vc = s.value_counts(dropna=False)
    if vc.sum() == 0:
        return False

    keep = vc.head(top_n).copy()

    if keep_unknown and "unknown" in vc.index and "unknown" not in keep.index:
        keep["unknown"] = int(vc["unknown"])

    others_count = int(vc.sum() - keep.sum())
    if others_count > 0:
        keep["others"] = others_count

    tiny = keep[(keep / keep.sum()) < min_pct_other].copy()
    if keep_unknown and "unknown" in tiny.index:
        tiny = tiny.drop(index="unknown", errors="ignore")

    if not tiny.empty:
        keep["others"] = int(keep.get("others", 0) + tiny.sum())
        keep = keep.drop(index=tiny.index, errors="ignore")

    if "others" in keep.index and int(keep["others"]) <= 0:
        keep = keep.drop(index="others")

    if keep.empty:
        return False

    labels = keep.index.tolist()
    values = keep.values.astype(int).tolist()

    fig, ax = plt.subplots(figsize=(9.5, 5.5))
    wedges, _ = ax.pie(values, labels=None, startangle=90)

    ax.legend(
        wedges,
        labels,
        loc="center left",
        bbox_to_anchor=(1.02, 0.5),
        frameon=False
    )

    ax.set_title(title)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return True


def _guess_province_col(df: pd.DataFrame) -> str | None:
    """Tự đoán cột tỉnh/thành."""
    candidates = [
        "Province", "province",
        "tinh_thanh", "Tỉnh/Thành", "tỉnh_thành",
        "Tinh_Thanh", "TINH_THANH",
    ]
    for c in candidates:
        if c in df.columns:
            return c
    return None


def _boxplot_price_by_province(
    df: pd.DataFrame,
    out_path: Path,
    *,
    province_col: str | None = None,
    top_n: int = 15,          # ✅ TOP 15 tỉnh
    min_group_size: int = 30,
) -> bool:
    """
    Boxplot Price theo tỉnh/thành (DẠNG DỌC).
    Chú thích rõ: Top 15 tỉnh theo số lượng mẫu (count), và sắp xếp theo median Price.
    """
    if "Price" not in df.columns:
        return False

    prov_col = province_col or _guess_province_col(df)
    if not prov_col or prov_col not in df.columns:
        return False

    tmp = df[[prov_col, "Price"]].copy()
    tmp[prov_col] = tmp[prov_col].astype("string").str.strip()
    tmp["Price"] = pd.to_numeric(tmp["Price"], errors="coerce")
    tmp = tmp.dropna(subset=[prov_col, "Price"])
    tmp = tmp[tmp[prov_col] != ""]
    if tmp.empty:
        return False

    # ✅ Top 15 tỉnh theo COUNT (lọc thêm điều kiện min_group_size)
    counts = tmp[prov_col].value_counts()
    keep = counts[counts >= min_group_size].head(top_n).index.tolist()
    if not keep:
        return False

    tmp = tmp[tmp[prov_col].isin(keep)]

    # ✅ sort theo median (để đọc dễ: từ median thấp -> cao)
    med = tmp.groupby(prov_col)["Price"].median().sort_values(ascending=True)
    ordered_prov = med.index.tolist()
    data = [tmp.loc[tmp[prov_col] == p, "Price"].to_numpy() for p in ordered_prov]

    fig, ax = plt.subplots(figsize=(12.5, 6.2))

    bp = ax.boxplot(
        data,
        vert=True,
        labels=[str(p) for p in ordered_prov],
        showfliers=True,
        patch_artist=True,  # ✅ tô màu box
    )

    # ✅ tô màu đẹp, tự động
    cmap = plt.get_cmap("tab20")
    for i, box in enumerate(bp["boxes"]):
        box.set_facecolor(cmap(i % 20))
        box.set_alpha(0.65)
        box.set_linewidth(1.1)

    for m in bp["medians"]:
        m.set_color("black")
        m.set_linewidth(1.2)

    # ✅ Title + chú thích "Top 15 theo count"
    ax.set_title(
        f"Price vs {prov_col} — Top {len(ordered_prov)} provinces"
    )
    ax.set_ylabel("Price")
    ax.set_xlabel(prov_col)

    # ✅ tick label dễ đọc
    ax.tick_params(axis="x", labelrotation=35)
    ax.grid(True, axis="y", alpha=0.3)

    # ✅ chừa đáy tránh đè chữ
    fig.tight_layout()
    fig.subplots_adjust(bottom=0.24)

    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return True


# =========================
# MAIN FUNCTION
# =========================

def ve_bieu_do(df: pd.DataFrame, plots_dir: str | Path) -> list[str]:
    """
    Vẽ biểu đồ và lưu PNG vào plots_dir + plots_dir/per_column
    - Định lượng: Price hist+kde, scatter vs Price, corr heatmap, per-column distributions
    - Định tính: Pie cho Legal status + Furniture state
    - NEW: Boxplot Price theo Province/tinh_thanh: TOP 15 tỉnh theo count, sort theo median Price
    """
    plots_dir = Path(plots_dir)
    plots_dir.mkdir(parents=True, exist_ok=True)

    # Xóa ảnh cũ trong folder chính
    for p in plots_dir.glob("*.png"):
        p.unlink(missing_ok=True)

    # Xóa ảnh cũ trong folder per_column
    per_col_dir = plots_dir / "per_column"
    per_col_dir.mkdir(parents=True, exist_ok=True)
    for p in per_col_dir.glob("*.png"):
        p.unlink(missing_ok=True)

    paths: list[str] = []

    # 1) Histogram + KDE của Price
    p = plots_dir / "price_hist_kde.png"
    if _hist_price_kde(df, p):
        paths.append(str(p))

    # 2) Scatter vs Price
    for col in ["Area", "Frontage", "Access Road", "Floors", "Bedrooms", "Bathrooms"]:
        if col not in df.columns:
            continue
        if pd.to_numeric(df[col], errors="coerce").dropna().shape[0] < 10:
            continue
        fname = f"scatter_{col.lower().replace(' ', '_')}_vs_price.png"
        p = plots_dir / fname
        if _scatter(df, col, p, f"Scatter Plot: {col} vs Price"):
            paths.append(str(p))

    # 3) Correlation heatmap (numeric only)
    p = plots_dir / "correlation_heatmap_full.png"
    if _corr_heatmap_full(df, p):
        paths.append(str(p))

    # 4) Pie charts cho 2 cột định tính
    p = plots_dir / "pie_legal_status.png"
    if _pie_categorical(df, "Legal status", p, title="Legal status composition", top_n=6):
        paths.append(str(p))

    p = plots_dir / "pie_furniture_state.png"
    if _pie_categorical(df, "Furniture state", p, title="Furniture state composition", top_n=6):
        paths.append(str(p))

    # 5) ✅ NEW: Boxplot Price theo Province/tinh_thanh (Top 15 theo COUNT)
    p = plots_dir / "box_price_by_province_top15.png"
    if _boxplot_price_by_province(df, p, top_n=15, min_group_size=30):
        paths.append(str(p))

    # 6) Per-column: phân phối cho cột số
    paths.extend(_plot_each_numeric_column_distribution(df, per_col_dir))

    return paths
