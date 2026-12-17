"""Đọc sổ quản lý hồ sơ/tài liệu cũ (Excel) của chi nhánh.

Nguyên tắc:
- Giữ nguyên văn mọi giá trị của sổ cũ (thời gian, thời hạn, vị trí) để đối chiếu.
- Chỉ chuyển đổi khi cách viết rõ ràng (ví dụ '30 năm', '05 năm', 'Vĩnh viễn', ngày dạng dd/mm/yyyy).
- Không suy ra thời hạn từ danh mục mới; dòng thiếu hoặc không đọc được thì đánh dấu "cần rà soát".
- Không lấy hộp/hồ sơ số của sổ cũ làm số trong phông (chỉ lưu nguyên văn).
"""
import datetime
import re

from django.conf import settings
from django.core.exceptions import ValidationError

from apps.danh_muc.dich_vu import _khong_dau, phan_tich_thoi_han
from apps.danh_muc.models import LoaiHoSo

# Tiêu đề cột của sổ cũ (không dấu, chữ thường, gộp khoảng trắng) -> trường.
# Thêm cách viết mới trong settings.HO_SO_COT_SO_CU mà không cần sửa mã.
COT_SO_CU = {
    "stt": "stt",
    "ngay thang nhap": "ngay_nhap", "ngay nhap": "ngay_nhap",
    "tai lieu cua don vi": "don_vi", "don vi": "don_vi",
    "hop/cap so": "hop", "hop so": "hop",
    "ho so so/don vi bao quan": "ho_so_so", "ho so so": "ho_so_so",
    "tieu de ho so/don vi bao quan": "tieu_de", "tieu de ho so": "tieu_de",
    "ngay thang bd - kt": "thoi_gian", "ngay thang bd-kt": "thoi_gian", "thoi gian": "thoi_gian",
    "thoi han": "thoi_han", "thoi han bao quan": "thoi_han",
    "ngay cong viec ket thuc": "ngay_ket_thuc",
    "so to": "so_to",
    "gia so": "gia",
    "ghi chu so tap": "ghi_chu", "ghi chu": "ghi_chu",
}
LOI_EXCEL = {"#VALUE!", "#REF!", "#N/A", "#DIV/0!", "#NAME?", "#NUM!", "#NULL!"}
NGAY_TOI_THIEU = datetime.date(1900, 1, 2)


def _cot():
    return {**COT_SO_CU, **getattr(settings, "HO_SO_COT_SO_CU", {})}


def _chuan_tieu_de(gia_tri):
    return re.sub(r"\s+", " ", _khong_dau(gia_tri)).strip()


def _chu(gia_tri):
    if gia_tri is None:
        return ""
    if isinstance(gia_tri, datetime.datetime):
        gia_tri = gia_tri.date()
    if isinstance(gia_tri, datetime.date):
        return gia_tri.strftime("%d/%m/%Y")
    if isinstance(gia_tri, float) and gia_tri.is_integer():
        gia_tri = int(gia_tri)
    return re.sub(r"\s+", " ", str(gia_tri).replace("\xa0", " ")).strip()


# ---------- ngày tháng ----------

def _ngay_hop_le(d, m, y):
    try:
        return datetime.date(y, m, d)
    except ValueError:
        return None


def doc_moc(chu, nam_mac_dinh=None):
    """Một mốc thời gian -> (chuỗi chuẩn 'dd/mm/yyyy' | 'mm/yyyy' | 'yyyy', năm) hoặc None.

    Nhận: 15/3/2013, 03/2024, T3/2024, 2024; '01/02' khi biết năm (vế đầu của '01/02 - 28/02/1996').
    """
    t = chu.strip().lower().removeprefix("t").strip()
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", t)
    if m:
        d, mo, y = map(int, m.groups())
        return (f"{d:02d}/{mo:02d}/{y}", y) if _ngay_hop_le(d, mo, y) else None
    m = re.fullmatch(r"(\d{1,2})/(\d{4})", t)
    if m:
        mo, y = map(int, m.groups())
        return (f"{mo:02d}/{y}", y) if 1 <= mo <= 12 else None
    m = re.fullmatch(r"(\d{4})", t)
    if m:
        return t, int(t)
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})", t)
    if m and nam_mac_dinh:
        d, mo = map(int, m.groups())
        return (f"{d:02d}/{mo:02d}/{nam_mac_dinh}", nam_mac_dinh) if _ngay_hop_le(d, mo, nam_mac_dinh) else None
    m = re.fullmatch(r"(\d{1,2})", t)  # 'T1/2023-T12/2023' đã tách; 'T1' đứng riêng
    if m and nam_mac_dinh and 1 <= int(t) <= 12:
        return f"{int(t):02d}/{nam_mac_dinh}", nam_mac_dinh
    return None


