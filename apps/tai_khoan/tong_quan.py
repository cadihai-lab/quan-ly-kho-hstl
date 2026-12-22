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
    from apps.ho_so.views import _co_the_xem, dot_con_ho_so, dot_trong_pham_vi, ho_so_trong_pham_vi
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
            {"ten": "Hồ sơ đang quản lý", "so": d["quan_ly"], "url": ds, "kieu": "chinh", "bt": "ho-so", "phu": "Tổng hồ sơ"},
            {"ten": "Trong kho", "so": d["trong_kho"], "url": f"{ds}?trang_thai={HS.TRONG_KHO}", "kieu": "xanh", "bt": "kho", "phu": "Đã xếp lên kệ"},
            {"ten": "Đã nộp lưu, chưa vào kho", "so": d["chua_vao_kho"], "url": f"{ds}?trang_thai={HS.DA_NOP_LUU}",
             "kieu": "vang", "bt": "nhap-kho", "phu": "Chờ xếp vào kho"},
            {"ten": "Cần rà soát", "so": d["ra_soat"], "url": f"{ds}?ra_soat=1", "kieu": "xam", "bt": "kiem-ke", "phu": "Thiếu thông tin"},
        ]
        if co_quyen(user, "ho_so.tiep_nhan"):
            n = dot_con_ho_so(dot_trong_pham_vi(user)).filter(trang_thai=DotNopLuu.TrangThai.CHO_TIEP_NHAN).count()
            viec.append(_viec("Đợt nộp lưu chờ lưu trữ nhập", n,
                              f"{reverse('dot_nop_luu_ds')}?trang_thai={DotNopLuu.TrangThai.CHO_TIEP_NHAN}"))
        cho = (("ho_so.kiem_soat_nop_luu", DotNopLuu.TrangThai.CHO_KIEM_SOAT, "Đợt nộp lưu chờ kiểm soát"),
               ("ho_so.duyet_nop_luu", DotNopLuu.TrangThai.CHO_PHE_DUYET, "Đợt nộp lưu chờ phê duyệt"))
        for quyen, tt, ten in cho:
            if co_quyen(user, quyen):
                n = dot_con_ho_so(dot_trong_pham_vi(user)).filter(trang_thai=tt).count()
                viec.append(_viec(ten, n, f"{reverse('dot_nop_luu_ds')}?trang_thai={tt}"))
        if co_quyen(user, "ho_so.duyet_xoa"):
            from apps.ho_so.models import DeXuatXoa

            n = DeXuatXoa.objects.filter(trang_thai=DeXuatXoa.TrangThai.CHO_DUYET,
                                         ho_so__in=ho_so_trong_pham_vi(user).values("pk")).count()
            viec.append(_viec("Đề xuất xóa hồ sơ chờ duyệt", n, reverse("de_xuat_xoa_ds")))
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
    from apps.xet_huy.dich_vu import tham_gia_hoi_dong
    from apps.xet_huy.models import DotXetHuy

    # Theo tư cách thành viên của từng đợt, không theo vai trò; không là thành viên thì không hiện dòng này.
    cho_y_kien = tham_gia_hoi_dong(user).filter(dot__trang_thai=DotXetHuy.TrangThai.HOI_DONG, gui_luc__isnull=True).count()
    if cho_y_kien:
        viec.append(_viec("Danh mục xét hủy chờ ý kiến của bạn (thành viên Hội đồng)", cho_y_kien,
                          reverse("hoi_dong_xet_huy_ds")))
    return the_so, viec


def bieu_do(user):
    """Biểu đồ trang Tổng quan: hồ sơ đang quản lý theo đơn vị, theo năm kết thúc, cơ cấu thời hạn.

    Chỉ trong phạm vi người dùng được xem hồ sơ; None nếu không xem được hồ sơ nào.
    """
    from urllib.parse import urlencode

    from apps.ho_so.views import _co_the_xem, ho_so_trong_pham_vi

    from .bieu_do import co_cau_thoi_han

    if not _co_the_xem(user):
        return None
    qs = ho_so_trong_pham_vi(user).filter(trang_thai__in=(HS.DA_NOP_LUU, HS.TRONG_KHO, HS.CHO_HUY))
    ds = reverse("ho_so_ds")

    def lk(**loc):  # liên kết danh sách hồ sơ đang quản lý, đúng phạm vi số trên biểu đồ
        return f"{ds}?{urlencode({'trang_thai': 'DANG_QUAN_LY', **loc})}"

    dv = list(qs.values("don_vi_id", "don_vi__ten").annotate(so=Count("id")).order_by("-so", "don_vi__ten")[:8])
    theo_dv = [{"nhan": d["don_vi__ten"], "so": d["so"], "url": lk(don_vi=d["don_vi_id"], chi_don_vi=1),
                "goi_y": "Xem hồ sơ của đơn vị"}
               for d in dv]
    nam = list(qs.exclude(nam_ket_thuc__isnull=True).values("nam_ket_thuc").annotate(so=Count("id"))
               .order_by("-nam_ket_thuc")[:20])
    theo_nam = [{"nhan": d["nam_ket_thuc"], "so": d["so"], "url": lk(nam_tu=d["nam_ket_thuc"], nam_den=d["nam_ket_thuc"])}
                for d in reversed(nam)]
    th = qs.aggregate(vv=Count("id", filter=Q(thoi_han_loai="VINH_VIEN")),
                      sn=Count("id", filter=Q(thoi_han_loai="SO_NAM")), tong=Count("id"))
    phan, tong = co_cau_thoi_han(th["vv"], th["sn"], th["tong"] - th["vv"] - th["sn"], url=lambda m: lk(thoi_han=m))
    return {
        "theo_dv": theo_dv, "toi_da_dv": max([d["so"] for d in theo_dv] or [0]),
        "theo_nam": theo_nam, "toi_da_nam": max([d["so"] for d in theo_nam] or [0]),
        "thoi_han": phan, "tong": tong,
    }
