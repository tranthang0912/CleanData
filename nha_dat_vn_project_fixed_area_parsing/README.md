# Project xử lý dữ liệu nhà đất Việt Nam (CSV)

## Mục tiêu
- Đọc dữ liệu CSV
- Làm sạch dữ liệu (trùng lặp, sai định dạng, giá trị không hợp lệ, unknown)
- Chuẩn hoá & tạo đặc trưng (giá/m2, z-score, cờ ngoại lệ IQR)
- Trực quan hoá bằng matplotlib
- Xuất kết quả: `cleaned.csv`, `summary.xlsx`, `report.txt`, thư mục `plots/`

## Cài đặt
```bash
pip install -r requirements.txt
```

## Chạy chương trình (CLI)
Mặc định đọc `data/vietnam_housing_dataset.csv` và xuất ra `output/`
```bash
python -m nha_dat_vn.main
```

Chỉ định file input/output:
```bash
python -m nha_dat_vn.main --input duong_dan/toi/file.csv --outdir output
```

## Giao diện (tuỳ chọn)
```bash
python -m nha_dat_vn.ui.tk_app
```