def doc_khoang(chu):
    """'01/01 - 30/01/1996', '15/3/2013-23/12/2020', '11/9/2019 đến 14/5/2020', '2012-2014' -> (bđ, kt) hoặc None."""
    t = chu.replace("–", "-").replace("—", "-")
    t = re.sub(r"\s+đến\s+", "-", t, flags=re.I)
    phan = [p.strip() for p in t.split("-")]
    if len(phan) == 1:
        moc = doc_moc(phan[0])
        return (moc, moc) if moc else None
    if len(phan) != 2 or not all(phan):
        return None
    sau = doc_moc(phan[1])
    if not sau:
        return None
    truoc = doc_moc(phan[0], nam_mac_dinh=sau[1])
    return (truoc, sau) if truoc else None


def _ngay_tu_o(gia_tri):
    """Ô 'Ngày ...' -> (nguyên văn, mốc) ; mốc None nếu không đọc được."""
    if isinstance(gia_tri, datetime.datetime):
        gia_tri = gia_tri.date()
    if isinstance(gia_tri, datetime.date):
        if gia_tri < NGAY_TOI_THIEU:
            return _chu(gia_tri), None
        return _chu(gia_tri), (gia_tri.strftime("%d/%m/%Y"), gia_tri.year)
    if isinstance(gia_tri, (int, float)) and 20000 < gia_tri < 80000:
        # Ô ngày để định dạng General nên Excel hiện số sê-ri (ví dụ 45504).
        from openpyxl.utils.datetime import from_excel

        d = from_excel(gia_tri).date()
        return f"{_chu(gia_tri)} (= {d:%d/%m/%Y})", (d.strftime("%d/%m/%Y"), d.year)
    chu = _chu(gia_tri)
    return chu, (doc_moc(chu) if chu else None)


# ---------- thời hạn, số tờ ----------

def doc_thoi_han(chu):
    """-> (loai, so_nam, hien_thi). Chỉ nhận 'N năm' và 'Vĩnh viễn' (kể cả viết '05 năm', '15.năm', 'VĨnh viễn')."""
    sach = re.sub(r"[.\s]+", " ", chu).strip(" '`,")
    loai, so_nam = phan_tich_thoi_han(sach)
    if loai == LoaiHoSo.LoaiThoiHan.VINH_VIEN:
        return loai, None, "Vĩnh viễn"
    if loai == LoaiHoSo.LoaiThoiHan.SO_NAM and so_nam:
        return loai, so_nam, f"{so_nam} năm"
    return LoaiHoSo.LoaiThoiHan.KHAC, None, chu


def la_thoi_han(chu):
    return bool(chu) and doc_thoi_han(chu)[0] != LoaiHoSo.LoaiThoiHan.KHAC


def doc_so_to(gia_tri):
    """-> (số tờ | None, đã_bỏ_ký_tự_thừa). '72 tờ' đọc thẳng; '19,' hoặc '12^' đọc là 19, 12 nhưng báo rà soát."""
    if isinstance(gia_tri, bool) or gia_tri is None:
        return None, False
    if isinstance(gia_tri, int) or (isinstance(gia_tri, float) and gia_tri.is_integer()):
        return (int(gia_tri), False) if gia_tri > 0 else (None, False)
    chu = _chu(gia_tri).lower()
    m = re.fullmatch(r"0*(\d+)\s*(tờ)?", chu)
    if m and int(m.group(1)) > 0:
        return int(m.group(1)), False
    m = re.fullmatch(r"[\s,.'`^!/\-]*0*(\d+)[\s,.'`^!/\-]*", chu)
    if m and int(m.group(1)) > 0:
        return int(m.group(1)), True
    return None, False


