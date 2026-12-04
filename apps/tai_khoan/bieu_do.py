"""Dựng số liệu cho các biểu đồ HTML/CSS (templates/_bieu_do_*.html). Không chứa nghiệp vụ."""

MAU_THOI_HAN = {"VINH_VIEN": "#AE1C3F", "SO_NAM": "#053E2B", "KHAC": "#C8CCD2"}


def phan_tron(cac_phan):
    """cac_phan: [(nhan, so, mau)] -> (phan, tong) cho _bieu_do_tron.html, bỏ phần bằng 0."""
    cac_phan = [(n, s or 0, m) for n, s, m in cac_phan if s]
    tong = sum(s for _, s, _ in cac_phan)
    phan, da = [], 0
    for nhan, so, mau in cac_phan:
        dau = round(da * 100 / tong, 2)
        da += so
        cuoi = round(da * 100 / tong, 2)
        # Vòng cung SVG (chu vi 100, bắt đầu ở đỉnh 12 giờ, theo chiều kim đồng hồ).
        phan.append({"nhan": nhan, "so": so, "mau": mau, "pt_dau": dau, "pt_cuoi": cuoi,
                     "do_dai": round(cuoi - dau, 2), "con_lai": round(100 - (cuoi - dau), 2),
                     "lech": round(25 - dau, 2)})
    return phan, tong


def co_cau_thoi_han(vinh_vien, co_thoi_han, khac, url=None):
    """url: hàm nhận mã nhóm thời hạn (VINH_VIEN/SO_NAM/KHAC) trả về liên kết danh sách; None thì không bấm được."""
    phan, tong = phan_tron([("Vĩnh viễn", vinh_vien, MAU_THOI_HAN["VINH_VIEN"]),
                            ("Có thời hạn", co_thoi_han, MAU_THOI_HAN["SO_NAM"]),
                            ("Chưa có hoặc khác", khac, MAU_THOI_HAN["KHAC"])])
    if url:
        ma = {"Vĩnh viễn": "VINH_VIEN", "Có thời hạn": "SO_NAM", "Chưa có hoặc khác": "KHAC"}
        for p in phan:
            p["url"] = url(ma[p["nhan"]])
    return phan, tong


def khoang_ngay(tu, den):
    """Đọc cặp ngày YYYY-MM-DD từ tham số GET; (tu, den) nếu cả hai hợp lệ và tu <= den, ngược lại None."""
    from datetime import date

    try:
        k = (date.fromisoformat(tu), date.fromisoformat(den))
    except (TypeError, ValueError):
        return None
    return k if k[0] <= k[1] else None
