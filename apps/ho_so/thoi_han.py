"""Sửa thời hạn bảo quản của hồ sơ đã nộp lưu: từng hồ sơ hoặc theo lô.

Thời hạn không do hệ thống tự suy ra: người sửa chọn mục danh mục đang hiệu lực, hoặc ghi 'Vĩnh viễn' / 'N năm',
và bắt buộc ghi căn cứ. Mỗi hồ sơ được sửa ghi một dòng nhật ký (thời hạn cũ, mới, căn cứ).
Chi nhánh xác nhận 04/12/2026: cán bộ lưu trữ (quyền tiếp nhận) được sửa mọi thời hạn, kể cả bỏ 'Vĩnh viễn'.
"""
from django.core.exceptions import ValidationError
from django.db import transaction

from apps.danh_muc.models import LoaiHoSo

from .models import HoSo

TT = HoSo.TrangThai
TRANG_THAI_SUA_DUOC = (TT.CHO_TIEP_NHAN, TT.DA_NOP_LUU, TT.TRONG_KHO)
# Lô lớn hơn thì chia nhỏ theo bộ lọc (mỗi hồ sơ một dòng nhật ký).
TOI_DA_MOT_LO = 5000


def _dot_xet_huy_dang_mo():
    from apps.xet_huy.models import DotXetHuy

    S = DotXetHuy.TrangThai
    return [S.LAP_DANH_MUC, S.HOI_DONG, S.DA_HOP, S.DA_QUYET_DINH, S.DA_BAN_GIAO]


def ly_do_khong_sua(hs):
    """None nếu sửa được thời hạn; ngược lại là câu giải thích."""
    if hs.trang_thai not in TRANG_THAI_SUA_DUOC:
        return f"Hồ sơ đang ở trạng thái '{hs.get_trang_thai_display()}'."
    if hs.dong_xet_huy.filter(con_trong_danh_muc=True, dot__trang_thai__in=_dot_xet_huy_dang_mo()).exists():
        return "Hồ sơ đang có trong danh mục của một đợt xét hủy chưa xong; bỏ khỏi danh mục trước."
    return None


def tach_sua_duoc(qs):
    """-> (queryset sửa được, queryset không sửa được) trên cùng tập hồ sơ."""
    dang_xet = qs.filter(dong_xet_huy__con_trong_danh_muc=True,
                         dong_xet_huy__dot__trang_thai__in=_dot_xet_huy_dang_mo()).values("pk")
    duoc = qs.filter(trang_thai__in=TRANG_THAI_SUA_DUOC).exclude(pk__in=dang_xet)
    return duoc, qs.exclude(pk__in=duoc.values("pk"))


def thoi_han_moi(loai_ho_so=None, loai=None, so_nam=None):
    """-> (loai, so_nam, hien_thi) từ mục danh mục hoặc từ giá trị nhập tay."""
    if loai_ho_so is not None:
        return loai_ho_so.loai_thoi_han, loai_ho_so.so_nam, loai_ho_so.thoi_han_hien_thi
    if loai == LoaiHoSo.LoaiThoiHan.VINH_VIEN:
        return loai, None, "Vĩnh viễn"
    if loai == LoaiHoSo.LoaiThoiHan.SO_NAM and so_nam:
        return loai, so_nam, f"{so_nam} năm"
    raise ValidationError("Chưa chọn thời hạn.")


DONG_RA_SOAT_THOI_HAN = ("Chưa có thời hạn", "Chưa gán thời hạn")


def bo_dong_thoi_han(can_ra_soat):
    """Bỏ các dòng 'cần rà soát' nói về việc chưa có thời hạn, giữ các dòng khác (vị trí, năm...)."""
    return "\n".join(d for d in (can_ra_soat or "").splitlines()
                     if d.strip() and not d.strip().startswith(DONG_RA_SOAT_THOI_HAN))


