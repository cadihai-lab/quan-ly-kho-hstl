from django.contrib.auth.signals import user_logged_in, user_logged_out
from django.db.models.signals import m2m_changed, post_delete, post_save
from django.dispatch import receiver

from apps.nhat_ky import dich_vu as nhat_ky
from apps.nhat_ky.middleware import lay_ip, yeu_cau_hien_tai
from apps.nhat_ky.models import NhatKyHeThong
from apps.to_chuc.models import DonVi

from .models import PhanCong, VaiTro


@receiver(user_logged_in)
def _dang_nhap(sender, request, user, **kwargs):
    nhat_ky.ghi(NhatKyHeThong.HanhDong.DANG_NHAP, nguoi_dung=user, dia_chi_ip=lay_ip(request))


@receiver(user_logged_out)
def _dang_xuat(sender, request, user, **kwargs):
    if user is not None:
        nhat_ky.ghi(NhatKyHeThong.HanhDong.DANG_XUAT, nguoi_dung=user, dia_chi_ip=lay_ip(request))


@receiver(m2m_changed, sender=VaiTro.quyen.through)
def _doi_quyen_vai_tro(sender, instance, action, pk_set, **kwargs):
    if action not in {"pre_add", "pre_remove", "pre_clear", "post_add", "post_remove", "post_clear"}:
        return
    if action.startswith("pre_"):
        instance._quyen_truoc = sorted(instance.quyen.values_list("ma", flat=True))
        return
    truoc = getattr(instance, "_quyen_truoc", None)
    sau = sorted(instance.quyen.values_list("ma", flat=True))
    if truoc == sau:
        return
    request = yeu_cau_hien_tai()
    nhat_ky.ghi(
        NhatKyHeThong.HanhDong.SUA,
        nguoi_dung=getattr(request, "user", None),
        dia_chi_ip=lay_ip(request),
        doi_tuong="tai_khoan.VaiTro",
        doi_tuong_id=instance.pk,
        mo_ta=f"Đổi quyền của vai trò {instance.ten}",
        du_lieu_truoc={"quyen": truoc},
        du_lieu_sau={"quyen": sau},
    )


@receiver(m2m_changed, sender=VaiTro.quyen.through, dispatch_uid="xoa_bo_nho_quyen_vai_tro")
@receiver(post_save, sender=PhanCong, dispatch_uid="xoa_bo_nho_quyen_phan_cong")
@receiver(post_delete, sender=PhanCong, dispatch_uid="xoa_bo_nho_quyen_phan_cong_xoa")
@receiver(post_save, sender=DonVi, dispatch_uid="xoa_bo_nho_quyen_don_vi")
def _xoa_bo_nho_quyen(sender, **kwargs):
    """Phân công hoặc quyền của vai trò đổi giữa một yêu cầu: lần kiểm tra quyền sau phải đọc lại CSDL."""
    from .phan_quyen import xoa_bo_nho_quyen

    xoa_bo_nho_quyen()
