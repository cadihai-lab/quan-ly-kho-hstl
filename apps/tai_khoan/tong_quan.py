"""Số liệu cho trang Tổng quan sau khi đăng nhập (chỉ đọc).

Mọi con số đều lấy trong phạm vi người dùng được xem, dùng lại đúng các hàm lọc phạm vi của từng phân hệ,
nên trang Tổng quan không cho thấy nhiều hơn những gì người dùng mở được ở danh sách tương ứng.
"""
from django.db.models import Count, Q
from django.urls import reverse

from apps.ho_so.models import DotNopLuu, HoSo
from apps.khai_thac import dich_vu as khai_thac
from apps.khai_thac.models import PhieuYeuCau

from .phan_quyen import co_quyen

HS = HoSo.TrangThai
PT = PhieuYeuCau.TrangThai


def _viec(ten, so, url, muc="thuong"):
    return {"ten": ten, "so": so, "url": url, "muc": muc}


def chi_so(user):
    """Trả về (the_so, viec_can_lam). the_so rỗng nếu người dùng không xem được hồ sơ."""
    from apps.ho_so.views import _co_the_xem, dot_trong_pham_vi, ho_so_trong_pham_vi
    from apps.khai_thac.views import _lap_duoc, _xem_tat_ca, phieu_trong_pham_vi

    the_so, viec = [], []
    ds = reverse("ho_so_ds")
    if _co_the_xem(user):
        d = ho_so_trong_pham_vi(user).aggregate(
            quan_ly=Count("id", filter=Q(trang_thai__in=(HS.DA_NOP_LUU, HS.TRONG_KHO, HS.CHO_HUY))),
            trong_kho=Count("id", filter=Q(trang_thai=HS.TRONG_KHO)),
            chua_vao_kho=Count("id", filter=Q(trang_thai=HS.DA_NOP_LUU)),
            ra_soat=Count("id", filter=~Q(can_ra_soat="")),
        )
        the_so = [
            {"ten": "Hồ sơ đang quản lý", "so": d["quan_ly"], "url": ds, "kieu": "chinh"},
            {"ten": "Trong kho", "so": d["trong_kho"], "url": f"{ds}?trang_thai={HS.TRONG_KHO}", "kieu": "xanh"},
            {"ten": "Đã nộp lưu, chưa vào kho", "so": d["chua_vao_kho"], "url": f"{ds}?trang_thai={HS.DA_NOP_LUU}",
             "kieu": "vang"},
            {"ten": "Cần rà soát", "so": d["ra_soat"], "url": f"{ds}?ra_soat=1", "kieu": "xam"},
        ]
        if co_quyen(user, "ho_so.tiep_nhan"):
            n = dot_trong_pham_vi(user).filter(trang_thai=DotNopLuu.TrangThai.CHO_TIEP_NHAN).count()
            viec.append(_viec("Đợt nộp lưu chờ tiếp nhận", n,
                              f"{reverse('dot_nop_luu_ds')}?trang_thai={DotNopLuu.TrangThai.CHO_TIEP_NHAN}"))
        if co_quyen(user, "ho_so.tiep_nhan") or co_quyen(user, "kho.nhap_kho"):
            viec.append(_viec("Hồ sơ đã nộp lưu, chưa xếp vào kho", d["chua_vao_kho"],
                              f"{ds}?trang_thai={HS.DA_NOP_LUU}"))

    if _lap_duoc(user) or _xem_tat_ca(user):
        phieu = phieu_trong_pham_vi(user)
        dp = phieu.aggregate(
            kiem_tra=Count("id", filter=Q(trang_thai=PT.CHO_KIEM_TRA)),
            duyet=Count("id", filter=Q(trang_thai=PT.CHO_DUYET)),
            giao=Count("id", filter=Q(trang_thai=PT.DA_DUYET)),
            dang_dung=Count("id", filter=Q(trang_thai=PT.DANG_SU_DUNG)),
        )
        qua_han = khai_thac.qua_han().filter(pk__in=phieu.values("pk")).count()
        url = reverse("phieu_ds")
        if co_quyen(user, "khai_thac.giao_nhan"):
            viec.append(_viec("Phiếu yêu cầu chờ kiểm tra", dp["kiem_tra"], f"{url}?loc={PT.CHO_KIEM_TRA}"))
        if co_quyen(user, "khai_thac.phe_duyet"):
            viec.append(_viec("Phiếu yêu cầu chờ duyệt", dp["duyet"], f"{url}?loc={PT.CHO_DUYET}"))
        if co_quyen(user, "khai_thac.giao_nhan"):
            viec.append(_viec("Phiếu đã duyệt, chờ giao tài liệu", dp["giao"], f"{url}?loc={PT.DA_DUYET}"))
        viec.append(_viec("Tài liệu đang cho sử dụng", dp["dang_dung"], f"{url}?loc={PT.DANG_SU_DUNG}"))
        viec.append(_viec("Phiếu quá hạn trả", qua_han, f"{url}?loc=qua_han", "nguy" if qua_han else "thuong"))
    return the_so, viec
