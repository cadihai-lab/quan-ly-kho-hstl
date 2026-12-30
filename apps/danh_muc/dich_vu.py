"""Nhập danh mục từ tệp CSV/Excel và ghi nhận ban hành."""
import csv
import hashlib
import io
import json
import re
import unicodedata

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.nhat_ky import dich_vu as nhat_ky
from apps.nhat_ky.middleware import lay_ip, yeu_cau_hien_tai
from apps.nhat_ky.models import NhatKyHeThong
from apps.tai_khoan.phan_quyen import co_quyen

from .models import BangDanhMuc, LoaiHoSo, NhomHoSo

# Tên cột chấp nhận (không dấu, chữ thường) -> trường
COT = {
    "stt": "stt",
    "ma": "ma", "so va ky hieu ho so": "ma", "so va ky hieu": "ma",
    "nhom": "nhom",
    "ten": "ten", "ten loai ho so, tai lieu": "ten", "ten loai ho so": "ten",
    "thoi_han": "thoi_han", "thoi han": "thoi_han", "thoi han bao quan": "thoi_han",
    "thoi_han_ghi_trong_qd": "thoi_han",
    "ghi_chu": "ghi_chu", "ghi chu": "ghi_chu",
}
BAT_BUOC = ["stt", "ma", "nhom", "ten", "thoi_han"]


def _khong_dau(s):
    s = unicodedata.normalize("NFD", str(s or "")).replace("đ", "d").replace("Đ", "D")
    return "".join(c for c in s if unicodedata.category(c) != "Mn").strip().lower()


def phan_tich_thoi_han(chu):
    """Trả về (loai, so_nam). Chỉ nhận dạng 'Vĩnh viễn' và 'N năm'; còn lại là KHAC, giữ nguyên văn."""
    t = _khong_dau(chu).rstrip(".").strip()
    if t == "vinh vien":
        return LoaiHoSo.LoaiThoiHan.VINH_VIEN, None
    m = re.fullmatch(r"0*(\d+)\s*nam", t)
    if m:
        return LoaiHoSo.LoaiThoiHan.SO_NAM, int(m.group(1))
    return LoaiHoSo.LoaiThoiHan.KHAC, None


def _o_chu(c):
    """Ô Excel -> chữ: ngày dạng dd/mm/yyyy, số nguyên không kèm '.0'."""
    import datetime

    if c is None:
        return ""
    if isinstance(c, datetime.datetime):
        c = c.date()
    if isinstance(c, datetime.date):
        return c.strftime("%d/%m/%Y")
    if isinstance(c, float) and c.is_integer():
        return str(int(c))
    return str(c)


def doc_tep(tep, cot=None, bat_buoc=None):
    """Đọc tệp .csv (UTF-8) hoặc .xlsx thành danh sách dict theo tên cột chuẩn."""
    cot = COT if cot is None else cot
    bat_buoc = BAT_BUOC if bat_buoc is None else bat_buoc
    ten = (getattr(tep, "name", "") or "").lower()
    if ten.endswith(".xlsx"):
        from openpyxl import load_workbook

        wb = load_workbook(tep, read_only=True, data_only=True)
        dong = [[_o_chu(c) for c in r] for r in wb.worksheets[0].iter_rows(values_only=True)]
        wb.close()
    elif ten.endswith(".csv"):
        noi_dung = tep.read()
        try:
            chu = noi_dung.decode("utf-8-sig")
        except UnicodeDecodeError as e:
            raise ValidationError("Tệp CSV phải lưu dạng UTF-8.") from e
        dong = list(csv.reader(io.StringIO(chu)))
    else:
        raise ValidationError("Chỉ nhận tệp .xlsx hoặc .csv.")
    if not dong:
        raise ValidationError("Tệp trống.")
    tieu_de = [cot.get(_khong_dau(c)) for c in dong[0]]
    thieu = [c for c in bat_buoc if c not in tieu_de]
    if thieu:
        raise ValidationError(f"Thiếu cột: {', '.join(thieu)}. Dòng đầu phải là tiêu đề cột.")
    ket_qua = []
    for i, r in enumerate(dong[1:], start=2):
        if not any(str(c).strip() for c in r):
            continue
        d = {k: str(r[j]).strip() for j, k in enumerate(tieu_de) if k and j < len(r)}
        d["_dong"] = i
        ket_qua.append(d)
    return ket_qua


