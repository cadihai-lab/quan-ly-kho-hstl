"""Nghiệp vụ số hóa (QĐ 424 Đ22, 23; QT 2719 Đ14 k6).

Phương án đề xuất 02/12/2026 (đang chờ chi nhánh xác nhận, sửa được ở một chỗ):
- Cán bộ lưu trữ tải PDF số hóa cho hồ sơ giấy đang ở lưu trữ; tên tệp "mã hồ sơ.STT"; ghi SHA-256.
- Xem: cán bộ lưu trữ, quản lý kho; phòng ban xem hồ sơ của phòng mình; người khác cần phiếu khai thác
  đang sử dụng hồ sơ đó (đọc tại chỗ hoặc mang ra), còn hạn. Chỉ người có quyền xem tất cả được tải về.
"""
import hashlib

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, Exists, Max, OuterRef, Q
from django.utils import timezone

from apps.ho_so.models import HoSo
from apps.tai_khoan.phan_quyen import co_quyen

from .models import TepSoHoa

HS = HoSo.TrangThai
DUOC_SO_HOA = (HS.DA_NOP_LUU, HS.TRONG_KHO)
DPI_TOI_THIEU = 200  # QĐ 424 Đ23 k2a


class QS:
    TAI_LEN = "so_hoa.tai_len"
    XEM_TAT_CA = "so_hoa.xem_tat_ca"
    XEM_TIEN_DO = "so_hoa.xem_tien_do"


def _sha256(tep):
    h = hashlib.sha256()
    for khoi in tep.chunks():
        h.update(khoi)
    tep.seek(0)
    return h.hexdigest()


@transaction.atomic
def tai_len(ho_so, nguoi_dung, tep, *, stt=None, thay_the=False, trich_yeu="", so_trang=None, do_phan_giai=None,
            mau_sac=TepSoHoa.MauSac.MAU, ghi_chu=""):
    hs = HoSo.objects.select_for_update(of=("self",)).get(pk=ho_so.pk)
    if hs.hinh_thuc != HoSo.HinhThuc.GIAY:
        raise ValidationError("Chỉ số hóa hồ sơ giấy. Hồ sơ điện tử ghi nơi lưu bản gốc trên hệ thống của Agribank.")
    if hs.trang_thai not in DUOC_SO_HOA:
        raise ValidationError(f"Hồ sơ đang ở trạng thái {hs.get_trang_thai_display().lower()}, không số hóa.")
    if do_phan_giai is not None and do_phan_giai < DPI_TOI_THIEU:
        raise ValidationError(f"Độ phân giải tối thiểu {DPI_TOI_THIEU} dpi (QĐ 424 Điều 23).")
    cu = None
    dang_co = hs.tep_so_hoa.filter(con_hieu_luc=True)
    if stt is None:
        stt = (dang_co.aggregate(m=Max("stt"))["m"] or 0) + 1
    else:
        cu = dang_co.filter(stt=stt).select_for_update().first()
        if cu and not thay_the:
            raise ValidationError(f"Tài liệu số {stt} đã có bản số hóa. Chọn thay thế nếu muốn tải lại.")
    if stt < 1:
        raise ValidationError("Số thứ tự bắt đầu từ 1.")
    if cu:
        cu.con_hieu_luc = False
        cu.save()
    moi = TepSoHoa(ho_so=hs, stt=stt, trich_yeu=(trich_yeu or "").strip(), so_trang=so_trang,
                   do_phan_giai=do_phan_giai, mau_sac=mau_sac, ghi_chu=(ghi_chu or "").strip(),
                   sha256=_sha256(tep), kich_thuoc=tep.size, nguoi_tai=nguoi_dung)
    moi.dat_ten()
    moi.tep.save(moi.ten_tep, tep, save=False)
    moi.save()
    if cu:
        cu.thay_the_boi = moi
        cu.save()
    return moi


def xem_tat_ca(u):
    return co_quyen(u, QS.XEM_TAT_CA) or co_quyen(u, QS.TAI_LEN)


def _phieu_dang_dung(u, ho_so):
    from apps.khai_thac.models import PhieuYeuCau

    return PhieuYeuCau.objects.filter(
        Q(nguoi_su_dung=u) | Q(nguoi_lap=u), ho_so=ho_so, trang_thai=PhieuYeuCau.TrangThai.DANG_SU_DUNG,
        hinh_thuc__in=[PhieuYeuCau.HinhThuc.TAI_CHO, PhieuYeuCau.HinhThuc.MANG_RA],
        han_tra__gte=timezone.localdate()).exists()


def xem_duoc(u, ho_so):
    if not getattr(u, "is_authenticated", False):
        return False
    if xem_tat_ca(u):
        return True
    if settings.SO_HOA_PHONG_XEM_HO_SO_CUA_MINH and u.don_vi_id and u.don_vi_id == ho_so.don_vi_id:
        return True
    return _phieu_dang_dung(u, ho_so)


def tai_ve_duoc(u):
    return xem_tat_ca(u)


def tien_do():
    """Tiến độ số hóa hồ sơ giấy đang ở lưu trữ, tách theo loại thời hạn (ưu tiên vĩnh viễn, QĐ 424 Đ22 k2a)."""
    co_ban = Exists(TepSoHoa.objects.filter(ho_so=OuterRef("pk"), con_hieu_luc=True))
    qs = HoSo.objects.filter(hinh_thuc=HoSo.HinhThuc.GIAY, trang_thai__in=DUOC_SO_HOA).annotate(da=co_ban)
    kq = {r["thoi_han_loai"] or "KHAC": r for r in qs.values("thoi_han_loai").annotate(
        tong=Count("id"), da_so_hoa=Count("id", filter=Q(da=True)))}
    return kq


def cho_so_hoa():
    """Hồ sơ giấy ở lưu trữ chưa có bản số hóa; vĩnh viễn trước, rồi theo thời hạn dài đến ngắn."""
    from django.db.models import Case, IntegerField, Value, When

    co_ban = Exists(TepSoHoa.objects.filter(ho_so=OuterRef("pk"), con_hieu_luc=True))
    return (HoSo.objects.filter(hinh_thuc=HoSo.HinhThuc.GIAY, trang_thai__in=DUOC_SO_HOA)
            .annotate(da=co_ban).filter(da=False)
            .annotate(uu_tien=Case(When(thoi_han_loai="VINH_VIEN", then=Value(0)), default=Value(1),
                                   output_field=IntegerField()))
            .order_by("uu_tien", "-thoi_han_so_nam", "phong__so", "ho_so_so", "id"))
