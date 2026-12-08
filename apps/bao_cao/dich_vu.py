"""Số liệu thống kê chung, lấy trực tiếp từ dữ liệu hệ thống (chỉ đọc).

Chi nhánh dùng trang này làm báo cáo thống kê (02/12/2026). Nếu sau này có mẫu báo cáo định kỳ bắt buộc,
ánh xạ các số liệu dưới đây vào mẫu đó; không tự đặt chỉ tiêu mới.
"""
from django.db.models import Count, Q, Sum

from apps.dieu_chuyen.models import DongDieuChuyen, DotDieuChuyen
from apps.ho_so.models import HoSo
from apps.khai_thac.models import GiaoNhan, PhieuYeuCau
from apps.kho.models import Hop, ViTri
from apps.kiem_ke.models import DongKiemKe, DotKiemKe
from apps.to_chuc.models import DonVi
from apps.xet_huy.models import DongDanhMuc, DotXetHuy

HS = HoSo.TrangThai
# Hồ sơ lưu trữ đang quản lý: đã nộp lưu (kể cả chưa vào kho) đến trước khi tiêu hủy hoặc chuyển đi
DANG_QUAN_LY = (HS.DA_NOP_LUU, HS.TRONG_KHO, HS.CHO_HUY)


def _dvs(x):
    """Chuẩn hóa phạm vi đơn vị: None (toàn chi nhánh), một DonVi, hoặc tập id."""
    if x is None:
        return None
    return {x.pk} if isinstance(x, DonVi) else set(x)


def _dem_thoi_han():
    return {
        "tong": Count("id"),
        "vinh_vien": Count("id", filter=Q(thoi_han_loai="VINH_VIEN")),
        "co_thoi_han": Count("id", filter=Q(thoi_han_loai="SO_NAM")),
        "khac": Count("id", filter=~Q(thoi_han_loai__in=["VINH_VIEN", "SO_NAM"])),
    }


def ho_so_dang_quan_ly(dvs=None):
    """dvs: tập id đơn vị được tính; None là toàn chi nhánh (không giới hạn)."""
    dvs = _dvs(dvs)
    qs = HoSo.objects.filter(trang_thai__in=DANG_QUAN_LY)
    return qs if dvs is None else qs.filter(don_vi_id__in=dvs)


def theo_don_vi(dvs=None):
    dvs = _dvs(dvs)
    ten = dict(DonVi.objects.values_list("id", "ten"))
    ma = dict(DonVi.objects.values_list("id", "ma"))
    dong = list(ho_so_dang_quan_ly(dvs).values("don_vi_id").annotate(
        **_dem_thoi_han(),
        giay=Count("id", filter=Q(hinh_thuc=HoSo.HinhThuc.GIAY)),
        dien_tu=Count("id", filter=Q(hinh_thuc=HoSo.HinhThuc.DIEN_TU)),
        chua_vao_kho=Count("id", filter=Q(trang_thai=HS.DA_NOP_LUU)),
        cho_huy=Count("id", filter=Q(trang_thai=HS.CHO_HUY)),
        so_to=Sum("so_to_trang")).order_by())
    for d in dong:
        d["ma"], d["ten"] = ma.get(d["don_vi_id"], ""), ten.get(d["don_vi_id"], "")
        d["so_to"] = d["so_to"] or 0
    dong.sort(key=lambda d: d["ma"])
    return dong, _cong(dong)


def theo_nam(dvs=None):
    dvs = _dvs(dvs)
    dong = list(ho_so_dang_quan_ly(dvs).values("nam_ket_thuc").annotate(**_dem_thoi_han()).order_by())
    dong.sort(key=lambda d: (d["nam_ket_thuc"] is None, d["nam_ket_thuc"] or 0))
    return dong, _cong(dong)


def kho():
    """Mỗi kho (vị trí gốc): hộp đang dùng so với sức chứa khai báo ở cấp kho; số hồ sơ trong kho."""
    ket_qua = []
    for k in ViTri.objects.filter(vi_tri_cha__isnull=True).order_by("ma"):
        ids = k.ds_id_hau_due() | {k.pk}
        so_hop = Hop.objects.filter(vi_tri_id__in=ids, con_su_dung=True).count()
        ket_qua.append({
            "kho": k, "so_hop": so_hop, "suc_chua": k.suc_chua_hop,
            "ty_le": round(so_hop * 100 / k.suc_chua_hop) if k.suc_chua_hop else None,
            "so_ho_so": HoSo.objects.filter(Q(hop__vi_tri_id__in=ids) | Q(vi_tri_id__in=ids),
                                            trang_thai__in=(HS.TRONG_KHO, HS.CHO_HUY)).count(),
        })
    return ket_qua