def kiem_tra_dong(ds):
    """Kiểm tra toàn bộ; trả về (danh sách dòng hợp lệ, danh sách lỗi). Không ghi gì."""
    loi, sach, ma_da_co, stt_da_co = [], [], {}, {}
    lo, hi = settings.THOI_HAN_NAM_TOI_THIEU, settings.THOI_HAN_NAM_TOI_DA
    for d in ds:
        n = d["_dong"]
        thieu = [k for k in BAT_BUOC if not d.get(k)]
        if thieu:
            loi.append(f"Dòng {n}: thiếu {', '.join(thieu)}.")
            continue
        if d["ten"].strip().lower().startswith("(ví dụ"):
            loi.append(f"Dòng {n}: dòng ví dụ của tệp mẫu, hãy xóa trước khi nhập.")
            continue
        try:
            stt = int(float(d["stt"]))
        except ValueError:
            loi.append(f"Dòng {n}: STT '{d['stt']}' không phải số.")
            continue
        ma = d["ma"].removesuffix(".0")
        if ma in ma_da_co:
            loi.append(f"Dòng {n}: số và ký hiệu {ma} trùng với dòng {ma_da_co[ma]}.")
        if stt in stt_da_co:
            loi.append(f"Dòng {n}: STT {stt} trùng với dòng {stt_da_co[stt]}.")
        ma_da_co.setdefault(ma, n)
        stt_da_co.setdefault(stt, n)
        loai, so_nam = phan_tich_thoi_han(d["thoi_han"])
        if loai == LoaiHoSo.LoaiThoiHan.SO_NAM and not (lo <= so_nam <= hi):
            loi.append(f"Dòng {n}: thời hạn {so_nam} năm nằm ngoài khoảng {lo}–{hi} năm (QĐ 424 Điều 9).")
        sach.append({"stt": stt, "ma": ma, "nhom": d["nhom"], "ten": d["ten"], "thoi_han": d["thoi_han"],
                     "loai": loai, "so_nam": so_nam, "ghi_chu": d.get("ghi_chu", "")})
    if not sach and not loi:
        loi.append("Tệp không có dòng dữ liệu nào.")
    return sach, loi


def ghi_nguoi_sua(bang, nguoi_dung):
    """Nhớ người vừa nhập, sửa bản nháp (gọi khi đang khóa dòng của `bang`)."""
    ds = BangDanhMuc.objects.values_list("nguoi_da_sua", flat=True).get(pk=bang.pk)
    BangDanhMuc.objects.filter(pk=bang.pk).update(nguoi_nhap_cuoi=nguoi_dung,
                                                  nguoi_da_sua=sorted({*ds, nguoi_dung.pk}))


def dau_van(bang):
    """Mã băm toàn bộ nội dung bản nháp: người ghi nhận chỉ được ghi nhận đúng bản họ đã xem."""
    noi_dung = [[str(v) for v in BangDanhMuc.objects.filter(pk=bang.pk).values_list(
        "so_quyet_dinh", "ngay_quyet_dinh", "nguoi_ky", "hieu_luc_tu", "trich_yeu", "thay_the", "tep_quyet_dinh").get()]]
    noi_dung += [list(r) for r in LoaiHoSo.objects.filter(bang=bang).order_by("stt").values_list(
        "stt", "ma", "nhom__ten", "ten", "loai_thoi_han", "so_nam", "thoi_han_nguyen_van", "ghi_chu")]
    return hashlib.sha256(json.dumps(noi_dung, ensure_ascii=False).encode()).hexdigest()


@transaction.atomic
def nhap_vao_bang(bang, ds_dong, nguoi_dung, ten_tep=""):
    """Thay toàn bộ nội dung bản nháp bằng các dòng đã kiểm tra. Ghi một dòng nhật ký tóm tắt."""
    bang = BangDanhMuc.objects.select_for_update().get(pk=bang.pk)
    if not bang.sua_duoc:
        raise ValidationError("Danh mục đã ban hành, không nhập lại được.")
    so_dong_cu = bang.loai_ho_so.count()
    # Bản nháp: xóa nội dung cũ để thay bằng tệp mới (không áp dụng cho danh mục đã ban hành).
    LoaiHoSo.objects.filter(bang=bang).delete()
    NhomHoSo.objects.filter(bang=bang).delete()
    nhom = {}
    for d in ds_dong:
        if d["nhom"] not in nhom:
            nhom[d["nhom"]] = NhomHoSo.objects.create(bang=bang, ten=d["nhom"], thu_tu=len(nhom) + 1)
    LoaiHoSo.objects.bulk_create([
        LoaiHoSo(bang=bang, nhom=nhom[d["nhom"]], stt=d["stt"], ma=d["ma"], ten=d["ten"],
                 loai_thoi_han=d["loai"], so_nam=d["so_nam"], thoi_han_nguyen_van=d["thoi_han"],
                 ghi_chu=d["ghi_chu"])
        for d in ds_dong
    ])
    ghi_nguoi_sua(bang, nguoi_dung)
    request = yeu_cau_hien_tai()
    nhat_ky.ghi(NhatKyHeThong.HanhDong.NHAP_DU_LIEU, nguoi_dung=nguoi_dung, dia_chi_ip=lay_ip(request),
                doi_tuong="danh_muc.BangDanhMuc", doi_tuong_id=bang.pk,
                mo_ta=f"Nhập {len(ds_dong)} dòng vào {bang} từ tệp {ten_tep} (thay {so_dong_cu} dòng cũ)",
                du_lieu_sau={"so_dong": len(ds_dong), "so_nhom": len(nhom), "tep": ten_tep})
    return len(ds_dong)


def la_nguoi_nhap(bang, nguoi_dung):
    return nguoi_dung.pk in {bang.nguoi_tao_id, bang.nguoi_nhap_cuoi_id, *bang.nguoi_da_sua}


