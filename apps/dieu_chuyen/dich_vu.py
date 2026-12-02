"""Nghiệp vụ điều chuyển hồ sơ (chi nhánh xác nhận 02/12/2026; QĐ 424 Đ35–37 cho trường hợp tổ chức lại).

Luồng chung: cán bộ lưu trữ lập đợt, chọn hồ sơ, gửi; Lãnh đạo lưu trữ (khác người lập) xác nhận thì:
- DON_VI: hồ sơ chuyển sang đơn vị nhận;
- HOP: hồ sơ chuyển sang hộp đích (kho khác trong chi nhánh);
- NGOAI: hồ sơ chuyển trạng thái "đã chuyển ra kho, chi nhánh khác", vẫn giữ thông tin.
Hồ sơ đang cho mượn phải nhận lại trước khi chuyển hộp hoặc chuyển ra ngoài. Không sửa sau khi đã điều chuyển.
"""
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.ho_so.models import HoSo

from .models import DongDieuChuyen, DotDieuChuyen

TT = DotDieuChuyen.TrangThai
HS = HoSo.TrangThai
L = DotDieuChuyen.Loai
DUOC_CHUYEN = {L.DON_VI: (HS.DA_NOP_LUU, HS.TRONG_KHO, HS.CHO_HUY), L.HOP: (HS.TRONG_KHO,),
               L.NGOAI: (HS.DA_NOP_LUU, HS.TRONG_KHO)}


def _khoa(dot):
    return DotDieuChuyen.objects.select_for_update(of=("self",)).get(pk=dot.pk)


def ho_so_dang_trong_dot():
    return HoSo.objects.filter(dieu_chuyen__con_trong_dot=True,
                               dieu_chuyen__dot__trang_thai__in=[TT.NHAP, TT.CHO_XAC_NHAN])


def ung_vien(dot):
    nguon = {"hop_id": dot.tu_hop_id} if dot.loai == L.HOP else {"don_vi_id": dot.tu_don_vi_id}
    return (HoSo.objects.filter(trang_thai__in=DUOC_CHUYEN[dot.loai], **nguon)
            .exclude(pk__in=ho_so_dang_trong_dot().values("pk")))


@transaction.atomic
def them_ho_so(dot, nguoi_dung, ds_ho_so):
    dot = _khoa(dot)
    if dot.trang_thai != TT.NHAP:
        raise ValidationError("Đợt không ở trạng thái đang lập.")
    ids = [h.pk for h in ds_ho_so]
    if not ids:
        raise ValidationError("Chọn ít nhất một hồ sơ.")
    hop_le = set(ung_vien(dot).filter(pk__in=ids).values_list("pk", flat=True))
    sai = [h for h in ds_ho_so if h.pk not in hop_le]
    if sai:
        raise ValidationError("Hồ sơ không thuộc đơn vị/hộp nguồn, không ở trạng thái được chuyển hoặc đang "
                              "trong đợt khác: " + "; ".join(str(h) for h in sai[:5]))
    DongDieuChuyen.objects.bulk_create([DongDieuChuyen(dot=dot, ho_so=h, don_vi_cu_id=h.don_vi_id, hop_cu_id=h.hop_id,
                                                       trang_thai_cu=h.trang_thai) for h in ds_ho_so])
    return len(ds_ho_so)


@transaction.atomic
def bo_ra(dot, dong_id):
    dot = _khoa(dot)
    if dot.trang_thai != TT.NHAP:
        raise ValidationError("Đợt không ở trạng thái đang lập.")
    d = DongDieuChuyen.objects.select_for_update().get(dot=dot, pk=dong_id, con_trong_dot=True)
    d.con_trong_dot = False
    d.save()


