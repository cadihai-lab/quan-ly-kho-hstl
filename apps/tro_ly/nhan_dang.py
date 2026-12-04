"""Nhận dạng câu hỏi tiếng Việt cho Trợ lý lưu trữ: không dùng AI, chỉ quy tắc và từ khóa.

Đầu vào là câu hỏi tự do (có dấu hoặc không dấu). Đầu ra là `CauHoi`: câu đã chuẩn hóa và các thành phần
tách được (mã hồ sơ, vị trí kho, đơn vị, năm, tháng, thời hạn, trạng thái). Việc chọn nhóm câu hỏi và tra dữ liệu
nằm ở tra_loi.py. Mọi đối chiếu với dữ liệu (mã hồ sơ, đơn vị, vị trí) đều do nơi gọi truyền vào danh sách
trong phạm vi người hỏi được xem, nên ở đây không tự truy vấn cơ sở dữ liệu.
"""
import re
from dataclasses import dataclass, field

from apps.danh_muc.dich_vu import _khong_dau

# Viết tắt thường gặp -> dạng đầy đủ (áp cho cả câu hỏi và tên đơn vị để so khớp được với nhau).
VIET_TAT = {
    "hs": "ho so", "hstl": "ho so tai lieu", "pgd": "phong giao dich", "ct": "chung tu", "ctkt": "chung tu ke toan",
    "tk": "tiet kiem", "vv": "vinh vien", "sl": "so luong", "bn": "bao nhieu", "ko": "khong", "k": "khong",
    "dc": "duoc", "j": "gi", "nk": "nha khach", "tg": "thoi gian", "th": "thoi han",
}

MA = re.compile(r"[a-z0-9]+(?:[-./][a-z0-9]+)+", re.I)
NAM = re.compile(r"(?<!\d)(19[5-9]\d|20[0-9]\d)(?!\d)")
THANG = re.compile(r"thang\s*(\d{1,2})\s*(?:/|-|nam\s*)\s*(19\d\d|20\d\d)|(?<![\d/])(\d{1,2})\s*/\s*(19\d\d|20\d\d)(?!\d)")
KHOANG_NAM = re.compile(r"tu\s*(?:nam\s*)?(19\d\d|20\d\d)\s*(?:den|toi|-)\s*(?:nam\s*)?(19\d\d|20\d\d)")


def chuan_hoa(cau):
    """Chữ thường, bỏ dấu, gom khoảng trắng, mở rộng viết tắt (từ đứng riêng)."""
    t = _khong_dau(cau)
    t = re.sub(r"[?!,;:()\"'“”]+", " ", t)
    t = re.sub(r"\s[-–—]+\s", " ", f" {t} ")
    t = " ".join(VIET_TAT.get(w, w) for w in t.split())
    return f" {t} "


def co(t, *cum):
    """Câu (đã chuẩn hóa, có khoảng trắng hai đầu) có chứa một trong các cụm từ nguyên vẹn không."""
    return any(f" {c} " in t for c in cum)


@dataclass
class CauHoi:
    goc: str
    t: str  # đã chuẩn hóa
    ma: list = field(default_factory=list)  # các chuỗi dạng mã (VH-KTNQ-..., VH-D01-K01...)
    nam: list = field(default_factory=list)
    khoang_nam: tuple | None = None
    thang: tuple | None = None  # (thang, nam)
    thoi_han: str = ""  # VINH_VIEN / SO_NAM / KHAC
    trang_thai: str = ""  # mã trạng thái HoSo, DANG_QUAN_LY, hoặc RA_SOAT
    don_vi: object = None
    kho: object = None  # ViTri gốc (kho) nhắc tới bằng tên


def tach(cau):
    goc = (cau or "").strip()[:300]
    t = chuan_hoa(goc)
    ch = CauHoi(goc=goc, t=t)
    ch.ma = [m.group(0).upper().strip(".-/") for m in MA.finditer(_khong_dau(goc))
             if re.search(r"[a-z]", m.group(0), re.I) and re.search(r"\d", m.group(0))]
    if (m := KHOANG_NAM.search(t)) is not None:
        a, b = sorted((int(m.group(1)), int(m.group(2))))
        ch.khoang_nam = (a, b)
    if (m := THANG.search(t)) is not None:
        th, nam = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
        if 1 <= int(th) <= 12:
            ch.thang = (int(th), int(nam))
    # Năm: bỏ các năm nằm trong mã (VH-KTNQ-CTKT-2010-0005) để không hiểu nhầm.
    bo_ma = t
    for m in MA.finditer(t):
        if re.search(r"[a-z]", m.group(0)):
            bo_ma = bo_ma.replace(m.group(0), " ")
    ch.nam = [int(x) for x in NAM.findall(bo_ma)]
    if co(t, "chua co thoi han", "khong co thoi han", "thoi han khac", "chua xac dinh thoi han"):
        ch.thoi_han = "KHAC"
    elif co(t, "vinh vien"):
        ch.thoi_han = "VINH_VIEN"
    elif co(t, "co thoi han", "co ky han", "thoi han so nam"):
        ch.thoi_han = "SO_NAM"
    if co(t, "chua vao kho", "chua xep", "chua nhap kho", "chua co vi tri", "chua len ke"):
        ch.trang_thai = "DA_NOP_LUU"
    elif co(t, "cho huy", "cho tieu huy"):
        ch.trang_thai = "CHO_HUY"
    elif co(t, "da huy", "da tieu huy", "bi huy"):
        ch.trang_thai = "DA_HUY"
    elif co(t, "can ra soat", "thieu thong tin", "ra soat"):
        ch.trang_thai = "RA_SOAT"
    elif co(t, "trong kho", "da vao kho", "tren ke", "da xep"):
        ch.trang_thai = "TRONG_KHO"
    return ch


def _ten_goi(ten):
    """Các cách gọi một đơn vị: tên đầy đủ, bỏ chữ "Phòng/Tổ/...", phần trước dấu gạch hoặc ngoặc."""
    goc = [ten, re.split(r"\s*[-–—(]\s*", ten)[0]]
    ra = set()
    for g in goc:
        g = chuan_hoa(g).strip()
        ra.add(g)
        for tien_to in ("phong giao dich ", "phong ", "to ", "ban ", "chi nhanh "):
            if g.startswith(tien_to):
                ra.add(g[len(tien_to):])
                break
    return [x for x in ra if len(x) >= 3]


def tim_don_vi(ch, ds_don_vi):
    """Đơn vị được nhắc tới (khớp dài nhất). ds_don_vi: các DonVi trong phạm vi người hỏi."""
    tot, dai = None, 0
    for dv in ds_don_vi:
        for u in _ten_goi(dv.ten) + [chuan_hoa(dv.ma).strip()]:
            if len(u) >= 3 and f" {u} " in ch.t and len(u) > dai:
                tot, dai = dv, len(u)
    return tot


def tim_kho(ch, ds_kho):
    """Kho (vị trí gốc) nhắc tới bằng tên hoặc mã đứng riêng, ví dụ 'kho Vĩnh Hiệp', 'kho VH'."""
    for k in ds_kho:
        ten = chuan_hoa(k.ten).strip()
        ten_ngan = ten[4:] if ten.startswith("kho ") else ten
        if (len(ten_ngan) >= 3 and f" {ten_ngan} " in ch.t) or co(ch.t, f"kho {k.ma.lower()}"):
            return k
    return None
