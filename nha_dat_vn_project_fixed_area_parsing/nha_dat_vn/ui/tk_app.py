from __future__ import annotations

import os
import sys
import threading
import queue
import subprocess
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import pandas as pd
from PIL import Image, ImageTk

from nha_dat_vn.main import chay_quy_trinh


# =========================
# Helpers
# =========================

def mo_thu_muc(path: str | Path) -> None:
    p = Path(path)
    if not p.exists():
        return
    try:
        if sys.platform.startswith("win"):
            os.startfile(str(p))  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.run(["open", str(p)], check=False)
        else:
            subprocess.run(["xdg-open", str(p)], check=False)
    except Exception:
        pass


def mo_tep(path: str | Path) -> None:
    p = Path(path)
    if not p.exists():
        return
    try:
        if sys.platform.startswith("win"):
            os.startfile(str(p))  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.run(["open", str(p)], check=False)
        else:
            subprocess.run(["xdg-open", str(p)], check=False)
    except Exception:
        pass


def to_float(x: str) -> float | None:
    x = (x or "").strip()
    if not x:
        return None
    try:
        return float(x)
    except Exception:
        try:
            return float(x.replace(",", "."))
        except Exception:
            return None


def is_numeric_series(s: pd.Series) -> bool:
    """Coi là cột số nếu dtype numeric hoặc convert được >=70% giá trị không-NA."""
    if pd.api.types.is_numeric_dtype(s):
        return True
    ss = pd.to_numeric(s, errors="coerce")
    non_na = ss.notna().sum()
    base = max(1, s.notna().sum())
    return (non_na / base) >= 0.7


def fmt_int(n: int) -> str:
    try:
        return f"{int(n):,}"
    except Exception:
        return str(n)


def fmt_pct(x: float) -> str:
    try:
        return f"{float(x):.2f}%"
    except Exception:
        return str(x)


def ellipsize(text: str, max_len: int = 40) -> str:
    t = (text or "").strip()
    return t if len(t) <= max_len else (t[: max_len - 1] + "…")


class ScrollableFrame(ttk.Frame):
    def __init__(self, parent: tk.Widget, height: int = 140):
        super().__init__(parent)
        self.canvas = tk.Canvas(self, highlightthickness=0, height=height)
        self.v_scroll = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = ttk.Frame(self.canvas)

        self.inner.bind("<Configure>", lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=self.v_scroll.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        self.v_scroll.pack(side="right", fill="y")

        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)

    def _on_mousewheel(self, event):
        try:
            self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        except Exception:
            pass


# =========================
# UI App
# =========================

