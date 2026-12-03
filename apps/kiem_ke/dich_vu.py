"""Nghiệp vụ kiểm kê kho (QĐ 424 Đ10). Chi nhánh xác nhận cách làm 02/12/2026; biên bản theo mẫu tự do.

Kiểm kê chỉ ghi nhận; không tự đổi trạng thái, vị trí hồ sơ.
"""
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.ho_so.models import HoSo
from apps.kho.models import Hop

from .models import DongKiemKe, DotKiemKe, HopKiemKe

TT = DotKiemKe.TrangThai
KQ = DongKiemKe.KetQua
# Hồ sơ được coi là đang nằm trong hộp theo hệ thống
TRONG_HOP = (HoSo.TrangThai.TRONG_KHO, HoSo.TrangThai.CHO_HUY)


def _khoa(dot):
    return DotKiemKe.objects.select_for_update(of=("self",)).get(pk=dot.pk)


@transaction.atomic
def tao_dot(nguoi_dung, *, ten, pham_vi, loai=DotKiemKe.Loai.DINH_KY, can_cu="", thanh_phan=""):
    from apps.khai_thac.dich_vu import ho_so_dang_su_dung

    ids_vi_tri = pham_vi.ds_id_hau_due() | {pham_vi.pk}
    ds_hop = list(Hop.objects.select_for_update().filter(vi_tri_id__in=ids_vi_tri, con_su_dung=True).order_by("ma"))
    # Hồ sơ để rời: mỗi tầng kệ có hồ sơ để rời là một đơn vị kiểm
    tang_de_roi = sorted(set(HoSo.objects.filter(vi_tri_id__in=ids_vi_tri, trang_thai__in=TRONG_HOP)
                             .values_list("vi_tri_id", flat=True)))
    if not ds_hop and not tang_de_roi:
        raise ValidationError("Phạm vi này không có hộp/cặp/bìa đang sử dụng hay hồ sơ để rời nào.")
    trung = HopKiemKe.objects.filter(Q(hop__in=ds_hop) | Q(hop__isnull=True, vi_tri_id__in=tang_de_roi),
                                     dot__trang_thai=TT.DANG_KIEM).select_related("dot", "hop", "vi_tri")
    if trung.exists():
        t = trung.first()
        raise ValidationError(f"{t} đang thuộc {t.dot} chưa kết thúc.")
    dot = DotKiemKe.objects.create(ten=ten.strip(), loai=loai, pham_vi=pham_vi, can_cu=(can_cu or "").strip(),
                                   thanh_phan=(thanh_phan or "").strip(), nguoi_lap=nguoi_dung)
    dang_muon = set(ho_so_dang_su_dung().values_list("pk", flat=True))
    for h in ds_hop:
        hk = HopKiemKe.objects.create(dot=dot, hop=h, vi_tri_id=h.vi_tri_id)
        DongKiemKe.objects.bulk_create([
            DongKiemKe(hop_kiem_ke=hk, ho_so=hs, dang_muon=hs.pk in dang_muon)
            for hs in HoSo.objects.filter(hop=h, trang_thai__in=TRONG_HOP).order_by("ho_so_so", "id")])
    for vt_id in tang_de_roi:
        hk = HopKiemKe.objects.create(dot=dot, hop=None, vi_tri_id=vt_id)
        DongKiemKe.objects.bulk_create([
            DongKiemKe(hop_kiem_ke=hk, ho_so=hs, dang_muon=hs.pk in dang_muon)
            for hs in HoSo.objects.filter(vi_tri_id=vt_id, trang_thai__in=TRONG_HOP).order_by("ho_so_so", "id")])
    return dot


@transaction.atomic
def ghi_hop(hop_kiem_ke, nguoi_dung, *, ket_qua, khong_tim_thay=False, sai_vi_tri="", tinh_trang=""):
    """ket_qua: {dong_id: (ma_ket_qua, ghi_chu)} cho các hồ sơ hệ thống ghi trong hộp."""
    hk = HopKiemKe.objects.select_for_update().select_related("dot").get(pk=hop_kiem_ke.pk)
    if hk.dot.trang_thai != TT.DANG_KIEM:
        raise ValidationError("Đợt kiểm kê đã kết thúc.")
    dong = {d.pk: d for d in hk.dong.filter(theo_he_thong=True).select_for_update(of=("self",))}
    loi = []
    for d in dong.values():
        if khong_tim_thay:
            d.ket_qua, d.ghi_chu = KQ.THIEU, "Không tìm thấy hộp" if hk.hop_id else "Không thấy trên tầng kệ"
            continue
        kq, ghi_chu = ket_qua.get(d.pk, (KQ.CHUA_KIEM, ""))
        if kq not in (KQ.CO, KQ.THIEU, KQ.HU_HONG):
            loi.append(f"Chưa ghi kết quả: {d.ho_so}")
            continue
        if kq == KQ.HU_HONG and not (ghi_chu or "").strip():
            loi.append(f"Ghi tình trạng hư hỏng: {d.ho_so}")
            continue
        d.ket_qua, d.ghi_chu = kq, (ghi_chu or "").strip()[:500]
    if loi:
        raise ValidationError(loi[:10])
    DongKiemKe.objects.bulk_update(dong.values(), ["ket_qua", "ghi_chu"])
    hk.da_kiem, hk.khong_tim_thay = True, khong_tim_thay
    hk.sai_vi_tri, hk.tinh_trang = (sai_vi_tri or "").strip()[:255], (tinh_trang or "").strip()[:500]
    hk.nguoi_kiem, hk.thoi_diem = nguoi_dung, timezone.now()
    hk.save()
    return hk


