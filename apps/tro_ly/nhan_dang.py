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


# Số đọc thành chữ (câu hỏi nói bằng giọng): "hai nghìn không trăm mười ba" -> 2013. Sau khi bỏ dấu,
# "mười" và "mươi" đều thành "muoi"; "năm" vừa là số 5 vừa là "năm" (year), "tư/từ", "sáu/sau", "lăm/làm" cũng
# trùng nhau, nên các từ đó chỉ được coi là số khi đứng đúng chỗ trong một cụm số.
CHU_SO = {"khong": 0, "linh": 0, "le": 0, "mot": 1, "hai": 2, "ba": 3, "bon": 4, "sau": 6, "bay": 7, "tam": 8,
          "chin": 9}
BOI = {"muoi", "tram", "nghin", "ngan", "trieu"}


def _la_so(ds, i, trong_cum, sau_thang=False):
    w = ds[i]
    sau = ds[i + 1] if i + 1 < len(ds) else ""
    truoc = ds[i - 1] if i else ""
    if w in BOI or w in ("linh", "le"):
        return w not in ("linh", "le") or trong_cum
    if w == "nam":  # 5 chỉ khi "năm trăm/nghìn/mươi" hoặc "linh năm"
        return sau in BOI or truoc in ("linh", "le")
    if w in ("lam", "tu"):  # mười lăm, hai mươi tư
        return truoc == "muoi"
    if w == "mot":  # hai mươi mốt, một trăm, một nghìn, linh một
        return truoc in ("muoi", "linh", "le") or sau in BOI
    if sau_thang and not trong_cum and w in CHU_SO:  # tháng ba, tháng bảy
        return True
    if w in ("sau", "bay", "tam"):  # dễ trùng từ thường: chỉ trong cụm số
        return trong_cum or sau in BOI
    return w in CHU_SO and (trong_cum or sau in BOI or sau in CHU_SO)


def _gia_tri(cum):
    tong, hien, co_so = 0, 0, False
    for w in cum:
        if w in ("nghin", "ngan"):
            tong += (hien or 1) * 1000
            hien, co_so = 0, False
        elif w == "trieu":
            tong += (hien or 1) * 1000000
            hien, co_so = 0, False
        elif w == "tram":
            hien = (hien if co_so else 1) * 100
            co_so = False
        elif w == "muoi":
            if co_so and 0 < hien % 100 < 10:
                hien = hien - hien % 10 + (hien % 10) * 10
            else:
                hien += 10
            co_so = False
        else:
            d = {"nam": 5, "lam": 5, "tu": 4}.get(w, CHU_SO.get(w, 0))
            hien += d
            co_so = True
    return tong + hien


def so_tu_chu(t):
    """Đổi các cụm số viết bằng chữ (đã bỏ dấu) thành chữ số. Cụm chỉ một chữ số đứng riêng thì giữ nguyên,
    trừ khi đứng sau "thang" (tháng ba -> tháng 3)."""
    ds, ra, i = t.split(), [], 0
    while i < len(ds):
        j, cum = i, []
        sau_thang = bool(ra) and ra[-1] == "thang"
        while j < len(ds) and _la_so(ds, j, bool(cum), sau_thang):
            cum.append(ds[j])
            j += 1
        manh = any(w in BOI or w in ("linh", "le") for w in cum)
        if cum and (manh or len(cum) > 1 or (ra and ra[-1] == "thang")):
            ra.append(str(_gia_tri(cum)))
            i = j
        else:
            ra.append(ds[i])
            i += 1
    return " ".join(ra)


def chuan_hoa(cau):
    """Chữ thường, bỏ dấu, gom khoảng trắng, đổi số đọc thành chữ số, mở rộng viết tắt (từ đứng riêng)."""
    t = _khong_dau(cau)
    t = re.sub(r"[?!,;:()\"'“”]+", " ", t)
    t = so_tu_chu(t)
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