@transaction.atomic
def gui(dot, nguoi_dung):
    dot = _khoa(dot)
    if dot.trang_thai != TT.NHAP:
        raise ValidationError("Đợt không ở trạng thái đang lập.")
    if not dot.dong.filter(con_trong_dot=True).exists():
        raise ValidationError("Đợt chưa có hồ sơ.")
    dot.trang_thai, dot.ly_do = TT.CHO_XAC_NHAN, ""
    dot.save()
    return dot


@transaction.atomic
def xac_nhan(dot, nguoi_dung, *, dong_y, ly_do=""):
    dot = _khoa(dot)
    if dot.trang_thai != TT.CHO_XAC_NHAN:
        raise ValidationError("Đợt không ở trạng thái chờ xác nhận.")
    if nguoi_dung.pk == dot.nguoi_lap_id:
        raise ValidationError("Người lập không tự xác nhận.")
    if not dong_y:
        if not (ly_do or "").strip():
            raise ValidationError("Ghi lý do trả lại.")
        dot.trang_thai, dot.ly_do = TT.NHAP, ly_do.strip()
        dot.save()
        return dot
    from apps.khai_thac.dich_vu import ho_so_dang_su_dung

    dong = list(dot.dong.filter(con_trong_dot=True))
    khoa = {h.pk: h for h in HoSo.objects.select_for_update(of=("self",)).filter(pk__in=[d.ho_so_id for d in dong])}
    def nguon_doi(h):
        return h.hop_id != dot.tu_hop_id if dot.loai == L.HOP else h.don_vi_id != dot.tu_don_vi_id

    sai = [h for h in khoa.values() if nguon_doi(h) or h.trang_thai not in DUOC_CHUYEN[dot.loai]]
    if sai:
        raise ValidationError("Hồ sơ đã thay đổi từ lúc lập đợt: " + "; ".join(str(h) for h in sai[:5]))
    if dot.loai in (L.HOP, L.NGOAI):
        dang_dung = list(ho_so_dang_su_dung().filter(pk__in=khoa).distinct())
        if dang_dung:
            raise ValidationError("Hồ sơ đang cho mượn, phải nhận lại trước: "
                                  + "; ".join(str(h) for h in dang_dung[:5]))
    if dot.loai == L.DON_VI:
        ma = {h.ma.lower() for h in khoa.values() if h.ma}
        trung = [h for h in HoSo.objects.filter(don_vi_id=dot.den_don_vi_id).exclude(trang_thai=HS.HUY_NHAP)
                 if h.ma and h.ma.lower() in ma]
        if trung:
            raise ValidationError("Đơn vị nhận đã có hồ sơ cùng mã: " + "; ".join(h.ma for h in trung[:5])
                                  + ". Sửa mã trước khi điều chuyển.")
    elif dot.loai == L.HOP:
        from apps.kho.models import Hop

        den = Hop.objects.select_for_update().get(pk=dot.den_hop_id)
        if not den.con_su_dung:
            raise ValidationError("Hộp đích đã ngừng sử dụng.")
    for h in khoa.values():  # save() ghi nhật ký SỬA qua theo_doi
        if dot.loai == L.DON_VI:
            h.don_vi_id = dot.den_don_vi_id
        elif dot.loai == L.HOP:
            h.hop_id = dot.den_hop_id
        else:
            h.trang_thai = HS.DA_CHUYEN_DI
        h.save()
    dot.trang_thai, dot.nguoi_xac_nhan, dot.thoi_diem_xac_nhan = TT.DA_DIEU_CHUYEN, nguoi_dung, timezone.now()
    dot.save()
    return dot


@transaction.atomic
def huy(dot, nguoi_dung, ly_do):
    dot = _khoa(dot)
    if dot.trang_thai not in (TT.NHAP, TT.CHO_XAC_NHAN):
        raise ValidationError("Đợt đã điều chuyển, không hủy được.")
    if not (ly_do or "").strip():
        raise ValidationError("Ghi lý do hủy.")
    dot.trang_thai, dot.ly_do = TT.HUY, ly_do.strip()
    dot.save()
    return dot