# ---------- đọc tệp ----------

def _tim_tieu_de(dong_dau, cot):
    for i, r in enumerate(dong_dau):
        ten = [cot.get(_chuan_tieu_de(c)) if isinstance(c, str) else None for c in r]
        if "tieu_de" in ten and len({t for t in ten if t}) >= 4:
            # Cột 'Ngày tháng BĐ - KT' gộp 2 ô: ô trống ngay sau là phần kết thúc.
            for j in range(1, len(ten)):
                if ten[j] is None and ten[j - 1] == "thoi_gian" and (r[j] in (None, "")):
                    ten[j] = "thoi_gian_kt"
            return i, ten
    return None, None


def doc_so_cu(duong_dan_hoac_tep):
    """-> {ten_trang: {"dong": [dict], "bo_qua": int}}; dict có khóa '_dong' (số dòng Excel)."""
    from openpyxl import load_workbook

    try:
        wb = load_workbook(duong_dan_hoac_tep, read_only=True, data_only=True)
    except Exception as e:  # tệp hỏng, không phải xlsx
        raise ValidationError("Không đọc được tệp Excel (.xlsx).") from e
    cot, ket_qua = _cot(), {}
    for ws in wb.worksheets:
        dong = list(ws.iter_rows(values_only=True))
        i_td, ten = _tim_tieu_de(dong[:30], cot)
        if i_td is None:
            continue
        ds, bo_qua = [], 0
        for k, r in enumerate(dong[i_td + 1:], start=i_td + 2):
            d = {t: r[j] for j, t in enumerate(ten) if t and j < len(r)}
            td = d.get("tieu_de")
            if not isinstance(td, str) or not _chu(td):
                # dòng đánh số cột (1, 2, 3…), dòng trống hoặc dòng tiêu đề nhóm không có tiêu đề hồ sơ
                if any(v not in (None, "") for v in r[:len(ten)]) and not isinstance(td, int):
                    bo_qua += 1
                continue
            if td.strip().lower().startswith("(ví dụ"):  # dòng ví dụ của tệp mẫu: không nhập
                bo_qua += 1
                continue
            d["_dong"] = k
            ds.append(d)
        ket_qua[ws.title] = {"dong": ds, "bo_qua": bo_qua}
    wb.close()
    if not ket_qua:
        raise ValidationError("Không tìm thấy trang tính nào có dòng tiêu đề cột của sổ quản lý hồ sơ "
                              "(cần ít nhất cột 'Tiêu đề hồ sơ/đơn vị bảo quản').")
    return ket_qua