@transaction.atomic
def ghi_nhan_ban_hanh(bang, nguoi_dung, dau_van_da_xem=None):
    bang = BangDanhMuc.objects.select_for_update().get(pk=bang.pk)
    if bang.trang_thai != BangDanhMuc.TrangThai.NHAP:
        raise ValidationError("Danh mục này không ở trạng thái nháp.")
    if not bang.loai_ho_so.exists():
        raise ValidationError("Danh mục chưa có dòng nào.")
    if dau_van_da_xem is not None and dau_van_da_xem != dau_van(bang):
        raise ValidationError("Bản nháp vừa được sửa sau khi bạn mở trang. Hãy xem lại nội dung mới rồi ghi nhận.")
    tu_ghi_nhan = la_nguoi_nhap(bang, nguoi_dung)
    if tu_ghi_nhan and not co_quyen(nguoi_dung, "danh_muc.tu_ghi_nhan"):
        raise ValidationError("Người nhập liệu không được tự ghi nhận ban hành. Cần người khác đối chiếu.")
    dang_hieu_luc = list(BangDanhMuc.objects.select_for_update().filter(trang_thai=BangDanhMuc.TrangThai.HIEU_LUC))
    if dang_hieu_luc and bang.thay_the_id not in {b.pk for b in dang_hieu_luc}:
        raise ValidationError("Đang có danh mục hiệu lực. Hãy chọn danh mục bị thay thế (theo Điều 2 của quyết định).")
    for cu in dang_hieu_luc:
        if cu.pk == bang.thay_the_id:
            BangDanhMuc.objects.filter(pk=cu.pk).update(trang_thai=BangDanhMuc.TrangThai.HET_HIEU_LUC)
    BangDanhMuc.objects.filter(pk=bang.pk).update(
        trang_thai=BangDanhMuc.TrangThai.HIEU_LUC, nguoi_ghi_nhan=nguoi_dung, thoi_diem_ghi_nhan=timezone.now())
    request = yeu_cau_hien_tai()
    nhat_ky.ghi(NhatKyHeThong.HanhDong.GHI_NHAN_BAN_HANH, nguoi_dung=nguoi_dung, dia_chi_ip=lay_ip(request),
                doi_tuong="danh_muc.BangDanhMuc", doi_tuong_id=bang.pk,
                mo_ta=f"Ghi nhận ban hành {bang}" + (f", thay thế QĐ {bang.thay_the.so_quyet_dinh}" if bang.thay_the_id else "")
                + (" (người nhập tự ghi nhận, không có người thứ hai đối chiếu)" if tu_ghi_nhan else ""),
                du_lieu_sau={"so_dong": bang.loai_ho_so.count(), "thay_the": bang.thay_the_id, "tu_ghi_nhan": tu_ghi_nhan})


def loai_ho_so_hieu_luc():
    """Các loại hồ sơ của danh mục đang hiệu lực (dùng cho giai đoạn lập hồ sơ)."""
    return LoaiHoSo.objects.filter(bang__trang_thai=BangDanhMuc.TrangThai.HIEU_LUC)


def tep_mau():
    """Tệp mẫu .xlsx để nhập danh mục hồ sơ (dữ liệu ví dụ hư cấu)."""
    from apps.ho_so.tep_mau import DAU_VI_DU, tao_tep

    return tao_tep(
        ten_trang="Danh muc",
        tieu_de=["STT", "Số và ký hiệu", "Nhóm", "Tên loại hồ sơ, tài liệu", "Thời hạn bảo quản", "Ghi chú"],
        vi_du=[[1, "VD.01", "Nhóm ví dụ: Văn bản chung", f"{DAU_VI_DU} Hồ sơ ví dụ thứ nhất", "Vĩnh viễn", ""],
               [2, "VD.02", "Nhóm ví dụ: Văn bản chung", f"{DAU_VI_DU} Hồ sơ ví dụ thứ hai", "10 năm", ""]],
        huong_dan=[
            ("STT", "Có", "Số thứ tự trong quyết định ban hành danh mục. Không trùng."),
            ("Số và ký hiệu", "Có", "Số, ký hiệu của loại hồ sơ trong danh mục (ví dụ 1203). Không trùng."),
            ("Nhóm", "Có", "Tên nhóm hồ sơ; các dòng cùng nhóm ghi giống hệt nhau."),
            ("Tên loại hồ sơ, tài liệu", "Có", "Ghi đúng như quyết định."),
            ("Thời hạn bảo quản", "Có", "'Vĩnh viễn' hoặc 'N năm' (từ 2 đến 70 năm, QĐ 424 Điều 9). Ghi khác thì "
                                        "giữ nguyên văn và đánh dấu xem xét riêng."),
            ("Ghi chú", "Không", ""),
        ],
        do_rong=[6, 14, 36, 60, 18, 30],
        cot_chu=[1],
        ghi_chu_cuoi="Nội dung tệp THAY TOÀN BỘ các dòng của bản nháp danh mục. Chỉ ghi đúng nội dung quyết định "
                     "đã ban hành; không tự đặt thời hạn.",
    )