def ap_dung(ds_id, *, loai_ho_so=None, loai=None, so_nam=None, can_cu, xong_ra_soat=False, nguoi_dung,
            mo_ta_lo="", chi_bo_ra_soat_thoi_han=False):
    """Ghi thời hạn mới cho các hồ sơ (id) trong một giao dịch. Hồ sơ không sửa được thì dừng cả lô.

    xong_ra_soat xóa hết nội dung 'cần rà soát'; chi_bo_ra_soat_thoi_han chỉ bỏ các dòng về thời hạn.

    Trả về số hồ sơ đã đổi (hồ sơ đã đúng thời hạn và không cần xóa cờ rà soát thì bỏ qua).
    """
    from apps.nhat_ky import dich_vu as nhat_ky
    from apps.nhat_ky.middleware import lay_ip, yeu_cau_hien_tai
    from apps.nhat_ky.models import NhatKyHeThong

    can_cu = (can_cu or "").strip()
    if not can_cu:
        raise ValidationError("Phải ghi căn cứ của thời hạn (mục danh mục, bìa hồ sơ, văn bản...).")
    ds_id = list(ds_id)
    if not ds_id:
        raise ValidationError("Chưa chọn hồ sơ nào.")
    if len(ds_id) > TOI_DA_MOT_LO:
        raise ValidationError(f"Mỗi lần sửa tối đa {TOI_DA_MOT_LO} hồ sơ; lọc hẹp hơn rồi làm nhiều lần.")
    loai, so_nam, hien_thi = thoi_han_moi(loai_ho_so, loai, so_nam)
    ip = lay_ip(yeu_cau_hien_tai())
    so_doi = 0
    with transaction.atomic():
        ds = list(HoSo.objects.select_for_update().filter(pk__in=ds_id).order_by("pk"))
        if len(ds) != len(set(ds_id)):
            raise ValidationError("Có hồ sơ không còn tồn tại; tải lại trang.")
        for hs in ds:
            if (ly_do := ly_do_khong_sua(hs)) is not None:
                raise ValidationError(f"{hs}: {ly_do}")
        for hs in ds:
            truoc = {"thoi_han": hs.thoi_han_hien_thi, "loai_ho_so": hs.loai_ho_so.ma if hs.loai_ho_so else "",
                     "can_cu": hs.thoi_han_can_cu, "can_ra_soat": hs.can_ra_soat}
            doi_lh = loai_ho_so is not None and hs.loai_ho_so_id != loai_ho_so.pk
            ra_soat_moi = ("" if xong_ra_soat else bo_dong_thoi_han(hs.can_ra_soat) if chi_bo_ra_soat_thoi_han
                           else hs.can_ra_soat)
            if (hs.thoi_han_loai, hs.thoi_han_so_nam, hs.thoi_han_hien_thi) == (loai, so_nam, hien_thi) \
                    and not doi_lh and hs.thoi_han_can_cu == can_cu and ra_soat_moi == hs.can_ra_soat:
                continue
            hs.thoi_han_loai, hs.thoi_han_so_nam, hs.thoi_han_hien_thi = loai, so_nam, hien_thi
            hs.thoi_han_can_cu = can_cu[:300]
            if loai_ho_so is not None:
                hs.loai_ho_so = loai_ho_so
            hs.can_ra_soat = ra_soat_moi
            hs.save(update_fields=["thoi_han_loai", "thoi_han_so_nam", "thoi_han_hien_thi", "thoi_han_can_cu",
                                   "loai_ho_so", "can_ra_soat", "ngay_cap_nhat"])
            sau = {"thoi_han": hien_thi, "loai_ho_so": hs.loai_ho_so.ma if hs.loai_ho_so else "",
                   "can_cu": hs.thoi_han_can_cu, "can_ra_soat": hs.can_ra_soat}
            nhat_ky.ghi(NhatKyHeThong.HanhDong.SUA, nguoi_dung=nguoi_dung, dia_chi_ip=ip, doi_tuong="ho_so.HoSo",
                        doi_tuong_id=hs.pk,
                        mo_ta=f"Sửa thời hạn {hs}: {truoc['thoi_han'] or 'chưa có'} → {hien_thi}. Căn cứ: {can_cu}"
                        + (f" ({mo_ta_lo})" if mo_ta_lo else ""),
                        du_lieu_truoc=truoc, du_lieu_sau=sau)
            so_doi += 1
    return so_doi