def chuyen_dong(d):
    """Một dòng sổ cũ -> (dict trường HoSo, điểm cần rà soát, ghi nhận đã xử lý). Không chạm CSDL."""
    ra_soat, ghi_nhan = [], []
    gt = {k: (None if isinstance(v, str) and v.strip() in LOI_EXCEL else v) for k, v in d.items()}
    for k, v in d.items():
        if isinstance(v, str) and v.strip() in LOI_EXCEL:
            ra_soat.append(f"Ô '{k}' trong sổ cũ bị lỗi công thức ({v.strip()}).")

    kq = {"tieu_de": _chu(gt.get("tieu_de")), "ghi_chu": _chu(gt.get("ghi_chu"))}

    # Thời hạn. Một số trang ghi thời hạn lệch sang ô thứ hai của cột 'Ngày tháng BĐ - KT'.
    th_chu, kt_rieng = _chu(gt.get("thoi_han")), gt.get("thoi_gian_kt")
    if not th_chu and isinstance(kt_rieng, str) and la_thoi_han(_chu(kt_rieng)):
        th_chu, kt_rieng = _chu(kt_rieng), None
        ghi_nhan.append("Thời hạn ghi lệch sang ô thứ hai của cột 'Ngày tháng BĐ - KT'; đã lấy làm thời hạn.")
    loai, so_nam, hien_thi = doc_thoi_han(th_chu)
    kq.update(thoi_han_loai=loai, thoi_han_so_nam=so_nam, thoi_han_hien_thi=hien_thi[:300])
    if not th_chu:
        ra_soat.append("Sổ cũ không ghi thời hạn bảo quản.")
    elif loai == LoaiHoSo.LoaiThoiHan.KHAC:
        ra_soat.append(f"Thời hạn '{th_chu}' không đọc được.")

    # Thời gian bắt đầu - kết thúc
    bd_o, kt_o = gt.get("thoi_gian"), kt_rieng
    if isinstance(bd_o, (datetime.date, datetime.datetime)) or isinstance(kt_o, (datetime.date, datetime.datetime)):
        bd_chu, bd = _ngay_tu_o(bd_o)
        kt_chu, kt = _ngay_tu_o(kt_o) if kt_o not in (None, "") else (bd_chu, bd)
        nguyen_van = f"{bd_chu} - {kt_chu}" if kt_o not in (None, "") else bd_chu
        khoang = (bd, kt) if bd and kt else None
    else:
        nguyen_van = _chu(bd_o)
        khoang = doc_khoang(nguyen_van) if nguyen_van else None
    kq["so_cu_thoi_gian"] = nguyen_van[:200]

    nkt_chu, nkt = _ngay_tu_o(gt.get("ngay_ket_thuc"))
    kq["so_cu_ngay_ket_thuc"] = nkt_chu[:100]

    ket_thuc = nkt or (khoang[1] if khoang else None)
    if nkt and khoang and nkt[1] != khoang[1][1]:
        # Không tự chọn một trong hai: năm kết thúc quyết định thời điểm hết hạn.
        ra_soat.append(f"Năm ở cột 'Ngày công việc kết thúc' ({nkt[1]}) khác năm kết thúc ở cột 'Ngày tháng "
                       f"BĐ - KT' ({khoang[1][1]}); chưa xác định năm kết thúc.")
        ket_thuc = None
    elif ket_thuc is None:
        ra_soat.append("Không xác định được năm kết thúc (cần để tính thời hạn).")
    kq["thoi_gian_ket_thuc"] = ket_thuc[0] if ket_thuc else ""
    kq["nam_ket_thuc"] = ket_thuc[1] if ket_thuc else None
    bat_dau = khoang[0] if khoang else None
    if bat_dau and ket_thuc and bat_dau[1] > ket_thuc[1]:
        ra_soat.append("Thời gian bắt đầu sau năm kết thúc.")
        bat_dau = None
    kq["thoi_gian_bat_dau"] = bat_dau[0] if bat_dau else ""

    # Số tờ
    so_to, da_lam_sach = doc_so_to(gt.get("so_to"))
    kq["so_to_trang"] = so_to
    if da_lam_sach:
        ra_soat.append(f"Số tờ ghi '{_chu(gt.get('so_to'))}', đã đọc là {so_to}.")
    if so_to is None:
        ra_soat.append(f"Số tờ '{_chu(gt.get('so_to'))}' không đọc được." if _chu(gt.get("so_to"))
                       else "Sổ cũ không ghi số tờ.")

    # Ngày nhập kho
    nn_chu, nn = _ngay_tu_o(gt.get("ngay_nhap"))
    kq["so_cu_ngay_nhap"] = (datetime.datetime.strptime(nn[0], "%d/%m/%Y").date()
                             if nn and len(nn[0]) == 10 else None)
    if nn_chu and kq["so_cu_ngay_nhap"] is None:
        ra_soat.append(f"Ngày nhập '{nn_chu}' không đọc được.")

    vi_tri = [f"{nhan}: {_chu(gt.get(k))}" for k, nhan in (("hop", "Hộp/cặp"), ("ho_so_so", "Hồ sơ số"),
                                                           ("gia", "Giá")) if _chu(gt.get(k))]
    kq["so_cu_vi_tri"] = "; ".join(vi_tri)[:200]
    return kq, ra_soat, ghi_nhan
