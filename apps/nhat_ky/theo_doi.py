"""Tự động ghi nhật ký khi tạo hoặc sửa các bản ghi được đăng ký theo dõi."""
from django.apps import apps
from django.db.models.signals import post_save, pre_save
from django.forms.models import model_to_dict

from . import dich_vu
from .middleware import lay_ip, yeu_cau_hien_tai
from .models import NhatKyHeThong

TRUONG_AN = {"password"}  # không bao giờ đưa vào nhật ký
# Thay đổi chỉ ở các trường này không sinh dòng "Sửa" (đã có dòng nhật ký riêng, ví dụ đăng nhập sai).
TRUONG_BO_QUA = {"ngay_cap_nhat", "last_login", "so_lan_dang_nhap_sai", "khoa_den"}
_da_dang_ky = set()


def anh_chup(instance):
    du_lieu = model_to_dict(instance)
    for f in instance._meta.concrete_fields:
        if f.name not in du_lieu:
            du_lieu[f.name] = f.value_from_object(instance)
    for t in TRUONG_AN:
        du_lieu.pop(t, None)
    for k, v in list(du_lieu.items()):
        if hasattr(v, "pk"):
            du_lieu[k] = v.pk
        elif isinstance(v, (list, tuple)):
            du_lieu[k] = sorted(getattr(x, "pk", x) for x in v)
    return du_lieu


def _truoc_khi_luu(sender, instance, **kwargs):
    if instance.pk:
        cu = sender.objects.filter(pk=instance.pk).first()
        instance._nhat_ky_truoc = anh_chup(cu) if cu else None
    else:
        instance._nhat_ky_truoc = None


def _sau_khi_luu(sender, instance, created, raw=False, **kwargs):
    if raw:
        return
    truoc = getattr(instance, "_nhat_ky_truoc", None)
    sau = anh_chup(instance)
    if not created and truoc is not None:
        thay_doi = {k for k in sau if truoc.get(k) != sau.get(k)}
        thay_doi -= TRUONG_BO_QUA
        if not thay_doi:
            return
        truoc = {k: truoc.get(k) for k in sorted(thay_doi)}
        sau = {k: sau.get(k) for k in sorted(thay_doi)}
    request = yeu_cau_hien_tai()
    dich_vu.ghi(
        NhatKyHeThong.HanhDong.TAO if created else NhatKyHeThong.HanhDong.SUA,
        nguoi_dung=getattr(request, "user", None),
        dia_chi_ip=lay_ip(request),
        doi_tuong=sender._meta.label,
        doi_tuong_id=instance.pk,
        mo_ta=str(instance),
        du_lieu_truoc=None if created else truoc,
        du_lieu_sau=sau,
    )


def dang_ky(model):
    if model in _da_dang_ky:
        return
    pre_save.connect(_truoc_khi_luu, sender=model, weak=False, dispatch_uid=f"nk_pre_{model._meta.label}")
    post_save.connect(_sau_khi_luu, sender=model, weak=False, dispatch_uid=f"nk_post_{model._meta.label}")
    _da_dang_ky.add(model)


def dang_ky_mac_dinh():
    for nhan in ["to_chuc.DonVi", "tai_khoan.NguoiDung", "tai_khoan.VaiTro", "tai_khoan.PhanCong",
                 "danh_muc.BangDanhMuc", "danh_muc.LoaiHoSo", "kho.ViTri", "kho.Hop",
                 "ho_so.Phong", "ho_so.HoSo", "ho_so.DotNopLuu", "ho_so.DotNhapKho",
                 "khai_thac.PhieuYeuCau", "khai_thac.GiaoNhan", "khai_thac.BienBanHuHong",
                 "xet_huy.DotXetHuy", "xet_huy.DongDanhMuc", "xet_huy.ThanhVienHoiDong", "xet_huy.YKienGiuLai",
                 "xet_huy.TepDot",
                 "kiem_ke.DotKiemKe", "kiem_ke.HopKiemKe", "kiem_ke.DongKiemKe",
                 "dieu_chuyen.DotDieuChuyen", "dieu_chuyen.DongDieuChuyen"]:
        dang_ky(apps.get_model(nhan))
