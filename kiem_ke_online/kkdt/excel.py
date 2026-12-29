"""Kết quả kiểm kê ra Excel: Tổng hợp, Chênh lệch, Hộp tầng kệ, Chi tiết."""
import io
from collections import Counter

from django.utils import timezone
from django.utils.dateparse import parse_datetime
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font, PatternFill

from . import goi

TEN = {"CO": "Có", "THIEU": "Thiếu", "HU_HONG": "Hư hỏng", "": "Chưa kiểm"}
MUON = "Thiếu, đang cho mượn"


def _ten_kq(x):
    return MUON if x["kq"] == "THIEU" and x["hs"]["dang_muon"] else TEN[x["kq"]]


def _gio(luc):
    return timezone.localtime(luc).strftime("%d/%m/%Y %H:%M") if luc else ""


def _trang(wb, ten, dau, dong, rong):
    ws = wb.create_sheet(ten)
    for i, r in enumerate(rong):
        ws.column_dimensions["ABCDEFGHIJKLMN"[i]].width = r
    if dau:
        ws.freeze_panes = "A2"

    def o(v, dam=False):
        if isinstance(v, str):
            v = ILLEGAL_CHARACTERS_RE.sub("", v).replace("\ufffe", "").replace("\uffff", "")
        c = WriteOnlyCell(ws, v if v != "" else None)
        if isinstance(v, str) and v:
            c.data_type = "s"  # chữ bắt đầu bằng "=" vẫn là chữ, không thành công thức
        c.alignment = Alignment(vertical="top", wrap_text=True)
        if dam:
            c.font, c.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="AE1C3F")
        return c

    if dau:
        ws.append([o(v, True) for v in dau])
    for d in dong:
        ws.append([o(v) for v in d])


def _chenh_lech(kq):
    noi = {}
    for h in kq:
        for x in h["hop"]["ho_so"]:
            if x["ma"]:
                noi.setdefault(x["ma"].upper(), []).append((h["hop"]["ma"], x))
    for h in kq:
        hop = h["hop"]
        dau = (hop["ma"], hop["vi_tri"])
        if h["xong"] and h["khong_tim_thay"]:
            yield ("Không tìm thấy hộp/tầng", *dau, "", "", "", "", h["tinh_trang"], h["nguoi"], _gio(h["luc"]))
        if h["sai_vi_tri"]:
            yield ("Hộp, hồ sơ nằm chỗ khác", *dau, "", "", "", "", f"Thực tế ở: {h['sai_vi_tri']}",
                   h["ai_sai_vi_tri"]["nguoi"], _gio(h["ai_sai_vi_tri"]["luc"]))
        for x in h["ho_so"]:
            if x["kq"] in ("THIEU", "HU_HONG"):
                s = x["hs"]
                yield (_ten_kq(x), *dau, s["ma"], s["tieu_de"], s["don_vi"], s["thoi_gian"], x["ghi_chu"], x["nguoi"],
                       _gio(x["luc"]))
        for t in h["thua"]:
            o_dau = noi.get(t["ma"].upper(), []) if t["ma"] else []
            s = o_dau[0][1] if len(o_dau) == 1 else {"tieu_de": "", "don_vi": "", "thoi_gian": ""}
            ghi = [f"Dữ liệu kho ghi ở {', '.join(ma for ma, _ in o_dau)}" if o_dau else "", t["mo_ta"], t["ghi_chu"]]
            yield ("Thừa", *dau, t["ma"], s["tieu_de"], s["don_vi"], s["thoi_gian"], " · ".join(g for g in ghi if g),
                   t["nguoi"], _gio(t["luc"]))


def tao(dot):
    kq = goi.ket_qua(dot, den=dot.seq)
    kho = dot.goi["kho"]
    dem = Counter(_ten_kq(x) for h in kq for x in h["ho_so"])
    nguoi = Counter(h["nguoi"] for h in kq if h["xong"])
    wb = Workbook(write_only=True)
    _trang(wb, "Tổng hợp", None, [
        ("Đợt kiểm kê", dot.ten), ("Kho", kho["ten"]), ("Dữ liệu kho lấy lúc", _gio(parse_datetime(kho["lay_luc"]))),
        ("Xuất kết quả lúc", _gio(timezone.now())), ("", ""),
        ("Hộp, tầng kệ đã kiểm xong", f"{sum(h['xong'] for h in kq)}/{len(kq)}"),
        ("Hồ sơ theo dữ liệu kho", sum(dem.values())), *((t, dem[t]) for t in ("Có", "Hư hỏng", "Thiếu", MUON)),
        ("Chưa kiểm", dem["Chưa kiểm"]), ("Thừa", sum(len(h["thua"]) for h in kq)), ("", ""),
        *((f"Người kiểm: {ten}", f"{so} hộp/tầng") for ten, so in sorted(nguoi.items()))], (34, 60))
    _trang(wb, "Chênh lệch", ("Loại", "Hộp/tầng", "Vị trí", "Mã hồ sơ", "Tiêu đề", "Đơn vị", "Thời gian", "Ghi chú",
                              "Người kiểm", "Lúc"), _chenh_lech(kq), (20, 18, 34, 24, 50, 26, 18, 36, 20, 17))
    _trang(wb, "Hộp, tầng kệ", ("Hộp/tầng", "Vị trí", "Kết quả", "Hồ sơ", "Đã kiểm", "Thực tế ở", "Tình trạng",
                                "Người kiểm", "Lúc"),
           ((h["hop"]["ma"], h["hop"]["vi_tri"],
             ("Không tìm thấy" if h["khong_tim_thay"] else "Xong") if h["xong"] else "Chưa xong", len(h["ho_so"]),
             sum(1 for x in h["ho_so"] if x["kq"]), h["sai_vi_tri"], h["tinh_trang"], h["nguoi"], _gio(h["luc"]))
            for h in kq), (18, 40, 16, 9, 9, 24, 30, 20, 17))
    _trang(wb, "Chi tiết", ("Hộp/tầng", "Vị trí", "Mã hồ sơ", "Tiêu đề", "Đơn vị", "Thời gian", "Thời hạn", "Số tờ",
                            "Kết quả", "Ghi chú", "Người kiểm", "Lúc"),
           ((h["hop"]["ma"], h["hop"]["vi_tri"], x["hs"]["ma"], x["hs"]["tieu_de"], x["hs"]["don_vi"],
             x["hs"]["thoi_gian"], x["hs"]["thoi_han"], x["hs"]["so_to"], _ten_kq(x), x["ghi_chu"], x["nguoi"],
             _gio(x["luc"])) for h in kq for x in h["ho_so"]), (18, 34, 24, 50, 26, 18, 14, 8, 20, 30, 20, 17))
    ra = io.BytesIO()
    wb.save(ra)
    return ra.getvalue()
