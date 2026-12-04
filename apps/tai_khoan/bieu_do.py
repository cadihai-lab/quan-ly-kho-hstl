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
        phan.append({"nhan": nhan, "so": so, "mau": mau, "pt_dau": dau, "pt_cuoi": round(da * 100 / tong, 2)})
    return phan, tong


def co_cau_thoi_han(vinh_vien, co_thoi_han, khac):
    return phan_tron([("Vĩnh viễn", vinh_vien, MAU_THOI_HAN["VINH_VIEN"]),
                      ("Có thời hạn", co_thoi_han, MAU_THOI_HAN["SO_NAM"]),
                      ("Chưa có hoặc khác", khac, MAU_THOI_HAN["KHAC"])])
