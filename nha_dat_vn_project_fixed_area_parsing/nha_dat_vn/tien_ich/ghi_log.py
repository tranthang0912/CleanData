from __future__ import annotations
import logging
from pathlib import Path

def lay_logger(tep_log: str | Path) -> logging.Logger:
    """Tạo logger ghi ra file + console."""
    tep_log = Path(tep_log)
    tep_log.parent.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger("nha_dat_vn")
    logger.setLevel(logging.INFO)

    # tránh add handler nhiều lần khi chạy lại trong IDE
    if logger.handlers:
        return logger

    fmt = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")

    fh = logging.FileHandler(tep_log, encoding="utf-8")
    fh.setFormatter(fmt)
    logger.addHandler(fh)

    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    logger.addHandler(sh)

    return logger