class UngDungNhaDat(ttk.Frame):
    def __init__(self, master: tk.Tk):
        super().__init__(master, padding=14)
        self.master = master

        self.csv_path = tk.StringVar(value=str(Path("data") / "vietnam_housing_dataset.csv"))
        self.out_dir = tk.StringVar(value=str(Path("output")))
        self.sep = tk.StringVar(value=",")

        self.running = False

        self.last_outdir: Path | None = None
        self.last_report: Path | None = None
        self.last_summary: Path | None = None
        self.last_cleaned: Path | None = None
        self.last_profile_cat_excel: Path | None = None
        self.last_profile_cat_csv: Path | None = None

        self.log_q: "queue.Queue[str]" = queue.Queue()

        self.df_goc: pd.DataFrame | None = None
        self.df_sach: pd.DataFrame | None = None

        self.range_rows: dict[str, dict] = {}

        # --- plot preview state ---
        self.plot_title = tk.StringVar(value="(Chọn 1 ảnh trong danh sách)")
        self._plot_img: ImageTk.PhotoImage | None = None

        # --- per-column plot mapping ---
        self.plots_all: list[Path] = []
        self.plots_by_col: dict[str, list[Path]] = {}
        self.selected_plot_col = tk.StringVar(value="(Tất cả)")

        # --- categorical profile UI state ---
        self.profile_df: pd.DataFrame | None = None
        self.profile_cols: list[str] = []
        self.profile_filter = tk.StringVar(value="")
        self.profile_selected_col = tk.StringVar(value="(Chọn cột)")

        # --- Data sort state (3-state click) ---
        self._base_view_df: pd.DataFrame | None = None
        self._current_view_df: pd.DataFrame | None = None
        self._sort_state: dict[str, int] = {}     # {col: 0/1/2}
        self._last_table_cols: list[str] = []
        self._col_widths: dict[str, int] = {}     # ✅ remember user-resized widths

        self._build_ui()
        self.after(120, self._pump_log)

    # -------------------------
    # Build UI
    # -------------------------

    def _build_ui(self) -> None:
        self.master.title("Xử lý dữ liệu nhà đất — UI (biểu đồ + định tính dạng card)")
        self.master.minsize(1260, 760)

        try:
            style = ttk.Style()
            if sys.platform.startswith("win"):
                style.theme_use("vista")
        except Exception:
            pass

        top = ttk.LabelFrame(self, text="Thiết lập chạy", padding=12)
        top.pack(fill="x")

        ttk.Label(top, text="File CSV đầu vào:").grid(row=0, column=0, sticky="w")
        ttk.Entry(top, textvariable=self.csv_path, width=98).grid(row=0, column=1, sticky="we", padx=(8, 8))
        ttk.Button(top, text="Chọn…", command=self._chon_csv).grid(row=0, column=2)

        ttk.Label(top, text="Thư mục output:").grid(row=1, column=0, sticky="w", pady=(8, 0))
        ttk.Entry(top, textvariable=self.out_dir, width=98).grid(row=1, column=1, sticky="we", padx=(8, 8), pady=(8, 0))
        ttk.Button(top, text="Chọn…", command=self._chon_outdir).grid(row=1, column=2, pady=(8, 0))

        opts = ttk.Frame(top)
        opts.grid(row=2, column=1, sticky="w", pady=(10, 0))
        ttk.Label(opts, text="Dấu phân cách CSV:").grid(row=0, column=0, sticky="w")
        ttk.Combobox(opts, textvariable=self.sep, values=[",", ";", "\t", "|"], width=6, state="readonly")\
            .grid(row=0, column=1, padx=(8, 18), sticky="w")

        btns = ttk.Frame(top)
        btns.grid(row=2, column=2, sticky="e", pady=(10, 0))
        self.btn_run = ttk.Button(btns, text="▶ Chạy", command=self._run)
        self.btn_run.grid(row=0, column=0, padx=(0, 8))
        self.btn_stop = ttk.Button(btns, text="⏹ Dừng", command=self._stop, state="disabled")
        self.btn_stop.grid(row=0, column=1)

        top.columnconfigure(1, weight=1)

        mid = ttk.Frame(self)
        mid.pack(fill="x", pady=(10, 0))
        self.status = tk.StringVar(value="Sẵn sàng.")
        ttk.Label(mid, textvariable=self.status).pack(side="left")
        self.pb = ttk.Progressbar(mid, mode="indeterminate", length=240)
        self.pb.pack(side="right")

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, pady=(10, 0))

        # Log tab
        tab_log = ttk.Frame(nb, padding=10)
        nb.add(tab_log, text="Log")
        self.txt = tk.Text(tab_log, wrap="word", height=18)
        self.txt.pack(fill="both", expand=True, side="left")
        scr = ttk.Scrollbar(tab_log, command=self.txt.yview)
        scr.pack(fill="y", side="right")
        self.txt.configure(yscrollcommand=scr.set)
        self._log("UI sẵn sàng. Chọn CSV và bấm Chạy.\n")

        # Results tab: plots
        tab_res = ttk.Frame(nb, padding=10)
        nb.add(tab_res, text="Kết quả (biểu đồ)")

        res_top = ttk.Frame(tab_res)
        res_top.pack(fill="x")
        ttk.Button(res_top, text="Mở thư mục output", command=self._open_outdir).pack(side="left")
        ttk.Button(res_top, text="Mở report.txt", command=self._open_report).pack(side="left", padx=(8, 0))
        ttk.Button(res_top, text="Mở summary.xlsx", command=self._open_summary).pack(side="left", padx=(8, 0))
        ttk.Button(res_top, text="Mở cleaned.csv", command=self._open_cleaned).pack(side="left", padx=(8, 0))
        ttk.Button(res_top, text="Mở profile_dinh_tinh.xlsx", command=self._open_profile_excel).pack(side="left", padx=(8, 0))
        ttk.Button(res_top, text="Mở profile_dinh_tinh_long.csv", command=self._open_profile_csv).pack(side="left", padx=(8, 0))

        ttk.Separator(tab_res).pack(fill="x", pady=10)

        ctl = ttk.Frame(tab_res)
        ctl.pack(fill="x")

        ttk.Label(ctl, text="Xem theo cột:").pack(side="left")
        self.cmb_plot_col = ttk.Combobox(
            ctl, textvariable=self.selected_plot_col,
            values=["(Tất cả)"], width=28, state="readonly"
        )
        self.cmb_plot_col.pack(side="left", padx=(8, 16))
        self.cmb_plot_col.set("(Tất cả)")
        self.cmb_plot_col.bind("<<ComboboxSelected>>", lambda _e: self._refresh_plot_list_by_col())

        ttk.Button(ctl, text="Refresh danh sách", command=self._refresh_plots).pack(side="left")

        ttk.Label(tab_res, text="Danh sách ảnh (lọc theo cột) — click để preview:").pack(anchor="w", pady=(8, 0))

        main = ttk.Frame(tab_res)
        main.pack(fill="both", expand=True, pady=(6, 0))

        left = ttk.Frame(main)
        left.pack(side="left", fill="both", expand=False)

        self.lst = tk.Listbox(left, height=18, width=70)
        self.lst.pack(side="left", fill="both", expand=True)
        lst_scr = ttk.Scrollbar(left, command=self.lst.yview)
        lst_scr.pack(side="right", fill="y")
        self.lst.configure(yscrollcommand=lst_scr.set)
        self.lst.bind("<<ListboxSelect>>", self._on_select_plot_preview)

        right = ttk.LabelFrame(main, text="Preview (fit khung)", padding=8)
        right.pack(side="left", fill="both", expand=True, padx=(10, 0))

        ttk.Label(right, textvariable=self.plot_title).pack(anchor="w")
        self.plot_preview = ttk.Label(right, anchor="center")
        self.plot_preview.pack(fill="both", expand=True, pady=(8, 0))
        right.bind("<Configure>", self._on_preview_resize)

        bottom = ttk.Frame(tab_res)
        bottom.pack(fill="x", pady=(8, 0))
        ttk.Button(bottom, text="Mở ảnh đang chọn", command=self._open_selected_plot).pack(side="left")

        # categorical tab
        tab_cat = ttk.Frame(nb, padding=10)
        nb.add(tab_cat, text="Định tính (card)")
        self._build_categorical_tab(tab_cat)

        # data tab
        tab_data = ttk.Frame(nb, padding=10)
        nb.add(tab_data, text="Dữ liệu (lọc & xem)")
        self._build_data_tab(tab_data)

        self.pack(fill="both", expand=True)

    def _build_categorical_tab(self, parent: ttk.Frame) -> None:
        top = ttk.Frame(parent)
        top.pack(fill="x")

        ttk.Button(top, text="Tải profile từ output", command=self._load_profile_from_output).pack(side="left")
        ttk.Button(top, text="Chọn file profile CSV…", command=self._choose_profile_csv).pack(side="left", padx=(8, 0))

        ttk.Label(top, text="Lọc cột:").pack(side="left", padx=(18, 4))
        ent = ttk.Entry(top, textvariable=self.profile_filter, width=28)
        ent.pack(side="left")
        ent.bind("<KeyRelease>", lambda _e: self._refresh_profile_col_list())

        ttk.Label(top, text="Chọn cột:").pack(side="left", padx=(18, 6))
        self.cmb_profile_col = ttk.Combobox(
            top, textvariable=self.profile_selected_col,
            values=["(Chọn cột)"], width=34, state="readonly"
        )
        self.cmb_profile_col.pack(side="left")
        self.cmb_profile_col.bind("<<ComboboxSelected>>", lambda _e: self._render_selected_profile_card())

        self.lbl_profile_info = tk.StringVar(value="Chưa tải profile.")
        ttk.Label(parent, textvariable=self.lbl_profile_info).pack(anchor="w", pady=(10, 0))

        ttk.Separator(parent).pack(fill="x", pady=10)

        body = ttk.Frame(parent)
        body.pack(fill="both", expand=True)

        left = ttk.LabelFrame(body, text="Danh sách cột", padding=8)
        left.pack(side="left", fill="y", padx=(0, 10))

        self.lst_profile_cols = tk.Listbox(left, width=42, height=22)
        self.lst_profile_cols.pack(side="left", fill="y")
        scr = ttk.Scrollbar(left, command=self.lst_profile_cols.yview)
        scr.pack(side="right", fill="y")
        self.lst_profile_cols.configure(yscrollcommand=scr.set)
        self.lst_profile_cols.bind("<<ListboxSelect>>", self._on_pick_profile_col_from_list)

        right = ttk.LabelFrame(body, text="Card", padding=8)
        right.pack(side="left", fill="both", expand=True)

        self.card_title = tk.StringVar(value="(Chọn 1 cột để xem)")
        ttk.Label(right, textvariable=self.card_title).pack(anchor="w")

        self.card_area = ScrollableFrame(right, height=520)
        self.card_area.pack(fill="both", expand=True, pady=(8, 0))

    # -------------------------
    # Run pipeline
    # -------------------------

    def _set_running(self, running: bool) -> None:
        self.running = running
        if running:
            self.btn_run.config(state="disabled")
            self.btn_stop.config(state="normal")
            self.pb.start(10)
        else:
            self.btn_run.config(state="normal")
            self.btn_stop.config(state="disabled")
            self.pb.stop()

    def _stop(self) -> None:
        messagebox.showinfo("Dừng", "Pipeline hiện chưa hỗ trợ dừng giữa chừng.\nBạn có thể đợi chạy xong hoặc đóng cửa sổ.")

    def _chon_csv(self) -> None:
        p = filedialog.askopenfilename(filetypes=[("CSV files", "*.csv"), ("All files", "*.*")])
        if p:
            self.csv_path.set(p)
            self.df_goc = None

    def _chon_outdir(self) -> None:
        p = filedialog.askdirectory()
        if p:
            self.out_dir.set(p)
            self.df_sach = None

    def _run(self) -> None:
        if self.running:
            return

        csvp = Path(self.csv_path.get()).expanduser()
        if not csvp.exists():
            messagebox.showerror("Lỗi", f"Không tìm thấy file CSV:\n{csvp}")
            return

        outd = Path(self.out_dir.get()).expanduser()
        outd.mkdir(parents=True, exist_ok=True)

        sep = self.sep.get() or ","

        self._set_running(True)
        self.status.set("Đang chạy pipeline…")
        self._log(f"Input: {csvp}\nOutput: {outd}\nSep: {sep}\n\n")

        t = threading.Thread(target=self._worker_run, args=(csvp, outd, sep), daemon=True)
        t.start()

    def _worker_run(self, csvp: Path, outd: Path, sep: str) -> None:
        try:
            self.log_q.put("Bắt đầu xử lý...\n")
            result = chay_quy_trinh(str(csvp), str(outd), sep=sep)

            self.last_outdir = Path(result.get("outdir", str(outd)))
            self.last_report = self.last_outdir / "report.txt"
            self.last_summary = self.last_outdir / "summary.xlsx"
            self.last_cleaned = self.last_outdir / "cleaned.csv"
            self.last_profile_cat_excel = self.last_outdir / "profile_dinh_tinh.xlsx"
            self.last_profile_cat_csv = self.last_outdir / "profile_dinh_tinh_long.csv"

            self.df_sach = None

            self.log_q.put("\nHoàn tất!\n")
            self.log_q.put(f"Output: {self.last_outdir}\n")

            self.master.after(0, self._refresh_plots)
            self.master.after(0, self._load_profile_from_output)

        except Exception as e:
            self.log_q.put(f"\n[LỖI] {e}\n")
        finally:
            self.master.after(0, lambda: self.status.set("Xong."))
            self.master.after(0, lambda: self._set_running(False))

    def _pump_log(self) -> None:
        try:
            while True:
                msg = self.log_q.get_nowait()
                self._log(msg)
        except queue.Empty:
            pass
        finally:
            self.after(120, self._pump_log)

    def _log(self, msg: str) -> None:
        self.txt.insert("end", msg)
        self.txt.see("end")

    # -------------------------
    # Open files
    # -------------------------

    def _open_outdir(self) -> None:
        mo_thu_muc(self.last_outdir if self.last_outdir else self.out_dir.get())

    def _open_report(self) -> None:
        p = (self.last_outdir / "report.txt") if self.last_outdir else (Path(self.out_dir.get()) / "report.txt")
        if p.exists():
            mo_tep(p)
        else:
            messagebox.showinfo("Thông báo", "Chưa có report.txt (hãy chạy pipeline trước).")

    def _open_summary(self) -> None:
        p = (self.last_outdir / "summary.xlsx") if self.last_outdir else (Path(self.out_dir.get()) / "summary.xlsx")
        if p.exists():
            mo_tep(p)
        else:
            messagebox.showinfo("Thông báo", "Chưa có summary.xlsx (hãy chạy pipeline trước).")

    def _open_cleaned(self) -> None:
        p = self._cleaned_path()
        if p and p.exists():
            mo_tep(p)
        else:
            messagebox.showinfo("Thông báo", "Chưa có cleaned.csv (hãy chạy pipeline trước).")

    def _open_profile_excel(self) -> None:
        p = self._profile_excel_path()
        if p and p.exists():
            mo_tep(p)
        else:
            messagebox.showinfo("Thông báo", "Chưa có profile_dinh_tinh.xlsx (hãy chạy pipeline trước).")

    def _open_profile_csv(self) -> None:
        p = self._profile_csv_path()
        if p and p.exists():
            mo_tep(p)
        else:
            messagebox.showinfo("Thông báo", "Chưa có profile_dinh_tinh_long.csv (hãy chạy pipeline trước).")

    def _cleaned_path(self) -> Path | None:
        base = self.last_outdir if self.last_outdir else Path(self.out_dir.get())
        return base / "cleaned.csv"

    def _profile_excel_path(self) -> Path | None:
        base = self.last_outdir if self.last_outdir else Path(self.out_dir.get())
        return base / "profile_dinh_tinh.xlsx"

    def _profile_csv_path(self) -> Path | None:
        base = self.last_outdir if self.last_outdir else Path(self.out_dir.get())
        return base / "profile_dinh_tinh_long.csv"

    # -------------------------
    # Results: per-column plots
    # -------------------------

    def _plots_dir(self) -> Path:
        base = self.last_outdir if self.last_outdir else Path(self.out_dir.get())
        return base / "plots"

    def _refresh_plots(self) -> None:
        self.plots_all.clear()
        self.plots_by_col.clear()

        plots_dir = self._plots_dir()
        if plots_dir.exists():
            self.plots_all = sorted(plots_dir.rglob("*.png"))
        else:
            self.plots_all = []

        self._build_plots_by_col()
        self._refresh_plot_col_combobox()
        self._refresh_plot_list_by_col()

    def _build_plots_by_col(self) -> None:
        by: dict[str, list[Path]] = {}
        for p in self.plots_all:
            name = p.stem
            cols: set[str] = set()

            if name.startswith("hist_"):
                cols.add(name.replace("hist_", "", 1))
            elif name.startswith("box_") and "_by_" in name:
                left = name.replace("box_", "", 1).split("_by_", 1)[0]
                cols.add(left)
            elif name.startswith("scatter_") and "_vs_" in name:
                core = name.replace("scatter_", "", 1)
                y, x = core.split("_vs_", 1)
                cols.add(y)
                cols.add(x)
            else:
                cols.add("(Khác)")

            for c in cols:
                by.setdefault(c, []).append(p)

        for k in list(by.keys()):
            by[k] = sorted(by[k], key=lambda x: x.name.lower())
        self.plots_by_col = by

    def _refresh_plot_col_combobox(self) -> None:
        cols = sorted([c for c in self.plots_by_col.keys() if c != "(Khác)"], key=lambda x: x.lower())
        if "(Khác)" in self.plots_by_col:
            cols.append("(Khác)")
        values = ["(Tất cả)"] + cols
        self.cmb_plot_col["values"] = values
        if self.selected_plot_col.get() not in values:
            self.selected_plot_col.set("(Tất cả)")

    def _refresh_plot_list_by_col(self) -> None:
        self.lst.delete(0, "end")
        self.plot_title.set("(Chọn 1 ảnh trong danh sách)")
        self.plot_preview.configure(image="")
        self._plot_img = None

        pick = self.selected_plot_col.get()
        paths = self.plots_all if pick == "(Tất cả)" else self.plots_by_col.get(pick, [])

        for p in paths:
            self.lst.insert("end", str(p))

        if self.lst.size() > 0:
            self.lst.selection_clear(0, "end")
            self.lst.selection_set(0)
            self._on_select_plot_preview()

    def _open_selected_plot(self) -> None:
        sel = self.lst.curselection()
        if not sel:
            messagebox.showinfo("Thông báo", "Chọn 1 ảnh trong danh sách trước.")
            return
        mo_tep(self.lst.get(sel[0]))

    def _on_select_plot_preview(self, _event=None) -> None:
        sel = self.lst.curselection()
        if not sel:
            return
        path = self.lst.get(sel[0])
        self._show_plot_preview(path)

    def _on_preview_resize(self, _event=None) -> None:
        sel = self.lst.curselection()
        if not sel:
            return
        path = self.lst.get(sel[0])
        if path:
            self._show_plot_preview(path)

    def _show_plot_preview(self, path: str) -> None:
        p = Path(path)
        if not p.exists():
            return

        self.plot_title.set(p.name)

        self.plot_preview.update_idletasks()
        max_w = max(260, self.plot_preview.winfo_width() - 10)
        max_h = max(220, self.plot_preview.winfo_height() - 10)

        try:
            img = Image.open(p)
            img.thumbnail((max_w, max_h), Image.LANCZOS)
            self._plot_img = ImageTk.PhotoImage(img)
            self.plot_preview.configure(image=self._plot_img)
        except Exception as e:
            self.plot_title.set(f"Lỗi hiển thị ảnh: {e}")
            self.plot_preview.configure(image="")
            self._plot_img = None

    # -------------------------
    # Categorical profile tab
    # -------------------------

    def _choose_profile_csv(self) -> None:
        p = filedialog.askopenfilename(filetypes=[("CSV files", "*.csv"), ("All files", "*.*")])
        if p:
            try:
                self._load_profile_csv(Path(p))
            except Exception as e:
                messagebox.showerror("Lỗi", str(e))

    def _load_profile_from_output(self) -> None:
        p = self._profile_csv_path()
        if p is None or not p.exists():
            self.lbl_profile_info.set("Chưa có profile_dinh_tinh_long.csv. Hãy chạy pipeline trước.")
            self.profile_df = None
            self.profile_cols = []
            self._refresh_profile_col_list()
            self._clear_card()
            return
        try:
            self._load_profile_csv(p)
        except Exception as e:
            self.lbl_profile_info.set(f"Lỗi tải profile: {e}")

    def _load_profile_csv(self, path: Path) -> None:
        df = pd.read_csv(path, encoding="utf-8-sig")
        need_cols = {"column", "label", "count", "share_pct", "total"}
        if not need_cols.issubset(set(df.columns)):
            raise ValueError(f"File profile thiếu cột bắt buộc: {sorted(need_cols)}. Hiện có: {list(df.columns)}")

        df["count"] = pd.to_numeric(df["count"], errors="coerce").fillna(0).astype(int)
        df["share_pct"] = pd.to_numeric(df["share_pct"], errors="coerce").fillna(0.0)

        self.profile_df = df
        self.profile_cols = sorted(df["column"].astype(str).unique().tolist(), key=lambda x: x.lower())

        self.lbl_profile_info.set(f"Đã tải profile: {path.name} — {len(self.profile_cols)} cột.")
        self._refresh_profile_col_list()

        if self.profile_cols:
            self.profile_selected_col.set(self.profile_cols[0])
            self._render_selected_profile_card()

    def _refresh_profile_col_list(self) -> None:
        self.lst_profile_cols.delete(0, "end")

        cols = self.profile_cols[:]
        q = (self.profile_filter.get() or "").strip().lower()
        if q:
            cols = [c for c in cols if q in c.lower()]

        for c in cols:
            self.lst_profile_cols.insert("end", c)

        values = ["(Chọn cột)"] + cols
        self.cmb_profile_col["values"] = values

        cur = self.profile_selected_col.get()
        if cur in values:
            self.cmb_profile_col.set(cur)
        else:
            self.profile_selected_col.set("(Chọn cột)")
            self.cmb_profile_col.set("(Chọn cột)")

    def _on_pick_profile_col_from_list(self, _event=None) -> None:
        sel = self.lst_profile_cols.curselection()
        if not sel:
            return
        col = self.lst_profile_cols.get(sel[0])
        self.profile_selected_col.set(col)
        self.cmb_profile_col.set(col)
        self._render_selected_profile_card()

    def _clear_card(self) -> None:
        self.card_title.set("(Chọn 1 cột để xem)")
        for w in list(self.card_area.inner.winfo_children()):
            w.destroy()

    def _render_selected_profile_card(self) -> None:
        if self.profile_df is None:
            self._clear_card()
            return
        col = self.profile_selected_col.get()
        if not col or col == "(Chọn cột)":
            self._clear_card()
            return

        df = self.profile_df
        sub = df[df["column"].astype(str) == str(col)].copy()
        if sub.empty:
            self._clear_card()
            return

        total = int(sub["total"].iloc[0]) if "total" in sub.columns else int(sub["count"].sum())
        miss = float(sub[sub["label"].astype(str) == "[null]"]["share_pct"].iloc[0]) if (sub["label"].astype(str) == "[null]").any() else 0.0
        self.card_title.set(f"{col}  —  total: {total:,}  —  missing: {miss:.2f}%")

        for w in list(self.card_area.inner.winfo_children()):
            w.destroy()

        sub["__is_null"] = (sub["label"].astype(str) == "[null]").astype(int)
        sub = sub.sort_values(by=["__is_null", "share_pct"], ascending=[False, False])

        for _, r in sub.iterrows():
            label = str(r["label"])
            share = float(r["share_pct"])
            count = int(r["count"])

            row = ttk.Frame(self.card_area.inner)
            row.pack(fill="x", pady=6)

            col_left = ttk.Frame(row)
            col_left.pack(side="left", fill="x", expand=True)

            col_mid = ttk.Frame(row, width=110)
            col_mid.pack(side="left", fill="y")
            col_mid.pack_propagate(False)

            col_right = ttk.Frame(row, width=120)
            col_right.pack(side="left", fill="y", padx=(6, 0))
            col_right.pack_propagate(False)

            ttk.Label(col_left, text=ellipsize(label), font=("Segoe UI", 10, "bold")).pack(anchor="w")
            ttk.Label(col_mid, text=fmt_pct(share), anchor="e").pack(fill="x")
            ttk.Label(col_right, text=f"({fmt_int(count)})", anchor="e").pack(fill="x")

            pb = ttk.Progressbar(row, orient="horizontal", length=240, mode="determinate", maximum=100.0)
            pb.pack(side="right", padx=(10, 0))
            pb["value"] = max(0.0, min(100.0, share))

    # -------------------------
    # Data tab
    # -------------------------

    def _build_data_tab(self, parent: ttk.Frame) -> None:
        top = ttk.LabelFrame(parent, text="Nguồn dữ liệu", padding=10)
        top.pack(fill="x")

        self.data_source = tk.StringVar(value="goc")
        ttk.Radiobutton(top, text="Dữ liệu gốc (CSV input)", value="goc",
                        variable=self.data_source, command=self._on_change_source).pack(side="left")
        ttk.Radiobutton(top, text="Dữ liệu sạch (cleaned.csv)", value="sach",
                        variable=self.data_source, command=self._on_change_source).pack(side="left", padx=(14, 0))

        ttk.Button(top, text="Tải dữ liệu", command=self._load_selected_source).pack(side="left", padx=(20, 0))

        self.lbl_count = tk.StringVar(value="Chưa tải dữ liệu.")
        ttk.Label(top, textvariable=self.lbl_count).pack(side="right")

        filt = ttk.LabelFrame(parent, text="Bộ lọc: Tỉnh/Thành + Khoảng (min–max) cho cột số", padding=6)
        filt.pack(fill="x", pady=(10, 0))

        row0 = ttk.Frame(filt)
        row0.pack(fill="x")

        ttk.Label(row0, text="Tỉnh/Thành (tinh_thanh):").pack(side="left")
        self.cmb_province = ttk.Combobox(row0, values=["(Tất cả)"], width=28, state="readonly")
        self.cmb_province.set("(Tất cả)")
        self.cmb_province.pack(side="left", padx=(8, 16))

        ttk.Label(row0, text="Số dòng preview:").pack(side="left")
        self.preview_rows = tk.StringVar(value="1000")
        ttk.Entry(row0, textvariable=self.preview_rows, width=8).pack(side="left", padx=(8, 16))

        ttk.Button(row0, text="Áp dụng lọc", command=self._apply_filter).pack(side="left")
        ttk.Button(row0, text="Reset lọc", command=self._reset_filter).pack(side="left", padx=(8, 0))

        ttk.Separator(filt).pack(fill="x", pady=6)

        self.scroll_ranges = ScrollableFrame(filt, height=140)
        self.scroll_ranges.pack(fill="x", expand=False)

        hdr = ttk.Frame(self.scroll_ranges.inner)
        hdr.pack(fill="x", pady=(0, 6))
        ttk.Label(hdr, text="Bật", width=4).pack(side="left")
        ttk.Label(hdr, text="Thuộc tính số", width=28).pack(side="left", padx=(6, 6))
        ttk.Label(hdr, text="Min", width=20).pack(side="left", padx=(6, 6))
        ttk.Label(hdr, text="Max", width=22).pack(side="left", padx=(6, 6))
        ttk.Label(hdr, text="(lọc: min ≤ x ≤ max)", width=24).pack(side="left", padx=(6, 6))

        ttk.Separator(parent).pack(fill="x", pady=6)

        table_frame = ttk.Frame(parent)
        table_frame.pack(fill="both", expand=True)

        self.tree = ttk.Treeview(table_frame, show="headings", height=22)
        self.tree.pack(side="left", fill="both", expand=True)

        yscroll = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        yscroll.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=yscroll.set)

        xscroll = ttk.Scrollbar(parent, orient="horizontal", command=self.tree.xview)
        xscroll.pack(fill="x")
        self.tree.configure(xscrollcommand=xscroll.set)

        self.tree.bind("<Double-1>", self._on_cell_double_click)

    def _on_change_source(self) -> None:
        self._reset_filter()
        self._load_selected_source()

    def _load_selected_source(self) -> None:
        try:
            src = self.data_source.get()
            sep = self.sep.get() or ","

            if src == "goc":
                if self.df_goc is None:
                    csvp = Path(self.csv_path.get())
                    if not csvp.exists():
                        self.lbl_count.set("Chưa có CSV gốc.")
                        return
                    self.df_goc = pd.read_csv(csvp, sep=sep, encoding="utf-8-sig", engine="python")
                df = self.df_goc
            else:
                if self.df_sach is None:
                    p = self._cleaned_path()
                    if p is None or not p.exists():
                        self.lbl_count.set("Chưa có cleaned.csv. Hãy chạy pipeline.")
                        return
                    self.df_sach = pd.read_csv(p, sep=sep, encoding="utf-8-sig", engine="python")
                df = self.df_sach

            self.lbl_count.set(f"Tổng dòng: {len(df):,}")
            self._update_province_values(df)
            self._build_range_rows(df)

            self._set_view_df_base(df)

        except Exception as e:
            messagebox.showerror("Lỗi tải dữ liệu", str(e))

    def _preview_limit(self) -> int:
        try:
            v = int((self.preview_rows.get() or "1000").strip())
            return max(10, min(20000, v))
        except Exception:
            return 1000

    def _get_current_df(self) -> pd.DataFrame | None:
        return self.df_goc if self.data_source.get() == "goc" else self.df_sach

    def _update_province_values(self, df: pd.DataFrame) -> None:
        if "tinh_thanh" in df.columns:
            vals = df["tinh_thanh"].astype("string").fillna("NA").value_counts().index.tolist()
            vals = ["(Tất cả)"] + vals[:300]
        else:
            vals = ["(Tất cả)"]
        self.cmb_province["values"] = vals
        self.cmb_province.set("(Tất cả)")

    def _build_range_rows(self, df: pd.DataFrame) -> None:
        children = list(self.scroll_ranges.inner.winfo_children())
        for w in children[1:]:
            w.destroy()
        self.range_rows.clear()

        preferred = [
            "Price", "Area", "Frontage", "Access Road",
            "Floors", "Bedrooms", "Bathrooms", "Price_per_m2"
        ]
        numeric_cols: list[str] = [c for c in preferred if c in df.columns and is_numeric_series(df[c])]

        others: list[str] = []
        for c in df.columns:
            if c in numeric_cols:
                continue
            if is_numeric_series(df[c]):
                others.append(c)
        numeric_cols += sorted(others, key=lambda x: x.lower())[:12]

        for col in numeric_cols:
            row = ttk.Frame(self.scroll_ranges.inner)
            row.pack(fill="x", pady=2)

            enabled = tk.BooleanVar(value=False)
            vmin = tk.StringVar(value="")
            vmax = tk.StringVar(value="")

            chk = ttk.Checkbutton(row, variable=enabled, command=lambda c=col: self._toggle_range_row(c))
            chk.pack(side="left", padx=(2, 2))

            ttk.Label(row, text=str(col), width=28).pack(side="left", padx=(6, 6))

            ent_min = ttk.Entry(row, textvariable=vmin, width=20, state="disabled")
            ent_min.pack(side="left", padx=(6, 6))

            ent_max = ttk.Entry(row, textvariable=vmax, width=22, state="disabled")
            ent_max.pack(side="left", padx=(6, 6))

            try:
                sn = pd.to_numeric(df[col], errors="coerce").dropna()
                hint = f"Gợi ý: [{float(sn.min()):g} .. {float(sn.max()):g}]" if len(sn) > 0 else ""
            except Exception:
                hint = ""

            ttk.Label(row, text=hint, width=28).pack(side="left", padx=(6, 6))

            self.range_rows[col] = {
                "enabled": enabled,
                "min": vmin,
                "max": vmax,
                "ent_min": ent_min,
                "ent_max": ent_max,
            }

    def _toggle_range_row(self, col: str) -> None:
        st = self.range_rows.get(col)
        if not st:
            return
        if st["enabled"].get():
            st["ent_min"].configure(state="normal")
            st["ent_max"].configure(state="normal")
        else:
            st["ent_min"].configure(state="disabled")
            st["ent_max"].configure(state="disabled")
            st["min"].set("")
            st["max"].set("")

    # -------------------------
    # Sort helpers (3-state)
    # -------------------------

    def _set_view_df_base(self, df: pd.DataFrame) -> None:
        self._base_view_df = df.copy()
        self._current_view_df = df.copy()
        self._sort_state.clear()
        self._show_df(self._current_view_df, limit=self._preview_limit())
        self._update_heading_sort_icons()

    def _update_heading_sort_icons(self) -> None:
        sort_col = None
        sort_state = 0
        if self._sort_state:
            sort_col = next(iter(self._sort_state.keys()))
            sort_state = self._sort_state.get(sort_col, 0)

        for c in self._last_table_cols:
            text = c
            if sort_col == c and sort_state in (1, 2):
                text = f"{c} {'↑' if sort_state == 1 else '↓'}"
            try:
                self.tree.heading(c, text=text, command=lambda col=c: self._toggle_sort(col))
            except Exception:
                pass

    def _apply_sort_state_and_show(self) -> None:
        if self._base_view_df is None:
            return

        if not self._sort_state:
            self._current_view_df = self._base_view_df.copy()
            self._show_df(self._current_view_df, limit=self._preview_limit())
            self._update_heading_sort_icons()
            return

        col = next(iter(self._sort_state.keys()))
        st = self._sort_state.get(col, 0)

        if st == 0:
            self._sort_state.clear()
            self._current_view_df = self._base_view_df.copy()
            self._show_df(self._current_view_df, limit=self._preview_limit())
            self._update_heading_sort_icons()
            return

        df_view = self._base_view_df.copy()
        if col not in df_view.columns:
            return

        if is_numeric_series(df_view[col]):
            key = pd.to_numeric(df_view[col], errors="coerce")
        else:
            key = df_view[col].astype("string").fillna("")

        ascending = (st == 1)
        df_view = df_view.assign(__k=key).sort_values("__k", ascending=ascending, na_position="last").drop(columns="__k")

        self._current_view_df = df_view
        self._show_df(self._current_view_df, limit=self._preview_limit())
        self._update_heading_sort_icons()

        try:
            self.status.set(f"Sort: {col} {'↑' if ascending else '↓'}")
        except Exception:
            pass

    def _toggle_sort(self, col: str) -> None:
        if self._base_view_df is None:
            return
        cur = self._sort_state.get(col, 0)
        nxt = (cur + 1) % 3
        self._sort_state = {col: nxt}
        if nxt == 0:
            self.status.set("Sort: (basic)")
        self._apply_sort_state_and_show()

    # -------------------------
    # Filter actions
    # -------------------------

    def _reset_filter(self) -> None:
        self.cmb_province.set("(Tất cả)")
        for st in self.range_rows.values():
            st["enabled"].set(False)
            st["min"].set("")
            st["max"].set("")
            st["ent_min"].configure(state="disabled")
            st["ent_max"].configure(state="disabled")

        df = self._get_current_df()
        if df is not None:
            self.lbl_count.set(f"Tổng dòng: {len(df):,}")
            self._set_view_df_base(df)

    def _apply_filter(self) -> None:
        df = self._get_current_df()
        if df is None:
            messagebox.showinfo("Thông báo", "Chưa tải dữ liệu. Bấm 'Tải dữ liệu' trước.")
            return

        out = df.copy()

        prov = self.cmb_province.get()
        if prov and prov != "(Tất cả)" and "tinh_thanh" in out.columns:
            out = out[out["tinh_thanh"].astype("string").fillna("NA") == prov]

        for col, st in self.range_rows.items():
            if not st["enabled"].get():
                continue

            lo = to_float(st["min"].get())
            hi = to_float(st["max"].get())
            if lo is None and hi is None:
                continue

            sn = pd.to_numeric(out[col], errors="coerce")
            if lo is not None:
                out = out[sn >= lo]
                sn = pd.to_numeric(out[col], errors="coerce")
            if hi is not None:
                out = out[sn <= hi]

        limit = self._preview_limit()
        self._set_view_df_base(out)
        self.lbl_count.set(f"Sau lọc: {len(out):,} dòng (preview {min(len(out), limit):,})")

    # -------------------------
    # Table render (FIX: keep column widths after sort)
    # -------------------------

    def _show_df(self, df: pd.DataFrame, limit: int = 200) -> None:
        # ✅ remember widths user resized
        try:
            cur_cols = list(self.tree["columns"])
            if cur_cols:
                for c in cur_cols:
                    self._col_widths[c] = int(self.tree.column(c, "width"))
        except Exception:
            pass

        view = df.head(limit)
        cols = list(view.columns)
        self._last_table_cols = cols

        numeric_cols = set()
        for c in cols:
            try:
                if is_numeric_series(df[c]):
                    numeric_cols.add(c)
            except Exception:
                pass

        need_rebuild = (list(self.tree["columns"]) != cols)

        if need_rebuild:
            self.tree["columns"] = cols
            for c in cols:
                self.tree.heading(c, text=c, command=lambda col=c: self._toggle_sort(col))

                cl = str(c).lower()
                if cl in ("address", "dia_chi", "địa chỉ", "mo_ta", "description", "mô tả"):
                    default_w = 520
                else:
                    default_w = 170

                # ✅ use remembered width if exists
                w = self._col_widths.get(c, default_w)

                anchor = "e" if c in numeric_cols else "w"
                self.tree.column(c, width=w, anchor=anchor, stretch=True)
        else:
            # columns unchanged -> do not touch widths
            for c in cols:
                try:
                    self.tree.heading(c, command=lambda col=c: self._toggle_sort(col))
                except Exception:
                    pass

        self.tree.delete(*self.tree.get_children())

        for _, row in view.iterrows():
            vals = []
            for c in cols:
                v = row[c]
                if pd.isna(v):
                    vals.append("")
                    continue

                if c in numeric_cols:
                    try:
                        fv = float(pd.to_numeric(pd.Series([v]), errors="coerce").iloc[0])
                        if abs(fv - round(fv)) < 1e-9:
                            s1 = fmt_int(int(round(fv)))
                        else:
                            s1 = f"{fv:,.2f}"
                    except Exception:
                        s1 = str(v)
                else:
                    s1 = str(v)

                if len(s1) > 250:
                    s1 = s1[:247] + "..."
                vals.append(s1)

            self.tree.insert("", "end", values=vals)

        self._update_heading_sort_icons()

    def _on_cell_double_click(self, event) -> None:
        item = self.tree.focus()
        if not item:
            return
        col = self.tree.identify_column(event.x)
        if not col.startswith("#"):
            return
        try:
            col_index = int(col[1:]) - 1
        except Exception:
            return
        values = self.tree.item(item, "values")
        if col_index < 0 or col_index >= len(values):
            return
        full_text = values[col_index]

        win = tk.Toplevel(self.master)
        win.title("Xem chi tiết ô")
        win.geometry("780x420")
        txt = tk.Text(win, wrap="word")
        txt.pack(fill="both", expand=True)
        txt.insert("1.0", full_text)
        txt.configure(state="disabled")
        ttk.Button(win, text="Đóng", command=win.destroy).pack(pady=6)


def main() -> None:
    root = tk.Tk()
    _ = UngDungNhaDat(root)
    root.mainloop()


if __name__ == "__main__":
    main()