@transaction.atomic
def them_thua(hop_kiem_ke, nguoi_dung, *, ho_so=None, mo_ta="", ghi_chu=""):
    """Hồ sơ có trong hộp (hoặc trên tầng kệ) nhưng hệ thống không ghi ở đó."""
    hk = HopKiemKe.objects.select_for_update().select_related("dot").get(pk=hop_kiem_ke.pk)
    if hk.dot.trang_thai != TT.DANG_KIEM:
        raise ValidationError("Đợt kiểm kê đã kết thúc.")
    mo_ta = (mo_ta or "").strip()
    if ho_so is None and not mo_ta:
        raise ValidationError("Chọn hồ sơ trong hệ thống hoặc ghi mô tả hồ sơ thừa.")
    if ho_so is not None and hk.dong.filter(ho_so=ho_so).exists():
        raise ValidationError("Hồ sơ này đã có trong danh sách.")
    return DongKiemKe.objects.create(hop_kiem_ke=hk, ho_so=ho_so, mo_ta=mo_ta[:500], theo_he_thong=False,
                                     ket_qua=KQ.THUA, ghi_chu=(ghi_chu or "").strip()[:500])


@transaction.atomic
def ket_thuc(dot, nguoi_dung, *, thanh_phan, ket_luan=""):
    dot = _khoa(dot)
    if dot.trang_thai != TT.DANG_KIEM:
        raise ValidationError("Đợt không ở trạng thái đang kiểm kê.")
    con = dot.hop.filter(da_kiem=False).count()
    if con:
        raise ValidationError(f"Còn {con} hộp/cặp/bìa hoặc tầng để rời chưa kiểm.")
    if not (thanh_phan or "").strip():
        raise ValidationError("Ghi thành phần tham gia kiểm kê.")
    dot.thanh_phan, dot.ket_luan = thanh_phan.strip(), (ket_luan or "").strip()
    dot.trang_thai, dot.ngay_ket_thuc = TT.HOAN_TAT, timezone.now()
    dot.save()
    return dot


@transaction.atomic
def dung(dot, nguoi_dung, ly_do):
    dot = _khoa(dot)
    if dot.trang_thai != TT.DANG_KIEM:
        raise ValidationError("Đợt không ở trạng thái đang kiểm kê.")
    if not (ly_do or "").strip():
        raise ValidationError("Ghi lý do dừng.")
    dot.trang_thai, dot.ly_do_dung, dot.ngay_ket_thuc = TT.DUNG, ly_do.strip(), timezone.now()
    dot.save()
    return dot


def tong_hop(dot):
    dong = DongKiemKe.objects.filter(hop_kiem_ke__dot=dot)
    he_thong = dong.filter(theo_he_thong=True)
    return {
        "so_hop": dot.hop.count(), "hop_da_kiem": dot.hop.filter(da_kiem=True).count(),
        "hop_khong_thay": dot.hop.filter(khong_tim_thay=True).count(),
        "hop_sai_vi_tri": dot.hop.exclude(sai_vi_tri="").count(),
        "theo_so": he_thong.count(), "co": he_thong.filter(ket_qua=KQ.CO).count(),
        "hu_hong": he_thong.filter(ket_qua=KQ.HU_HONG).count(),
        "thieu": he_thong.filter(ket_qua=KQ.THIEU, dang_muon=False).count(),
        "thieu_dang_muon": he_thong.filter(ket_qua=KQ.THIEU, dang_muon=True).count(),
        "thua": dong.filter(theo_he_thong=False).count(),
        "chua_kiem": he_thong.filter(ket_qua=KQ.CHUA_KIEM).count(),
    }


def chenh_lech(dot):
    """Các dòng cần xử lý: thiếu (không kể đang mượn), hư hỏng, thừa."""
    from django.db.models import Q

    return (DongKiemKe.objects.filter(hop_kiem_ke__dot=dot)
            .filter(Q(ket_qua=KQ.THIEU, dang_muon=False) | Q(ket_qua=KQ.HU_HONG) | Q(ket_qua=KQ.THUA))
            .select_related("hop_kiem_ke__hop", "hop_kiem_ke__vi_tri", "ho_so__hop__vi_tri", "ho_so__vi_tri",
                            "ho_so__phong")
            .order_by("ket_qua", "hop_kiem_ke__hop__ma", "hop_kiem_ke__vi_tri__ma", "id"))