def trong_ky(tu, den, dvs=None):
    """Hoạt động có ngày trong [tu, den] (ngày, tính theo giờ địa phương). dvs: tập id đơn vị, None là toàn chi nhánh;
    khi có giới hạn, mọi số liệu chỉ tính hồ sơ của các đơn vị đó."""
    dvs = _dvs(dvs)
    hs = HoSo.objects.all() if dvs is None else HoSo.objects.filter(don_vi_id__in=dvs)
    giao = GiaoNhan.objects.filter(thoi_gian_giao__date__range=(tu, den))
    if dvs is not None:
        giao = giao.filter(phieu__ho_so__don_vi_id__in=dvs).distinct()
    phieu = PhieuYeuCau.objects.filter(pk__in=giao.values("phieu_id"))
    khai_thac = [{"hinh_thuc": ten, "so_phieu": phieu.filter(hinh_thuc=ma).count(),
                  "so_luong": giao.filter(phieu__hinh_thuc=ma).aggregate(n=Sum("so_luong"))["n"] or 0}
                 for ma, ten in PhieuYeuCau.HinhThuc.choices]
    dot_huy = DotXetHuy.objects.filter(trang_thai=DotXetHuy.TrangThai.HOAN_TAT, huy_ngay__range=(tu, den))
    da_huy = DongDanhMuc.objects.filter(dot__in=dot_huy, da_huy=True)
    dot_kk = DotKiemKe.objects.filter(trang_thai=DotKiemKe.TrangThai.HOAN_TAT, ngay_ket_thuc__date__range=(tu, den))
    dong_kk = DongKiemKe.objects.filter(hop_kiem_ke__dot__in=dot_kk)
    KQ = DongKiemKe.KetQua
    dot_dc = DotDieuChuyen.objects.filter(trang_thai=DotDieuChuyen.TrangThai.DA_DIEU_CHUYEN,
                                          thoi_diem_xac_nhan__date__range=(tu, den))
    dong_dc = DongDieuChuyen.objects.filter(dot__in=dot_dc, con_trong_dot=True)
    if dvs is not None:
        da_huy = da_huy.filter(ho_so__don_vi_id__in=dvs)
        dong_dc = dong_dc.filter(don_vi_cu_id__in=dvs)
        dot_huy = dot_huy.filter(dong__ho_so__don_vi_id__in=dvs).distinct()
        dot_kk = dot_kk.filter(hop__dong__ho_so__don_vi_id__in=dvs).distinct()
        dong_kk = dong_kk.filter(ho_so__don_vi_id__in=dvs)
        dot_dc = dot_dc.filter(dong__don_vi_cu_id__in=dvs).distinct()
    return {
        "tiep_nhan": hs.filter(dot_nop_luu__thoi_diem_tiep_nhan__date__range=(tu, den)).count(),
        "nhap_kho": hs.filter(dot_nhap_kho__thoi_diem_nhap_kho__date__range=(tu, den)).count(),
        "du_lieu_cu": hs.filter(nguon=HoSo.Nguon.DU_LIEU_CU, ngay_tao__date__range=(tu, den)).count(),
        "khai_thac": khai_thac,
        "khai_thac_phieu": phieu.count(),
        "khai_thac_ngoai": phieu.filter(ben_ngoai=True).count(),
        "dot_huy": dot_huy.count(),
        "da_huy": da_huy.count(),
        "dot_kiem_ke": dot_kk.count(),
        "kk_thieu": dong_kk.filter(ket_qua=KQ.THIEU, dang_muon=False).count(),
        "kk_hu_hong": dong_kk.filter(ket_qua=KQ.HU_HONG).count(),
        "kk_thua": dong_kk.filter(ket_qua=KQ.THUA).count(),
        "dieu_chuyen": [{"loai": ten, "so_dot": dot_dc.filter(loai=ma).count(),
                         "so_ho_so": dong_dc.filter(dot__loai=ma).count()}
                        for ma, ten in DotDieuChuyen.Loai.choices],
    }


def hien_tai(dvs=None):
    """Số liệu tại thời điểm xem, không theo kỳ."""
    dvs = _dvs(dvs)
    from apps.khai_thac.dich_vu import qua_han
    from apps.xet_huy.dich_vu import ho_so_dang_xet, ho_so_het_han

    het_han = ho_so_het_han().exclude(pk__in=ho_so_dang_xet().values("pk"))
    qh = qua_han()
    if dvs is not None:
        het_han = het_han.filter(don_vi_id__in=dvs)
        qh = qh.filter(ho_so__don_vi_id__in=dvs).distinct()
    return {"het_han_chua_xet": het_han.count(), "qua_han_tra": qh.count()}


def _cong(dong):
    tong = {}
    for d in dong:
        for k, v in d.items():
            if isinstance(v, int) and not isinstance(v, bool) and k not in ("don_vi_id", "nam_ket_thuc"):
                tong[k] = tong.get(k, 0) + v
    return tong
