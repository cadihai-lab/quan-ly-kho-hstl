from django.contrib.auth.signals import user_logged_in, user_logged_out
from django.db.models.signals import m2m_changed
from django.dispatch import receiver

from apps.nhat_ky import dich_vu as nhat_ky
from apps.nhat_ky.middleware import lay_ip, yeu_cau_hien_tai
from apps.nhat_ky.models import NhatKyHeThong

from .models import VaiTro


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
