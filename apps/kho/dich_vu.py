from django.core.exceptions import ValidationError
from django.db import transaction

from apps.nhat_ky import dich_vu as nhat_ky
from apps.nhat_ky.middleware import lay_ip, yeu_cau_hien_tai
from apps.nhat_ky.models import NhatKyHeThong

from .models import DiChuyenHop, Hop, ViTri

KHOA_SUC_CHUA = 734_201_002


def kiem_tra_suc_chua(vi_tri, them=1):
    """Báo lỗi nếu đặt thêm `them` hộp vào vi_tri làm vượt sức chứa ở vị trí đó hoặc cấp trên."""
    for nut in [vi_tri, *vi_tri.ds_to_tien()]:
        if nut.suc_chua_hop is not None:
            dang_co = nut.so_hop()
            if dang_co + them > nut.suc_chua_hop:
                raise ValidationError(f"{nut} đã đủ sức chứa ({dang_co}/{nut.suc_chua_hop} hộp).")


def _khoa():
    from django.db import connection

    with connection.cursor() as c:
        c.execute("SELECT pg_advisory_xact_lock(%s)", [KHOA_SUC_CHUA])


@transaction.atomic
def tao_hop(hop, nguoi_dung):
    _khoa()
    if not hop.vi_tri.con_su_dung:
        raise ValidationError("Vị trí đã ngừng sử dụng.")
    kiem_tra_suc_chua(hop.vi_tri)
    hop.nguoi_tao = nguoi_dung
    hop.save()
    DiChuyenHop.objects.create(hop=hop, tu_vi_tri=None, den_vi_tri=hop.vi_tri, ly_do="Đặt hộp lần đầu",
                               nguoi_thuc_hien=nguoi_dung)
    return hop


@transaction.atomic
def di_chuyen_hop(hop, den, ly_do, nguoi_dung):
    _khoa()
    hop = Hop.objects.select_for_update().get(pk=hop.pk)
    if den.pk == hop.vi_tri_id:
        raise ValidationError("Hộp đang ở vị trí này.")
    if not den.con_su_dung:
        raise ValidationError("Vị trí đến đã ngừng sử dụng.")
    if not (ly_do or "").strip():
        raise ValidationError("Phải ghi lý do di chuyển.")
    if hop.con_su_dung:
        # Hộp đang ở trong cây của `den` (ví dụ chuyển từ Ngăn lên Kệ cha) không làm tăng số hộp của tổ tiên chung.
        cung_nhanh = {v.pk for v in [den, *den.ds_to_tien()]} & {v.pk for v in [hop.vi_tri, *hop.vi_tri.ds_to_tien()]}
        for nut in [den, *den.ds_to_tien()]:
            if nut.pk in cung_nhanh or nut.suc_chua_hop is None:
                continue
            if nut.so_hop() + 1 > nut.suc_chua_hop:
                raise ValidationError(f"{nut} đã đủ sức chứa ({nut.so_hop()}/{nut.suc_chua_hop} hộp).")
    tu = hop.vi_tri
    DiChuyenHop.objects.create(hop=hop, tu_vi_tri=tu, den_vi_tri=den, ly_do=ly_do.strip(), nguoi_thuc_hien=nguoi_dung)
    Hop.objects.filter(pk=hop.pk).update(vi_tri=den)
    nhat_ky.ghi(NhatKyHeThong.HanhDong.DI_CHUYEN, nguoi_dung=nguoi_dung, dia_chi_ip=lay_ip(yeu_cau_hien_tai()),
                doi_tuong="kho.Hop", doi_tuong_id=hop.pk, mo_ta=f"{hop}: {tu.ma} → {den.ma}. Lý do: {ly_do.strip()}",
                du_lieu_truoc={"vi_tri": tu.ma}, du_lieu_sau={"vi_tri": den.ma})


def vi_tri_trong_pham_vi(nguoi_dung, ma_quyen):
    """Vị trí thuộc các kho có đơn vị quản lý nằm trong phạm vi được giao.

    Kho chưa gán đơn vị quản lý chỉ hiện với người có phạm vi toàn chi nhánh.
    """
    from django.db.models import Q

    from apps.tai_khoan.phan_quyen import _pham_vi_cua, phan_cong_hieu_luc

    pham_vi = _pham_vi_cua(phan_cong_hieu_luc(nguoi_dung), ma_quyen)
    if pham_vi is None:
        return ViTri.objects.all()
    return ViTri.objects.filter(Q(kho__isnull=True, don_vi_quan_ly_id__in=pham_vi)
                                | Q(kho__don_vi_quan_ly_id__in=pham_vi))
